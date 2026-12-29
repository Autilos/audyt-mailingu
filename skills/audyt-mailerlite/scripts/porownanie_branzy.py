"""Sekcja raportu „Twój sklep na tle branży” — konto na tle porównywarki newsletterów sklepów.

Dane innych sklepów leżą obok w porownanie_branzy.json (agregaty na branżę, bez nazw sklepów; generator:
porownywarka/generuj_branze_audytu.py). Działa offline i w trybie pokazowym. Definicje: docs/CONCEPTS.md.
Plik identyczny w obu skillach (GetResponse i MailerLite).
"""
import datetime as dt
import json
import os
import re
import unicodedata

PLIK_DANYCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "porownanie_branzy.json")
NAZWA_WSZYSTKIE = "Wszystkie sklepy"
MIN_PROBA = 5  # mniej sklepów w branży = porównujemy ze wszystkimi sklepami i piszemy to wprost
MIN_NEWSLETTEROW_RABAT = 3  # odsetek z 1–2 newsletterów to przypadek, nie zwyczaj sklepu
BRANZA_POKAZU = "Spożywcze"  # tryb pokazowy: fikcyjny sklep z herbatą

# Rabat w temacie: słowo rabat / zniżka / kupon / voucher / kod / taniej, procent, „1+1”, albo kwota w złotych podana
# jako obniżka („−50 zł”, „50 zł taniej”, „odbierz 15 PLN”). Sama cena („od 199 zł”, „0 zł za wysyłkę”) to nie rabat.
# Ta sama funkcja liczy konto audytowane i sklepy z porównywarki (generator ją importuje).
_KWOTA = r"\d+(?:[,.]\d+)?\s*(?:zł|pln)\b"
RE_RABAT_TEMAT = re.compile(
    r"\d\s*%|%\s*\d|\brabat|zniżk|znizk|\bkupon|\bvoucher|\bbon(?:em|u|y)? (?:na|o wartości)|\bkod(?:em|u|y)?\b|\btaniej\b"
    r"|\b\d\s*\+\s*\d\b"
    r"|[-−–]\s*" + _KWOTA + r"|" + _KWOTA + r"\s*(?:taniej|mniej|rabatu|zniżki|na (?:zakupy|start|pierwsze|kolejne)|w prezencie)"
    r"|(?:odbierz|zyskaj|zgarnij|dostajesz|masz|łap)\s+(?:aż\s+|nawet\s+)?" + _KWOTA, re.I)


def rabat_w_temacie(temat):
    return bool(RE_RABAT_TEMAT.search(unicodedata.normalize("NFKC", str(temat or ""))))


def _klucz(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)).replace("ł", "l"))


