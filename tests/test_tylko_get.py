"""Tylko odczyt: kod wysyła do API GetResponse i MailerLite wyłącznie zapytania GET.

Dwie warstwy (bez klucza i bez internetu):
1. Kontrola statyczna całego kodu wtyczki (skills/*/scripts, hooks): jedyne miejsce, które łączy się z siecią,
   to `_OTWIERACZ.open(urllib.request.Request(url, headers=...))` — bez treści (data) i bez innej metody (method).
   Żadnych innych bibliotek sieciowych ani niskopoziomowych połączeń.
2. Atrapa klienta: klasa klienta API z każdego skryptu wysyła zapytanie przez atrapę, która odrzuca wszystko poza GET.
   Pełny audyt na atrapie (każda dozwolona ścieżka, sprawdzenie metody każdego zapytania) robi test kanarek.

Plus: klucz z konfiguracji wtyczki (userConfig) — hak startu sesji i odczyt w skryptach.
"""
import ast
import io
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GR_DIR = os.path.join(KORZEN, "skills", "audyt-getresponse", "scripts")
ML_DIR = os.path.join(KORZEN, "skills", "audyt-mailerlite", "scripts")
HAK = os.path.join(KORZEN, "hooks", "klucz_z_konfiguracji.py")
sys.path.insert(0, GR_DIR)
sys.path.insert(0, ML_DIR)
import audyt_getresponse as G  # noqa: E402
import audyt_mailerlite as M  # noqa: E402
import wspolne  # noqa: E402


def pliki_kodu():
    for katalog in (os.path.join(KORZEN, "skills"), os.path.join(KORZEN, "hooks")):
        for kat, _, nazwy in os.walk(katalog):
            for n in sorted(nazwy):
                if n.endswith(".py"):
                    yield os.path.join(kat, n)


def drzewo_kodu(p):
    with open(p, encoding="utf-8") as f:
        return ast.parse(f.read(), p)


def nazwa(wezel):
    """Pełna nazwa wywoływanego obiektu, np. 'urllib.request.Request' albo '_OTWIERACZ.open'."""
    if isinstance(wezel, ast.Name):
        return wezel.id
    if isinstance(wezel, ast.Attribute):
        przod = nazwa(wezel.value)
        return (przod + "." if przod else "") + wezel.attr
    return ""


ZAKAZANE_MODULY = {"requests", "httpx", "aiohttp", "urllib3", "pycurl", "ftplib", "smtplib", "xmlrpc", "websocket"}
ZAKAZANE_WYWOLANIA = {"urllib.request.urlopen", "urlopen", "http.client.HTTPConnection", "http.client.HTTPSConnection",
                      "HTTPConnection", "HTTPSConnection", "socket.socket", "socket.create_connection",
                      "create_connection", "urllib.request.urlretrieve", "urlretrieve"}
METODY_ZAPISU = {"POST", "PUT", "PATCH", "DELETE"}


class TestStatycznie(unittest.TestCase):
    """Przegląd kodu bez uruchamiania: jak i dokąd skrypty mogą wysyłać zapytania."""

    def test_sa_pliki(self):
        self.assertGreaterEqual(len(list(pliki_kodu())), 10)

    def test_bez_innych_bibliotek_sieciowych(self):
        for p in pliki_kodu():
            drzewo = drzewo_kodu(p)
            for w in ast.walk(drzewo):
                if isinstance(w, ast.Import):
                    moduly = [a.name for a in w.names]
                elif isinstance(w, ast.ImportFrom):
                    moduly = [w.module or ""]
                    if w.module in ("urllib.request", "http.client", "socket"):
                        self.assertFalse({a.name for a in w.names} & {"urlopen", "HTTPConnection", "HTTPSConnection",
                                                                        "socket", "create_connection", "urlretrieve"},
                                         f"{p}:{w.lineno} import funkcji sieciowej")
                else:
                    continue
                for m in moduly:
                    self.assertNotIn(m.split(".")[0], ZAKAZANE_MODULY, f"{p}:{w.lineno} biblioteka sieciowa {m}")

    def test_jedyne_polaczenia_to_get(self):
        """Każde Request(...) ma tylko adres i nagłówki; każde .open(...) dostaje Request i timeout, bez treści."""
        zapytania = 0
        for p in pliki_kodu():
            drzewo = drzewo_kodu(p)
            for w in ast.walk(drzewo):
                if not isinstance(w, ast.Call):
                    continue
                n = nazwa(w.func)
                miejsce = f"{os.path.relpath(p, KORZEN)}:{w.lineno}"
                self.assertNotIn(n, ZAKAZANE_WYWOLANIA, f"{miejsce} niedozwolone połączenie {n}")
                for kw in w.keywords:
                    if kw.arg == "method":
                        self.fail(f"{miejsce} jawna metoda HTTP w {n}")
                    if isinstance(kw.value, ast.Constant) and kw.value.value in METODY_ZAPISU:
                        self.fail(f"{miejsce} metoda {kw.value.value} w {n}")
                if n.split(".")[-1] == "Request":
                    zapytania += 1
                    self.assertEqual(len(w.args), 1, f"{miejsce} Request z treścią (drugi argument = data)")
                    self.assertEqual({k.arg for k in w.keywords}, {"headers"}, f"{miejsce} Request z innymi polami")
                if n.endswith("_OTWIERACZ.open"):
                    self.assertEqual(len(w.args), 1, f"{miejsce} open() z treścią")
                    self.assertTrue(isinstance(w.args[0], ast.Call) and nazwa(w.args[0].func).endswith("Request"),
                                    f"{miejsce} open() bez Request")
                    self.assertEqual({k.arg for k in w.keywords} - {"timeout"}, set(), f"{miejsce} open() z innymi polami")
        self.assertEqual(zapytania, 2, "spodziewane dokładnie dwa miejsca z zapytaniem: klient GetResponse i MailerLite")

    def test_otwieracz_bez_przekierowan(self):
        for modul in (G, M):
            self.assertTrue(any(isinstance(h, modul._BezPrzekierowan) for h in modul._OTWIERACZ.handlers))


