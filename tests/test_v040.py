"""Testy v0.4.0: sekcja „Twój sklep na tle branży” — definicje metryk, okno, mała próba, brak danych, kanarek."""
import datetime as dt
import filecmp
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GR = os.path.join(KORZEN, "skills", "audyt-getresponse", "scripts")
ML = os.path.join(KORZEN, "skills", "audyt-mailerlite", "scripts")
sys.path.insert(0, GR)
sys.path.insert(0, os.path.join(KORZEN, "porownywarka"))
import porownanie_branzy as P  # noqa: E402
import generuj_branze_audytu as GB  # noqa: E402


def mail(sklep, dzien, typ, temat="Nowości", n=[0]):
    n[0] += 1
    d = dt.datetime(2026, 11, dzien, 10, 0)
    return ({"klucz": f"k{n[0]}", "sklep": sklep, "data": d.strftime("%a, %b %d, %Y, %I:%M %p"), "temat": temat},
            {"klucz": f"k{n[0]}", "typ": typ})


def dane(wpisy):
    maile, klas = [], {}
    for w in wpisy:
        m, k = mail(*w)
        maile.append(m)
        klas[k["klucz"]] = k
    return maile, klas


def sklep(nazwa, branza, zapis, status="zapisany"):
    return {"nazwa": nazwa, "branza": branza, "zapis": zapis, "status": status, "domeny": [nazwa.lower() + ".pl"]}


class RabatWTemacie(unittest.TestCase):
    def test_tak(self):
        for t in ("−20% na wszystko", "Rabat dla Ciebie", "Zniżki do końca dnia", "Kupon na 50 zł", "Z kodem LATO",
                  "Tylko dziś 30 zł mniej", "Do -50 % w Black Week", "RABATY", "Odbierz 15 PLN na zakup opon",
                  "Voucher na święta", "Kup 2, zapłać za 1 — 1+1 gratis", "Wszystko taniej", "−40 zł na pierwsze zakupy"):
            self.assertTrue(P.rabat_w_temacie(t), t)

    def test_nie(self):
        for t in ("Nowa kolekcja jesienna", "Złota kolekcja biżuterii", "Jak parzyć herbatę", "Kodeks dobrego sklepu",
                  "Black Friday już jest", "0 zł za wysyłkę", "Apartamenty od 199 zł/doba", "Premium od 799 zł",
                  "Raty poniżej 100 zł", "Rok 2026 + 1 nowość", "", None):
            self.assertFalse(P.rabat_w_temacie(t), t)

    def test_generator_liczy_ta_sama_funkcja(self):
        self.assertIs(GB.rabat_w_temacie, P.rabat_w_temacie)


