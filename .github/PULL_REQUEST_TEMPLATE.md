## Co zmieniasz i dlaczego

<!-- Krótko, pełnymi zdaniami. -->

## Lista przed wysłaniem

- [ ] Testy przechodzą: `python3 -m unittest discover -s tests -v`
- [ ] Jest wpis w `CHANGELOG.md`
- [ ] Brak danych osobowych: skrypt nie pobiera adresów e-mail ani danych kontaktów, a w zmianie nie ma kluczy API, prawdziwych raportów, zrzutów z danymi (tylko zmyślone dane, np. `kanarek@example.com`)
- [ ] Skrypty wysyłają tylko zapytania odczytu (GET); nowe miejsce w API jest na liście `DOZWOLONE_SCIEZKI` i w teście „kanarek”
- [ ] `README.md` i `README.en.md` mówią to samo (albo żaden się nie zmienił)
- [ ] Wspólne pliki (`seria_powitalna.py`, `rekomendacje.py`, `raport_pdf.py`) zmienione w obu skillach (albo żaden się nie zmienił)
