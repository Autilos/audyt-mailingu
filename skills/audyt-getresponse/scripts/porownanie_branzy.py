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

# Rabat w temacie: słowo rabat / zniżka / kupon / kod, procent albo kwota w złotych.
# Ta sama funkcja liczy konto audytowane i sklepy z porównywarki (generator ją importuje).
RE_RABAT_TEMAT = re.compile(r"\d\s*%|%\s*\d|\brabat|zniżk|znizk|\bkupon|\bkod(?:em|u|y)?\b|\d\s*zł\b|\bzł\b", re.I)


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
    nl = D.get("newslettery") or []
    seria = _seria(D.get("seria_powitalna"), "nie znaleziono serii powitalnej po nazwie — sprawdź w panelu")
    listy = D.get("listy") or []
    pot = listy[0].get("podwojne") if listy else None
    if pot in ("double", "single"):
        podwojne, uwaga = pot == "double", f"zapis przez formularze na największej liście, „{listy[0]['nazwa']}”"
    else:
        podwojne, uwaga = None, "API nie podało ustawienia potwierdzenia zapisu dla największej listy"
    return _konto(D["okno_dni"], [x.get("temat") for x in nl], seria, podwojne, uwaga)


def konto_mailerlite(D):
    kp = D.get("kampanie") or []
    seria = _seria(D.get("seria_powitalna"), "nie znaleziono automatu powitalnego z mailami")
    return _konto(D["okno_dni"], [x.get("temat") for x in kp], seria, None,
                  "API MailerLite nie podaje tego ustawienia w danych, które czyta audyt — sprawdź w panelu MailerLite")


def _seria(grupy, brak):
    """Seria powitalna z największą liczbą wysłanych: ile jej maili jest włączonych i naprawdę wychodzi."""
    grupy = [g for g in grupy or [] if g.get("maile")]
    if not grupy:
        return None, brak
    g = max(grupy, key=lambda g: sum(m.get("wyslane") or 0 for m in g["maile"]))
    return sum(1 for m in g["maile"] if m.get("wlaczony") and (m.get("wyslane") or 0) > 0), None


def _konto(okno, tematy, seria, podwojne, uwaga_podwojne):
    n = len(tematy)
    z_rabatem = sum(1 for t in tematy if rabat_w_temacie(t))
    return {
        "okno_dni": okno,
        "newslettery": n,
        "newslettery_tydzien": round(n / (okno / 7), 1) if okno else None,
        "seria_powitalna": seria[0], "seria_uwaga": seria[1],
        "podwojne_potwierdzenie": podwojne, "podwojne_uwaga": uwaga_podwojne,
        "rabat_w_temacie_proc": round(100 * z_rabatem / n) if n >= MIN_NEWSLETTEROW_RABAT else None,
        "rabat_uwaga": None if n >= MIN_NEWSLETTEROW_RABAT else f"za mało newsletterów w okresie audytu ({n}), żeby policzyć odsetek",
    }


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
    wiersze = {}
    for metryka, pole in (("newslettery_tydzien", "mediana"), ("seria_powitalna", "mediana"),
                          ("podwojne_potwierdzenie", "proc"), ("rabat_w_temacie", "mediana_proc")):
        x, grupa, w_branzy = _wybierz(dane, branza, metryka, pole)
        wiersze[metryka] = {"inni": x.get(pole), "sklepy": x["sklepy"], "grupa": grupa, "w_branzy_za_malo": w_branzy}
        if metryka == "seria_powitalna":
            wiersze[metryka]["z_powitaniem"] = x.get("z_powitaniem")
        if metryka == "podwojne_potwierdzenie":
            wiersze[metryka]["tak"] = x.get("tak")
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
        L.append(f"Nie mam w danych branży „{P['branza_podana']}”, więc porównuję ze wszystkimi sklepami.")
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
          + (f" ({_sklepow(wszyscy)})" if wszyscy else "") + ". "
          f"Twoje liczby są z okresu audytu (ostatnie {k['okno_dni']} dni), więc to nie są dokładnie te same dni."]
    if _black_week(od, do):
        L.append("W tych dniach trwał Black Week — sklepy wysyłały wtedy więcej maili i więcej rabatów niż zwykle.")
    L += ["", "| Co porównuję | Twój sklep | Inne sklepy | Z ilu sklepów |", "|---|---|---|---|"]

    def grupa(x):
        if x["grupa"] != NAZWA_WSZYSTKIE:
            return f"{_sklepow(x['sklepy'])} (branża {x['grupa']})"
        if x["w_branzy_za_malo"] is not None:
            return f"{_sklepow(x['sklepy'])} (wszystkie sklepy; w branży {P['branza']} tylko {x['w_branzy_za_malo']})"
        return f"{_sklepow(x['sklepy'])} (wszystkie sklepy)"

    def brak(uwaga):
        return f"brak danych ({uwaga})"

    x = w["newslettery_tydzien"]
    L.append(f"| Newsletterów tygodniowo | {_liczba(k['newslettery_tydzien'])} | typowy sklep: {_liczba(x['inni'])} | {grupa(x)} |")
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
    t = _jak(k["newslettery_tydzien"], w["newslettery_tydzien"]["inni"], "rzadziej niż", "częściej niż", "mniej więcej tyle co")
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
    if r is not None and ri is not None:
        zd.append("Rabat w temacie dajesz " + ("częściej niż" if r > ri + 10 else "rzadziej niż" if r < ri - 10 else "mniej więcej tak często jak")
                  + " typowy sklep.")
    if zd:
        L += ["", " ".join(zd)]
    L += ["", "Jak liczę:",
          "- **Typowy sklep** — połowa sklepów ma mniej, połowa więcej.",
          "- **Newsletterów tygodniowo** — zwykłe newslettery bez maili powitalnych i potwierdzeń zapisu, w przeliczeniu na tydzień. "
          "Sklep, który w tych dniach nic nie wysłał, liczy się jako 0.",
          "- **Maili w serii powitalnej** — u Ciebie: włączone maile serii powitalnej, które naprawdę wychodzą; u innych sklepów: "
          "maile powitalne i przypomnienia kodu powitalnego, które przyszły po zapisie (prośba o potwierdzenie zapisu się nie liczy). "
          "Sklep bez maila powitalnego liczy się jako 0"
          + (f"; choć jeden mail powitalny wysyła {w['seria_powitalna']['z_powitaniem']} z {w['seria_powitalna']['sklepy']} sklepów." if w["seria_powitalna"].get("z_powitaniem") is not None else "."),
          "- **Podwójne potwierdzenie zapisu** — po zapisie trzeba kliknąć link w mailu, zanim sklep zacznie wysyłać newsletter.",
          f"- **Rabat w temacie** — temat ma słowo rabat, zniżka, kupon albo kod, procent albo kwotę w złotych. Liczę sklepy, które "
          f"wysłały w tych dniach co najmniej {MIN_NEWSLETTEROW_RABAT} newslettery.",
          "- To porównanie pokazuje, jak robią inni, a nie jak trzeba. Więcej maili czy rabatów nie znaczy lepiej.", ""]
    return L
