# Jak pomóc w rozwoju

English: [CONTRIBUTING.en.md](CONTRIBUTING.en.md)

Dziękujemy, że chcesz coś poprawić. To projekt jednej osoby, więc krótkie i konkretne zmiany mają największą szansę trafić do wersji.

## Zanim zaczniesz

- Przeczytaj [docs/CONCEPTS.md](docs/CONCEPTS.md) — tam jest opisane, co znaczy każde pojęcie w kodzie i raporcie. Jeśli zmieniasz znaczenie pojęcia, zmień je najpierw tam.
- Większą zmianę najpierw opisz w zgłoszeniu (zakładka Issues → „Pomysł na zmianę”), żeby nie robić pracy, której nie przyjmiemy.
- Problem z bezpieczeństwem zgłaszaj prywatnie — opis w [SECURITY.md](SECURITY.md).

## Jak uruchomić testy

Wystarczy Python 3.10 lub nowszy, bez dodatkowych bibliotek, bez klucza API i bez internetu:

```bash
python3 -m unittest discover -s tests -v
```

Test „kanarek” sprawdza, że żadne dane osobowe nie wychodzą poza skrypt:

```bash
python3 tests/test_kanarek.py -v
```

Wszystkie testy muszą przechodzić, zanim zgłosisz zmianę.

## Zasady

1. **Żadnych danych osobowych — nigdy.** Skrypt nie może pobierać adresów e-mail, imion, telefonów, adresów ani innych danych subskrybentów i kupujących. Takich danych nie wolno też dodawać do repozytorium: w testach, przykładach i zgłoszeniach używaj zmyślonych danych (np. `kanarek@example.com`). Nie wrzucaj kluczy API, raportów z prawdziwych kont ani zrzutów ekranu z danymi.
2. **Tylko odczyt.** Skrypty wysyłają do API wyłącznie zapytania GET. Nowe miejsce w API można dodać dopiero po sprawdzeniu na prawdziwym koncie, że odpowiedź nie zawiera danych osobowych, i po dopisaniu go do listy dozwolonych ścieżek (`DOZWOLONE_SCIEZKI`) oraz do testu „kanarek”.
3. **Dwa opisy, ta sama treść.** `README.md` (po polsku) i `README.en.md` (po angielsku) mówią to samo. Zmieniasz jeden — zmień drugi w tej samej zmianie.
4. **Każda zmiana w `CHANGELOG.md`.** Dopisz krótki wpis: co się zmieniło i dlaczego, pełnymi zdaniami.
5. **Prosty język.** Raport, strona i README po polsku piszemy tak, jak do właściciela sklepu — bez żargonu, bez obietnic wzrostu sprzedaży i bez obietnic terminów.
6. **Wspólne pliki w obu skillach.** `seria_powitalna.py`, `rekomendacje.py` i `raport_pdf.py` są identyczne w `skills/audyt-getresponse/scripts/` i `skills/audyt-mailerlite/scripts/` — zmieniaj je w obu miejscach.

## Zgłoszenie zmiany (pull request)

Formularz zgłoszenia ma krótką listę do odhaczenia: testy, wpis w `CHANGELOG.md`, brak danych osobowych, oba pliki README. Wypełnij ją przed wysłaniem.