class AtrapaTylkoGet:
    """Atrapa sieci: przyjmuje wyłącznie GET bez treści, inne metody kończą test błędem."""

    def __init__(self, dane):
        self.dane, self.metody = dane, []

    def __call__(self, req, timeout=None):
        self.metody.append(req.get_method())
        if req.get_method() != "GET" or req.data is not None:
            raise AssertionError(f"odrzucone zapytanie {req.get_method()} {req.full_url}")
        odp = io.BytesIO(json.dumps(self.dane).encode())
        odp.headers = {"TotalPages": "1"}
        return odp


def bez_sieci(*a, **k):
    raise AssertionError("próba połączenia z prawdziwą siecią")


class TestAtrapaKlienta(unittest.TestCase):
    """Klient API każdego skryptu, uruchomiony na atrapie, wysyła tylko GET."""

    def test_getresponse(self):
        atrapa = AtrapaTylkoGet([{"campaignId": "x"}])
        with mock.patch.object(G._OTWIERACZ, "open", side_effect=atrapa), \
                mock.patch.object(socket, "create_connection", side_effect=bez_sieci), mock.patch("time.sleep"):
            gr = G.GR("klucz-testowy", G.DOZWOLONE_API[0], None, wspolne.Pamiec("t", "k", wlaczona=False))
            gr.get("/campaigns", {"perPage": 1, "fields": "campaignId"})
        self.assertEqual(atrapa.metody, ["GET"])

    def test_mailerlite(self):
        atrapa = AtrapaTylkoGet({"data": [], "links": {"next": None}})
        with mock.patch.object(M._OTWIERACZ, "open", side_effect=atrapa), \
                mock.patch.object(socket, "create_connection", side_effect=bez_sieci), mock.patch("time.sleep"):
            ml = M.ML("klucz-testowy", wspolne.Pamiec("t", "k", wlaczona=False))
            ml.get("/groups", {"limit": 1})
        self.assertEqual(atrapa.metody, ["GET"])

    def test_atrapa_odrzuca_post(self):
        """Sprawdzian samej atrapy: zapytanie POST musi zostać odrzucone."""
        import urllib.request
        with self.assertRaises(AssertionError):
            AtrapaTylkoGet({})(urllib.request.Request("https://api.mailerlite.com/api/x", data=b"{}"))


