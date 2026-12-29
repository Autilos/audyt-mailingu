#!/usr/bin/env python3
"""Audyt e-mail marketingu w MailerLite — TYLKO ODCZYT.

Sprawdza: automatyzacje (wyzwalacz, czy działają, czy są zepsute, każdy mail z wynikami,
link do wypisu), kampanie z ostatnich N dni, sklep (liczba zamówień i przychód z raportu zbiorczego sklepu,
w tym część z kampanii i automatów — bez pojedynczych zamówień),
ustawienia liczenia sprzedaży i listę kontrolną automatów sklepu internetowego.

Nie zmienia niczego na koncie. Wywołuje wyłącznie zapytania GET.
Nie pobiera adresów e-mail ani danych subskrybentów i kupujących — tylko liczby zbiorcze. Z każdej odpowiedzi API
od razu zostają wyłącznie pola potrzebne audytowi (WZORY_ODPOWIEDZI); reszta jest odrzucana, zanim trafi na dysk.

Użycie:
  export MAILERLITE_API_KEY=...        # MailerLite → Integracje → MailerLite API → Wygeneruj nowy token
  python3 audyt_mailerlite.py --dni 90 --raport raport.md
Działa z nowym MailerLite (konta od 22.03.2022). MailerLite Classic ma inne API — nieobsługiwane.
"""
import argparse
import datetime as dt
import http.client
import json
import os
import re
import socket
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from seria_powitalna import klasyfikuj, wniosek_serii  # noqa: E402
from rekomendacje import rekomendacja_serii, uloz, sekcja_dla_ai, za_rzadko, zdania_o_seriach_bez_rady  # noqa: E402
from wspolne import Postep, Pamiec, klucz_z_env_albo_pliku, przytnij, maskuj_wszystko, KOD  # noqa: E402
from wspolne import BRAK, STAN_BEZ_WYNIKOW, BrakDodatku, liczba_albo_brak, calkowita_albo_brak, ile  # noqa: E402
from porownanie_branzy import porownaj, konto_mailerlite, sekcja as sekcja_branzy, wczytaj as wczytaj_branze, BRANZA_POKAZU  # noqa: E402

API = "https://connect.mailerlite.com/api"
HOST_API = "connect.mailerlite.com"
PRZERWA = 0.55  # limit MailerLite: 120 zapytań na minutę


