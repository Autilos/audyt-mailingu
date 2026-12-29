"""Testy v0.5.1 (dane zmyślone, bez sieci): rady nie mogą przeczyć reszcie raportu."""
import datetime as dt
import os
import sys
import unittest

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KORZEN, "skills", "audyt-getresponse", "scripts"))
sys.path.insert(0, os.path.join(KORZEN, "skills", "audyt-mailerlite", "scripts"))
import audyt_getresponse as G  # noqa: E402
import audyt_mailerlite as M  # noqa: E402
from rekomendacje import REKOMENDACJE, za_rzadko, zdania_o_seriach_bez_rady  # noqa: E402

DZIS = dt.date.today()
WZNOW = REKOMENDACJE["brak_newsletterow"][1]
WYLACZONY = REKOMENDACJE["automat_wylaczony"][1]
PO_ZAKUPIE = REKOMENDACJE["po_zakupie_brak"][1]


def dni_temu(*ile):
    return [(DZIS - dt.timedelta(days=n)).isoformat() for n in ile]


def seria(*klasy):
    return [{"dzien": 3 * i, "klasa": k, "wlaczony": True, "wyslane": 10} for i, k in enumerate(klasy)]


def dane_ml(daty=(), po_zakupie="brak", maile=None):
    return {"lista_kontrolna": [{"automat": "Po zakupie", "stan": po_zakupie, "trafienia": [] if po_zakupie == "brak" else ["Automat zmyślony"]}],
            "automaty": [], "sklepy": [], "ustawienia": {}, "okno_dni": 90,
            "kampanie": [{"wyslany": d, "problemy": [], "sledzi_sprzedaz": True} for d in daty],
            "seria_powitalna": [{"automat": "Powitanie", "maile": maile}] if maile else []}


def dane_gr(daty=(), po_zakupie="nie znaleziono po nazwie — sprawdź w panelu", maile=None):
    lista = [{"automat": n, "stan": "działa", "trafienia": []} for n in ("Powitanie", "Koszyk", "Po zakupie", "Przeglądanie", "Drugi", "Reaktywacja")]
    lista[2].update(stan=po_zakupie, trafienia=["Automat zmyślony"] if po_zakupie.startswith("jest") else [])
    return {"lista_kontrolna": lista, "automaty": [], "sklepy": [], "maile_automatow": [], "okno_dni": 90,
            "newslettery": [{"wyslany": d, "problemy": [], "wyslane": 5, "liczy_przychod": True} for d in daty],
            "seria_powitalna": [{"zrodlo": "autorespondery", "lista": "Zmyślona", "maile": maile}] if maile else []}


OBA = ((M, dane_ml), (G, dane_gr))


class WznowWysylki(unittest.TestCase):
    def test_granice(self):
        self.assertTrue(za_rzadko([], 90, DZIS))
        self.assertTrue(za_rzadko(dni_temu(10, 31, 60), 90, DZIS))
        self.assertFalse(za_rzadko(dni_temu(10, 30), 90, DZIS))
        self.assertFalse(za_rzadko(dni_temu(*range(35, 85, 7)), 90, DZIS))  # średnio co najmniej raz na dwa tygodnie
        self.assertFalse(za_rzadko([], 0, DZIS))

    def test_w_raporcie(self):
        for modul, dane in OBA:
            with self.subTest(modul.__name__):
                self.assertNotIn(WZNOW, "\n".join(modul.sekcja_rekomendacji(dane(dni_temu(5, 12, 20)))))
                self.assertIn(WZNOW, "\n".join(modul.sekcja_rekomendacji(dane(dni_temu(50, 60, 70)))))


class AutomatWylaczony(unittest.TestCase):
    def test_istniejacy_automat_nie_dostaje_rady_zbuduj(self):
        for modul, dane in OBA:
            with self.subTest(modul.__name__):
                t = "\n".join(modul.sekcja_rekomendacji(dane(po_zakupie="jest, ale nie działa (wyłączony)")))
                self.assertIn(f"{WYLACZONY}** (Automat zmyślony)", t)
                self.assertNotIn(PO_ZAKUPIE, t)

    def test_ten_sam_automat_nie_ma_dwoch_rad(self):
        for modul, dane, martwy in ((M, dane_ml, {"wlaczony": True, "uwagi": ["włączony, ale nikt do niego nie wszedł"], "maile": []}),
                                    (G, dane_gr, {"aktywny": True, "uwagi": ["nikt przez niego nie przeszedł"]})):
            with self.subTest(modul.__name__):
                D = dane(po_zakupie="jest, ale nie działa (nikt nie wchodzi)")
                D["automaty"] = [{"nazwa": "Automat zmyślony", **martwy}, {"nazwa": "Inny zmyślony", **martwy}]
                t = "\n".join(modul.sekcja_rekomendacji(D))
                self.assertEqual(t.count("Automat zmyślony"), 1)
                self.assertIn(f"{REKOMENDACJE['automat_martwy'][1]}** (Inny zmyślony)", t)

    def test_brak_automatu_bez_zmian(self):
        for modul, dane in OBA:
            with self.subTest(modul.__name__):
                t = "\n".join(modul.sekcja_rekomendacji(dane()))
                self.assertIn(PO_ZAKUPIE, t)
                self.assertNotIn(WYLACZONY, t)


class SeriaBezRady(unittest.TestCase):
    def test_nierozpoznana_nie_jest_chwalona(self):
        for modul, dane in OBA:
            with self.subTest(modul.__name__):
                t = "\n".join(modul.sekcja_rekomendacji(dane(maile=seria("SPRZEDAŻOWY", "NIEOKREŚLONY", "SPRZEDAŻOWY"))))
                self.assertNotIn("wygląda dobrze", t)
                self.assertIn("Przeczytaj serię powitalną", t)

    def test_seria_z_trescia_dalej_dobra(self):
        for modul, dane in OBA:
            with self.subTest(modul.__name__):
                t = "\n".join(modul.sekcja_rekomendacji(dane(maile=seria("SPRZEDAŻOWY", "WARTOŚCIOWY", "NIEOKREŚLONY"))))
                self.assertIn("wygląda dobrze", t)
                self.assertNotIn("Przeczytaj serię", t)

    def test_dwie_serie_dwa_zdania(self):
        z = zdania_o_seriach_bez_rady([("A", seria("MIESZANY", "SPRZEDAŻOWY")), ("B", seria("NIEOKREŚLONY", "NIEOKREŚLONY"))])
        self.assertEqual(len(z), 2)
        self.assertIn("(A)", z[0])
        self.assertIn("(B)", z[1])


if __name__ == "__main__":
    unittest.main()