class Generator(unittest.TestCase):
    """Okno 10 dni do 30.11 = od 21.11. Baza: zapisani przed 21.11, z co najmniej jednym mailem."""

    def policz(self, sklepy, wpisy, potw=()):
        maile, klas = dane(wpisy)
        return GB.policz_branze(maile, klas, sklepy, {s: {"jak": "prosba"} for s in potw}, okno_dni=10,
                                teraz=dt.datetime(2026, 12, 1))

    def test_okno_i_baza_tylko_zapisani_przed_oknem(self):
        sklepy = [sklep(f"Moda{i}", "Moda", "2026-11-12") for i in range(5)] + [sklep("Nowy", "Moda", "2026-11-21"),
                                                                                 sklep("Czeka", "Moda", "2026-11-12", "niepewne")]
        wpisy = [(f"Moda{i}", 25, "promocja") for i in range(5)] + [("Nowy", 22, "promocja")] * 9 + [("Czeka", 22, "promocja")] * 9
        wpisy += [("Moda0", 30, "potwierdzenie"), ("Moda1", 20, "promocja")]  # ostatni dzień danych 30.11; 20.11 = przed oknem
        w = self.policz(sklepy, wpisy)
        self.assertEqual(w["okres"], {"od": "2026-11-21", "do": "2026-11-30", "dni": 10})
        self.assertEqual(w["branze"]["Moda"]["sklepy"], 5, "sklep zapisany w 1. dniu okna i sklep bez zapisu nie wchodzą")
        self.assertEqual(w["branze"]["Moda"]["newslettery_tydzien"]["mediana"], 0.7)  # 1 newsletter / 10 dni × 7

    def test_jawne_okno_od_do(self):
        """--od/--do: okno z podanych dni (obie włącznie), maile po --do się nie liczą, baza = zapisani przed --od."""
        sklepy = [sklep(f"Moda{i}", "Moda", "2026-11-12") for i in range(5)] + [sklep("Nowy", "Moda", "2026-11-16")]
        wpisy = [(f"Moda{i}", 20, "promocja") for i in range(5)] + [("Moda0", 29, "promocja")] * 5 + [("Nowy", 17, "promocja")]
        maile, klas = dane(wpisy)
        w = GB.policz_branze(maile, klas, sklepy, {}, teraz=dt.datetime(2026, 12, 1),
                             od=dt.date(2026, 11, 16), do=dt.date(2026, 11, 22))
        self.assertEqual(w["okres"], {"od": "2026-11-16", "do": "2026-11-22", "dni": 7})
        self.assertEqual(w["branze"]["Moda"]["sklepy"], 5, "sklep zapisany w 1. dniu okna nie wchodzi")
        self.assertEqual(w["branze"]["Moda"]["newslettery_tydzien"]["mediana"], 1.0, "maile z 29.11 są po oknie")
        with self.assertRaises(ValueError):
            GB.policz_branze(maile, klas, sklepy, {}, od=dt.date(2026, 11, 22), do=dt.date(2026, 11, 16))

    def test_maile_startowe_i_sprzed_okna_nie_licza_sie_jako_newslettery(self):
        sklepy = [sklep(f"S{i}", "Uroda", "2026-11-11") for i in range(5)]
        wpisy = []
        for i in range(5):
            wpisy += [(f"S{i}", 11, "potwierdzenie"), (f"S{i}", 11, "powitalny"), (f"S{i}", 13, "przypomnienie-kodu"),
                      (f"S{i}", 15, "promocja"), (f"S{i}", 30, "powitalny")]
        wpisy += [("S0", 22, "promocja"), ("S0", 23, "black-friday"), ("S1", 24, "promocja"), ("S2", 24, "inne")]
        w = self.policz(sklepy, wpisy)["branze"]["Uroda"]
        self.assertEqual(w["newslettery_tydzien"]["mediana"], 0.0, "3 z 5 sklepów nie wysłały newslettera w oknie (typ „inne” się nie liczy)")
        self.assertEqual(w["seria_powitalna"]["mediana"], 3.0, "powitalne + przypomnienie kodu, bez potwierdzenia")
        self.assertEqual(w["seria_powitalna"]["z_powitaniem"], 5)

    def test_rabat_mediana_sklepow_z_co_najmniej_3_newsletterami(self):
        sklepy = [sklep(f"S{i}", "Dom", "2026-11-11") for i in range(6)]
        wpisy = []
        for i in range(5):  # 5 sklepów × 4 newslettery, i z nich z rabatem w temacie → 0, 25, 50, 75, 100%
            wpisy += [(f"S{i}", 22 + j, "promocja", "−10% dziś" if j < i else "Nowości") for j in range(4)]
        wpisy += [("S5", 22, "promocja", "Rabat"), ("S5", 23, "promocja", "Rabat")]  # 2 newslettery = poza próbą
        w = self.policz(sklepy, wpisy)["branze"]["Dom"]["rabat_w_temacie"]
        self.assertEqual(w, {"sklepy": 5, "mediana_proc": 50})

    def test_podwojne_odsetek_bazy(self):
        sklepy = [sklep(f"S{i}", "Sport", "2026-11-11") for i in range(5)]
        w = self.policz(sklepy, [(f"S{i}", 12, "potwierdzenie") for i in range(5)] + [("S0", 30, "promocja")], potw=("S0", "S1"))
        self.assertEqual(w["branze"]["Sport"]["podwojne_potwierdzenie"], {"sklepy": 5, "tak": 2, "proc": 40})

    def test_mala_proba_bez_wynikow(self):
        sklepy = [sklep(f"S{i}", "Kawa", "2026-11-11") for i in range(4)] + [sklep(f"M{i}", "Moda", "2026-11-11") for i in range(5)]
        w = self.policz(sklepy, [(s["nazwa"], 25, "promocja") for s in sklepy])
        self.assertNotIn("Kawa", w["branze"], "branża z mniej niż 5 sklepami nie trafia do pliku wcale")
        self.assertEqual(w["branze"][P.NAZWA_WSZYSTKIE]["sklepy"], 9)
        self.assertIsNone(w["branze"]["Moda"]["rabat_w_temacie"]["mediana_proc"], "metryka z < 5 sklepami = bez wyniku")

    def test_nazwa_tylko_dokladnie(self):
        sklepy = [sklep(f"Moda{i}", "Moda", "2026-11-12") for i in range(5)] + [sklep("Moda0 Outlet", "Uroda", "2026-11-25")]
        w = self.policz(sklepy, [(f"Moda{i}", 30, "promocja") for i in range(5)] + [("Moda0 Outlet", 30, "promocja")] * 5)
        self.assertEqual(w["branze"]["Moda"]["newslettery_tydzien"]["mediana"], 0.7, "maile innego sklepu nie dopisane przez podciąg")