class _BezPrzekierowan(urllib.request.HTTPRedirectHandler):
    """Przekierowanie = błąd. urllib przy przekierowaniu wysyła nagłówki (z kluczem) pod nowy adres."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OTWIERACZ = urllib.request.build_opener(_BezPrzekierowan)

# Zero danych osobowych: wyłącznie te ścieżki (statystyki, ustawienia, treść maili).
# Celowo brak /subscribers, /ecommerce/shops/{id}/orders (zamówienia mają dane kupującego), /account (adres firmy/właściciela).
# /ecommerce/shops/{id}/reports/stats = raport zbiorczy sklepu: same liczby (zamówienia, przychód, podział dzienny
# na kampanie i automaty), sprawdzony na żywym koncie 23.11.2026 — bez danych kupujących.
DOZWOLONE_SCIEZKI = [re.compile(x) for x in (
    r"^/groups$", r"^/ecommerce/settings$", r"^/ecommerce/shops$", r"^/automations$", r"^/campaigns$",
    r"^/forms/(popup|embedded|promotion)$", r"^/ecommerce/shops/[0-9]+/reports/stats$",
    # Od v0.5.0: liczby zbiorcze jednego automatu. Kształt odpowiedzi sprawdzony na żywym koncie
    # 29.12.2026 — bez danych osób. Sito i tak przepuszcza tylko liczby i identyfikator kroku. Obok leżą ścieżki z danymi osób
    # (/activity/…/subscribers, /order-activity) — tych na liście nie ma i nie może być.
    r"^/automations/[0-9]+/monthly-totals/ecommerce$", r"^/automations/[0-9]+/steps/run-counts$",
)]
MAKS_AUTOMATOW = 100  # najwyżej tyle automatów pytamy o sprzedaż i o kroki (każdy = osobne zapytanie)
MAKS_DNI_RAPORTU_SKLEPU = 365  # API odrzuca dłuższy okres (sprawdzone: 365 dni działa, 366 — błąd 422)


def sciezka_dozwolona(url):
    if not url.startswith(API + "/"):
        return False
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or u.netloc != HOST_API:
        return False
    sciezka = u.path[len(urllib.parse.urlsplit(API).path):]
    return any(r.match(sciezka) for r in DOZWOLONE_SCIEZKI)


# Z odpowiedzi zostają WYŁĄCZNIE te pola (wspolne.przytnij) — wszystko inne, np. adresy nadawcy (from, reply_to),
# dane dostępowe sklepu czy pola, które MailerLite doda w przyszłości, jest odrzucane od razu po odebraniu strony.
_STAWKA = {"float": True, "string": True}
_STRONA = {"next": True}  # link do kolejnej strony; sprawdzany: tylko adres API MailerLite
_STATY_MAILA = {k: _STAWKA for k in ("open_rate", "click_rate", "unsubscribe_rate", "spam_rate", "hard_bounce_rate")}
_STATY_MAILA["sent"] = True
_TRESC = {"html": True, "plain": True}


def _liczba_albo_nic(v):
    """Raport sklepu: przechodzi wyłącznie liczba (także zapisana jako tekst, np. "40.00"); cokolwiek innego — nic."""
    return v if isinstance(v, int) and not isinstance(v, bool) else liczba_albo_brak(v)


_ZAMOWIENIA_DZIENNIE = {k: _liczba_albo_nic for k in ("campaign_orders_count", "automation_orders_count", "campaign_revenue", "automation_revenue")}
WZORY_ODPOWIEDZI = [
    (r"^/groups$", {"data": {k: True for k in ("name", "active_count", "unsubscribed_count", "bounced_count", "junk_count", "unconfirmed_count")},
                    "links": _STRONA}),
    (r"^/forms/(popup|embedded|promotion)$", {"data": {"name": True, "active": True, "is_broken": True, "opens_count": True,
                                                       "conversions_count": True, "conversion_rate": _STAWKA}, "links": _STRONA}),
    (r"^/ecommerce/settings$", {"data": {"ecommerce_tracking_in_campaigns": True, "ecommerce_tracking_in_automations": True,
                                         "ecommerce_attribution_window": True}}),
    (r"^/ecommerce/shops$", {"data": {"id": KOD, "name": True, "platform": KOD, "enabled": True, "internal": True, "currency": KOD}, "links": _STRONA}),
    # Raport zbiorczy sklepu: wyłącznie liczby; data dnia i wszystko inne odpada.
    (r"^/ecommerce/shops/[0-9]+/reports/stats$", {"data": {
        "ecommerce": {k: _liczba_albo_nic for k in ("orders_count", "revenue", "average_order_value")},
        "series": _ZAMOWIENIA_DZIENNIE}}),
    # Sprzedaż jednego automatu: tylko liczba zamówień, przychód i średnie zamówienie (best_performing_email odpada w całości).
    (r"^/automations/[0-9]+/monthly-totals/ecommerce$", {"data": {
        "ecommerce": {k: _liczba_albo_nic for k in ("orders_count", "revenue", "average_order_value")}}}),
    (r"^/automations/[0-9]+/steps/run-counts$", {"data": {
        "step_id": KOD, "completed_step_runs": _liczba_albo_nic, "in_queue_step_runs": _liczba_albo_nic}}),
    (r"^/automations$", {"data": {
        "id": KOD, "name": True, "enabled": True, "created_at": KOD, "broken": True, "complete": True,
        "warnings": {"type": KOD, "message": True, "code": KOD},  # napis przechodzi; ze słownika tylko te pola
        "stats": {"completed_subscribers_count": True, "subscribers_in_queue_count": True, "sent": True,
                  "click_rate": _STAWKA, "unsubscribe_rate": _STAWKA},
        "triggers": {"type": KOD}, "trigger_data": {"track_ecommerce": True},
        "steps": {"id": KOD, "parent_id": KOD, "type": KOD, "value": KOD, "unit": KOD, "delay": {"value": KOD, "unit": KOD},
                  "subject": True, "content": _TRESC, "has_unsubscribe_url": True, "has_unlinked_buttons": True, "broken": True,
                  "email": {"subject": True, "content": _TRESC, "html": True, "plain_text": True, "stats": _STATY_MAILA}},
    }, "links": _STRONA}),
    (r"^/campaigns$", {"data": {"name": True, "finished_at": KOD, "started_at": KOD, "scheduled_for": KOD,
                                "settings": {"ecommerce_tracking": True},
                                "stats": _STATY_MAILA,  # wynik całej kampanii (wszystkie wersje maila razem)
                                "emails": {"subject": True, "stats": _STATY_MAILA}}, "links": _STRONA}),
]
WZORY_ODPOWIEDZI = [(re.compile(r), w) for r, w in WZORY_ODPOWIEDZI]


def przytnij_odpowiedz(url, d):
    """Odpowiedź API → tylko potrzebne pola. Ścieżka bez wzoru = nic nie zostaje (bezpieczny domyślny wybór)."""
    sciezka = urllib.parse.urlsplit(url).path[len(urllib.parse.urlsplit(API).path):]
    wzor = next((w for r, w in WZORY_ODPOWIEDZI if r.match(sciezka)), None)
    return przytnij(d, wzor) if wzor is not None else None

# Lista kontrolna wg WYZWALACZA automatu (API MailerLite go pokazuje). Wyzwalacze ogólne
# (formularz, grupa, segment, pole) rozstrzyga nazwa automatu.
KOSZYK = {"abandoned_cart", "abandoned_checkout"}
ZAKUP = {"purchased_any_product", "purchased_from_category", "purchased_specific_product"}
PONOWNY = {"purchase_frequency"}
SLOWA = {
    "Po zakupie": ["po zakup", "post-purchase", "dziękujemy za zakup", "dziękujemy za zamówienie", "opini", "recenz", "kupił", "kupil"],
    "Porzucony koszyk": ["koszyk", "cart", "porzuc"],
    "Drugi zakup / reaktywacja": ["ponowny zakup", "ponowne zamów", "ponownego zakupu", "drugi zakup", "kolejne zamów", "replenish", "uzupełn", "reaktyw", "win-back", "winback", "tęsknimy", "dawno cię", "dawno nie"],
    "Powitanie": ["powital", "powitan", "welcome", "witaj", "po zapisie", "za zapis", "onboard"],
}
LISTA = ["Powitanie", "Porzucony koszyk", "Po zakupie", "Drugi zakup / reaktywacja"]


class ML:
    def __init__(self, klucz, pamiec=None):
        self.pamiec = pamiec
        self.h = {"Authorization": "Bearer " + klucz, "Accept": "application/json"}
        self.zapytan = 0
        self.niedostepne = []
        self.ostrzezenia = []

    def get(self, sciezka, params=None, dodatek=False):
        """dodatek=True: każdy błąd API (także brak uprawnień) → BrakDodatku zamiast przerwania audytu."""
        def przerwij(komunikat, kod=None):
            if dodatek:
                raise BrakDodatku(kod)
            sys.exit(komunikat)

        ostatnia = 2 if dodatek else 4
        url = sciezka if sciezka.startswith("https://") else API + sciezka
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, safe="[]")
        u = urllib.parse.urlsplit(url)
        if not url.startswith(API + "/") or u.scheme != "https" or u.netloc != HOST_API:
            sys.exit("Nieoczekiwany adres spoza API MailerLite — przerwano, token nie zostanie wysłany.")
        if not sciezka_dozwolona(url):
            sys.exit(f"Ścieżka spoza listy dozwolonych ({url.split('?')[0]}) — przerwano. Audyt nie czyta danych osobowych.")
        z_pamieci = self.pamiec.czytaj(url) if self.pamiec else None
        if z_pamieci is not None:
            return przytnij_odpowiedz(url, z_pamieci)  # pamięć ze starszej wersji też przechodzi przez sito
        for proba in range(ostatnia + 1):
            time.sleep(PRZERWA)
            self.zapytan += 1
            try:
                r = _OTWIERACZ.open(urllib.request.Request(url, headers=self.h), timeout=120)
                surowe = r.read() or b"null"
                try:
                    d = przytnij_odpowiedz(url, json.loads(surowe))
                except ValueError:
                    przerwij("API zwróciło odpowiedź, która nie jest JSON-em — przerwano (treści odpowiedzi nie pokazujemy).")
                finally:
                    surowe = None  # surowa odpowiedź nie jest nigdzie zapisywana ani wypisywana
                if self.pamiec:
                    self.pamiec.zapisz(url, d)
                return d
            except (socket.timeout, TimeoutError, http.client.IncompleteRead, ConnectionError):
                if proba < ostatnia:
                    time.sleep(5 * (proba + 1))
                    continue
                przerwij("Połączenie z API MailerLite zrywa się — przerwano. Uruchom ponownie za kilka minut.")
            except urllib.error.HTTPError as e:
                e.close()  # treść odpowiedzi z błędem nie jest czytana ani wypisywana (mogłaby zawierać dane)
                if 300 <= e.code < 400:
                    sys.exit(f"API odpowiedziało przekierowaniem ({e.code}) — przerwano, token nie został wysłany pod inny adres.")
                if e.code == 429:
                    try:
                        czekaj = int(e.headers.get("Retry-After") or 60)
                    except ValueError:
                        czekaj = 60
                    print(f"  limit zapytań — czekam {czekaj} s", file=sys.stderr)
                    time.sleep(min(czekaj, 300))
                    continue
                if dodatek and e.code < 500:
                    raise BrakDodatku(e.code)
                if e.code == 401:
                    sys.exit("Błąd 401: token API nieprawidłowy albo usunięty (MailerLite → Integracje → MailerLite API).")
                if e.code in (403, 404):
                    sama = urllib.parse.urlsplit(url).path[len(urllib.parse.urlsplit(API).path):]  # bez ?cursor=…
                    if sama not in self.niedostepne:
                        self.niedostepne.append(sama)
                    return None
                if e.code >= 500 and proba < ostatnia:
                    time.sleep(3 * (proba + 1))
                    continue
                przerwij(f"API MailerLite zwróciło błąd {e.code} dla {sciezka.split('?')[0]} — przerwano.", e.code)
            except urllib.error.URLError:
                if proba < ostatnia:
                    time.sleep(3 * (proba + 1))
                    continue
                przerwij("Brak połączenia z API MailerLite (sieć, proxy albo zapora) — przerwano.")
        przerwij(f"API MailerLite nie odpowiedziało po 5 próbach ({sciezka.split('?')[0]}) — przerwano, żeby raport nie był oparty na brakujących danych.")

    def wszystkie(self, sciezka, params=None, max_stron=50):
        wynik, nastepna = [], None
        p = dict(params or {}, limit=100)
        for strona in range(1, max_stron + 1):
            d = self.get(nastepna) if nastepna else self.get(sciezka, p)
            if not isinstance(d, dict):
                if strona > 1:
                    self.ostrzezenia.append(f"{sciezka}: kolejna strona niedostępna — dane mogą być niepełne.")
                break
            wynik += d.get("data") or []
            nastepna = (d.get("links") or {}).get("next")
            if not nastepna:
                break
        else:
            self.ostrzezenia.append(f"{sciezka}: pobrano maksymalnie {max_stron * 100} pozycji — reszta pominięta.")
        return wynik


def raport_sklepu(ml, id_sklepu, od, do):
    """Liczby zbiorcze sklepu z /ecommerce/shops/{id}/reports/stats: zamówienia, przychód i część z maili.
    Pusty słownik = API nie podało raportu (wtedy raport mówi „nieznane”, a nie „0”)."""
    if not re.fullmatch(r"[0-9]+", str(id_sklepu or "")):
        return {}
    d = ml.get(f"/ecommerce/shops/{id_sklepu}/reports/stats", {"start_date": od, "end_date": do})
    dane = (d or {}).get("data") if isinstance(d, dict) else None
    if not isinstance(dane, dict) or not isinstance(dane.get("ecommerce"), dict):
        return {}
    e = dane["ecommerce"]
    if e.get("orders_count") is None:
        return {}
    seria = [x for x in dane.get("series") or [] if isinstance(x, dict)]

    def suma(klucz):
        znane = [v for v in (liczba_albo_brak(x.get(klucz)) for x in seria) if v is not None]
        return sum(znane) if znane else None
    return {"zamowienia": calkowita_albo_brak(e.get("orders_count")), "przychod": liczba_albo_brak(e.get("revenue")),
            "srednie_zamowienie": liczba_albo_brak(e.get("average_order_value")),
            "z_kampanii_zamowienia": calkowita_albo_brak(suma("campaign_orders_count")),
            "z_kampanii_przychod": suma("campaign_revenue"),
            "z_automatow_zamowienia": calkowita_albo_brak(suma("automation_orders_count")),
            "z_automatow_przychod": suma("automation_revenue")}


def sprzedaz_automatow(ml, pary, sklepy, od, do, postep=lambda t: None):
    """Zamówienia i przychód każdego automatu, osobno dla każdego sklepu, za ten sam okres co raport sklepu.
    pary: [(surowy automat, wpis raportu)]; sklepy: [(id, nazwa, waluta)]. Brak dostępu nie przerywa audytu."""
    wynik = {"powod": None, "wiersze": [], "bez_wysylek": 0, "niesprawdzone": 0, "kilka_sklepow": len(sklepy) > 1}
    if not sklepy:
        wynik["powod"] = "na koncie nie ma podłączonego, włączonego sklepu"
        return wynik
    do_sprawdzenia = []
    for x, a in pary:
        if a["wyslane"] == 0:
            wynik["bez_wysylek"] += 1  # nic nie wysłał, więc nie mógł dać sprzedaży
        elif re.fullmatch(r"[0-9]+", str(x.get("id") or "")):
            do_sprawdzenia.append((x, a))
        else:
            wynik["niesprawdzone"] += 1
    do_sprawdzenia.sort(key=lambda p: (not p[1]["wlaczony"], -ile(p[1]["wyslane"])))
    wynik["niesprawdzone"] += len(do_sprawdzenia[MAKS_AUTOMATOW:])
    do_sprawdzenia = do_sprawdzenia[:MAKS_AUTOMATOW]
    for i, (x, a) in enumerate(do_sprawdzenia):
        if i and i % 10 == 0:
            postep(f"3/5 sprzedaż automatów {i}/{len(do_sprawdzenia)}")
        wiersze = []
        for sid, nazwa, waluta in sklepy:
            w = {"automat": a["nazwa"], "wlaczony": a["wlaczony"], "sklep": nazwa, "waluta": waluta,
                 "zamowienia": None, "przychod": None, "srednie_zamowienie": None, "uwaga": ""}
            try:
                d = ml.get(f"/automations/{x['id']}/monthly-totals/ecommerce",
                           {"start_date": od, "end_date": do, "shop_id": sid}, dodatek=True)
            except BrakDodatku as e:
                if not e.tylko_ten_element:
                    wynik["powod"] = e.powod
                    break
                d = None
            dane = d.get("data") if isinstance(d, dict) else None
            e = dane.get("ecommerce") if isinstance(dane, dict) else None
            e = e if isinstance(e, dict) else {}
            w.update(zamowienia=calkowita_albo_brak(e.get("orders_count")), przychod=liczba_albo_brak(e.get("revenue")),
                     srednie_zamowienie=liczba_albo_brak(e.get("average_order_value")))
            if (x.get("trigger_data") or {}).get("track_ecommerce") is False:
                w["uwaga"] = "liczenie sprzedaży wyłączone"
                if not w["zamowienia"]:
                    w.update(zamowienia=None, przychod=None, srednie_zamowienie=None)  # MailerLite zwraca wtedy zera — to brak pomiaru, nie brak sprzedaży
            elif w["zamowienia"] is None and w["przychod"] is None:
                w["uwaga"] = "MailerLite nie podał wyniku"
            wiersze.append(w)
        if wynik["powod"]:  # brak uprawnień albo awaria dotyczy wszystkich — nie pytamy dalej na próżno
            wynik["niesprawdzone"] += len(do_sprawdzenia) - i
            break
        wynik["wiersze"] += wiersze
    wynik["wiersze"].sort(key=lambda w: (-ile(w["przychod"]), -ile(w["zamowienia"]), w["zamowienia"] is None))
    return wynik


JEDNOSTKI = (("min", ("minuta", "minuty", "minut")), ("hour", ("godzina", "godziny", "godzin")), ("day", ("dzień", "dni", "dni")),
             ("week", ("tydzień", "tygodnie", "tygodni")), ("month", ("miesiąc", "miesiące", "miesięcy")))
ROZGALEZIENIA = ("condition", "abtest", "ab_test", "split")


def opis_kroku(k):
    typ = k.get("type")
    if typ == "email":
        e = k.get("email") if isinstance(k.get("email"), dict) else {}
        return f"mail „{czysc(k.get('subject') or e.get('subject')) or 'bez tematu'}”"
    if typ == "delay":
        op = k.get("delay") if isinstance(k.get("delay"), dict) else {}
        v, u = calkowita_albo_brak(k.get("value") or op.get("value")), str(k.get("unit") or op.get("unit") or "").lower()
        formy = next((fo for klucz, fo in JEDNOSTKI if u.startswith(klucz)), None)
        return f"czekanie {v} {odm(v, *formy)}" if v and formy else "czekanie do wybranego terminu"
    return {"condition": "warunek (podział na dwie drogi)", "abtest": "test A/B", "ab_test": "test A/B", "split": "test A/B",
            "action": "akcja (np. zmiana grupy)", "webhook": "wysłanie danych do innego systemu"}.get(typ, "inny krok")


def kroki_po_kolei(kroki):
    """[(krok, rodzic, czy po rozgałęzieniu)] w kolejności automatu — po drzewie parent_id, nie po kolejności w API."""
    po_id = {k.get("id"): k for k in kroki if k.get("id") is not None}
    dzieci = {}
    for k in kroki:
        dzieci.setdefault(k.get("parent_id") if k.get("parent_id") in po_id else None, []).append(k)
    wynik, widziane = [], set()
    stos = [(k, None, False) for k in reversed(dzieci.get(None, []))]
    while stos:
        k, rodzic, galaz = stos.pop()
        if id(k) in widziane:
            continue
        widziane.add(id(k))
        wynik.append((k, rodzic, galaz))
        if k.get("id") is not None:
            stos += [(d, k, galaz or k.get("type") in ROZGALEZIENIA) for d in reversed(dzieci.get(k["id"], []))]
    return wynik + [(k, None, True) for k in kroki if id(k) not in widziane]


def kroki_automatow(ml, pary, postep=lambda t: None):
    """Ile przejść ma każdy krok włączonego automatu i ile osób przy nim czeka. Tylko liczby, bez listy osób."""
    wynik = {"powod": None, "automaty": [], "niesprawdzone": 0}
    wybrane = [(x, a) for x, a in pary if a["wlaczony"] and x.get("steps")
               and not (a["zakonczyli"] == a["w_kolejce"] == a["wyslane"] == 0)]
    wybrane.sort(key=lambda p: -(ile(p[1]["zakonczyli"]) + ile(p[1]["w_kolejce"])))
    dobre = [(x, a) for x, a in wybrane if re.fullmatch(r"[0-9]+", str(x.get("id") or ""))]
    wynik["niesprawdzone"] = len(wybrane) - len(dobre[:MAKS_AUTOMATOW])
    dobre = dobre[:MAKS_AUTOMATOW]
    for i, (x, a) in enumerate(dobre):
        if i and i % 10 == 0:
            postep(f"3/5 kroki automatów {i}/{len(dobre)}")
        try:
            d = ml.get(f"/automations/{x['id']}/steps/run-counts", dodatek=True)
        except BrakDodatku as e:
            if e.tylko_ten_element:
                wynik["niesprawdzone"] += 1
                continue
            wynik["powod"] = e.powod
            wynik["niesprawdzone"] += len(dobre) - i
            return wynik
        dane = d.get("data") if isinstance(d, dict) else None
        liczby = {str(r.get("step_id")): (calkowita_albo_brak(r.get("completed_step_runs")), calkowita_albo_brak(r.get("in_queue_step_runs")))
                  for r in (dane if isinstance(dane, list) else []) if isinstance(r, dict) and r.get("step_id") is not None}
        kroki = []
        for k, rodzic, galaz in kroki_po_kolei([k for k in x["steps"] if isinstance(k, dict)]):
            przeszlo, czeka = liczby.get(str(k.get("id")), (None, None))
            przed = liczby.get(str(rodzic.get("id")), (None, None))[0] if rodzic else None
            uwaga = "nikt tu jeszcze nie doszedł" if przeszlo == 0 and czeka == 0 and ile(przed) > 0 and not galaz else ""
            kroki.append({"krok": opis_kroku(k), "przeszlo": przeszlo, "czeka": czeka, "po_rozgalezieniu": galaz, "uwaga": uwaga})
        wynik["automaty"].append({"automat": a["nazwa"], "kroki": kroki})
    return wynik


def liczba(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def stawka(s, klucz):
    """MailerLite podaje stawki jako {"float": 0.12, "string": "12%"} — zwraca procent."""
    v = (s or {}).get(klucz)
    if isinstance(v, dict):
        v = v.get("float") if v.get("float") is not None else v.get("string")
    if v is None:
        return None
    if isinstance(v, str):
        try:
            return round(float(v.strip().rstrip("%").replace(",", ".")), 2)
        except ValueError:
            return None
    return round(100.0 * liczba(v), 2)


def czysc(t):
    t = unicodedata.normalize("NFKC", str(t) if t else "")
    return re.sub(r"\{\$?[a-z_]+[^}]*\}|\{\{[^}]*\}\}", "…", t).strip()


def dopasuj(tekst, slowa):
    t = czysc(tekst).lower()
    return any(s in t for s in slowa)


def wyniki_maila(stats):
    s = stats or {}
    return {"wyslane": calkowita_albo_brak(s.get("sent")),
            "otwarcia_proc": stawka(s, "open_rate"),
            "klikniecia_proc": stawka(s, "click_rate"),
            "wypisy_proc": stawka(s, "unsubscribe_rate"),
            "skargi_proc": stawka(s, "spam_rate"),
            "odbicia_proc": stawka(s, "hard_bounce_rate")}


def wyniki_kampanii(c):
    """Wynik całej kampanii: zbiorcze stats kampanii, czyli wszystkie wersje maila razem (test A/B, ponowna wysyłka).
    Bez nich: kampania z jedną wersją maila → wynik tego maila; z kilkoma → „brak danych”, bo jedna wersja to nie całość."""
    maile = [e for e in c.get("emails") or [] if isinstance(e, dict)]
    zbiorcze = c.get("stats") if isinstance(c.get("stats"), dict) else {}
    if liczba_albo_brak(zbiorcze.get("sent")) is not None:
        m, zrodlo = wyniki_maila(zbiorcze), "kampania"
    elif len(maile) == 1 and liczba_albo_brak((maile[0].get("stats") or {}).get("sent")) is not None:
        m, zrodlo = wyniki_maila(maile[0]["stats"]), "jedyny mail"
    else:
        m, zrodlo = wyniki_maila(None), "brak"
    m.update({"zrodlo_wyniku": zrodlo, "wersji": len(maile),
              "temat": czysc((maile[0].get("subject") if maile else None) or c.get("name"))})
    return m


def problemy_maila(m):
    p = []
    if m["wyslane"] is None:
        return ["MailerLite nie podał wyniku"]
    if m["wyslane"] == 0:
        return ["jeszcze nie wysłany"]
    if m["wyslane"] >= 200:
        if (m["wypisy_proc"] or 0) > 0.5:
            p.append("dużo wypisów " + f(m["wypisy_proc"]))
        if (m["skargi_proc"] or 0) >= 0.3:
            p.append("skargi na spam " + f(m["skargi_proc"]) + " — przekroczony próg Google 0,3%")
        elif (m["skargi_proc"] or 0) > 0.1:
            p.append("skargi na spam " + f(m["skargi_proc"]) + " — powyżej zalecanych przez Google 0,1%")
        if (m["odbicia_proc"] or 0) > 2:
            p.append("odbicia " + f(m["odbicia_proc"]))
        if m["klikniecia_proc"] is not None and m["klikniecia_proc"] < 0.5:
            p.append("prawie nikt nie klika (" + f(m["klikniecia_proc"]) + ")")
    return p


def kategoria(automat):
    typy = {t.get("type") for t in automat.get("triggers") or []}
    if typy & KOSZYK:
        return "Porzucony koszyk"
    if typy & ZAKUP:
        return "Po zakupie"
    if typy & PONOWNY:
        return "Drugi zakup / reaktywacja"
    for k in ("Porzucony koszyk", "Po zakupie", "Drugi zakup / reaktywacja", "Powitanie"):
        if dopasuj(automat.get("name"), SLOWA[k]):
            return k
    if typy & {"form_completed", "subscriber_joins_group"}:
        return "Powitanie"  # nowy subskrybent z formularza/grupy — zwykle seria powitalna
    return None


def opoznienie_dni(k):
    """Krok „delay” → liczba dni. Pola MailerLite: value + unit (minutes/hours/days/weeks); inaczej None."""
    try:
        v = float(k.get("value") or (k.get("delay") or {}).get("value"))
    except (TypeError, ValueError):
        return None
    u = str(k.get("unit") or (k.get("delay") or {}).get("unit") or "").lower()
    for klucz, mnoznik in (("min", 1 / 1440), ("hour", 1 / 24), ("day", 1), ("week", 7), ("month", 30)):
        if klucz in u:
            return v * mnoznik
    return None


def dni_krokow(kroki):
    """Dzień każdego kroku liczony po drzewie parent_id (kolejność w API nie jest kolejnością w automacie).
    Po rozgałęzieniu (warunek, test A/B) dzień jest nieznany (None)."""
    po_id = {k.get("id"): k for k in kroki}
    wynik = {}

    def dzien(k, glebokosc=0):
        kid = k.get("id")
        if kid in wynik:
            return wynik[kid]
        if glebokosc > 200:
            return None
        rodzic = po_id.get(k.get("parent_id"))
        baza = 0.0 if rodzic is None else dzien(rodzic, glebokosc + 1)
        if baza is not None and rodzic is not None and rodzic.get("type") in ("condition", "split", "ab_test"):
            baza = None
        if baza is not None and k.get("type") == "delay":
            d = opoznienie_dni(k)
            baza = None if d is None else baza + d
        wynik[kid] = baza
        return baza

    for k in kroki:
        dzien(k)
    return wynik


def main():
    ap = argparse.ArgumentParser(description="Audyt MailerLite (tylko odczyt)")
    ap.add_argument("--dni", type=int, default=30, help="okres audytu kampanii w dniach (domyślnie 30; pełne 90 na prośbę)")
    ap.add_argument("--postep", default=None, help="plik postępu (domyślnie obok raportu: <raport>.postep.txt)")
    ap.add_argument("--plik-klucza", default="~/.config/audyt-mailingu/mailerlite.key", help="plik z tokenem, gdy nie ma zmiennej MAILERLITE_API_KEY")
    ap.add_argument("--bez-pamieci", action="store_true", help="nie używaj pamięci odpowiedzi API (pobierz wszystko od nowa)")
    ap.add_argument("--test-polaczenia", action="store_true", help="tylko sprawdź, czy token działa (jedno zapytanie), i zakończ")
    ap.add_argument("--raport", default="audyt-mailerlite.md")
    ap.add_argument("--json", default="")
    ap.add_argument("--branza", default=None, help="branża sklepu do porównania z innymi sklepami (np. Moda, Uroda); bez niej — porównanie ze wszystkimi")
    ap.add_argument("--pokaz", action="store_true", help="tryb pokazowy: bez tokena i bez internetu, na zmyślonych danych sklepu z herbatą")
    a = ap.parse_args()
    if a.dni < 1:
        sys.exit("--dni musi być co najmniej 1.")
    postep = Postep(a.postep or (os.path.splitext(a.raport)[0] + ".postep.txt"))
    if a.pokaz:
        from pokaz_ml import PokazML
        ml = PokazML()
    else:
        klucz = klucz_z_env_albo_pliku("MAILERLITE_API_KEY", a.plik_klucza, "mailerlite.key")
        if not klucz:
            sys.exit("Brak tokena: nie ma go w konfiguracji wtyczki (/plugin → Installed → audyt-mailingu → Configure options), "
                     "w zmiennej MAILERLITE_API_KEY ani w pliku " + a.plik_klucza + ". Token: MailerLite → Integracje → MailerLite API → Wygeneruj nowy token. "
                     "Chcesz najpierw zobaczyć przykładowy raport bez tokena? Uruchom z --pokaz.")
        ml = ML(klucz, Pamiec("mailerlite", klucz, wlaczona=not a.bez_pamieci))
        if a.test_polaczenia:
            d = ml.get("/groups", {"limit": 1})
            print("Połączenie działa — token ma dostęp do konta (odczyt grup)." if d is not None else "API odpowiedziało, ale bez danych.")
            return
    dzis = dt.date.today()
    od = (dzis - dt.timedelta(days=a.dni)).isoformat()
    D = {"data_audytu": dzis.isoformat(), "okno_dni": a.dni, "od": od, "pokaz": a.pokaz}

    postep("1/5 grupy")
    D["grupy"] = sorted(({"nazwa": g.get("name"), "aktywni": calkowita_albo_brak(g.get("active_count")),
                          "wypisani": calkowita_albo_brak(g.get("unsubscribed_count")), "odbicia": calkowita_albo_brak(g.get("bounced_count")),
                          "spam": calkowita_albo_brak(g.get("junk_count")), "niepotwierdzeni": calkowita_albo_brak(g.get("unconfirmed_count"))}
                         for g in ml.wszystkie("/groups")), key=lambda x: -ile(x["aktywni"]))

    postep("1/5 formularze")
    D["formularze"] = []
    for typ in ("popup", "embedded", "promotion"):
        for x in ml.wszystkie(f"/forms/{typ}"):
            odw, zap = calkowita_albo_brak(x.get("opens_count")), calkowita_albo_brak(x.get("conversions_count"))
            konw = stawka(x, "conversion_rate") if odw != 0 else None
            uwagi = []
            if x.get("is_broken"):
                uwagi.append("zepsuty")
            if x.get("active") and zap == 0 and odw == 0:
                uwagi.append("włączony, ale bez wyświetleń i zapisów")
            elif ile(odw) >= 200 and konw is not None and konw < 1.0:
                uwagi.append(f"niska konwersja ({f(konw)})")
            D["formularze"].append({"nazwa": czysc(x.get("name")), "typ": typ, "aktywny": bool(x.get("active")),
                                    "wyswietlenia": odw, "zapisy": zap, "konwersja_proc": konw, "uwagi": uwagi})

    postep("2/5 ustawienia sprzedaży i sklepy")
    ust = (ml.get("/ecommerce/settings") or {}).get("data") or {}
    D["ustawienia"] = {"sledzenie_kampanie": ust.get("ecommerce_tracking_in_campaigns"),
                       "sledzenie_automaty": ust.get("ecommerce_tracking_in_automations"),
                       "okno_przypisania_dni": ust.get("ecommerce_attribution_window")}
    D["sklepy"] = []
    sklepy_do_automatow = []
    # Raport sklepu obejmuje najwyżej 365 dni wstecz (limit API); przy dłuższym okresie audytu — ostatnie 365 dni.
    od_sklep = max(od, (dzis - dt.timedelta(days=MAKS_DNI_RAPORTU_SKLEPU)).isoformat())
    D["sklep_od"] = od_sklep
    for s in ml.wszystkie("/ecommerce/shops"):
        # Pojedynczych zamówień NIE pobieramy: API MailerLite zwraca je z danymi kupującego i nie pozwala ograniczyć pól.
        # Bierzemy tylko raport zbiorczy sklepu (same liczby).
        sklep = {"nazwa": czysc(s.get("name")) or "—", "platforma": s.get("platform"), "wlaczony": s.get("enabled"),
                 "wewnetrzny": bool(s.get("internal")),  # sklep MailerLite zakładany automatycznie
                 "waluta": s.get("currency")}
        sklep.update(raport_sklepu(ml, s.get("id"), od_sklep, dzis.isoformat()))
        D["sklepy"].append(sklep)
        # wewnętrzny sklep MailerLite zakłada się sam — pytamy o niego tylko, gdy ma jakieś zamówienia
        if sklep["wlaczony"] and (not sklep["wewnetrzny"] or ile(sklep.get("zamowienia"))) and re.fullmatch(r"[0-9]+", str(s.get("id") or "")):
            sklepy_do_automatow.append((str(s["id"]), sklep["nazwa"], sklep["waluta"]))

    postep("3/5 automatyzacje")
    D["automaty"] = []
    pary = []
    for x in ml.wszystkie("/automations"):
        st = x.get("stats") or {}
        zak, kol = calkowita_albo_brak(st.get("completed_subscribers_count")), calkowita_albo_brak(st.get("subscribers_in_queue_count"))
        wys = calkowita_albo_brak(st.get("sent"))
        utw = str(x.get("created_at") or "")[:10]
        uwagi = []
        if x.get("broken"):
            uwagi.append("zepsuty (MailerLite oznacza go jako broken)")
        if not x.get("complete"):
            uwagi.append("niedokończony")
        for w in x.get("warnings") or []:
            uwagi.append("ostrzeżenie: " + czysc(w if isinstance(w, str) else json.dumps(w, ensure_ascii=False))[:80])
        if not x.get("stats"):
            uwagi.append("API nie podało statystyk")
        elif None in (zak, kol, wys):
            uwagi.append("API nie podało wszystkich liczb")
        elif x.get("enabled") and zak + kol + wys == 0:
            mlody = utw and (dzis - dt.date.fromisoformat(utw)).days < 14
            uwagi.append("włączony < 14 dni, za wcześnie na ocenę" if mlody else "włączony, ale nikt do niego nie wszedł")
        sklep_jest = any(s["wlaczony"] and not s["wewnetrzny"] for s in D["sklepy"])
        if sklep_jest and not (x.get("trigger_data") or {}).get("track_ecommerce"):
            uwagi.append("bez śledzenia sprzedaży")
        maile = []
        dni_kroku = dni_krokow(x.get("steps") or [])
        for k in x.get("steps") or []:
            if k.get("type") != "email":
                continue
            e = k.get("email") if isinstance(k.get("email"), dict) else {}
            m = wyniki_maila(e.get("stats"))
            m["temat"] = czysc(k.get("subject") or e.get("subject"))
            m["dzien"] = None if dni_kroku.get(k.get("id")) is None else int(dni_kroku[k.get("id")])
            tresc = e.get("content") or e.get("html") or k.get("content") or e.get("plain_text") or ""
            if isinstance(tresc, dict):
                tresc = tresc.get("html") or tresc.get("plain") or ""
            m["klasa"], m["powod"] = klasyfikuj(m["temat"], tresc)
            if not tresc:
                m["powod"] += " — API nie podało treści, ocena tylko z tematu"
            m["problemy"] = problemy_maila(m)
            if k.get("has_unsubscribe_url") is False:
                m["problemy"].append("BRAK LINKU DO WYPISU")
            if k.get("has_unlinked_buttons"):
                m["problemy"].append("przycisk bez linku")
            if k.get("broken"):
                m["problemy"].append("mail zepsuty")
            maile.append(m)
        D["automaty"].append({"nazwa": czysc(x.get("name")) or "—", "wlaczony": bool(x.get("enabled")), "utworzony": utw,
                              "wyzwalacze": [t.get("type") for t in x.get("triggers") or [] if isinstance(t, dict) and t.get("type")],
                              "kategoria": kategoria(x), "zakonczyli": zak, "w_kolejce": kol, "wyslane": wys,
                              "klikniecia_proc": stawka(st, "click_rate"), "wypisy_proc": stawka(st, "unsubscribe_rate"),
                              "uwagi": uwagi, "maile": maile})
        pary.append((x, D["automaty"][-1]))

    postep("3/5 sprzedaż i kroki automatów")
    D["sprzedaz_automatow"] = sprzedaz_automatow(ml, pary, sklepy_do_automatow, od_sklep, dzis.isoformat(), postep)
    D["kroki_automatow"] = kroki_automatow(ml, pary, postep)

    postep(f"4/5 kampanie z {a.dni} dni")
    D["kampanie"] = []
    D["kampanie_bez_daty"] = 0
    for c in ml.wszystkie("/campaigns", {"filter[status]": "sent"}):
        kiedy = str(c.get("finished_at") or c.get("started_at") or c.get("scheduled_for") or "")[:10]
        if not kiedy:
            D["kampanie_bez_daty"] += 1
            continue
        if kiedy < od:
            continue
        m = wyniki_kampanii(c)
        m.update({"wyslany": kiedy,
                  "sledzi_sprzedaz": bool((c.get("settings") or {}).get("ecommerce_tracking"))})
        m["problemy"] = problemy_maila(m)
        D["kampanie"].append(m)
    D["kampanie"].sort(key=lambda x: x["wyslany"], reverse=True)

    D["seria_powitalna"] = []
    for x in D["automaty"]:
        if x["kategoria"] != "Powitanie" or not x["maile"]:
            continue
        poz = [{"temat": m["temat"], "dzien": m.get("dzien"), "wlaczony": x["wlaczony"], "wyslane": m["wyslane"],
                "otwarcia_proc": m["otwarcia_proc"], "klikniecia_proc": m["klikniecia_proc"],
                "klasa": m["klasa"], "powod": m["powod"]} for m in x["maile"]]
        poz.sort(key=lambda m: (m["dzien"] is None, m["dzien"] or 0))
        D["seria_powitalna"].append({"automat": x["nazwa"], "maile": poz, "wnioski": wniosek_serii(poz)})

    D["na_tle_branzy"] = porownaj(konto_mailerlite(D), a.branza or (BRANZA_POKAZU if a.pokaz else None), wczytaj_branze())

    postep("5/5 lista kontrolna i raport")
    D["lista_kontrolna"] = []
    for k in LISTA:
        tr = [x for x in D["automaty"] if x["kategoria"] == k]
        if any(x["wlaczony"] and ile(x["zakonczyli"]) + ile(x["w_kolejce"]) + ile(x["wyslane"]) > 0 for x in tr):
            stan = "działa"
        elif any(x["wlaczony"] and None in (x["zakonczyli"], x["w_kolejce"], x["wyslane"]) for x in tr):
            stan = STAN_BEZ_WYNIKOW
        elif tr:
            stan = "jest, ale nie działa (wyłączony albo nikt nie wchodzi)"
        elif k in ("Porzucony koszyk", "Drugi zakup / reaktywacja") and not any(s["wlaczony"] and not s["wewnetrzny"] for s in D["sklepy"]):
            stan = "brak (wymaga podłączonego sklepu)"
        else:
            stan = "brak"
        D["lista_kontrolna"].append({"automat": k, "stan": stan, "trafienia": [x["nazwa"] for x in tr][:3]})
    D["zapytan_api"] = ml.zapytan
    D["niedostepne"] = ml.niedostepne
    D["ostrzezenia"] = ml.ostrzezenia

    D = maskuj_wszystko(D)  # e-mail albo telefon wpisany w nazwę grupy, automatu czy temat → zamaskowany
    with open(a.raport, "w", encoding="utf-8") as plik:
        plik.write(raport(D))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as plik:
            json.dump(D, plik, ensure_ascii=False, indent=1)
    postep(f"Gotowe: {a.raport} ({ml.zapytan} zapytań do API)")


def tn(x):
    return "nieznane" if x is None else ("tak" if x else "nie")


def odm(n, jeden, kilka, wiele):
    if n == 1:
        return jeden
    return kilka if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else wiele


def f(x, suf="%"):
    return "—" if x is None else f"{str(x).replace('.', ',')}{suf}"


def fm(m, klucz):
    """Odsetek z wyników: „—” przy zerze wysłanych (nie ma z czego liczyć), „brak danych”, gdy MailerLite go nie podał."""
    return BRAK if m[klucz] is None and m["wyslane"] != 0 else f(m[klucz])


def zl(x):
    if x is None:
        return BRAK
    try:
        return f"{float(x):,.0f}".replace(",", " ")
    except (TypeError, ValueError):
        return str(x)


STOPKA_GWIAZDKA = "Audyt się przydał? Zostaw gwiazdkę: https://github.com/Autilos/audyt-mailingu albo krótką opinię: https://github.com/Autilos/audyt-mailingu/discussions/3"
STOPKA_RAPORTU = "To podstawowy audyt. Chcesz pełny audyt albo wdrożenie poprawek? Napisz do mnie: https://marketingkrokpokroku.pl/audyt-mailingu/?zrodlo=raport#kontakt (Wojciech Nowak) albo wnowak@autilo.eu"

KLUCZ_LISTY = {"Powitanie": "powitanie_brak", "Porzucony koszyk": "koszyk_brak", "Po zakupie": "po_zakupie_brak",
               "Drugi zakup / reaktywacja": "drugi_zakup_brak"}


def sekcja_rekomendacji(D):
    k, wylaczone = {}, []
    for x in D["lista_kontrolna"]:
        if x["stan"].startswith("jest, ale") and x["automat"] != "Powitanie":  # powitanie ma własną radę (rekomendacja_serii)
            wylaczone += x["trafienia"]
        elif x["stan"] not in ("działa", STAN_BEZ_WYNIKOW):
            k[KLUCZ_LISTY[x["automat"]]] = ""
            if x["automat"] == "Drugi zakup / reaktywacja":
                k["reaktywacja_brak"] = ""
    bez_wypisu = sum(1 for a in D["automaty"] for m in a["maile"] if "BRAK LINKU DO WYPISU" in m["problemy"])
    if wylaczone:
        k["automat_wylaczony"] = "; ".join(wylaczone[:3])
    if bez_wypisu:
        k["brak_wypisu"] = f"{bez_wypisu} {odm(bez_wypisu, 'mail', 'maile', 'maili')}"
    zepsute = [a["nazwa"] for a in D["automaty"] if any(u.startswith("zepsuty") or u == "niedokończony" for u in a["uwagi"])]
    if zepsute:
        k["automat_zepsuty"] = "; ".join(zepsute[:3])
    martwe = [a["nazwa"] for a in D["automaty"] if "włączony, ale nikt do niego nie wszedł" in a["uwagi"] and a["nazwa"] not in wylaczone[:3]]
    if martwe:
        k["automat_martwy"] = "; ".join(martwe[:3])
    sklepy_wl = [s for s in D["sklepy"] if s["wlaczony"] and not s["wewnetrzny"]]
    if not sklepy_wl:
        k["brak_sklepu"] = ""
    puste = [s["nazwa"] for s in sklepy_wl if s.get("zamowienia") == 0]
    if puste:
        k["sklep_bez_zamowien"] = "; ".join(puste[:3])
    zywe = [m for a in D["automaty"] if a["wlaczony"] for m in a["maile"]] + D["kampanie"]
    if any(p.startswith("skargi") for m in zywe for p in m["problemy"]):
        k["skargi_spam"] = ""
    if any(p.startswith("dużo wypisów") for m in zywe for p in m["problemy"]):
        k["duzo_wypisow"] = ""
    if sklepy_wl and (D["ustawienia"].get("sledzenie_kampanie") is False or any(not x["sledzi_sprzedaz"] for x in D["kampanie"])):
        k["bez_sledzenia"] = ""
    n_tyg = len(D["kampanie"]) / (D["okno_dni"] / 7)
    if n_tyg > 3:
        k["za_czesto"] = ""
    elif not D.get("kampanie_bez_daty") and za_rzadko([x["wyslany"] for x in D["kampanie"]], D["okno_dni"], dt.date.today()):
        k["brak_newsletterow"] = ""
    fb = [x["nazwa"] for x in D.get("formularze") or [] if any("bez wyświetleń" in u or u == "zepsuty" for u in x["uwagi"])]
    if fb:
        k["formularz_bez_ruchu"] = "; ".join(fb[:3])
    fn = [x["nazwa"] for x in D.get("formularze") or [] if any(u.startswith("niska") for u in x["uwagi"])]
    if fn:
        k["formularz_niska_konwersja"] = "; ".join(fn[:3])
    serie, bez_rady = [], []
    for g in D.get("seria_powitalna") or []:
        rs = rekomendacja_serii(g["maile"])
        (serie.append((rs[0], rs[1], g["automat"])) if rs else bez_rady.append((g["automat"], g["maile"])))
    lista = uloz(k, serie)
    D["_rekomendacje"] = lista
    L = ["## Rekomendacje — co zrobić i w jakiej kolejności", "",
         "Kolejność: najpierw dane (bez nich automaty nie działają), potem dostarczalność, potem automaty od najbardziej dochodowych. Rekomendacje dotyczą tylko tego, co wykrył audyt.", ""]
    for i, (tyt, tresc, szcz) in enumerate(lista, 1):
        L.append(f"{i}. **{tyt}**" + (f" ({szcz})" if szcz else "") + f". {tresc}")
    L += [f"{i}. {t}" for i, t in enumerate(zdania_o_seriach_bez_rady(bez_rady), len(lista) + 1)]
    if not lista and not bez_rady:
        L.append("Audyt nie wykrył problemów, które wymagają zmian.")
    return L + [""]


def okres_sklepu(D):
    od = D.get("sklep_od") or D["od"]
    return f"od {od} do {D['data_audytu']}" + (" (MailerLite podaje raport sklepu najwyżej za 365 dni)" if od != D["od"] else "")


def kwota(x, waluta):
    v = liczba_albo_brak(x)
    if v is None:
        return BRAK
    t = f"{v:,.2f}".replace(",", " ").replace(".", ",")
    if t.endswith(",00"):
        t = t[:-3]
    return f"{t} {waluta or ''}".strip()


def linie_sklepu(s, D):
    if s.get("zamowienia") is None:
        return [f"- Raport sprzedaży sklepu: API go nie podało (funkcja może nie wchodzić w plan) — liczby zamówień i przychodu sprawdź w panelu: E-commerce."]
    w = s.get("waluta")
    n = s["zamowienia"]
    L = [f"- Zamówienia przesłane do MailerLite ({okres_sklepu(D)}): **{zl(n)}**, przychód: **{kwota(s.get('przychod'), w)}**"
         + (f", średnie zamówienie: {kwota(s.get('srednie_zamowienie'), w)}" if n and s.get("srednie_zamowienie") is not None else "") + "."]
    zk, za = s.get("z_kampanii_zamowienia"), s.get("z_automatow_zamowienia")
    if zk is not None or za is not None:
        pk, pa = s.get("z_kampanii_przychod"), s.get("z_automatow_przychod")
        zm = None if None in (zk, za) else zk + za
        pm = None if None in (pk, pa) else pk + pa
        okno = (D.get("ustawienia") or {}).get("okno_przypisania_dni")
        L.append(f"- Przypisane do maili (zakup po kliknięciu w mail" + (f", do {okno} dni po kliknięciu" if okno else "") + f"): "
                 + (f"**{zl(zm)}** {odm(zm, 'zamówienie', 'zamówienia', 'zamówień')} na {kwota(pm, w)} — " if zm is not None else "")
                 + f"z kampanii {zl(zk)} ({kwota(pk, w)}), z automatów {zl(za)} ({kwota(pa, w)}).")
    if n == 0 and not s["wewnetrzny"] and s["wlaczony"]:
        L.append("- Zero zamówień przy podłączonym sklepie: jeśli sklep w tym czasie sprzedawał, integracja najpewniej nie przesyła zamówień. Zrób zamówienie testowe i sprawdź, czy pojawi się w MailerLite (E-commerce → zamówienia).")
    return L


def sekcja_sprzedazy_automatow(D):
    S = D.get("sprzedaz_automatow")
    if S is None:
        return []
    L = ["### Sprzedaż z każdego automatu", ""]
    if S["powod"] and not S["wiersze"]:
        return L + [f"**Brak danych** — {S['powod']}. Reszta audytu jest kompletna.", ""]
    if not S["wiersze"]:
        return L + ["**Brak danych** — " + (f"nie udało się sprawdzić {S['niesprawdzone']} {odm(S['niesprawdzone'], 'automatu', 'automatów', 'automatów')}." if S["niesprawdzone"] else "żaden automat nic jeszcze nie wysłał."), ""]
    kilka = S["kilka_sklepow"]
    L += [f"Zamówienia, które MailerLite przypisał do maili z danego automatu ({okres_sklepu(D)}).", "",
          "| Automat | " + ("Sklep | " if kilka else "") + "Włączony | Zamówienia | Przychód | Średnie zamówienie | Uwagi |",
          "|---|" + ("---|" if kilka else "") + "---|---|---|---|---|"]
    for w in S["wiersze"]:
        srednie = "—" if w["zamowienia"] == 0 else kwota(w["srednie_zamowienie"], w["waluta"])
        L.append(f"| {w['automat']} | " + (f"{w['sklep']} | " if kilka else "")
                 + f"{'tak' if w['wlaczony'] else 'nie'} | {zl(w['zamowienia'])} | {kwota(w['przychod'], w['waluta'])} | {srednie} | {w['uwaga']} |")
    L.append("")
    naj = S["wiersze"][0]
    if not kilka and ile(naj["zamowienia"]) > 0:
        L.append(f"- Najwięcej sprzedaży dał automat „{naj['automat']}”: {zl(naj['zamowienia'])} {odm(naj['zamowienia'], 'zamówienie', 'zamówienia', 'zamówień')}, {kwota(naj['przychod'], naj['waluta'])}.")
    if S["bez_wysylek"]:
        n = S["bez_wysylek"]
        L.append(f"- W tabeli nie ma {n} {odm(n, 'automatu, który nic jeszcze nie wysłał', 'automatów, które nic jeszcze nie wysłały', 'automatów, które nic jeszcze nie wysłały')}.")
    if S["niesprawdzone"]:
        n = S["niesprawdzone"]
        L.append(f"- {n} {odm(n, 'automatu', 'automatów', 'automatów')} nie udało się sprawdzić" + (f": {S['powod']}" if S["powod"] else f" (sprawdzam najwyżej {MAKS_AUTOMATOW})") + ". Ich wynik to brak danych, a nie zero.")
    if any(w["uwaga"].startswith("liczenie") for w in S["wiersze"]):
        L.append("- „Liczenie sprzedaży wyłączone”: automat mógł sprzedawać, ale MailerLite tego nie liczył. Włącz śledzenie e-commerce w ustawieniach automatu.")
    L.append("- To sprzedaż po kliknięciu w mail, nie cały przychód sklepu.")
    return L + [""]


MAKS_TABEL_KROKOW = 10


def sekcja_krokow(D):
    K = D.get("kroki_automatow")
    if K is None:
        return []
    L = ["### Przejścia przez kroki automatów", ""]
    if not K["automaty"]:
        if K["powod"]:
            return L + [f"**Brak danych** — {K['powod']}. Reszta audytu jest kompletna.", ""]
        return L + ["**Brak danych** — MailerLite nie podał liczb dla kroków automatów." if K["niesprawdzone"] else "Nie ma włączonego automatu, do którego ktoś wszedł.", ""]
    L += ["Ile razy odbiorcy przeszli przez każdy krok i ile osób teraz przy nim czeka. Tylko włączone automaty. Ta sama osoba może przejść automat więcej niż raz. "
          "Po podziale na drogi („↳”) liczby są mniejsze, bo każda osoba idzie tylko jedną z nich.", ""]
    for a in K["automaty"][:MAKS_TABEL_KROKOW]:
        L += [f"**{a['automat']}**", "", "| Krok | Przeszło | Czeka teraz | Uwagi |", "|---|---|---|---|"]
        for i, k in enumerate(a["kroki"], 1):
            L.append(f"| {i}. {'↳ ' if k['po_rozgalezieniu'] else ''}{k['krok']} | {zl(k['przeszlo'])} | {zl(k['czeka'])} | {k['uwaga']} |")
        L.append("")
        top = max(a["kroki"], key=lambda k: ile(k["czeka"]), default=None)
        if top and ile(top["czeka"]) > 0:
            L += [f"Najwięcej osób czeka teraz przy kroku: {top['krok']} ({zl(top['czeka'])})."
                  + (" To normalne — automat odlicza czas do następnego kroku." if top["krok"].startswith("czekanie")
                     else " Jeśli ta liczba nie spada, otwórz ten krok w panelu."), ""]
    if len(K["automaty"]) > MAKS_TABEL_KROKOW:
        L += [f"Pokazuję {MAKS_TABEL_KROKOW} z {len(K['automaty'])} automatów — te, przez które przeszło najwięcej osób.", ""]
    if K["niesprawdzone"]:
        n = K["niesprawdzone"]
        L += [f"{n} {odm(n, 'automatu', 'automatów', 'automatów')} nie udało się sprawdzić" + (f": {K['powod']}" if K["powod"] else "") + ".", ""]
    return L


def raport(D):
    L = [f"# Audyt e-mail marketingu — MailerLite ({D['data_audytu']})", ""]
    if D.get("pokaz"):
        L += ["> **Raport pokazowy — dane zmyślone.** Fikcyjny sklep z herbatą, bez połączenia z żadnym kontem. Tak wygląda raport z prawdziwego konta.", ""]
    L += [f"Okres audytu kampanii: ostatnie {D['okno_dni']} dni (od {D['od']}). Tylko odczyt, wyłącznie statystyki, ustawienia i treść maili — bez danych osobowych.", ""]
    naj = []
    brak = [x for x in D["lista_kontrolna"] if x["stan"] not in ("działa", STAN_BEZ_WYNIKOW)]
    if brak:
        naj.append(f"Brakuje albo nie działa {len(brak)} z {len(D['lista_kontrolna'])} podstawowych automatów: "
                   + ", ".join(x["automat"].lower() for x in brak) + ".")
    bez_wypisu = sum(1 for a in D["automaty"] for m in a["maile"] if "BRAK LINKU DO WYPISU" in m["problemy"])
    if bez_wypisu:
        naj.append(f"{bez_wypisu} {odm(bez_wypisu, 'mail w automatach nie ma', 'maile w automatach nie mają', 'maili w automatach nie ma')} linku do wypisu — to wymóg prawny i sygnał spamu dla Gmaila. Popraw w pierwszej kolejności.")
    zepsute = [a for a in D["automaty"] if any(u.startswith("zepsuty") or u == "niedokończony" for u in a["uwagi"])]
    if zepsute:
        naj.append(f"{len(zepsute)} {odm(len(zepsute), 'automat jest zepsuty albo niedokończony', 'automaty są zepsute albo niedokończone', 'automatów jest zepsutych albo niedokończonych')}: " + ", ".join(a["nazwa"] for a in zepsute[:3]) + ".")
    martwe = [a for a in D["automaty"] if "włączony, ale nikt do niego nie wszedł" in a["uwagi"]]
    if martwe:
        naj.append(f"{len(martwe)} {odm(len(martwe), 'automat jest włączony', 'automaty są włączone', 'automatów jest włączonych')}, ale nikt do {odm(len(martwe), 'niego', 'nich', 'nich')} nie wszedł — sprawdź wyzwalacz.")
    sklepy_wl = [s for s in D["sklepy"] if s["wlaczony"] and not s["wewnetrzny"]]
    if not sklepy_wl:
        naj.append("API nie pokazuje żadnego podłączonego zewnętrznego sklepu — porzucony koszyk, przypomnienie o ponownym zakupie i liczenie sprzedaży z maili nie mają danych. "
                   "Jeśli masz sklep (np. WooCommerce, Shopify), podłącz go w MailerLite: Integracje → e-commerce.")
    for s in sklepy_wl:
        if s.get("zamowienia") == 0:
            naj.append(f"Sklep „{s['nazwa']}” jest podłączony, ale MailerLite nie ma z niego żadnego zamówienia w okresie {okres_sklepu(D)}. "
                       "Jeśli sklep w tym czasie sprzedawał, integracja najpewniej nie przesyła zamówień — a bez nich nie działają porzucony koszyk, maile po zakupie i liczenie przychodu z maili.")
    u = D["ustawienia"]
    if sklepy_wl and u.get("sledzenie_kampanie") is False:
        naj.append("Nowe kampanie mają domyślnie wyłączone liczenie sprzedaży — nie wiesz, ile zarabia każdy newsletter. Włącz w ustawieniach e-commerce.")
    kp = D["kampanie"]
    n_tyg = len(kp) / (D["okno_dni"] / 7)
    if not kp and not D.get("kampanie_bez_daty"):
        naj.append(f"W ostatnich {D['okno_dni']} dniach nie wyszła żadna kampania (newsletter).")
    elif n_tyg > 3:
        naj.append(f"Kampanie: średnio {n_tyg:.1f} tygodniowo — ryzyko zmęczenia bazy.".replace(".", ",", 1))
    L += ["## Najważniejsze", ""] + [f"{i}. {t}" for i, t in enumerate(naj or ["Nie znaleziono poważnych problemów w danych dostępnych przez API."], 1)] + [""]
    D["_najwazniejsze"] = naj
    L += sekcja_rekomendacji(D)

    L += ["## Lista kontrolna automatów sklepu", "", "| Automat | Stan | Znalezione |", "|---|---|---|"]
    for x in D["lista_kontrolna"]:
        ik = "✅" if x["stan"] == "działa" else ("⚠️" if x["stan"].startswith("jest") or "wymaga" in x["stan"] else "❌")
        L.append(f"| {x['automat']} | {ik} {x['stan']} | {'; '.join(x['trafienia']) or '—'} |")
    L += ["", "Rozpoznanie po wyzwalaczu automatu (koszyk, zakup, częstotliwość zakupów); przy wyzwalaczach ogólnych (formularz, grupa) — po nazwie. "
          "Automatu „porzucone przeglądanie” MailerLite nie oferuje, więc go nie sprawdzamy.", "Porzucony koszyk i maile po zakupie może wysyłać sam sklep albo inny serwis (maile transakcyjne sklepu, wtyczka). Jeśli tak jest, brak takiego automatu tutaj nie jest problemem — nie warto go dublować.", ""]

    L += ["## Automatyzacje", "", "| Automat | Wyzwalacz | Włączony | Zakończyli | W kolejce | Wysłane | Kliknięcia | Uwagi |", "|---|---|---|---|---|---|---|---|"]
    for x in sorted(D["automaty"], key=lambda x: (not x["wlaczony"], -ile(x["wyslane"]))):
        L.append(f"| {x['nazwa']} | {', '.join(x['wyzwalacze']) or '—'} | {'tak' if x['wlaczony'] else 'nie'} | {zl(x['zakonczyli'])} | {zl(x['w_kolejce'])} | {zl(x['wyslane'])} | {fm(x, 'klikniecia_proc')} | {'; '.join(x['uwagi'])} |")
    L.append("")
    L += sekcja_sprzedazy_automatow(D) + sekcja_krokow(D)
    L += ["### Maile w automatach", "", "Otwarcia w MailerLite obejmują też automatyczne otwarcia programów pocztowych — oceniaj po kliknięciach.", "",
          "| Automat | Temat | Wysłane | Otwarcia | Kliknięcia | Wypisy | Problemy |", "|---|---|---|---|---|---|---|"]
    for x in D["automaty"]:
        for m in x["maile"]:
            L.append(f"| {x['nazwa']} | {m['temat'] or '—'} | {zl(m['wyslane'])} | {fm(m, 'otwarcia_proc')} | {fm(m, 'klikniecia_proc')} | {fm(m, 'wypisy_proc')} | {', '.join(m['problemy'])} |")
    L += [""]

    L += ["## Seria powitalna (sprzedażowe vs wartościowe)", "",
          "Podział to **ocena po słowach i elementach maila — może się pomylić**. Liczona z tematu i treści maila (kod rabatowy, procent, kwota, „kup/zamów/promocja”, link do produktu lub koszyka = sprzedaż; poradnik, historia marki, opinie, dłuższy tekst = wartość). Może się mylić — zwłaszcza przy mailach złożonych z samych obrazków. "
          "Dzień liczony z kroków opóźnienia w automacie; po rozgałęzieniu — nieznany.", ""]
    if not D.get("seria_powitalna"):
        L += ["Nie znaleziono automatu powitalnego z mailami.", ""]
    for g in D.get("seria_powitalna") or []:
        L += [f"**{g['automat']}**", ""] + [f"- {w}" for w in g["wnioski"]] + ["",
              "| Dzień | Temat | Wysłane | Otwarcia | Kliknięcia | Klasa | Dlaczego |", "|---|---|---|---|---|---|---|"]
        for m in g["maile"]:
            L.append(f"| {'—' if m['dzien'] is None else m['dzien']} | {m['temat'] or '—'} | {zl(m['wyslane'])} | {fm(m, 'otwarcia_proc')} | {fm(m, 'klikniecia_proc')} | {m['klasa'].lower()} | {m['powod']} |")
        L += [""]

    L += [f"## Kampanie — ostatnie {D['okno_dni']} dni", ""]
    if kp:
        L += [f"- Wysłanych kampanii: **{len(kp)}** (średnio {n_tyg:.1f} tygodniowo).".replace(".", ",", 1),
              f"- Z liczeniem sprzedaży: {sum(1 for x in kp if x['sledzi_sprzedaz'])} z {len(kp)}.", "",
              "| Data | Temat | Wysłane | Kliknięcia | Wypisy | Problemy |", "|---|---|---|---|---|---|"]
        for x in kp[:25]:
            wersje = f" _({x['wersji']} {odm(x['wersji'], 'wersja', 'wersje', 'wersji')} maila)_" if x["wersji"] > 1 else ""
            L.append(f"| {x['wyslany']} | {x['temat']}{wersje} | {zl(x['wyslane'])} | {fm(x, 'klikniecia_proc')} | {fm(x, 'wypisy_proc')} | {', '.join(x['problemy'] + ([] if x['sledzi_sprzedaz'] else ['bez liczenia sprzedaży']))} |")
        if any(x["wersji"] > 1 for x in kp):
            L += ["", "Przy kampanii z kilkoma wersjami maila (np. test A/B) liczby dotyczą całej kampanii, a temat jest z pierwszej wersji."]
        jedyny, bez = (sum(1 for x in kp if x["zrodlo_wyniku"] == z) for z in ("jedyny mail", "brak"))
        if jedyny:
            L += ["", f"Dla {jedyny} {odm(jedyny, 'kampanii', 'kampanii', 'kampanii')} z jedną wersją maila MailerLite nie podał wyniku zbiorczego, więc pokazuję wynik tego maila."]
        if bez:
            L += ["", f"Dla {bez} {odm(bez, 'kampanii', 'kampanii', 'kampanii')} MailerLite nie podał wyniku zbiorczego — stąd „brak danych”. Wyniku pojedynczej wersji nie pokazuję, bo nie mówi o całej kampanii."]
    else:
        L.append("Brak wysłanych kampanii w tym okresie.")
    if D.get("kampanie_bez_daty"):
        L.append(f"Uwaga: {D['kampanie_bez_daty']} wysłanych kampanii nie ma daty w API — pominięte w zestawieniu.")
    L += [""]

    L += sekcja_branzy(D.get("na_tle_branzy"))

    L += ["## Baza kontaktów (stan na dziś)", ""]
    if D["grupy"]:
        L += ["| Grupa | Aktywni | Wypisani | Odbicia | Spam | Niepotwierdzeni |", "|---|---|---|---|---|---|"]
        for g in D["grupy"][:20]:
            L.append(f"| {g['nazwa']} | {zl(g['aktywni'])} | {zl(g['wypisani'])} | {zl(g['odbicia'])} | {zl(g['spam'])} | {zl(g['niepotwierdzeni'])} |")
        L += ["", "Jedna osoba może być w kilku grupach, więc sum nie dodawaj. Przyrostu i odpływu w czasie (dzień po dniu, źródła zapisów) API MailerLite nie udostępnia — zobacz w panelu: Subskrybenci → statystyki.", ""]
    else:
        L += ["Brak grup.", ""]
    L += ["## Formularze zapisu", ""]
    if D.get("formularze"):
        L += ["| Formularz | Typ | Włączony | Wyświetlenia | Zapisy | Konwersja | Uwagi |", "|---|---|---|---|---|---|---|"]
        for x in sorted(D["formularze"], key=lambda x: -ile(x["wyswietlenia"]))[:20]:
            L.append(f"| {x['nazwa']} | {x['typ']} | {'tak' if x['aktywny'] else 'nie'} | {zl(x['wyswietlenia'])} | {zl(x['zapisy'])} | {BRAK if x['konwersja_proc'] is None and x['wyswietlenia'] != 0 else f(x['konwersja_proc'])} | {', '.join(x['uwagi'])} |")
        L += ["", "Wyświetlenia formularzy osadzonych MailerLite liczy tylko w niektórych przypadkach — przy zerze wyświetleń i zapisach > 0 konwersja jest nieznana. Próg niskiej konwersji (poniżej 1% przy co najmniej 200 wyświetleniach) to orientacyjna granica z praktyki.", ""]
    else:
        L += ["Brak formularzy.", ""]
    L += ["## Dostarczalność", "", "Statusu domeny nadawcy (DKIM, SPF, DMARC) audyt nie sprawdza: MailerLite pokazuje go tylko w danych konta, razem z adresem firmy, a ten audyt nie czyta takich danych. Zobacz w panelu: Ustawienia → Domeny.", ""]

    L += ["## Sklep i liczenie sprzedaży", "",
          f"- Liczenie sprzedaży w nowych kampaniach: **{tn(u.get('sledzenie_kampanie'))}**, w nowych automatach: **{tn(u.get('sledzenie_automaty'))}**, czas przypisania sprzedaży: {u.get('okno_przypisania_dni') or '—'} dni po kliknięciu."]
    for s in D["sklepy"]:
        L.append(f"- Sklep „{s['nazwa']}” ({'wewnętrzny sklep MailerLite' if s['wewnetrzny'] else s['platforma']}, {'włączony' if s['wlaczony'] else 'wyłączony'}).")
        L += linie_sklepu(s, D)
    if D["sklepy"]:
        L.append("- Liczby pochodzą z raportu zbiorczego sklepu w MailerLite. **Pojedynczych zamówień audyt nie pobiera**: API MailerLite zwraca je razem z danymi kupującego (e-mail, imię) i nie pozwala ograniczyć pól, a ten audyt nie czyta danych osobowych. "
                 "Przychód przypisany do maili to sprzedaż po kliknięciu w mail, a nie cały przychód sklepu. Sprzedaż z każdego automatu jest wyżej, w sekcji Automatyzacje; z poszczególnych kampanii — w panelu, w raporcie kampanii.")
    if not D["sklepy"]:
        L.append("- Brak podłączonego sklepu.")
    L += ["", "## Czego ten audyt nie widzi", "",
          "- Czy oferta w mailach ma sens — treść maili służy tylko do podziału serii powitalnej na sprzedażowe i wartościowe.",
          "- Pojedynczych zamówień i przychodu z poszczególnych kampanii — widzimy tylko liczby zbiorcze sklepu i automatów (API zwraca zamówienia z danymi kupującego, więc ich nie pobieramy).",
          "- Statusu domeny nadawcy i przyrostu bazy w czasie.",
          "- Progi w kolumnie „Problemy” (wypisy > 0,5%, kliknięcia < 0,5%, odbicia > 2%, ocena od 200 wysłanych) to orientacyjne granice z praktyki. Skargi: Google wymaga poniżej 0,3% i zaleca poniżej 0,1%.", ""]
    if D.get("niedostepne"):
        L += ["**Niedostępne na tym koncie (403/404 — funkcja może nie wchodzić w plan):** " + ", ".join(f"`{x}`" for x in D["niedostepne"][:8]), ""]
    if D.get("ostrzezenia"):
        L += ["**Ostrzeżenia:**", ""] + [f"- {x}" for x in D["ostrzezenia"]] + [""]
    L += [f"_Zapytań do API: {D['zapytan_api']}._", ""]
    L += sekcja_dla_ai(D.get("_najwazniejsze") or [], D.get("_rekomendacje") or [], ["Pojedynczych zamówień i przychodu z poszczególnych kampanii (widzimy tylko liczby zbiorcze sklepu i automatów).", "Statusu domeny nadawcy i przyrostu bazy w czasie.", "Czy oferta w mailach ma sens — treść maili służy tylko do podziału serii powitalnej."])
    L += ["---", "", STOPKA_RAPORTU, "", STOPKA_GWIAZDKA, ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
