#!/usr/bin/env python3
"""Dane do sekcji raportu audytu „Twój sklep na tle branży” — z danych obserwacji porównywarki newsletterów.

Zapisuje jeden mały plik JSON (te same bajty w obu skillach), który skill audytu czyta offline, także w trybie
pokazowym. W pliku są WYŁĄCZNIE agregaty na branżę: mediana albo odsetek i liczba sklepów w próbie.
Bez nazw sklepów, domen, tematów, treści, adresów i nazwy skrzynki testowej. Liczba poniżej MIN_PROBA sklepów
nie trafia do pliku, a branża z mniej niż MIN_PROBA sklepami — wcale (plik jest w publicznym repo). Odświeżaj plik
przy wydaniu wersji skilla, nie codziennie: kolejne wersje różniące się jednym sklepem łatwiej porównać.

Okno i baza (lekcja z porównania „6,5× vs 1,9×”: sklepy zapisane w trakcie okna zawyżały i zaniżały liczby):
  okno = --od … --do (jawne daty, obie włącznie) albo ostatnie --okno dni danych (domyślnie 10);
  baza = sklepy ZAPISANE PRZED pierwszym dniem okna,
  które przysłały choć jeden mail. Każdy sklep z bazy jest obserwowany przez całe okno, a jego seria powitalna
  zdążyła przyjść, zanim okno się zaczęło.

Metryki (definicje w docs/CONCEPTS.md, „Twój sklep na tle branży”):
  newslettery_tydzien  — newslettery sklepu w oknie (bez maili startowych i typu „inne”) / dni okna × 7; mediana sklepów z bazy (0 też się liczy)
  seria_powitalna      — maile powitalne i przypomnienia kodu powitalnego od sklepu (bez prośby o potwierdzenie);
                          mediana sklepów z bazy (sklep bez powitania = 0)
  podwojne_potwierdzenie — odsetek sklepów z bazy z podwójnym potwierdzeniem (monitor.podwojne_potwierdzenie)
  rabat_w_temacie      — odsetek zwykłych newsletterów sklepu w oknie z rabatem w temacie (porownanie_branzy.rabat_w_temacie);
                          mediana sklepów z bazy, które wysłały w oknie co najmniej MIN_NEWSLETTEROW_RABAT newsletterów

Przy odświeżaniu wybieraj okno ręcznie: pełne tygodnie (każdy dzień tygodnia tyle samo razy), bez Black Weeku
i z dniami, które skan zebrał w całości (ostatni dzień danych bywa ucięty godziną skanu).

Użycie:
  python3 porownywarka/generuj_branze_audytu.py --zrodlo ~/Obsidian/Zasoby/Newslettery-obserwacja --od 2026-12-01 --do 2026-12-14
  (domyślnie zapisuje skills/audyt-getresponse/scripts/porownanie_branzy.json i to samo w audyt-mailerlite)
"""
import argparse
import collections
import datetime as dt
import json
import os
import statistics as st
import sys

TU = os.path.dirname(os.path.abspath(__file__))
KORZEN = os.path.dirname(TU)
sys.path.insert(0, TU)
sys.path.insert(0, os.path.join(KORZEN, "skills", "audyt-getresponse", "scripts"))
import generuj_dane as G  # noqa: E402
from porownanie_branzy import rabat_w_temacie, MIN_PROBA, MIN_NEWSLETTEROW_RABAT, NAZWA_WSZYSTKIE  # noqa: E402

WERSJA = 1
OKNO_DNI = 10
TYPY_POWITALNE = {"powitalny", "przypomnienie-kodu"}
# Do newsletterów nie liczymy maili startowych ani typu „inne” (automaty: wypis, po wizycie, transakcyjne) —
# konto audytowane liczy tylko kampanie, więc tu też tylko newslettery. To węższa definicja niż na stronie porównywarki.
POMIJANE = set(G.TYPY_STARTOWE) | {"inne"}
CELE = [os.path.join(KORZEN, "skills", s, "scripts", "porownanie_branzy.json") for s in ("audyt-getresponse", "audyt-mailerlite")]


def data_zapisu(s):
    try:
        return dt.date.fromisoformat(str((s or {}).get("zapis") or ""))
    except ValueError:
        return None