class KanarekDanychPorownawczych(unittest.TestCase):
    """Do pliku z danymi innych sklepów nie trafia nic poza agregatami: żadna nazwa sklepu, domena, temat ani adres."""

    ZAKAZANE = re.compile(r"kanarek|example|@|%40|\+48|ul\. |\.pl\b|\.com\b", re.I)

    def test_generator_na_zatrutych_danych(self):
        sklepy = [{"nazwa": f"Sklep Kanarek{i}", "branza": "Moda", "zapis": "2026-11-11", "status": "zapisany",
                   "domeny": [f"kanarek{i}.example.com"], "uwaga": f"Jan Kanarek{i}, kanarek-{i}@example.com"} for i in range(6)]
        maile, klas = [], {}
        for i in range(6):
            for j in range(4):
                m, k = mail(f"Sklep Kanarek{i}", 22 + j, "promocja", f"Jan Kanarek{i}, kanarek-{i}@example.com −10%")
                m.update({"email": f"kanarek-{i}@example.com", "nadawca": f"Jan Kanarek{i}", "tresc": "tel. +48 600 000 001"})
                maile.append(m)
                klas[k["klucz"]] = k
        w = GB.policz_branze(maile, klas, sklepy, {"Sklep Kanarek0": {"jak": "prosba", "temat": "kanarek-0@example.com"}},
                             okno_dni=10)
        tekst = json.dumps(w, ensure_ascii=False)
        self.assertEqual(w["branze"]["Moda"]["sklepy"], 6)
        self.assertIsNone(self.ZAKAZANE.search(tekst.replace(w["zrodlo"], "")), tekst)

    def test_plik_w_repo_to_same_agregaty(self):
        with open(P.PLIK_DANYCH, encoding="utf-8") as f:
            tekst = f.read()
        d = json.loads(tekst)
        self.assertEqual(set(d), {"wersja", "wygenerowano", "zrodlo", "okres", "progi", "branze"})
        self.assertIsNone(self.ZAKAZANE.search(tekst.replace(d["zrodlo"], "")))
        self.assertIn(P.NAZWA_WSZYSTKIE, d["branze"])
        klucze = {"sklepy", "newslettery_tydzien", "seria_powitalna", "podwojne_potwierdzenie", "rabat_w_temacie"}
        for nazwa, b in d["branze"].items():
            self.assertRegex(nazwa, r"^[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż /]+$")
            self.assertEqual(set(b), klucze)
            self.assertGreaterEqual(b["sklepy"], P.MIN_PROBA, f"branża {nazwa} z małą liczbą sklepów w publicznym pliku")
            for metryka, x in b.items():
                if metryka == "sklepy":
                    continue
                for v in x.values():
                    self.assertTrue(v is None or isinstance(v, (int, float)), (nazwa, metryka, v))
                if x["sklepy"] < P.MIN_PROBA:  # przy małej próbie wynik = pojedyncze sklepy, więc go nie ma
                    self.assertTrue(all(v is None for k, v in x.items() if k != "sklepy"), (nazwa, metryka))
        self.assertGreaterEqual(d["branze"][P.NAZWA_WSZYSTKIE]["sklepy"], P.MIN_PROBA)
        self.assertLess(d["okres"]["od"], d["okres"]["do"])

    def test_pliki_identyczne_w_obu_skillach(self):
        for plik in ("porownanie_branzy.py", "porownanie_branzy.json"):
            self.assertTrue(filecmp.cmp(os.path.join(GR, plik), os.path.join(ML, plik), shallow=False), plik)


