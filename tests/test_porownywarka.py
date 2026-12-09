"""Testy generatora liczb porównywarki newsletterów — na zmyślonych danych (prawdziwe dane nie trafiają do repo)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KORZEN, "porownywarka"))

import generuj_dane as g  # noqa: E402

TAJNE = "Tajnaskrzynka"  # udaje nazwę skrzynki testowej w temacie — nie może trafić do pliku


def mail(sklep, data, temat, typ, kat, rabat=None, kody=None):
    klucz = "%s|%s|%s" % (sklep, data, temat)
    return ({"klucz": klucz, "sklep": sklep, "data": data, "temat": temat, "tresc": "treść " + TAJNE,
             "email": "news@" + sklep.lower() + ".pl", "kody": kody or []},
            {"klucz": klucz, "sklep": sklep, "kategoria": kat, "typ": typ, "rabat_max": rabat})


def zestaw():
    m = []
    for s in ("Alfa", "Beta", "Gamma"):
        m.append(mail(s, "Mon, Nov 2, 2026, 9:00 AM", "Potwierdź zapis", "potwierdzenie", "niesprzedazowy"))
        m.append(mail(s, "Mon, Nov 2, 2026, 9:05 AM", "Witaj! -10% na start", "powitalny", "sprzedazowy", "10%",
                      ["KOD"] if s != "Gamma" else []))
    # Alfa: 4 zwykłe w 14 dni = 2/tydz.; Beta: 2 = 1/tydz.; Gamma: 0
    for d in (3, 5, 10, 12):
        m.append(mail("Alfa", "Thu, Nov %d, 2026, 12:00 PM" % d, TAJNE + ", rabat -20% 🔥", "promocja", "sprzedazowy", "20%"))
    m.append(mail("Beta", "Fri, Nov 6, 2026, 5:00 PM", "Black Friday już jest", "black-friday", "sprzedazowy", "30%"))
    m.append(mail("Beta", "Sun, Nov 15, 2026, 5:00 PM", "Poradnik zimowy", "tresc/poradnik", "niesprzedazowy"))
    m.append(mail("Delta", "Sun, Nov 15, 2026, 5:00 PM", "Nowości", "promocja", "sprzedazowy"))
    sklepy = [
        {"nazwa": "Alfa", "branza": "Odzież/obuwie", "status": "zapisany", "zapis": "2026-11-02"},
        {"nazwa": "Beta", "branza": "Moda", "status": "zapisany", "zapis": "2026-11-02"},
        {"nazwa": "Gamma", "branza": "Moda", "status": "zapisany", "zapis": "2026-11-02"},
        {"nazwa": "Delta", "branza": "Kawa", "status": "zapisany", "zapis": "2026-11-14"},
        {"nazwa": "Cisza", "branza": "Moda", "status": "zapisany", "zapis": "2026-11-02"},
        {"nazwa": "Kandydat", "branza": "Moda", "status": "brak_formularza"},
    ]
    return [x for x, _ in m], {k["klucz"]: k for _, k in m}, sklepy


# Wynik monitor.podwojne_potwierdzenie() dla zestawu: Alfa i Beta proszą (Beta z rabatem w temacie),
# Gamma ma tylko podziękowanie za potwierdzenie, Delta — nic.
POTW = {"Alfa": {"jak": "prosba", "zacheta": False, "jezyk": "PL"},
        "Beta": {"jak": "prosba", "zacheta": True, "jezyk": "EN"},
        "Gamma": {"jak": "podziekowanie", "zacheta": False, "jezyk": "PL"}}

# Zastępczy monitor.py do testu CLI (prawdziwy leży przy danych, poza repo).
MONITOR_STUB = (
    "def podwojne_potwierdzenie(maile):\n"
    "    w = {}\n"
    "    for m in maile:\n"
    "        if m['typ'] == 'potwierdzenie':\n"
    "            w[m['sklep']] = {'jak': 'prosba', 'zacheta': False, 'jezyk': 'PL'}\n"
    "    return w\n")


class Generator(unittest.TestCase):
    def setUp(self):
        maile, klas, sklepy = zestaw()
        self.d = g.policz(maile, klas, sklepy, {"alfa": "EmailLabs", "beta": "nierozpoznane"}, POTW)

    def test_okres_i_liczby(self):
        self.assertEqual(self.d["okres"]["od"], "2026-11-02")
        self.assertEqual(self.d["okres"]["do"], "2026-11-15")
        self.assertEqual(self.d["okres"]["dni"], 14)
        self.assertEqual(self.d["liczby"]["maile"], 13)
        self.assertEqual(self.d["liczby"]["sklepy_wysylajace"], 4)
        self.assertEqual(self.d["liczby"]["sklepy_zapisane"], 5)

    def test_karta_mody(self):
        self.assertEqual([b["nazwa"] for b in self.d["branze"]], ["Moda"])
        b = self.d["branze"][0]
        self.assertEqual(b["sklepy"], 3)
        self.assertEqual(b["regularne"], 6)  # bez potwierdzeń i powitań
        self.assertEqual(b["tydzien"], {"mediana": "1,0", "od": "0,0", "do": "2,0", "sklepy": 3})
        self.assertEqual(b["sprzedazowe_proc"], 83)  # 5 z 6
        self.assertEqual(b["dni_top"], ["we wtorek", "w czwartek"])  # 3, 10.11 = wt; 5, 12.11 = czw
        self.assertEqual(b["tematy"]["rabat"], 67)
        self.assertEqual(b["tematy"]["emoji"], 67)
        self.assertEqual(b["tematy"]["black"], 17)
        self.assertEqual(b["potwierdzenie"], {"prosi": 3, "z_zacheta": 1, "sklepy": 3})
        self.assertEqual(b["powitanie"], {"z_rabatem": 3, "sklepy": 3})  # rabat_max wystarcza, nawet bez kodu
        self.assertEqual(b["systemy"], [{"nazwa": "EmailLabs", "sklepy": 1}])
        self.assertEqual(b["najczesciej"][0]["nazwa"], "Alfa")
        self.assertEqual(b["cisza"], 1)
        self.assertEqual(b["tabela"], {"tydzien": "1,0", "tydzien_wartosc": 1.0, "oferty_proc": 83,
                                       "potwierdzenie": {"prosi": 3, "sklepy": 3},
                                       "powitanie": {"z_rabatem": 3, "sklepy": 3}})
        self.assertEqual(b["systemy_linia"], "EmailLabs")
        self.assertEqual(len(b["wnioski"]), 3)
        self.assertIn("1,0", b["wnioski"][0])
        self.assertIn("83%", b["wnioski"][1])

    def test_ogolem(self):
        o = self.d["ogolem"]
        self.assertEqual(o["sklepy"], 4)
        self.assertEqual(o["oferty_proc"], 86)  # 6 z 7 newsletterów (z Deltą)
        self.assertEqual(o["potwierdzenie"], {"prosi": 3, "sklepy": 4})
        self.assertEqual(o["powitanie"], {"z_rabatem": 3, "sklepy": 3})

    def test_ciekawostki_najwyzej_cztery(self):
        self.assertLessEqual(len(self.d["ciekawostki"]), 4)
        tekst = json.dumps(self.d["ciekawostki"], ensure_ascii=False)
        for zakazane in ("zwykł", "rozrzut", "potwierdzenie zapisu"):
            self.assertNotIn(zakazane, tekst)

    def test_podwojne_potwierdzenie(self):
        p = self.d["podwojne"]
        self.assertEqual((p["sklepy"], p["z_potwierdzeniem"], p["proc"], p["bez"]), (4, 3, 75, 1))
        self.assertEqual((p["prosba"], p["tylko_podziekowanie"], p["z_zacheta"], p["po_angielsku"]), (2, 1, 1, 1))
        self.assertEqual(p["przyklady_zachety"], ["Beta"])
        # ta sama liczba w tabeli (wiersz „Wszystkie sklepy”) i w bloku
        self.assertEqual(self.d["ogolem"]["potwierdzenie"], {"prosi": 3, "sklepy": 4})
        # w branżach tylko te z kartą (co najmniej 3 sklepy) — Kawa (1 sklep) nie
        self.assertEqual(p["branze"], [{"nazwa": "Moda", "slug": "moda", "sklepy": 3, "z_potwierdzeniem": 3, "proc": 100}])
        self.assertIsNone(p["poprzedni"])

    def test_historia(self):
        with tempfile.TemporaryDirectory() as k:
            plik = os.path.join(k, "pomiary.json")
            self.assertIsNone(g.historia(plik, self.d, "2026-11-26"))
            self.assertIsNone(g.historia(plik, self.d, "2026-11-26"))  # ten sam dzień = nadpisanie, bez „zmiany”
            with open(plik, encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)), 1)
            pop = g.historia(plik, self.d, "2026-11-27")
            self.assertEqual((pop["data"], pop["data_pl"], pop["z_potwierdzeniem"], pop["sklepy"], pop["proc"]),
                             ("2026-11-26", "26.11.2026", 3, 4, 75))
            with open(plik, encoding="utf-8") as f:
                self.assertEqual([x["data"] for x in json.load(f)], ["2026-11-26", "2026-11-27"])

    def test_mala_branza_bez_karty(self):
        self.assertEqual(self.d["inne_branze"], [{"nazwa": "Kawa", "sklepy": 1, "maile": 1}])

    def test_krotko_obserwowany_bez_czestotliwosci(self):
        # Delta zapisana 14.11 → 2 dni obserwacji, nie wchodzi do „tygodniowo”.
        self.assertEqual(self.d["liczby"]["tydzien_mediana"], "1,0")

    def test_bez_tematow_i_skrzynki(self):
        tekst = json.dumps(self.d, ensure_ascii=False)
        for zakazane in (TAJNE, "Potwierdź zapis", "Poradnik", "@", "treść"):
            self.assertNotIn(zakazane, tekst)

    def test_ciekawostki_maja_liczby(self):
        self.assertTrue(self.d["ciekawostki"])
        for c in self.d["ciekawostki"]:
            self.assertRegex(c["liczba"], r"\d")


def zestaw_bf():
    """Zmyślony Black Friday (27.11): 4 sklepy w bazie, 1 zapisany w dniu BF (poza bazą), duplikat, potwierdzenie, powitanie."""
    m = []
    # zwykłe dni 13–18.11 (A i B zapisane do 20.11): po jednym mailu dziennie od A → mediana 1
    for d in range(13, 19):
        m.append(mail("Alfa", "Fri, Nov %d, 2026, 10:00 AM" % d, "Nowości %d" % d, "promocja", "sprzedazowy"))
    # tydzień przed 21–26.11: po 2 maile dziennie (A i B) → mediana 2
    for d in range(21, 27):
        m.append(mail("Alfa", "Sat, Nov %d, 2026, 9:00 AM" % d, "BF wkrótce %d" % d, "black-friday", "sprzedazowy"))
        m.append(mail("Beta", "Sat, Nov %d, 2026, 6:00 PM" % d, "Black Week %d" % d, "black-friday", "sprzedazowy"))
    bf = "Fri, Nov 27, 2026, %s"
    m += [mail("Alfa", bf % "9:00 AM", "Black Friday -30% 🔥", "black-friday", "sprzedazowy", "30%"),
          mail("Alfa", bf % "9:00 AM", "Black Friday -30% 🔥", "black-friday", "sprzedazowy", "30%"),  # duplikat
          mail("Alfa", bf % "6:00 PM", "Ostatnie godziny -80% ⏰", "black-friday", "sprzedazowy", "80%"),
          mail("Alfa", bf % "8:00 PM", "Już po BF? Nie! -40%", "black-friday", "sprzedazowy", "40%"),
          mail("Beta", bf % "9:30 AM", "Do -30% na wszystko ♡", "black-friday", "sprzedazowy", "30%"),
          mail("Beta", bf % "9:45 AM", "Witaj w klubie", "powitalny", "niesprzedazowy"),  # powitanie liczy się w dniu BF
          mail("Gamma", bf % "6:30 PM", "Potwierdź zapis", "potwierdzenie", "niesprzedazowy"),  # potwierdzenie — nie
          mail("Delta", bf % "11:00 AM", "Black Friday " + TAJNE, "black-friday", "sprzedazowy"),
          mail("Nowy", bf % "11:00 AM", "Hej", "promocja", "sprzedazowy")]  # zapisany 27.11 — poza bazą
    m.append(mail("Alfa", "Sat, Nov 28, 2026, 9:00 AM", "Weekend", "black-friday", "sprzedazowy"))
    sklepy = [
        {"nazwa": "Alfa", "branza": "Odzież/obuwie", "status": "zapisany", "zapis": "2026-11-02"},
        {"nazwa": "Beta", "branza": "Beauty/perfumy", "status": "zapisany", "zapis": "2026-11-10"},
        {"nazwa": "Gamma", "branza": "Moda", "status": "zapisany", "zapis": "2026-11-20"},
        {"nazwa": "Delta", "branza": "Drogerie", "status": "zapisany", "zapis": "2026-11-25"},
        {"nazwa": "Nowy", "branza": "Moda", "status": "zapisany", "zapis": "2026-11-27"},
        {"nazwa": "Epsilon", "branza": "Moda", "status": "zapisany", "zapis": "2026-11-13"},  # w 1. dniu okna 13–18.11
        {"nazwa": "Kandydat", "branza": "Moda", "status": "brak_formularza", "zapis": "2026-11-01"},
    ]
    return [x for x, _ in m], {k["klucz"]: k for _, k in m}, sklepy


class BlackFriday(unittest.TestCase):
    def setUp(self):
        self.b = g.black_friday(*zestaw_bf())

    def test_liczby_dnia(self):
        b = self.b
        self.assertEqual((b["baza"], b["maile"], b["sklepy"]), (5, 6, 3))  # bez duplikatu, potwierdzenia i „Nowego”
        self.assertEqual((b["srednio"], b["max"], b["wiecej_niz_jeden"]), ("2,0", 3, 2))
        self.assertEqual(b["szczyt"], {"godzina": "9:00", "maile": 3})
        self.assertEqual(b["szczyt_wieczor"], {"godzina": "18:00", "maile": 1})  # remis 18 i 20 → wcześniejsza
        self.assertEqual((b["temat_bf"], b["temat_emoji"]), (3, 2))  # „♡” to nie emoji; „Witaj” bez BF
        self.assertEqual((b["rabat_najczestszy"], b["rabat_najwyzszy"]), ([30], 80))

    def test_branze_laczone(self):
        self.assertEqual(self.b["branze"], [{"nazwa": "Moda", "maile": 3}, {"nazwa": "Uroda", "maile": 3}])

    def test_porownanie_ta_sama_grupa(self):
        p = self.b["porownanie"]
        # połowa listopada: zapisani przed 13.11 (Alfa, Beta) — bez Gammy (20.11) i Epsilona (13.11, 1. dzień okna)
        z = p["zwykly"]
        self.assertEqual((z["sklepy"], z["zapis_do_pl"], z["mediana"], z["dzien"], z["razy"]), (2, "12.11", "1", 4, "4,0"))
        # tydzień przed: zapisani przed 21.11 (Alfa, Beta, Gamma, Epsilon); w BF bez powitań i potwierdzeń: Alfa 3 + Beta 1
        pr = p["przed"]
        self.assertEqual((pr["sklepy"], pr["zapis_do_pl"], pr["mediana"], pr["dzien"], pr["razy"]), (4, "20.11", "2", 4, "2,0"))

    def test_baza_porownania_tylko_sprzed_okna(self):
        maile, klas, sklepy = zestaw_bf()
        for okno, klucz in ((g.BF_ZWYKLE_DNI, "zwykly"), (g.BF_TYDZIEN_PRZED, "przed")):
            oczek = sum(1 for s in sklepy if s["status"] == "zapisany" and s["zapis"] < okno[0].isoformat())
            self.assertEqual(self.b["porownanie"][klucz]["sklepy"], oczek)
        # sklep zapisany w trakcie okna nie może trafić do bazy, nawet jeśli pisał w BF
        sklepy.append({"nazwa": "Zeta", "branza": "Moda", "status": "zapisany", "zapis": "2026-11-16"})
        z, k = mail("Zeta", "Fri, Nov 27, 2026, 10:00 AM", "Black Friday", "black-friday", "sprzedazowy")
        maile.append(z); klas[k["klucz"]] = k
        b = g.black_friday(maile, klas, sklepy)
        self.assertEqual((b["porownanie"]["zwykly"]["sklepy"], b["porownanie"]["zwykly"]["dzien"]), (2, 4))
        self.assertEqual((b["porownanie"]["przed"]["sklepy"], b["porownanie"]["przed"]["dzien"]), (5, 5))

    def test_weekend_i_wnioski(self):
        self.assertEqual(self.b["weekend"][0]["tekst"], "w sobotę 28.11 – 1 mail od 1 sklepu")
        self.assertEqual(len(self.b["weekend"]), 1)  # niedziela bez maili — pomijamy
        self.assertTrue(2 <= len(self.b["wnioski"]) <= 3)

    def test_bez_nazw_i_tematow(self):
        tekst = json.dumps(self.b, ensure_ascii=False)
        for zakazane in ("Alfa", "Beta", "Delta", TAJNE, "Ostatnie godziny", "🔥"):
            self.assertNotIn(zakazane, tekst)

    def test_brak_maili_w_dniu(self):
        maile, klas, sklepy = zestaw()
        self.assertIsNone(g.black_friday(maile, klas, sklepy))


class Pomocnicze(unittest.TestCase):
    def test_branze_black_friday(self):
        self.assertEqual([g.branza_bf(x) for x in ("Beauty/perfumy", "beauty/perfumy", "Kosmetyki", "Uroda/kosmetyki",
                                                   "Drogerie", "Odzież/obuwie", "Podróże/hotele", "")],
                         ["Uroda"] * 5 + ["Moda", "Podróże/hotele", "Inne"])

    def test_branze(self):
        self.assertEqual(g.branza_wspolna("Beauty/perfumy"), "Uroda")
        self.assertEqual(g.branza_wspolna("Podróże/hotele"), "Podróże")
        self.assertEqual(g.branza_wspolna("Odzież/obuwie sportowe"), "Sport")
        self.assertEqual(g.branza_wspolna("Apteka/suplementy"), "Apteka i drogeria")

    def test_zaokraglenie_polowki_w_gore(self):
        self.assertEqual(g.zaokr(3.15), 3.2)
        self.assertEqual(g.zaokr(2.25), 2.3)

    def test_remisy(self):
        import collections
        c = collections.Counter({0: 2, 1: 2, 3: 2, 5: 1})
        self.assertEqual(g.najczestsze(c, 2, str), ["0", "1", "3"])  # remis — wszystkie trzy, nie arbitralnie dwa
        self.assertEqual(g.najczestsze(collections.Counter({i: 1 for i in range(6)}), 2, str), [])

    def test_liczba_strony(self):
        self.assertEqual([g.liczba_strony(x) for x in (None, 0.0, 0.8, 1.0, 1.95, 2.0, 2.5, 3.2, 8.0)],
                         [None, "0", "0,8", "1,0", "2,0", "2", "3", "3", "8"])

    def test_wyroznienia(self):
        def b(slug, tyd, of, prosi, n, malo=False):
            return {"slug": slug, "malo_danych": malo, "tabela": {
                "tydzien": tyd, "oferty_proc": of, "potwierdzenie": {"prosi": prosi, "sklepy": n},
                "powitanie": {"z_rabatem": 1, "sklepy": 1}}}
        br = [b("a", "0,8", 90, 1, 4), b("b", "3", 70, 3, 4), b("c", "3", 80, 2, 2), b("d", "9", 10, 0, 5, malo=True)]
        g.wyroznij(br)
        w = {x["slug"]: x["wyroznienie"] for x in br}
        self.assertEqual(w["a"]["tydzien"], "min")
        self.assertEqual((w["b"]["tydzien"], w["c"]["tydzien"]), ("max", "max"))  # remis po zaokrągleniu
        self.assertEqual(w["d"], {})  # mało maili — bez wyróżnień
        self.assertEqual((w["a"]["potwierdzenie"], w["b"]["potwierdzenie"]), ("min", "max"))
        self.assertNotIn("potwierdzenie", w["c"])  # 2 z 2 — za mała próba
        self.assertNotIn("powitanie", w["a"])  # wszędzie 1 z 1

    def test_odmiana(self):
        self.assertEqual([g.odmiana(n, "sklep", "sklepy", "sklepów") for n in (1, 3, 5, 12, 22)],
                         ["sklep", "sklepy", "sklepów", "sklepów", "sklepy"])

    def test_systemy_z_monitora(self):
        with tempfile.TemporaryDirectory() as k:
            os.makedirs(os.path.join(k, "Raporty"))
            with open(os.path.join(k, "Raporty", "Monitor-2026-11-01.md"), "w", encoding="utf-8") as f:
                f.write("x\n| System | Sklepów | Sklepy |\n|---|---|---|\n| EmailLabs (Vercom) | 2 | Alfa, Beta |\n"
                        "| Platforma sklepu (IdoSell, Shoper) | 1 | Gamma |\n\npo tabeli | A | 1 | Zeta |\n")
            s, plik = g.systemy_z_monitora(k)
        self.assertEqual(plik, "Monitor-2026-11-01.md")
        self.assertEqual(s, {"alfa": "EmailLabs", "beta": "EmailLabs", "gamma": "platforma sklepu (np. IdoSell, Shoper)"})

    def test_cli(self):
        maile, klas, sklepy = zestaw()
        with tempfile.TemporaryDirectory() as k:
            with open(os.path.join(k, "maile.jsonl"), "w", encoding="utf-8") as f:
                f.writelines(json.dumps(m, ensure_ascii=False) + "\n" for m in maile)
            with open(os.path.join(k, "klasyfikacja.jsonl"), "w", encoding="utf-8") as f:
                f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in klas.values())
            with open(os.path.join(k, "sklepy.json"), "w", encoding="utf-8") as f:
                json.dump(sklepy, f)
            wy = os.path.join(k, "dane.json")
            cmd = [sys.executable, "-I", os.path.join(KORZEN, "porownywarka", "generuj_dane.py"), "--zrodlo", k, "--wyjscie", wy]
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)  # bez monitor.py nie liczymy po swojemu
            self.assertIn("monitor.py", r.stderr)
            with open(os.path.join(k, "monitor.py"), "w", encoding="utf-8") as f:
                f.write(MONITOR_STUB)
            r = subprocess.run(cmd + ["--historia", os.path.join(k, "pomiary.json")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(wy, encoding="utf-8") as f:
                d = json.load(f)
            self.assertTrue(os.path.exists(os.path.join(k, "pomiary.json")))
        self.assertEqual(d["liczby"]["maile"], 13)
        self.assertIsNone(d["zrodlo_systemow"])
        self.assertEqual((d["podwojne"]["z_potwierdzeniem"], d["podwojne"]["sklepy"]), (3, 4))
        # Plik leży publicznie: domyślnie bez nazw sklepów, liczby zostają.
        tekst = json.dumps(d, ensure_ascii=False)
        for s in sklepy:
            self.assertNotIn('"%s"' % s["nazwa"], tekst)
        self.assertTrue(all("maile" in n and "nazwa" not in n for b in d["branze"] for n in b["najczesciej"]))
        self.assertEqual(d["podwojne"]["przyklady_zachety"], [])


if __name__ == "__main__":
    unittest.main()
