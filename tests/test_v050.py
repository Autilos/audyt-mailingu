"""Testy v0.5.0 (dane zmyślone, bez sieci): wynik całej kampanii MailerLite, „brak danych” zamiast 0, sprzedaż i kroki każdego
automatu MailerLite, pop-upy i strony zapisu GetResponse. Kształty nowych odpowiedzi pochodzą z dokumentacji; potwierdzone na żywych kontach 29.12.2026."""
import contextlib
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from unittest import mock

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KORZEN, "skills", "audyt-getresponse", "scripts"))
sys.path.insert(0, os.path.join(KORZEN, "skills", "audyt-mailerlite", "scripts"))
import audyt_getresponse as G  # noqa: E402
import audyt_mailerlite as M  # noqa: E402
import porownanie_branzy  # noqa: E402
import seria_powitalna  # noqa: E402
from wspolne import BRAK, STAN_BEZ_WYNIKOW, BrakDodatku, liczba_albo_brak  # noqa: E402

DZIS = dt.date.today()
WCZORAJ = (DZIS - dt.timedelta(days=1)).isoformat()
OSOBA = {"email": "kanarek@example.com", "name": "Jan Kanarek", "phone": "+48 600 000 001", "ip_address": "203.0.113.7"}
ZAKAZANE = ["kanarek@example.com", "Jan Kanarek", "600 000 001", "203.0.113.7"]


def staty(sent, klik=0.05):
    return {"sent": sent, "open_rate": {"float": 0.4}, "click_rate": {"float": klik}, "unsubscribe_rate": {"float": 0.001},
            "spam_rate": {"float": 0}, "hard_bounce_rate": {"float": 0}}


class Odpowiedz(io.BytesIO):
    def __init__(self, dane):
        super().__init__(json.dumps(dane).encode())
        self.headers = {"TotalPages": "1"}


def automat(nr, **zmiany):
    a = {"id": str(nr), "name": f"Automat {nr}", "enabled": True, "complete": True, "created_at": "2025-01-01 10:00:00",
         "triggers": [{"type": "subscriber_joins_group"}], "trigger_data": {"track_ecommerce": True},
         "stats": {"completed_subscribers_count": 10, "subscribers_in_queue_count": 2, "sent": 300},
         "steps": [{"id": "e2", "parent_id": "d1", "type": "email", "subject": "Drugi", "email": {"stats": staty(280)}},
                   {"id": "e1", "parent_id": None, "type": "email", "subject": "Pierwszy", "email": {"stats": staty(300)}},
                   {"id": "d1", "parent_id": "e1", "type": "delay", "value": 3, "unit": "days"}]}
    a.update(zmiany)
    return a


SPRZEDAZ = {"data": {"ecommerce": {"orders_count": 2, "revenue": 250.5, "average_order_value": 125.25, "conversion_rate": "1%", **OSOBA},
                     "best_performing_email": {"subject": "Witaj", **OSOBA}, **OSOBA}}
KROKI = {"data": [{"step_id": "e1", "completed_step_runs": 300, "in_queue_step_runs": 0, "subscriber": OSOBA, **OSOBA},
                  {"step_id": "d1", "completed_step_runs": 280, "in_queue_step_runs": 20},
                  {"step_id": "e2", "completed_step_runs": 280, "in_queue_step_runs": 0}]}