DANE = {"okres": {"od": "2026-11-21", "do": "2026-11-30", "dni": 10}, "wygenerowano": "2026-12-01",
        "branze": {P.NAZWA_WSZYSTKIE: {"sklepy": 40, "newslettery_tydzien": {"sklepy": 40, "mediana": 2.8},
                                       "seria_powitalna": {"sklepy": 40, "mediana": 1.0, "z_powitaniem": 30},
                                       "podwojne_potwierdzenie": {"sklepy": 40, "tak": 30, "proc": 75},
                                       "rabat_w_temacie": {"sklepy": 30, "mediana_proc": 50}},
                   "Moda": {"sklepy": 8, "newslettery_tydzien": {"sklepy": 8, "mediana": 4.0},
                            "seria_powitalna": {"sklepy": 8, "mediana": 2.0, "z_powitaniem": 7},
                            "podwojne_potwierdzenie": {"sklepy": 8, "tak": 2, "proc": 25},
                            "rabat_w_temacie": {"sklepy": 3, "mediana_proc": None}},
                   "Kawa": {"sklepy": 2, "newslettery_tydzien": {"sklepy": 2, "mediana": None},
                            "seria_powitalna": {"sklepy": 2, "mediana": None, "z_powitaniem": None},
                            "podwojne_potwierdzenie": {"sklepy": 2, "tak": None, "proc": None},
                            "rabat_w_temacie": {"sklepy": 1, "mediana_proc": None}}}}


def konto_gr(optin="double", newslettery=8, okno=28, dzis="2026-12-01"):
    od = (dt.date.fromisoformat(dzis) - dt.timedelta(days=okno)).isoformat()
    return P.konto_getresponse({
        "okno_dni": okno, "od": od, "data_audytu": dzis,
        "newslettery": [{"temat": "−20% dziś" if i % 2 else "Nowości", "wyslany": f"2026-11-{21 + i % 10:02d}"}
                        for i in range(newslettery)] + [{"temat": "Rabat", "wyslany": "2026-11-05"}],
        "listy": [{"nazwa": "Newsletter", "kontakty": 900, "podwojne": optin}, {"nazwa": "Mała", "kontakty": 3, "podwojne": "single"}],
        "seria_powitalna": [{"maile": [{"wlaczony": True, "wyslane": 100}, {"wlaczony": True, "wyslane": 80},
                                       {"wlaczony": False, "wyslane": 50}, {"wlaczony": True, "wyslane": 0},
                                       {"wlaczony": True, "wyslane": 90, "dzien": 30}]},
                            {"maile": [{"wlaczony": True, "wyslane": 5}]}]})