def policz_branze(maile, klas, sklepy, potwierdzenia, okno_dni=OKNO_DNI, teraz=None, od=None, do=None):
    """Agregaty na branżę + „Wszystkie sklepy”. potwierdzenia = wynik monitor.podwojne_potwierdzenie().
    od/do (datetime.date, obie włącznie) = jawne okno; bez nich ostatnie okno_dni dni danych."""
    po_nazwie = {G.norm(s["nazwa"]): s for s in sklepy}

    def z_listy(n):
        return po_nazwie.get(G.norm(n))  # tylko dokładne dopasowanie — podciąg mógłby przypisać maile innemu sklepowi

    daty = {id(m): G.data_maila(m["data"]) for m in maile}
    if od is not None and do is not None:
        if do < od:
            raise ValueError("koniec okna przed początkiem")
        okno_dni = (do - od).days + 1
    else:
        do = max(daty.values()).date()
        od = do - dt.timedelta(days=okno_dni - 1)
    per_sklep = collections.defaultdict(list)
    for m in maile:
        per_sklep[m["sklep"]].append(m)

    wiersze = []  # jeden na sklep z bazy — bez nazwy
    for nazwa, ms in per_sklep.items():
        s = z_listy(nazwa)
        z = data_zapisu(s)
        if not s or s.get("status") != "zapisany" or not z or z >= od:
            continue
        typ = lambda m: (klas.get(m["klucz"]) or {}).get("typ")  # noqa: E731
        w_oknie = [m for m in ms if od <= daty[id(m)].date() <= do and klas.get(m["klucz"]) and typ(m) not in POMIJANE]
        wiersze.append({
            "branza": G.branza_wspolna(s.get("branza")),
            "tydzien": len(w_oknie) / okno_dni * 7,
            "powitalne": sum(1 for m in ms if typ(m) in TYPY_POWITALNE),
            "podwojne": nazwa in potwierdzenia,
            "rabat": (sum(1 for m in w_oknie if rabat_w_temacie(m.get("temat"))) / len(w_oknie)
                      if len(w_oknie) >= MIN_NEWSLETTEROW_RABAT else None),
        })

    def grupa(ws):
        n = len(ws)
        rab = [w["rabat"] for w in ws if w["rabat"] is not None]
        tak = sum(1 for w in ws if w["podwojne"])
        z_pow = sum(1 for w in ws if w["powitalne"])
        dosc = n >= MIN_PROBA
        return {
            "sklepy": n,
            "newslettery_tydzien": {"sklepy": n, "mediana": G.zaokr(st.median(w["tydzien"] for w in ws)) if dosc else None},
            "seria_powitalna": {"sklepy": n, "mediana": G.zaokr(st.median(w["powitalne"] for w in ws)) if dosc else None,
                                "z_powitaniem": z_pow if dosc else None},
            "podwojne_potwierdzenie": {"sklepy": n, "tak": tak if dosc else None, "proc": G.procent(tak, n) if dosc else None},
            "rabat_w_temacie": {"sklepy": len(rab), "mediana_proc": round(100 * st.median(rab)) if len(rab) >= MIN_PROBA else None},
        }

    po_branzy = collections.defaultdict(list)
    for w in wiersze:
        po_branzy[w["branza"]].append(w)
    branze = {NAZWA_WSZYSTKIE: grupa(wiersze)}
    for b in sorted(po_branzy):
        # Branża z mniej niż MIN_PROBA sklepami nie trafia do pliku wcale (ani nazwa, ani liczba) — plik jest publiczny.
        if b != "Inne" and len(po_branzy[b]) >= MIN_PROBA:
            branze[b] = grupa(po_branzy[b])
    return {
        "wersja": WERSJA,
        "wygenerowano": (teraz or dt.datetime.now()).strftime("%Y-%m-%d"),
        "zrodlo": "porównywarka newsletterów sklepów, marketingkrokpokroku.pl/porownywarka-newsletterow/",
        "okres": {"od": od.isoformat(), "do": do.isoformat(), "dni": okno_dni},
        "progi": {"min_proba": MIN_PROBA, "min_newsletterow_rabat": MIN_NEWSLETTEROW_RABAT},
        "branze": branze,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--zrodlo", default=os.path.expanduser("~/Obsidian/Zasoby/Newslettery-obserwacja"))
    p.add_argument("--okno", type=int, default=OKNO_DNI, help="ile ostatnich dni danych liczyć (domyślnie %d)" % OKNO_DNI)
    p.add_argument("--od", type=dt.date.fromisoformat, help="pierwszy dzień okna RRRR-MM-DD (razem z --do)")
    p.add_argument("--do", type=dt.date.fromisoformat, help="ostatni dzień okna RRRR-MM-DD, włącznie")
    p.add_argument("--wyjscie", action="append", help="plik wyjściowy (można kilka); domyślnie oba skille")
    a = p.parse_args(argv)
    if (a.od is None) != (a.do is None):
        p.error("--od i --do podaje się razem")
    maile, klas, sklepy = G.wczytaj(a.zrodlo)
    potwierdzenia = G.potwierdzenia_z_monitora(a.zrodlo, maile, klas)
    wynik = policz_branze(maile, klas, sklepy, potwierdzenia, a.okno, od=a.od, do=a.do)
    tekst = json.dumps(wynik, ensure_ascii=False, indent=1) + "\n"
    for cel in a.wyjscie or CELE:
        with open(cel, "w", encoding="utf-8") as f:
            f.write(tekst)
    w = wynik["branze"][NAZWA_WSZYSTKIE]
    print("Zapisano %s: okres %s–%s, %d sklepów w bazie, branże z wynikiem: %s"
          % (", ".join(os.path.relpath(c, KORZEN) for c in (a.wyjscie or CELE)), wynik["okres"]["od"], wynik["okres"]["do"],
             w["sklepy"], ", ".join(b for b, x in wynik["branze"].items() if x["sklepy"] >= MIN_PROBA and b != NAZWA_WSZYSTKIE)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