class ApiML:
    """Atrapa MailerLite. bledy: {wzorzec ścieżki: kod HTTP}."""

    def __init__(self, automaty=None, kampanie=(), sklepy=1, bledy=None):
        self.automaty = [automat(1)] if automaty is None else automaty
        self.kampanie, self.sklepy, self.bledy = list(kampanie), sklepy, bledy or {}
        self.zapytania = []

    def __call__(self, req, timeout=None):
        u = urllib.parse.urlsplit(req.full_url)
        s, q = u.path[len("/api"):], dict(urllib.parse.parse_qsl(u.query))
        self.zapytania.append((s, q))
        for wzor, kod in self.bledy.items():
            if re.search(wzor, s):
                raise urllib.error.HTTPError(req.full_url, kod, OSOBA["email"], {}, io.BytesIO(json.dumps(OSOBA).encode()))
        if s == "/ecommerce/shops":
            d = {"data": [{"id": str(i + 1), "name": f"Sklep {i + 1}", "platform": "woocommerce", "enabled": True, "internal": False,
                           "currency": "PLN"} for i in range(self.sklepy)]}
        elif s.endswith("/reports/stats"):
            d = {"data": {"ecommerce": {"orders_count": 9, "revenue": 900, "average_order_value": 100}, "series": []}}
        elif s == "/ecommerce/settings":
            d = {"data": {"ecommerce_tracking_in_campaigns": True}}
        elif s == "/automations":
            d = {"data": self.automaty}
        elif s == "/campaigns":
            d = {"data": self.kampanie}
        elif s.endswith("/monthly-totals/ecommerce"):
            d = SPRZEDAZ
        elif s.endswith("/steps/run-counts"):
            d = KROKI
        elif s == "/groups" or s.startswith("/forms/"):
            d = {"data": []}
        else:
            raise AssertionError("ścieżka spoza atrapy: " + s)
        return Odpowiedz(d)

    def do(self, koncowka):
        return [z for z in self.zapytania if z[0].endswith(koncowka)]