class Konto(unittest.TestCase):
    def test_getresponse_te_same_dni(self):
        k = P.porownaj(konto_gr(), None, DANE)["konto"]
        self.assertTrue(k["te_same_dni"])
        self.assertEqual(k["newslettery"], 8, "newsletter z 05.11 jest poza dniami innych sklepów")
        self.assertEqual(k["newslettery_tydzien"], 5.6)  # 8 / 10 dni × 7
        self.assertEqual(k["seria_powitalna"], 2, "włączone, wysłane, do 14. dnia, z serii z największą liczbą wysłanych")
        self.assertIs(k["podwojne_potwierdzenie"], True)
        self.assertEqual(k["rabat_w_temacie_proc"], 50)
        self.assertIs(konto_gr("single")["podwojne_potwierdzenie"], False)
        self.assertNotIn("temat", json.dumps(k), "z tematów zostaje tylko tak/nie")

    def test_inne_dni_bez_porownania_slowami(self):
        P2 = P.porownaj(konto_gr(dzis="2027-03-01"), None, DANE)
        self.assertFalse(P2["konto"]["te_same_dni"])
        t = "\n".join(P.sekcja(P2))
        self.assertIn("nie z tych samych dni", t)
        self.assertNotIn("Wysyłasz newslettery", t)
        self.assertNotIn("Rabat w temacie dajesz", t)

    def test_mailerlite_kampanie_bez_daty_brak_danych(self):
        k = P.konto_mailerlite({"okno_dni": 30, "od": "2026-11-01", "data_audytu": "2026-12-01", "kampanie_bez_daty": 2,
                                "kampanie": [{"temat": "Rabat", "wyslany": "2026-11-25"}] * 5, "seria_powitalna": []})
        t = "\n".join(P.sekcja(P.porownaj(k, None, DANE)))
        self.assertIn("| Newsletterów tygodniowo | brak danych (2 wysłanych kampanii nie ma daty w API)", t)

    def test_brak_danych_nie_zgadujemy(self):
        P2 = P.porownaj(konto_gr(optin=None, newslettery=2), None, DANE)
        self.assertIsNone(P2["konto"]["podwojne_potwierdzenie"])
        self.assertIsNone(P2["konto"]["rabat_w_temacie_proc"])
        tekst = "\n".join(P.sekcja(P2))
        self.assertIn("brak danych (API nie podało ustawienia", tekst)
        self.assertIn("brak danych (w tych dniach 2 newslettery, a do odsetka potrzeba co najmniej 3)", tekst)

    def test_mailerlite_podwojne_zawsze_brak_danych(self):
        k = P.konto_mailerlite({"okno_dni": 30, "od": "2026-11-01", "data_audytu": "2026-12-01",
                                "kampanie": [{"temat": "Rabat", "wyslany": "2026-11-25"}] * 3, "seria_powitalna": []})
        self.assertIsNone(k["podwojne_potwierdzenie"])
        self.assertIsNone(k["seria_powitalna"])
        tekst = "\n".join(P.sekcja(P.porownaj(k, "Moda", DANE)))
        self.assertIn("brak danych (API MailerLite nie podaje", tekst)
        self.assertIn("brak danych (nie znaleziono automatu powitalnego", tekst)