def wczytaj(sciezka=PLIK_DANYCH):
    try:
        with open(sciezka, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def znajdz_branze(nazwa, dane):
    """Nazwa podana przez użytkownika → nazwa branży z danych (bez wielkości liter i ogonków) albo None."""
    k = _klucz(nazwa)
    if not k:
        return None
    nazwy = [b for b in (dane or {}).get("branze", {}) if b != NAZWA_WSZYSTKIE]
    for b in nazwy:
        if _klucz(b) == k:
            return b
    pasujace = [b for b in nazwy if _klucz(b).startswith(k) or k.startswith(_klucz(b))]
    return pasujace[0] if len(pasujace) == 1 else None


def _black_week(od, do):
    """Czy okno zahacza o tydzień przed Black Friday … Cyber Monday (Black Friday = dzień po 4. czwartku listopada)."""
    for rok in {od.year, do.year}:
        listopad = dt.date(rok, 11, 1)
        czwartek = listopad + dt.timedelta(days=(3 - listopad.weekday()) % 7 + 21)
        bf = czwartek + dt.timedelta(days=1)
        if od <= bf + dt.timedelta(days=3) and do >= bf - dt.timedelta(days=7):
            return True
    return False


def _liczba(x):
    if x is None:
        return "—"
    if float(x).is_integer():
        return str(int(x))
    return ("%.1f" % x).replace(".", ",")


def _data(s):
    return dt.date.fromisoformat(s).strftime("%d.%m.%Y")


def _sklepow(n):
    if n == 1:
        return "1 sklep"
    return f"{n} sklepy" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else f"{n} sklepów"


def _wybierz(dane, branza, metryka, pole):
    """Wynik branży, a gdy w branży mniej niż MIN_PROBA sklepów — wynik wszystkich sklepów (i informacja o tym)."""
    br = dane["branze"]
    if branza and branza in br:
        x = br[branza][metryka]
        if x["sklepy"] >= MIN_PROBA and x.get(pole) is not None:
            return x, branza, None
        return br[NAZWA_WSZYSTKIE][metryka], NAZWA_WSZYSTKIE, x["sklepy"]
    return br[NAZWA_WSZYSTKIE][metryka], NAZWA_WSZYSTKIE, None


def konto_getresponse(D):
    """Liczby konta GetResponse do porównania (z danych audytu, bez nowych zapytań)."""
    nl = [(x.get("wyslany"), x.get("temat")) for x in D.get("newslettery") or []]
    seria = _seria(D.get("seria_powitalna"), "nie znaleziono serii powitalnej po nazwie — sprawdź w panelu")
    listy = D.get("listy") or []
    pot = listy[0].get("podwojne") if listy else None
    if pot in ("double", "single"):
        podwojne, uwaga = pot == "double", f"zapis przez formularze na największej liście, „{listy[0]['nazwa']}”"
    else:
        podwojne, uwaga = None, "API nie podało ustawienia potwierdzenia zapisu dla największej listy"
    return _konto(D, nl, seria, podwojne, uwaga)


def konto_mailerlite(D):
    kp = [(x.get("wyslany"), x.get("temat")) for x in D.get("kampanie") or []]
    seria = _seria(D.get("seria_powitalna"), "nie znaleziono automatu powitalnego z mailami")
    return _konto(D, kp, seria, None,
                  "API MailerLite nie podaje tego ustawienia w danych, które czyta audyt — sprawdź w panelu MailerLite",
                  bez_daty=D.get("kampanie_bez_daty") or 0)


DNI_SERII = 14  # mail serii (autorespondera) wysyłany później niż 14 dni po zapisie to już nie powitanie


def _seria(grupy, brak):
    """Seria powitalna z największą liczbą wysłanych: ile jej maili w pierwszych DNI_SERII dniach po zapisie
    (albo z nieznanym dniem) jest włączonych i naprawdę wychodzi."""
    grupy = [g for g in grupy or [] if g.get("maile")]
    if not grupy:
        return None, brak
    g = max(grupy, key=lambda g: sum(m.get("wyslane") or 0 for m in g["maile"]))
    wlaczone = [m for m in g["maile"] if m.get("wlaczony") and (m.get("dzien") is None or m["dzien"] <= DNI_SERII)]
    if any(m.get("wyslane", 0) is None for m in wlaczone):
        return None, "API nie podało, ile maili serii wysłano"
    return sum(1 for m in wlaczone if (m.get("wyslane") or 0) > 0), None


def _konto(D, maile, seria, podwojne, uwaga_podwojne, bez_daty=0):
    """maile = [(data wysyłki RRRR-MM-DD, temat)]. Z tematów zostaje tylko „z rabatem: tak/nie”."""
    return {
        "okno_dni": D["okno_dni"], "od": str(D["od"])[:10], "data_audytu": str(D["data_audytu"])[:10],
        "wyslane": sorted([str(d or "")[:10], rabat_w_temacie(t)] for d, t in maile), "bez_daty": bez_daty,
        "seria_powitalna": seria[0], "seria_uwaga": seria[1],
        "podwojne_potwierdzenie": podwojne, "podwojne_uwaga": uwaga_podwojne,
    }


def _newslettery_konta(k, okres):
    """Newslettery konta w tych samych dniach co dane innych sklepów, jeśli okres audytu je obejmuje;
    inaczej w okresie audytu (wtedy bez porównania słowami — to inne dni)."""
    k = dict(k)
    k["te_same_dni"] = k["od"] <= okres["od"] and okres["do"] <= k["data_audytu"]
    od, do, dni = (okres["od"], okres["do"], okres["dni"]) if k["te_same_dni"] else (k["od"], k["data_audytu"], k["okno_dni"])
    ws = [r for d, r in k["wyslane"] if od <= d <= do]
    n = len(ws)
    k["newslettery"] = n
    if k["bez_daty"]:
        uw = f"{k['bez_daty']} wysłanych kampanii nie ma daty w API"
        k.update(newslettery_tydzien=None, newslettery_uwaga=uw, rabat_w_temacie_proc=None, rabat_uwaga=uw)
        return k
    k["newslettery_tydzien"] = round(n / dni * 7, 1) if dni else None
    k["newslettery_uwaga"] = None
    k["rabat_w_temacie_proc"] = round(100 * sum(ws) / n) if n >= MIN_NEWSLETTEROW_RABAT else None
    k["rabat_uwaga"] = None if n >= MIN_NEWSLETTEROW_RABAT else f"w tych dniach {n} {'newsletter' if n == 1 else 'newslettery' if n else 'newsletterów'}, a do odsetka potrzeba co najmniej {MIN_NEWSLETTEROW_RABAT}"
    return k


def _jak(ty, inni, rzadziej, czesciej, tak_samo):
    if ty is None or inni is None:
        return None
    if inni == 0:
        return tak_samo if ty == 0 else czesciej
    if ty < 0.75 * inni:
        return rzadziej
    if ty > 1.33 * inni:
        return czesciej
    return tak_samo


def porownaj(konto, branza_podana, dane):
    """Wynik porównania: liczby konta, liczby innych sklepów i z jakiej grupy pochodzą. Same liczby i nazwy branż."""
    if not dane:
        return None
    branza = znajdz_branze(branza_podana, dane) if branza_podana else None
    konto = _newslettery_konta(konto, dane["okres"])
    wiersze = {}
    for metryka, pole in (("newslettery_tydzien", "mediana"), ("seria_powitalna", "mediana"),
                          ("podwojne_potwierdzenie", "proc"), ("rabat_w_temacie", "mediana_proc")):
        x, grupa, w_branzy = _wybierz(dane, branza, metryka, pole)
        wiersze[metryka] = {"inni": x.get(pole), "sklepy": x["sklepy"], "grupa": grupa, "w_branzy_za_malo": w_branzy}
        if metryka == "seria_powitalna":
            wiersze[metryka]["z_powitaniem"] = x.get("z_powitaniem")
        if metryka == "podwojne_potwierdzenie":
            wiersze[metryka]["tak"] = x.get("tak")
    # Mediana newsletterów 0 = co najmniej połowa sklepów w grupie nic w tych dniach nie wysłała (nie zaokrąglenie).
    # „Typowy sklep: 0” wygląda wtedy jak błąd i nie mówi, jak często piszą sklepy, które wysyłają — zamiast liczby
    # piszemy „za mało danych” i nie porównujemy słowami. Dotyczy tylko tej miary: 0 maili powitalnych albo 0% rabatów
    # to prawdziwy zwyczaj sklepów (z wysyłających), a nie brak wysyłek.
    x = wiersze["newslettery_tydzien"]
    x["za_malo_wysylek"] = x["inni"] is not None and x["inni"] == 0
    return {"branza_podana": branza_podana or None, "branza": branza, "okres": dane["okres"],
            "wygenerowano": dane.get("wygenerowano"), "konto": konto, "wiersze": wiersze}


def sekcja(P):
    """Sekcja raportu (Markdown). P = wynik porownaj() albo None (brak pliku z danymi)."""
    L = ["## Twój sklep na tle branży", ""]
    if not P:
        L += ["Brak pliku z danymi innych sklepów (porownanie_branzy.json obok skryptu), więc tej części nie ma.", ""]
        return L
    k, w, o = P["konto"], P["wiersze"], P["okres"]
    od, do = dt.date.fromisoformat(o["od"]), dt.date.fromisoformat(o["do"])
    wszyscy = w["newslettery_tydzien"]["sklepy"] if w["newslettery_tydzien"]["grupa"] == NAZWA_WSZYSTKIE else None
    L += ["Porównanie z newsletterami innych polskich sklepów, które obserwuję w porównywarce newsletterów "
          "(https://marketingkrokpokroku.pl/porownywarka-newsletterow/). Pokazuję tylko liczby zbiorcze — bez nazw sklepów.", ""]
    if P["branza"]:
        L.append(f"Branża Twojego sklepu: **{P['branza']}**.")
    elif P["branza_podana"]:
        L.append(f"Z branży „{P['branza_podana']}” nie mam w danych co najmniej {MIN_PROBA} sklepów, więc porównuję ze wszystkimi sklepami.")
    else:
        L.append("Nie wiem, z jakiej branży jest Twój sklep, więc porównuję ze wszystkimi sklepami.")
    za_malo = [x["w_branzy_za_malo"] for x in w.values() if x["w_branzy_za_malo"] is not None]
    if P["branza"] and len(za_malo) == len(w):
        L.append(f"W tej branży mam za mało sklepów (potrzeba co najmniej {MIN_PROBA}), więc porównuję ze wszystkimi sklepami.")
    elif P["branza"] and za_malo:
        L.append(f"Przy części liczb w tej branży mam za mało sklepów (potrzeba co najmniej {MIN_PROBA}) — tam pokazuję wynik "
                 "wszystkich sklepów i piszę to w tabeli.")
    L += ["", f"Dane innych sklepów: {_data(o['od'])}–{_data(o['do'])} ({o['dni']} dni). Liczę tylko sklepy zapisane do newslettera "
          f"przed {_data(o['od'])}, żeby każdy był obserwowany przez cały ten czas"
          + (f" ({_sklepow(wszyscy)})" if wszyscy else "") + "."]
    if k["te_same_dni"]:
        L.append("Twoje newslettery i rabaty w tematach liczę z tych samych dni.")
    else:
        L.append(f"Twoje newslettery i rabaty w tematach są z okresu audytu (ostatnie {k['okno_dni']} dni), a nie z tych samych dni "
                 "co dane innych sklepów, więc przy tych dwóch liczbach nie piszę, czy częściej, czy rzadziej.")
    if _black_week(od, do):
        L.append("W tych dniach trwał Black Week — wtedy sklepy wysyłają więcej maili i więcej rabatów niż zwykle.")
    L += ["", "| Co porównuję | Twój sklep | Inne sklepy | Z ilu sklepów |", "|---|---|---|---|"]

    def grupa(x):
        if x["grupa"] != NAZWA_WSZYSTKIE:
            return f"{_sklepow(x['sklepy'])} (branża {x['grupa']})"
        if x["w_branzy_za_malo"] is not None:
            return f"{_sklepow(x['sklepy'])} (wszystkie sklepy; w branży {P['branza']} za mało sklepów)"
        return f"{_sklepow(x['sklepy'])} (wszystkie sklepy)"

    def brak(uwaga):
        return f"brak danych ({uwaga})"

    x = w["newslettery_tydzien"]
    ty = _liczba(k["newslettery_tydzien"]) if k["newslettery_tydzien"] is not None else brak(k["newslettery_uwaga"])
    inni = ("za mało danych — w tych dniach co najmniej połowa sklepów nie wysłała żadnego newslettera"
            if x.get("za_malo_wysylek") else f"typowy sklep: {_liczba(x['inni'])}")
    L.append(f"| Newsletterów tygodniowo | {ty} | {inni} | {grupa(x)} |")
    x = w["seria_powitalna"]
    ty = _liczba(k["seria_powitalna"]) if k["seria_powitalna"] is not None else brak(k["seria_uwaga"])
    L.append(f"| Maili w serii powitalnej | {ty} | typowy sklep: {_liczba(x['inni'])} | {grupa(x)} |")
    x = w["podwojne_potwierdzenie"]
    ty = {True: "tak", False: "nie", None: brak(k["podwojne_uwaga"])}[k["podwojne_potwierdzenie"]]
    if k["podwojne_potwierdzenie"] is not None:
        ty += f" — {k['podwojne_uwaga']}"
    L.append(f"| Podwójne potwierdzenie zapisu | {ty} | ma je {x['inni']}% sklepów ({x['tak']} z {x['sklepy']}) | {grupa(x)} |")
    x = w["rabat_w_temacie"]
    ty = f"{k['rabat_w_temacie_proc']}%" if k["rabat_w_temacie_proc"] is not None else brak(k["rabat_uwaga"])
    L.append(f"| Newsletterów z rabatem w temacie | {ty} | typowy sklep: {x['inni']}% | {grupa(x)} |")

    zd = []
    t = k["te_same_dni"] and not w["newslettery_tydzien"].get("za_malo_wysylek") and _jak(k["newslettery_tydzien"], w["newslettery_tydzien"]["inni"], "rzadziej niż", "częściej niż", "mniej więcej tyle co")
    if t:
        zd.append(f"Wysyłasz newslettery {t} typowy sklep.")
    s, si = k["seria_powitalna"], w["seria_powitalna"]["inni"]
    if s is not None and si is not None:
        zd.append("W Twojej serii powitalnej jest " + ("mniej maili niż" if s < si else "więcej maili niż" if s > si else "tyle maili co")
                  + " u typowego sklepu.")
    p, pi = k["podwojne_potwierdzenie"], w["podwojne_potwierdzenie"]["inni"]
    if p is not None and pi is not None:
        ty = "Masz podwójne potwierdzenie zapisu" if p else "Nie masz podwójnego potwierdzenia zapisu"
        if pi == 50:
            zd.append(ty + ", a połowa sklepów je ma.")
        elif (pi > 50) == p:
            zd.append(ty + ", tak jak większość sklepów.")
        else:
            zd.append(ty + ", a większość sklepów " + ("go nie ma." if p else "je ma."))
    r, ri = k["rabat_w_temacie_proc"], w["rabat_w_temacie"]["inni"]
    if k["te_same_dni"] and r is not None and ri is not None:
        zd.append("Rabat w temacie dajesz " + ("częściej niż" if r > ri + 10 else "rzadziej niż" if r < ri - 10 else "mniej więcej tak często jak")
                  + " typowy sklep.")
    if zd:
        L += ["", " ".join(zd)]
    L += ["", "Jak liczę:",
          "- **Typowy sklep** — połowa sklepów ma mniej, połowa więcej.",
          "- **Newsletterów tygodniowo** — u Ciebie: wysłane newslettery (kampanie); u innych sklepów: newslettery bez maili "
          "powitalnych, potwierdzeń zapisu i maili wysyłanych automatycznie. W przeliczeniu na tydzień; sklep, który w tych dniach "
          "nic nie wysłał, liczy się jako 0."
          + (" Gdy w tych dniach co najmniej połowa sklepów nic nie wysłała, typowy sklep wychodzi 0 — wtedy zamiast liczby "
             "piszę „za mało danych”." if w["newslettery_tydzien"].get("za_malo_wysylek") else ""),
          f"- **Maili w serii powitalnej** — u Ciebie: włączone maile serii powitalnej z pierwszych {DNI_SERII} dni po zapisie, które "
          "naprawdę wychodzą; u innych sklepów: maile powitalne i przypomnienia kodu powitalnego, które przyszły po zapisie "
          "(prośba o potwierdzenie zapisu się nie liczy). Sklep bez maila powitalnego liczy się jako 0."
          + (f" Mail powitalny wysyła {w['seria_powitalna']['z_powitaniem']} z {w['seria_powitalna']['sklepy']} sklepów." if w["seria_powitalna"].get("z_powitaniem") is not None else ""),
          "- **Podwójne potwierdzenie zapisu** — po zapisie trzeba kliknąć link w mailu, zanim sklep zacznie wysyłać newsletter. "
          "U Ciebie sprawdzam ustawienie w systemie mailowym; u innych sklepów — czy po zapisie przyszła prośba o kliknięcie "
          "(albo podziękowanie za potwierdzenie). Sklep, od którego takiego maila nie było, liczy się jako bez potwierdzenia.",
          f"- **Rabat w temacie** — temat ma słowo rabat, zniżka, kupon, voucher, kod albo „taniej”, procent, „1+1” albo kwotę "
          f"obniżki w złotych (sama cena, np. „od 199 zł”, się nie liczy). Liczę, gdy w tych dniach wyszły co najmniej "
          f"{MIN_NEWSLETTEROW_RABAT} newslettery.",
          "- To porównanie pokazuje, jak robią inni, a nie jak trzeba. Więcej maili czy rabatów nie znaczy lepiej.", ""]
    return L
