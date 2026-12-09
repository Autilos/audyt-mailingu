"""Hak startu sesji Claude Code: przekazuje klucze API z konfiguracji wtyczki (userConfig) skryptom audytu.

Claude Code trzyma pola oznaczone „sensitive” w bezpiecznym magazynie systemu i przekazuje je WYŁĄCZNIE hakom
(zmienne CLAUDE_PLUGIN_OPTION_<KLUCZ>). Komendy, które Claude uruchamia narzędziem Bash (w tym skrypty audytu),
tych zmiennych nie dostają. Dlatego hak:

- zapisuje każdy podany klucz do pliku z prawami tylko dla właściciela (0600) w katalogu danych wtyczki
  (CLAUDE_PLUGIN_DATA, usuwany przy odinstalowaniu wtyczki); pusty klucz w konfiguracji = plik usunięty,
- do pliku środowiska sesji (CLAUDE_ENV_FILE) dopisuje tylko ŚCIEŻKĘ tego katalogu, nigdy sam klucz — klucz nie
  trafia do zmiennych środowiskowych komend ani do rozmowy,
- niczego nie wypisuje na standardowe wyjście (wyjście haka startu sesji trafiłoby do rozmowy z modelem).

Bez sieci, bez zapytań do API. Każdy błąd jest cichy: wtedy skrypt audytu użyje dotychczasowej drogi
(zmienna GETRESPONSE_API_KEY / MAILERLITE_API_KEY albo plik w ~/.config/audyt-mailingu/).
"""
import os
import shlex
import sys

# opcja userConfig (wielkimi literami, jak w CLAUDE_PLUGIN_OPTION_<KLUCZ>) → nazwa pliku w katalogu danych wtyczki
OPCJE = {"GETRESPONSE_API_KEY": "getresponse.key", "MAILERLITE_API_KEY": "mailerlite.key"}
ZMIENNA_KATALOGU = "AUDYT_MAILINGU_DANE_WTYCZKI"  # ta sama nazwa co w skills/*/scripts/wspolne.py


def zapisz_0600(plik, tresc):
    tmp = plik + ".tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(tresc)
    os.chmod(tmp, 0o600)
    os.replace(tmp, plik)


def main(env=None):
    env = os.environ if env is None else env
    katalog = env.get("CLAUDE_PLUGIN_DATA")
    if not katalog:
        return 0
    zapisane = False
    for opcja, nazwa in OPCJE.items():
        wartosc = (env.get("CLAUDE_PLUGIN_OPTION_" + opcja) or "").strip()
        plik = os.path.join(katalog, nazwa)
        if wartosc:
            os.makedirs(katalog, mode=0o700, exist_ok=True)
            zapisz_0600(plik, wartosc)  # poprawność znaków sprawdza skrypt audytu (czysty_klucz), bez wypisywania klucza
            zapisane = True
        elif os.path.exists(plik):
            os.remove(plik)  # klucz usunięty z konfiguracji → usuń też kopię
    plik_env = env.get("CLAUDE_ENV_FILE")
    if zapisane and plik_env:
        with open(plik_env, "a", encoding="utf-8") as f:
            f.write("export " + ZMIENNA_KATALOGU + "=" + shlex.quote(katalog) + "\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 — hak nie może przerwać startu sesji; bez treści wyjątku (mogłaby zawierać ścieżki)
        print("audyt-mailingu: nie udało się przekazać klucza z konfiguracji wtyczki (" + type(e).__name__ + ").",
              file=sys.stderr)
        sys.exit(0)