class TestKluczZKonfiguracji(unittest.TestCase):
    """userConfig → hak startu sesji → plik 0600 w katalogu danych wtyczki → skrypt audytu."""

    def uruchom_hak(self, dane, env_plik, opcje):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_PLUGIN_OPTION_")}
        env.update({"CLAUDE_PLUGIN_DATA": dane, "CLAUDE_ENV_FILE": env_plik}, **opcje)
        return subprocess.run([sys.executable, HAK], env=env, capture_output=True, text=True, timeout=30)

    def test_hak_zapisuje_klucz_0600_i_nie_wypisuje_go(self):
        with tempfile.TemporaryDirectory() as tmp:
            dane, env_plik = os.path.join(tmp, "dane wtyczki"), os.path.join(tmp, "env.sh")
            r = self.uruchom_hak(dane, env_plik, {"CLAUDE_PLUGIN_OPTION_GETRESPONSE_API_KEY": " klucz-GR-SEKRET \n"})
            self.assertEqual(r.returncode, 0)
            self.assertEqual(r.stdout, "")  # wyjście haka trafiłoby do rozmowy z modelem
            self.assertNotIn("SEKRET", r.stderr)
            plik = os.path.join(dane, "getresponse.key")
            self.assertEqual(open(plik).read(), "klucz-GR-SEKRET")
            self.assertEqual(stat.S_IMODE(os.stat(plik).st_mode), 0o600)
            self.assertFalse(os.path.exists(os.path.join(dane, "mailerlite.key")))
            sesja = open(env_plik).read()
            self.assertNotIn("SEKRET", sesja)  # do środowiska sesji idzie tylko ścieżka katalogu
            self.assertIn("AUDYT_MAILINGU_DANE_WTYCZKI=", sesja)
            # zmienna z pliku sesji (jak w Claude Code: plik wykonywany przed komendą) → skrypt czyta klucz
            wynik = subprocess.run(["sh", "-c", '. "$1"; printf %s "$AUDYT_MAILINGU_DANE_WTYCZKI"', "sh", env_plik],
                                   capture_output=True, text=True).stdout
            self.assertEqual(wynik, dane)
            with mock.patch.dict(os.environ, {"AUDYT_MAILINGU_DANE_WTYCZKI": wynik, "GETRESPONSE_API_KEY": "z-env"}):
                self.assertEqual(wspolne.klucz_z_env_albo_pliku("GETRESPONSE_API_KEY", "/nie/ma", "getresponse.key"),
                                 "klucz-GR-SEKRET")
            # klucz usunięty z konfiguracji → kopia też znika
            r = self.uruchom_hak(dane, env_plik, {})
            self.assertEqual((r.returncode, r.stdout), (0, ""))
            self.assertFalse(os.path.exists(plik))

    def test_hak_bez_katalogu_danych_nic_nie_robi(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
        env["CLAUDE_PLUGIN_OPTION_MAILERLITE_API_KEY"] = "x"
        r = subprocess.run([sys.executable, HAK], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_zapasowa_droga_bez_konfiguracji(self):
        with tempfile.TemporaryDirectory() as tmp:
            plik = os.path.join(tmp, "mailerlite.key")
            with open(plik, "w") as f:
                f.write("z-pliku")
            czyste = {k: v for k, v in os.environ.items() if k not in ("AUDYT_MAILINGU_DANE_WTYCZKI", "MAILERLITE_API_KEY")}
            with mock.patch.dict(os.environ, czyste, clear=True):
                self.assertEqual(wspolne.klucz_z_env_albo_pliku("MAILERLITE_API_KEY", plik, "mailerlite.key"), "z-pliku")
                with mock.patch.dict(os.environ, {"MAILERLITE_API_KEY": "z-env"}):
                    self.assertEqual(wspolne.klucz_z_env_albo_pliku("MAILERLITE_API_KEY", plik, "mailerlite.key"), "z-env")
                # katalog wtyczki ustawiony, ale bez pliku tego systemu → dalej zmienna / plik
                with mock.patch.dict(os.environ, {"AUDYT_MAILINGU_DANE_WTYCZKI": tmp + "/pusty"}):
                    self.assertEqual(wspolne.klucz_z_env_albo_pliku("MAILERLITE_API_KEY", plik, "mailerlite.key"), "z-pliku")

    def test_zly_klucz_w_konfiguracji_bez_wypisywania(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "getresponse.key"), "w") as f:
                f.write("zły klucz-SEKRET")
            with mock.patch.dict(os.environ, {"AUDYT_MAILINGU_DANE_WTYCZKI": tmp}):
                with self.assertRaises(SystemExit) as e:
                    wspolne.klucz_z_env_albo_pliku("GETRESPONSE_API_KEY", "/nie/ma", "getresponse.key")
            self.assertNotIn("SEKRET", str(e.exception.code))

    def test_manifest(self):
        with open(os.path.join(KORZEN, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual(m["homepage"], "https://marketingkrokpokroku.pl/audyt-mailingu/")
        opcje = m["userConfig"]
        self.assertEqual(set(opcje), {"getresponse_api_key", "mailerlite_api_key"})
        for o in opcje.values():
            self.assertTrue(o["sensitive"])
            self.assertEqual(o["type"], "string")
            self.assertTrue(o["title"] and o["description"])
            self.assertLessEqual(set(o), {"type", "title", "description", "sensitive", "required", "default"})
        with open(os.path.join(KORZEN, "hooks", "hooks.json"), encoding="utf-8") as f:
            h = json.load(f)
        hak = h["hooks"]["SessionStart"][0]["hooks"][0]
        self.assertEqual(hak["args"], ["${CLAUDE_PLUGIN_ROOT}/hooks/klucz_z_konfiguracji.py"])
        # nazwy opcji w haku = klucze userConfig wielkimi literami
        with open(HAK, encoding="utf-8") as f:
            zrodlo = f.read()
        for k in opcje:
            self.assertIn('"' + k.upper() + '"', zrodlo)
        self.assertIn('"' + wspolne.ZMIENNA_KATALOGU_WTYCZKI + '"', zrodlo)


if __name__ == "__main__":
    unittest.main()
