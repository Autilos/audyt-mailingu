"""Testy v0.4.2 (kanarki): „typowy sklep: 0 newsletterów” w sekcji branży i samo „---” na końcu PDF."""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKRYPTY = {s: os.path.join(KORZEN, "skills", s, "scripts") for s in ("audyt-getresponse", "audyt-mailerlite")}
AUDYT = {"audyt-getresponse": "audyt_getresponse.py", "audyt-mailerlite": "audyt_mailerlite.py"}


def wczytaj(skill, modul):
    sciezka = os.path.join(SKRYPTY[skill], modul + ".py")
    spec = importlib.util.spec_from_file_location(f"{modul}_{skill.replace('-', '_')}", sciezka)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def grupa(mediana_nl, sklepy=6):
    return {"sklepy": sklepy, "newslettery_tydzien": {"sklepy": sklepy, "mediana": mediana_nl},
            "seria_powitalna": {"sklepy": sklepy, "mediana": 0.0, "z_powitaniem": 2},
            "podwojne_potwierdzenie": {"sklepy": sklepy, "tak": 5, "proc": 83},
            "rabat_w_temacie": {"sklepy": 2, "mediana_proc": None}}


DANE = {"okres": {"od": "2026-12-01", "do": "2026-12-14", "dni": 14}, "wygenerowano": "2026-12-15",
        "branze": {"Wszystkie sklepy": dict(grupa(1.0, 147), rabat_w_temacie={"sklepy": 71, "mediana_proc": 25}),
                   "Spożywcze": grupa(0.0), "Sport": grupa(0.3, 10)}}

# Liczby „newsletterów tygodniowo” z porownanie_branzy.json (01–14.12.2026) — poprawka nie może ich zmienić.
MEDIANY_W_REPO = {"Wszystkie sklepy": 1.0, "Biżuteria": 0.0, "Dom": 1.0, "Dzieci": 1.0, "Elektronika": 2.0, "Książki": 2.0,
                  "Moda i obuwie": 2.5, "Podróże": 2.5, "Sport": 0.3, "Spożywcze": 0.0, "Uroda": 1.0}


def konto(P, n=4):
    return P.konto_getresponse({"okno_dni": 30, "od": "2026-11-20", "data_audytu": "2026-12-19",
                                "newslettery": [{"temat": "Nowości", "wyslany": f"2026-12-{2 + i:02d}"} for i in range(n)],
                                "listy": [{"nazwa": "Newsletter", "podwojne": "double"}], "seria_powitalna": []})


class ZeroNewsletterow(unittest.TestCase):
    def test_zero_zamiast_liczby_za_malo_danych(self):
        for skill in SKRYPTY:
            P = wczytaj(skill, "porownanie_branzy")
            t = "\n".join(P.sekcja(P.porownaj(konto(P), "Spożywcze", DANE)))
            self.assertIn("| Newsletterów tygodniowo | 2 | za mało danych — w tych dniach co najmniej połowa sklepów nie "
                          "wysłała żadnego newslettera | 6 sklepów (branża Spożywcze) |", t, skill)
            wiersz = next(x for x in t.splitlines() if x.startswith("| Newsletterów tygodniowo |"))
            self.assertNotIn("typowy sklep: 0", wiersz, "zero newsletterów jako „typowy sklep”")
            self.assertNotIn("Wysyłasz newslettery", t, "bez porównania słowami, gdy liczby nie ma")
            # 0 maili powitalnych to prawdziwy zwyczaj sklepów (z wysyłających) — ta liczba zostaje.
            self.assertIn("| Maili w serii powitalnej | brak danych (nie znaleziono serii powitalnej po nazwie — sprawdź w panelu) "
                          "| typowy sklep: 0 |", t)

    def test_inne_branze_bez_zmian(self):
        for skill in SKRYPTY:
            P = wczytaj(skill, "porownanie_branzy")
            t = "\n".join(P.sekcja(P.porownaj(konto(P), "Sport", DANE)))
            self.assertIn("| typowy sklep: 0,3 | 10 sklepów (branża Sport) |", t)
            self.assertIn("Wysyłasz newslettery częściej niż typowy sklep.", t)
            self.assertNotIn("za mało danych", t, "adnotacja tylko przy zerze")

    def test_plik_danych_liczby_bez_zmian_i_kazda_branza(self):
        """Kanarek na prawdziwym pliku: liczby w repo te same, a żadna branża nie pokazuje „typowy sklep: 0” newsletterów."""
        for skill in SKRYPTY:
            P = wczytaj(skill, "porownanie_branzy")
            dane = P.wczytaj()
            self.assertEqual({b: x["newslettery_tydzien"]["mediana"] for b, x in dane["branze"].items()}, MEDIANY_W_REPO)
            for b in dane["branze"]:
                t = "\n".join(P.sekcja(P.porownaj(konto(P), b, dane)))
                wiersz = next(x for x in t.splitlines() if x.startswith("| Newsletterów tygodniowo |"))
                self.assertNotIn("typowy sklep: 0 |", wiersz, b)
                if MEDIANY_W_REPO[b] == 0:
                    self.assertIn("za mało danych", wiersz, b)
                else:
                    self.assertIn(f"typowy sklep: {P._liczba(MEDIANY_W_REPO[b])} |", wiersz, b)


class KoniecRaportuBezKresek(unittest.TestCase):
    def test_linia_pozioma_nie_drukuje_sie_jako_tekst(self):
        for skill in SKRYPTY:
            R = wczytaj(skill, "raport_pdf")
            for kreska in ("---", "***", "___", "- - -"):
                h = R.md_na_html(f"Akapit.\n\n{kreska}\n\nStopka.\n")
                self.assertEqual(h, "<p>Akapit.</p>\n<p>Stopka.</p>", (skill, kreska))
            h = R.md_na_html("| a | b |\n|---|---|\n| 1 | 2 |\n")
            self.assertIn("<td>1</td>", h, "tabela nadal działa")

    def test_pokaz_pdf_html_bez_kresek_ze_stopka(self):
        for skill in SKRYPTY:
            R = wczytaj(skill, "raport_pdf")
            with tempfile.TemporaryDirectory() as d:
                md = os.path.join(d, "r.md")
                env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
                w = subprocess.run([sys.executable, "-I", os.path.join(SKRYPTY[skill], AUDYT[skill]), "--pokaz", "--raport", md,
                                    "--json", os.path.join(d, "r.json")], capture_output=True, text=True, env=env, cwd=d, timeout=60)
                self.assertEqual(w.returncode, 0, w.stderr)
                with open(md, encoding="utf-8") as f:
                    h = R.dokument(f.read())
            tekst = re.sub(r"<[^>]+>", "\n", h)
            self.assertFalse([x for x in tekst.splitlines() if re.fullmatch(r"\s*[-*_]{3,}\s*", x)], skill)
            self.assertIn("To podstawowy audyt.", tekst, "stopka raportu zostaje po wycięciu sekcji dla asystenta AI")
            self.assertNotIn("Dla asystenta AI", tekst)
            self.assertIn("za mało danych — w tych dniach co najmniej połowa sklepów", tekst, "pokaz = branża Spożywcze")


if __name__ == "__main__":
    unittest.main()