def audyt(modul, api, zmienna, *arg, sen=None):
    with tempfile.TemporaryDirectory() as tmp, mock.patch("tempfile.gettempdir", return_value=tmp), \
            mock.patch.object(modul._OTWIERACZ, "open", side_effect=api), mock.patch("time.sleep", side_effect=sen), \
            mock.patch.dict(os.environ, {zmienna: "falszywy-klucz"}):
        md, js, out = os.path.join(tmp, "r.md"), os.path.join(tmp, "r.json"), io.StringIO()
        with mock.patch.object(sys, "argv", ["x", "--raport", md, "--json", js, *arg]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            modul.main()
        pamiec = ""
        for kat, _, pliki in os.walk(tmp):
            for p in pliki:
                with open(os.path.join(kat, p), encoding="utf-8") as f:
                    pamiec += f.read()
        with open(md, encoding="utf-8") as p1, open(js, encoding="utf-8") as p2:
            return p1.read(), json.load(p2), pamiec + out.getvalue()


def audyt_ml(api, *arg, **kw):
    return audyt(M, api, "MAILERLITE_API_KEY", *arg, **kw)


class LiczbaAlboBrak(unittest.TestCase):
    def test_brak_to_nie_zero(self):
        for x in (None, True, "", "abc", {}, [], float("nan"), "inf"):
            self.assertIsNone(liczba_albo_brak(x), repr(x))
        for x, w in ((0, 0), ("0", 0), ("40.00", 40), ("1,5", 1.5)):
            self.assertEqual(liczba_albo_brak(x), w)


class WynikKampanii(unittest.TestCase):
    def test_zbiorczy_wynik_a_nie_pierwsza_wersja(self):
        c = {"name": "K", "stats": staty(2000, 0.05), "emails": [{"subject": "A", "stats": staty(200, 0.001)}, {"subject": "B", "stats": staty(1800)}]}
        m = M.wyniki_kampanii(c)
        self.assertEqual((m["wyslane"], m["klikniecia_proc"], m["wersji"], m["zrodlo_wyniku"], m["temat"]), (2000, 5.0, 2, "kampania", "A"))
        self.assertEqual(M.problemy_maila(m), [])

    def test_bez_zbiorczego_jedna_wersja(self):
        m = M.wyniki_kampanii({"emails": [{"subject": "A", "stats": staty(200)}]})
        self.assertEqual((m["wyslane"], m["zrodlo_wyniku"]), (200, "jedyny mail"))

    def test_bez_zbiorczego_kilka_wersji_to_brak_danych(self):
        for zbiorcze in ({}, {"stats": None}, {"stats": {}}, {"stats": {"sent": None}}):
            m = M.wyniki_kampanii({"emails": [{"subject": "A", "stats": staty(200)}, {"subject": "B", "stats": staty(300)}], **zbiorcze})
            self.assertEqual((m["wyslane"], m["klikniecia_proc"], m["zrodlo_wyniku"]), (None, None, "brak"))

    def test_zero_zostaje_zerem(self):
        self.assertEqual(M.wyniki_kampanii({"stats": staty(0), "emails": [{"stats": staty(5)}]})["wyslane"], 0)

    def test_bez_maili(self):
        self.assertIsNone(M.wyniki_kampanii({"name": "K"})["wyslane"])

    def test_raport_zaznacza(self):
        w = {"finished_at": WCZORAJ + " 09:00:00", "settings": {"ecommerce_tracking": True}}
        dwie = [{"subject": "Wersja A", "stats": staty(111)}, {"subject": "Wersja B", "stats": staty(222)}]
        md, _, _ = audyt_ml(ApiML(kampanie=[{**w, "name": "1", "stats": staty(333), "emails": dwie}, {**w, "name": "2", "emails": dwie},
                                            {**w, "name": "3", "emails": [{"subject": "Jedna", "stats": staty(444)}]}]))
        self.assertIn("| Wersja A _(2 wersje maila)_ | 333 | 5,0% |", md)
        self.assertIn(f"| Wersja A _(2 wersje maila)_ | {BRAK} | {BRAK} | {BRAK} | MailerLite nie podał wyniku |", md)
        self.assertIn("| Jedna | 444 |", md)
        self.assertIn("Dla 1 kampanii z jedną wersją maila MailerLite nie podał wyniku zbiorczego", md)
        self.assertNotIn("| 111 |", md)


class BrakDanychGR(unittest.TestCase):
    def test_wyniki_maila(self):
        m = G.wyniki_ze_statystyk([{"sent": 1000, "uniqueHumanOpened": 0, "unsubscribed": 5}])
        self.assertEqual((m["wyslane"], m["otwarcia_ludzi_proc"], m["wypisy_proc"]), (1000, 0.0, 0.5))
        self.assertIsNone(m["klikniecia_ludzi_proc"])
        self.assertEqual((G.fm(m, "otwarcia_ludzi_proc"), G.fm(m, "klikniecia_ludzi_proc")), ("0,0%", BRAK))
        m["liczy_przychod"] = True
        self.assertEqual(G.problemy_maila(m), [])

    def test_brak_liczby_wyslanych_to_nie_nigdy_nie_wyslany(self):
        for d in (None, {}, [None], [{}], [{"sent": None}]):
            m = dict(G.wyniki_ze_statystyk(d), liczy_przychod=True)
            self.assertIsNone(m["wyslane"])
            self.assertEqual(G.problemy_maila(m), ["API nie podało liczby wysłanych"])
        for d in ([{"sent": 0}], []):  # pusta lista = prawdziwe API przy mailu, który nigdy nie wyszedł
            zero = dict(G.wyniki_ze_statystyk(d), liczy_przychod=True)
            self.assertEqual((G.problemy_maila(zero), G.fm(zero, "wypisy_proc")), (["nigdy nie wysłany"], "—"))

    def test_flagi_po_przecinku(self):
        """Prawdziwe API: newslettery mają flagi w jednym tekście, autorespondery jako listę."""
        for flagi, sledzi in (("openrate,clicktrack,ecommerce_tracking", True), ("openrate, ecommerce_tracking", True), ("openrate,clicktrack", False),
                              ("", False), (None, False), (["clicktrack", "ecommerce_tracking"], True)):
            for s in ("/newsletters", "/autoresponders"):
                d = G.przytnij_odpowiedz(s, [{"flags": flagi}])
                self.assertEqual("ecommerce_tracking" in d[0]["flags"], sledzi, (s, flagi))
        self.assertEqual(G.przytnij_odpowiedz("/newsletters", [{"flags": "Jan Kanarek,kanarek@example.com,openrate"}])[0]["flags"], ["openrate"])
        nl = [{"newsletterId": "N1", "name": "A", "subject": "A", "status": "enabled", "flags": "openrate,clicktrack,ecommerce_tracking",
               "sendOn": WCZORAJ + "T09:00:00+0000"}]
        md, _, _ = audyt_gr(ApiGR({"/newsletters": nl, "/newsletters/N1/statistics": [{"sent": 500, "uniqueHumanClicked": 20, "unsubscribed": 0}]}))
        self.assertIn("Ze śledzeniem e-commerce: 1 z 1", md)
        self.assertNotIn("bez śledzenia e-commerce |", md)

    def test_suma_pola(self):
        self.assertIsNone(G.suma_pola(None, "x"))
        self.assertIsNone(G.suma_pola({"L": [{"y": 1}]}, "x"))
        self.assertEqual(G.suma_pola({"L": [{"x": 0}], "M": [{"y": 1}]}, "x"), 0)
        self.assertEqual(G.suma_pola([{"x": 2}, {"x": "3"}], "x"), 5)

    def test_seria_i_branza_bez_falszywych_wnioskow(self):
        maile = [{"dzien": 0, "klasa": "WARTOŚCIOWY", "wyslane": None, "wlaczony": True}]
        w = " ".join(seria_powitalna.wniosek_serii(maile))
        self.assertIn("API nie podało, ile maili serii wysłano", w)
        self.assertNotIn("Żaden włączony mail", w)
        self.assertEqual(porownanie_branzy._seria([{"maile": maile}], "")[0], None)
        self.assertEqual(porownanie_branzy._seria([{"maile": [dict(maile[0], wyslane=0)]}], "")[0], 0)


class ApiGR:
    """Konto GetResponse, na którym API nie podaje żadnej liczby. bledy: {ścieżka: kod HTTP}."""

    def __init__(self, dane=None, bledy=None):
        self.dane, self.bledy, self.zapytania = dane or {}, bledy or {}, []

    def __call__(self, req, timeout=None):
        u = urllib.parse.urlsplit(req.full_url)
        s = u.path[len("/v3"):]
        self.zapytania.append((s, dict(urllib.parse.parse_qsl(u.query))))
        if s in self.bledy:
            raise urllib.error.HTTPError(req.full_url, self.bledy[s], OSOBA["email"], {}, io.BytesIO(json.dumps(OSOBA).encode()))
        domyslne = {"/campaigns": [{"campaignId": "L1", "name": "Klienci"}], "/workflow": [{"workflowId": "W1"}],
                    "/workflow/W1": {"workflowId": "W1", "name": "Porzucony koszyk", "status": "active", "dateStart": "2025-01-01"},
                    "/newsletters": [{"newsletterId": "N1", "name": "Nowości", "subject": "Nowości", "status": "enabled",
                                      "flags": ["ecommerce_tracking"], "sendOn": WCZORAJ + "T09:00:00+0000"}],
                    "/newsletters/N1": {"content": {"html": "x"}}, "/newsletters/N1/statistics": [{}],
                    "/autoresponders": [{"autoresponderId": "A1", "name": "Dzień 0", "subject": "Witaj", "status": "enabled",
                                         "flags": ["ecommerce_tracking"], "campaignId": "L1", "triggerSettings": {"dayOfCycle": 0}}],
                    "/autoresponders/A1": {"content": {"html": "x"}}, "/autoresponders/A1/statistics": [{}],
                    "/shops": [{"shopId": "S1", "name": "Sklep", "currency": "PLN"}]}
        return Odpowiedz(self.dane.get(s, domyslne.get(s, [])))


def audyt_gr(api, *arg):
    return audyt(G, api, "GETRESPONSE_API_KEY", "--bez-zamowien", *arg)


class PelnyAudytGR(unittest.TestCase):
    def test_konto_bez_liczb_nie_ma_zer_ani_falszywych_alarmow(self):
        md, D, _ = audyt_gr(ApiGR())
        self.assertIn(f"| Klienci | {BRAK} |", md)
        self.assertIn(f"| Porzucony koszyk | tak | {BRAK} | {BRAK} | API nie podało, ile osób przeszło |", md)
        self.assertIn("liczby wysłanych maili API nie podało", md)
        for zle in ("nigdy nie wysłany", "nikt przez niego nie przeszedł", "Baza się kurczy", "które nigdy nie wyszły"):
            self.assertNotIn(zle, md)
        stany = {x["automat"].split(" (")[0]: x["stan"] for x in D["lista_kontrolna"]}
        self.assertEqual((stany["Porzucony koszyk"], stany["Powitanie nowego subskrybenta"]), (STAN_BEZ_WYNIKOW, STAN_BEZ_WYNIKOW))
        self.assertNotIn("Uruchom porzucony koszyk", md)

    def test_popupy_i_strony_brak_dostepu_nie_przerywa(self):
        for kod in (400, 401, 403, 404, 422, 500):
            md, D, wszystko = audyt_gr(ApiGR(bledy={"/popups": kod, "/lps": kod}))
            self.assertEqual(md.count("**Brak danych** — "), 2, kod)
            self.assertIn("## Dostarczalność", md)
            self.assertTrue(D["popupy"]["powod"])
            for zle in ZAKAZANE:
                self.assertNotIn(zle, wszystko)

    def test_podstawowe_czesci_nadal_przerywaja(self):
        with self.assertRaises(SystemExit):
            audyt_gr(ApiGR(bledy={"/campaigns": 403}))

    def test_popupy_i_strony_w_raporcie(self):
        api = ApiGR({"/popups": [
            {**OSOBA, "popupId": "p", "name": "Słaby", "status": "published", "type": "popup", "statistics": {**OSOBA, "views": 1000, "leads": 5, "ctr": 0}},
            {"popupId": "r", "name": "Martwy", "status": "published", "type": "inline", "statistics": {"views": 0, "leads": 0, "ctr": 0}},
            {"popupId": "q", "name": "Bez liczb", "status": "published", "type": "popup"}],
            "/lps": [{"lpsId": "l", "name": "Poradnik", "status": "published", "statistics": {"visits": 1000, "leads": 4, "subscriptionRate": 0}},
                     {"lpsId": "k", "name": "Stara", "status": "unpublished", "statistics": {"visits": 900, "leads": 0, "subscriptionRate": 0}}]})
        md, _, wszystko = audyt_gr(api, "--dni", "30")
        self.assertIn("| Słaby | wyskakujący | tak | 1 000 | 5 | 0,5 | — | mało zapisów (0,5%) |", md)
        self.assertIn(f"| Bez liczb | wyskakujący | tak | {BRAK} | {BRAK} | {BRAK} | {BRAK} |  |", md)
        self.assertIn("| Poradnik | tak | 1 000 | 4 | 0,4 | mało zapisów (0,4%) |", md)  # z liczb, nie z zaokrąglonego 0 z API
        self.assertIn("| Stara | nie | 900 | 0 | 0,0 |  |", md)  # nieopublikowana — bez uwagi
        self.assertIn("Popraw formularz z niską konwersją** (Słaby; Poradnik)", md)
        self.assertIn("Sprawdź formularze bez odwiedzin** (Martwy)", md)
        for zle in ZAKAZANE:
            self.assertNotIn(zle, wszystko)
        for s in ("/popups", "/lps"):
            q = next(q for x, q in api.zapytania if x == s)
            # sama data: z godziną prawdziwe API odpowiada 400
            self.assertEqual((q["stats[from]"], q["stats[to]"]), ((DZIS - dt.timedelta(days=30)).isoformat(), DZIS.isoformat()))

    def test_popup_z_samym_przyciskiem_nie_jest_slabym_formularzem(self):
        def popup(nazwa, ctr):
            return {"popupId": nazwa, "name": nazwa, "status": "published", "type": "popup", "statistics": {"views": 9000, "leads": 0, "ctr": ctr}}
        md, D, _ = audyt_gr(ApiGR({"/popups": [popup("Przycisk", 20.2541), popup("Zapis", 0)]}))
        self.assertRegex(md, r"\| Przycisk \| wyskakujący \| tak \| 9 000 \| 0 \| — \| 20,25% \| sam przycisk, bez zapisu — oceniaj po kliknięciach \|")
        self.assertIn("| Zapis | wyskakujący | tak | 9 000 | 0 | 0,0 | 0,0% | mało zapisów (0,0%) |", md)
        self.assertIn("Popraw formularz z niską konwersją** (Zapis)", md)

    def test_formularze_liczby_w_statistics_albo_na_glownym_poziomie(self):
        for rate in (0.005, 0.5, None):  # ułamek, procent albo brak — konwersję liczymy sami
            liczby = {"visitors": 2000, "uniqueVisitors": 1500, "subscribed": 10, "subscriptionRate": rate}
            for f in ({"statistics": {**OSOBA, **liczby}}, liczby):
                md, _, wszystko = audyt_gr(ApiGR({"/forms": [{**OSOBA, "formId": "F", "name": "Stopka", "status": "published", **f}]}))
                self.assertIn("| Stopka | published | 2 000 | 10 | 0,5% | niska konwersja (0,5%) |", md)
                for zle in ZAKAZANE:
                    self.assertNotIn(zle, wszystko)

    def test_formularze_bez_liczb_to_brak_danych(self):
        md, _, _ = audyt_gr(ApiGR({"/forms": [{"formId": "F", "name": "Stopka", "status": "published", "statistics": {}}]}))
        self.assertIn(f"| Stopka | published | {BRAK} | {BRAK} | {BRAK} |  |", md)


class SprzedazAutomatow(unittest.TestCase):
    def test_wiersz_i_parametry(self):
        api = ApiML()
        md, D, wszystko = audyt_ml(api)
        self.assertIn("| Automat 1 | tak | 2 | 250,50 PLN | 125,25 PLN |  |", md)
        (s, q), = api.do("/monthly-totals/ecommerce")
        self.assertEqual((s, q), ("/automations/1/monthly-totals/ecommerce",
                                  {"shop_id": "1", "start_date": (DZIS - dt.timedelta(days=30)).isoformat(), "end_date": DZIS.isoformat()}))
        for zle in ZAKAZANE:
            self.assertNotIn(zle, wszystko)

    def test_kilka_sklepow_osobno(self):
        api = ApiML(sklepy=2)
        md, _, _ = audyt_ml(api)
        self.assertEqual([q["shop_id"] for _, q in api.do("/monthly-totals/ecommerce")], ["1", "2"])
        self.assertIn("| Automat 1 | Sklep 2 | tak | 2 |", md)

    def test_wylaczone_liczenie_to_brak_danych(self):
        zero = {"data": {"ecommerce": {"orders_count": 0, "revenue": 0, "average_order_value": 0}}}
        with mock.patch.dict(SPRZEDAZ, zero):
            md, _, _ = audyt_ml(ApiML([automat(1, trigger_data={"track_ecommerce": False}), automat(2)]))
        self.assertIn(f"| Automat 1 | tak | {BRAK} | {BRAK} | {BRAK} | liczenie sprzedaży wyłączone |", md)
        self.assertIn("| Automat 2 | tak | 0 | 0 PLN | — |  |", md)

    def test_brak_uprawnien_jedno_zapytanie_i_audyt_idzie_dalej(self):
        for kod in (400, 401, 402, 403, 422):
            api = ApiML([automat(i) for i in range(1, 6)], bledy={"monthly-totals|run-counts": kod})
            md, _, wszystko = audyt_ml(api)
            self.assertEqual((len(api.do("/monthly-totals/ecommerce")), len(api.do("/steps/run-counts"))), (1, 1), kod)
            self.assertEqual(md.count("**Brak danych** — "), 2, kod)
            self.assertIn("## Dla asystenta AI", md)
            for zle in ZAKAZANE:
                self.assertNotIn(zle, wszystko)

    def test_usuniety_automat_nie_zatrzymuje_reszty(self):
        api = ApiML([automat(1), automat(2)], bledy={"/automations/1/": 410})
        md, _, _ = audyt_ml(api)
        self.assertIn(f"| Automat 1 | tak | {BRAK} | {BRAK} | {BRAK} | MailerLite nie podał wyniku |", md)
        self.assertIn("| Automat 2 | tak | 2 |", md)
        self.assertIn("1 automatu nie udało się sprawdzić.", md)

    def test_awaria_w_polowie_zostawia_pobrane(self):
        api = ApiML([automat(i, stats={"sent": 1000 - i, "completed_subscribers_count": 100 - i, "subscribers_in_queue_count": 0}) for i in (1, 2, 3)],
                    bledy={"/automations/2/": 503})
        md, D, _ = audyt_ml(api)
        self.assertEqual([w["automat"] for w in D["sprzedaz_automatow"]["wiersze"]], ["Automat 1"])
        self.assertEqual(D["sprzedaz_automatow"]["niesprawdzone"], 2)
        self.assertIn("to brak danych, a nie zero", md)

    def test_bez_wysylek_i_bez_sklepu_nie_pytamy(self):
        api = ApiML([automat(1, stats={"sent": 0, "completed_subscribers_count": 0, "subscribers_in_queue_count": 0})])
        md, _, _ = audyt_ml(api)
        self.assertEqual(api.do("/monthly-totals/ecommerce") + api.do("/steps/run-counts"), [])
        self.assertIn("żaden automat nic jeszcze nie wysłał", md)
        api = ApiML(sklepy=0)
        md, _, _ = audyt_ml(api)
        self.assertEqual(api.do("/monthly-totals/ecommerce"), [])
        self.assertIn("nie ma podłączonego, włączonego sklepu", md)


class Kroki(unittest.TestCase):
    def test_kolejnosc_i_liczby(self):
        md, D, _ = audyt_ml(ApiML())
        self.assertEqual([(k["krok"], k["przeszlo"], k["czeka"]) for k in D["kroki_automatow"]["automaty"][0]["kroki"]],
                         [("mail „Pierwszy”", 300, 0), ("czekanie 3 dni", 280, 20), ("mail „Drugi”", 280, 0)])
        self.assertIn("Najwięcej osób czeka teraz przy kroku: czekanie 3 dni (20). To normalne", md)

    def test_brak_kroku_w_odpowiedzi_to_brak_danych(self):
        with mock.patch.dict(KROKI, {"data": KROKI["data"][:2]}):
            md, _, _ = audyt_ml(ApiML())
        self.assertIn(f"| 3. mail „Drugi” | {BRAK} | {BRAK} |  |", md)

    def test_rozgalezienie_petla_i_nieznany_typ(self):
        kroki = [{"id": "w", "parent_id": None, "type": "condition"}, {"id": "a", "parent_id": "w", "type": "email"},
                 {"id": "b", "parent_id": "w", "type": "webhook"}, {"id": "c", "parent_id": "b", "type": "cos_nowego"},
                 {"id": "p1", "parent_id": "p2", "type": "delay"}, {"id": "p2", "parent_id": "p1", "type": "delay"}]
        w = M.kroki_po_kolei(kroki)
        self.assertEqual([k["id"] for k, _, _ in w], ["w", "a", "b", "c", "p1", "p2"])
        self.assertEqual([g for _, _, g in w][:4], [False, True, True, True])
        self.assertEqual(M.opis_kroku({"type": "cos_nowego"}), "inny krok")
        self.assertEqual(M.opis_kroku({"type": "delay", "unit": "next_weekday"}), "czekanie do wybranego terminu")
        self.assertEqual(M.opis_kroku({"type": "delay", "unit": "hours", "value": 5}), "czekanie 5 godzin")

    def test_nikt_nie_doszedl(self):
        with mock.patch.dict(KROKI, {"data": KROKI["data"][:2] + [{"step_id": "e2", "completed_step_runs": 0, "in_queue_step_runs": 0}]}):
            md, _, _ = audyt_ml(ApiML())
        self.assertIn("| 3. mail „Drugi” | 0 | 0 | nikt tu jeszcze nie doszedł |", md)


class Prywatnosc(unittest.TestCase):
    def test_sasiednie_sciezki_z_danymi_osob_zablokowane(self):
        for zla in ("/automations/1", "/automations/1/order-activity", "/automations/1/activity", "/automations/1/activity/steps/2/subscribers",
                    "/automations/1/activity/triggers/2/subscribers", "/automations/1/steps/run-counts/2", "/automations/a/steps/run-counts",
                    "/automations/1/monthly-totals/ecommerce/x", "/automations/1/monthly-totals/email"):
            self.assertFalse(M.sciezka_dozwolona(M.API + zla), zla)
            with self.assertRaises(SystemExit, msg="zakaz działa także dla części dodatkowych"):
                M.ML("k").get(zla, dodatek=True)
        for zla in ("/popups/abc", "/lps/abc", "/popups/abc/leads", "/statistics/popups/abc/performance"):
            self.assertFalse(G.sciezka_dozwolona(zla), zla)

    def test_sito_przepuszcza_tylko_liczby_i_identyfikator_kroku(self):
        self.assertEqual(M.przytnij_odpowiedz(M.API + "/automations/1/monthly-totals/ecommerce", SPRZEDAZ),
                         {"data": {"ecommerce": {"orders_count": 2, "revenue": 250.5, "average_order_value": 125.25}}})
        d = M.przytnij_odpowiedz(M.API + "/automations/1/steps/run-counts", {"data": [
            {**OSOBA, "step_id": "Jan Kanarek", "completed_step_runs": OSOBA["email"], "in_queue_step_runs": OSOBA}]})
        self.assertEqual(d, {"data": [{"step_id": None, "completed_step_runs": None, "in_queue_step_runs": None}]})
        for s in ("/popups", "/lps"):
            d = G.przytnij_odpowiedz(s, [{**OSOBA, "name": "Pop-up", "status": "published", "href": "https://x",
                                          "statistics": {"views": OSOBA["email"], "visits": 3, "leads": OSOBA, **OSOBA}}])
            self.assertEqual(set(d[0]), {"name", "status", "statistics"})
            self.assertLessEqual(set(d[0]["statistics"]), {"views", "visits", "leads"})
            self.assertIsNone(d[0]["statistics"]["leads"])
            self.assertNotIn("kanarek", json.dumps(d))

    def test_przekierowanie_przerywa_takze_dodatek(self):
        blad = urllib.error.HTTPError(M.API + "/automations/1/steps/run-counts", 302, "x", {}, io.BytesIO(b""))
        with mock.patch.object(M._OTWIERACZ, "open", side_effect=blad), mock.patch("time.sleep"), self.assertRaises(SystemExit):
            M.ML("k").get("/automations/1/steps/run-counts", dodatek=True)


class LimitZapytan(unittest.TestCase):
    def test_najwyzej_120_na_minute_i_ograniczona_liczba(self):
        """Zegar udawany: rusza się tylko w time.sleep (odpowiedzi w 0 s — najgorszy przypadek)."""
        zegar, chwile = [0.0], []
        api = ApiML([automat(i) for i in range(1, 151)])

        def otworz(req, timeout=None):
            chwile.append(zegar[0])
            return api(req)

        md, D, _ = audyt_ml(otworz, sen=lambda s: zegar.__setitem__(0, zegar[0] + s))
        self.assertEqual((len(api.do("/monthly-totals/ecommerce")), len(api.do("/steps/run-counts"))), (M.MAKS_AUTOMATOW,) * 2)
        najwiecej = max(sum(1 for c in chwile if t <= c < t + 60) for t in chwile)
        self.assertLessEqual(najwiecej, 120)
        self.assertGreater(najwiecej, 60, "sprawdzian testu: zapytania naprawdę idą seriami")
        self.assertIn("50 automatów nie udało się sprawdzić (sprawdzam najwyżej 100)", md)

    def test_dodatek_429_konczy_sie_brakiem_a_nie_przerwaniem(self):
        blad = urllib.error.HTTPError("https://x", 429, "x", {"Retry-After": "1"}, io.BytesIO(b""))
        with mock.patch.object(M._OTWIERACZ, "open", side_effect=blad) as o, mock.patch("time.sleep"), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(BrakDodatku):
                M.ML("k").get("/automations/1/steps/run-counts", dodatek=True)
        self.assertEqual(o.call_count, 3)


if __name__ == "__main__":
    unittest.main()