class Sekcja(unittest.TestCase):
    def tekst(self, branza, konto=None):
        return "\n".join(P.sekcja(P.porownaj(konto or konto_gr(), branza, DANE)))

    def test_branza_i_wylacznie_jej_liczby(self):
        t = self.tekst("moda")
        self.assertIn("Branża Twojego sklepu: **Moda**.", t)
        self.assertIn("| Newsletterów tygodniowo | 5,6 | typowy sklep: 4 | 8 sklepów (branża Moda) |", t)
        self.assertIn("ma je 25% sklepów (2 z 8)", t)
        self.assertIn("30 sklepów (wszystkie sklepy; w branży Moda za mało sklepów)", t, "rabat: za mało sklepów w branży, bez liczby")
        self.assertIn("Przy części liczb w tej branży mam za mało sklepów", t)
        self.assertIn("Masz podwójne potwierdzenie zapisu, a większość sklepów go nie ma.", t)

    def test_mala_branza_wszystkie_sklepy_wprost(self):
        t = self.tekst("Kawa")
        self.assertIn("W tej branży mam za mało sklepów (potrzeba co najmniej 5), więc porównuję ze wszystkimi sklepami.", t)
        self.assertNotIn("branża Kawa", t)
        self.assertNotIn("tylko 2", t)

    def test_nieznana_albo_brak_branzy(self):
        self.assertIn("Z branży „Akwarystyka” nie mam w danych co najmniej 5 sklepów, więc porównuję ze wszystkimi sklepami.",
                      self.tekst("Akwarystyka"))
        self.assertIn("Nie wiem, z jakiej branży jest Twój sklep, więc porównuję ze wszystkimi sklepami.", self.tekst(None))

    def test_okres_danych_i_black_week(self):
        t = self.tekst(None)
        self.assertIn("Dane innych sklepów: 21.11.2026–30.11.2026 (10 dni).", t)
        self.assertIn("przed 21.11.2026", t)
        self.assertIn("Twoje newslettery i rabaty w tematach liczę z tych samych dni.", t)
        self.assertIn("Black Week", t)
        d = dict(DANE, okres={"od": "2027-02-01", "do": "2027-02-10", "dni": 10})
        self.assertNotIn("Black Week", "\n".join(P.sekcja(P.porownaj(konto_gr(), None, d))))

    def test_bez_zargonu(self):
        t = self.tekst("Moda").lower()
        for slowo in ("mediana", "heurystyk", "hipotez", "okno", "flaga", "holdout", "sunset", "benchmark", "próba"):
            self.assertNotIn(slowo, t)

    def test_bez_pliku_danych(self):
        self.assertIn("Brak pliku z danymi innych sklepów", "\n".join(P.sekcja(P.porownaj(konto_gr(), None, None))))


class TrybPokazowy(unittest.TestCase):
    def uruchom(self, skrypt, *arg):
        with tempfile.TemporaryDirectory() as d:
            md, js = os.path.join(d, "r.md"), os.path.join(d, "r.json")
            env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
            w = subprocess.run([sys.executable, "-I", skrypt, "--pokaz", "--raport", md, "--json", js, *arg],
                               capture_output=True, text=True, env=env, cwd=d, timeout=60)
            self.assertEqual(w.returncode, 0, w.stderr)
            with open(md, encoding="utf-8") as f, open(js, encoding="utf-8") as g:
                return f.read(), json.load(g)

    def test_oba_systemy_maja_sekcje_offline(self):
        for skrypt in (os.path.join(GR, "audyt_getresponse.py"), os.path.join(ML, "audyt_mailerlite.py")):
            md, js = self.uruchom(skrypt)
            self.assertIn("## Twój sklep na tle branży", md)
            # branża pokazu jest w danych (co najmniej 5 sklepów) albo raport mówi wprost, że jej nie ma
            self.assertTrue("Branża Twojego sklepu: **Spożywcze**." in md
                            or "Z branży „Spożywcze” nie mam w danych co najmniej 5 sklepów" in md)
            self.assertIn("Dane innych sklepów:", md)
            self.assertEqual(js["na_tle_branzy"]["branza_podana"], "Spożywcze")
            self.assertNotIn("temat", json.dumps(js["na_tle_branzy"]))
        self.assertIn("| Podwójne potwierdzenie zapisu | nie — zapis przez formularze", self.uruchom(os.path.join(GR, "audyt_getresponse.py"))[0])

    def test_branza_z_parametru(self):
        md, _ = self.uruchom(os.path.join(GR, "audyt_getresponse.py"), "--branza", "Moda")
        self.assertIn("Branża Twojego sklepu: **Moda i obuwie**.", md, "„Moda” dopasowana do nazwy branży z danych")


if __name__ == "__main__":
    unittest.main()
