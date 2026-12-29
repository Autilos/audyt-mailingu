# Zmiany

## 0.5.1 — 2026-12-29

Nowe części MailerLite sprawdzone na prawdziwym koncie i trzy poprawki rekomendacji (GetResponse i MailerLite).

- **„Wznów regularne wysyłki”**: raport radził to także komuś, kto niedawno zaczął wysyłać newslettery, bo liczył średnią z całego okresu. Teraz nie radzi, gdy w ostatnich 30 dniach wyszły co najmniej dwa.
- **Automat, który już jest, ale nie działa**: raport radził zbudować nowy. Teraz radzi sprawdzić i włączyć ten, który jest na koncie, i podaje jego nazwę.
- **„Seria powitalna wygląda dobrze”**: raport pisał tak również wtedy, gdy nie rozpoznał żadnego maila z treścią. Teraz prosi, żeby przeczytać serię samemu.
- **MailerLite, sprawdzone na prawdziwym koncie**: kształt odpowiedzi o sprzedaży i krokach automatów (same liczby, bez danych osób), zbiorczy wynik kampanii z jedną wersją maila, kod 404 dla automatu, którego nie ma, i kod 422 dla sklepu, którego nie ma.
- **Nadal niesprawdzone na prawdziwym koncie MailerLite**: sprzedaż automatów w sklepie z zamówieniami, wynik kampanii z kilkoma wersjami maila, odpowiedź przy braku uprawnień oraz to, czy przejścia przez kroki obejmują więcej niż ostatnie miesiące. Lista: `docs/BEZPIECZENSTWO-przeglad.md`.
- Testy: `tests/test_v051.py`. `landing/przykladowy-raport-audyt-mailingu.pdf` wygenerowany na nowo (`--pokaz --dni 90`).

## 0.5.0 — 2026-12-29

Dokładniejsze liczby i cztery nowe części raportu. Nadal tylko odczyt i zero danych osobowych.

**Masz raport GetResponse z wersji 0.3.4–0.4.2?** Mógł niesłusznie podawać „bez śledzenia e-commerce” przy mailach, które mają je włączone. Po aktualizacji warto zrobić raport jeszcze raz.

Nowe części MailerLite (sprzedaż i kroki automatów, wynik kampanii z kilkoma wersjami maila) sprawdziliśmy na danych pokazowych i dokumentacji, jeszcze nie na prawdziwym koncie.

- **MailerLite, wynik kampanii**: audyt bierze zbiorczy wynik całej kampanii. Wcześniej brał wynik pierwszej wersji maila, więc przy kilku wersjach (test A/B, wersje językowe) liczby nie obejmowały całej kampanii. Gdy MailerLite nie poda wyniku zbiorczego: przy jednej wersji audyt bierze jej wynik i to zaznacza, przy kilku pisze „brak danych”.
- **„Brak danych” zamiast zera** (GetResponse i MailerLite): gdy API nie poda liczby, raport nie zamienia jej już na 0. Nie pisze też wtedy „nigdy nie wysłany” ani „nikt nie przeszedł” i nie daje z tego powodu rad. Ten sam błąd był w MailerLite (grupy, formularze, automaty, maile, raport sklepu) — też naprawiony.
- **MailerLite, sprzedaż z każdego automatu**: zamówienia, przychód i średnie zamówienie w okresie audytu, osobno dla każdego sklepu. Automat z wyłączonym liczeniem sprzedaży ma „brak danych”, a nie 0.
- **MailerLite, przejścia przez kroki automatów**: ile razy odbiorcy przeszli przez każdy krok i ile osób teraz przy nim czeka (włączone automaty, najwyżej 10 tabel).
- **GetResponse, pop-upy i strony zapisu**: odsłony albo wizyty, zapisy i zapisy na 100 odsłon w okresie audytu. Opublikowane z małą liczbą zapisów trafiają do „Najważniejsze” i do rekomendacji. Pop-up z samym przyciskiem (bez zapisu) nie jest oznaczany jako słaby — ocenia się go po kliknięciach.
- **GetResponse, śledzenie e-commerce**: od wersji 0.3.4 raport mylnie pisał „bez śledzenia e-commerce” przy newsletterach i mailach automatów, które mają je włączone. API podaje ustawienia maila jednym tekstem po przecinku, a audyt go odrzucał. Naprawione i sprawdzone na prawdziwym koncie.
- **GetResponse, klasyczne formularze**: audyt czyta liczby także z pola `statistics`, w którym podaje je dokumentacja, i sam liczy konwersję.
- Brak uprawnień, brak modułu w planie albo awaria nowej części nie przerywa audytu — w raporcie jest „Brak danych” z powodem.
- MailerLite: odstęp między zapytaniami (0,55 s) bez zmian, czyli najwyżej ok. 109 na minutę (limit 120); nowe części sprawdzają najwyżej 100 automatów.
- Prywatność: cztery nowe ścieżki na liście dozwolonych, w sicie i w teście „kanarek”. Sąsiednie ścieżki z danymi osób zablokowane i sprawdzane testem.
- Sprawdzone na prawdziwym koncie GetResponse: pop-upy i strony zapisu. Na prawdziwym koncie nie sprawdziliśmy też, gdzie GetResponse podaje liczby klasycznych formularzy. Lista rzeczy do potwierdzenia: `docs/BEZPIECZENSTWO-przeglad.md`.
- Tryb pokazowy, dokumentacja i testy (`tests/test_v050.py`) uzupełnione; `landing/przykladowy-raport-audyt-mailingu.pdf` wygenerowany na nowo (`--pokaz --dni 90`).

## 0.4.2 — 2026-12-17

Dwie poprawki raportu PDF (GetResponse i MailerLite). Liczby w `porownanie_branzy.json` bez zmian.

- Sekcja „Twój sklep na tle branży”: branża Spożywcze (6 sklepów) pokazywała „typowy sklep: 0” newsletterów tygodniowo. To nie zaokrąglenie: w danych obserwacji z 01–14.12.2026 od czterech z sześciu sklepów spożywczych nie ma żadnego maila, więc połowa sklepów ma 0 i typowy sklep wychodzi 0 (tak samo Biżuteria: cztery z siedmiu). Wszystkie takie sklepy ucichły 26–27.11 — do sprawdzenia przy następnym odświeżeniu danych, czy skan ich nie gubi. Teraz, gdy typowy sklep ma 0 newsletterów, raport pisze zamiast liczby „za mało danych — w tych dniach co najmniej połowa sklepów nie wysłała żadnego newslettera”, nie porównuje słowami („częściej/rzadziej”) i dopisuje jedno zdanie w „Jak liczę”. Pozostałe branże i miary bez zmian (Sport 0,3 zostaje; 0 maili powitalnych w branży Dom i 0% rabatów w Elektronice to prawdziwy zwyczaj sklepów, więc zostają liczbą).
- Koniec raportu PDF: przed stopką drukowało się samo „---” (linia pozioma z pliku .md). `raport_pdf.py` pomija teraz linie poziome Markdown (`---`, `***`, `___`) — plik .md zostaje bez zmian, a sekcja „Dla asystenta AI” nadal kończy się na tej linii.
- Testy `tests/test_v042.py` (kanarki): zero newsletterów → „za mało danych” w obu skillach, inne branże bez zmian, liczby w pliku danych bez zmian, PDF trybu pokazowego bez samotnej kreski i ze stopką.
- `landing/przykladowy-raport-audyt-mailingu.pdf` wygenerowany na nowo (`--pokaz --dni 90`).

## 0.4.1 — 2026-12-15

Odświeżone dane sekcji „Twój sklep na tle branży” (GetResponse i MailerLite): dwa zwykłe tygodnie zamiast Black Weeku.

- `porownanie_branzy.json` (ten sam w obu skillach) z okresu 01.12–14.12.2026: 14 dni, każdy dzień tygodnia dwa razy (wtorek–poniedziałek, bo 30.11 to jeszcze Cyber Monday), bez Black Weeku. Liczą się tylko sklepy zapisane przed 01.12 — 147 sklepów (wcześniej 75 z 21–30.11). Wszystkie sklepy: newsletterów tygodniowo 1 (było 2,1), maili w serii powitalnej 1 (bez zmian), podwójne potwierdzenie 73% (było 79%), newsletterów z rabatem w temacie 25% (było 50%).
- Maile z hasłem Black Friday albo Cyber Monday wysłane w grudniu (przedłużone promocje) zostają w danych, bo okres wyznaczają daty, a takie maile to zwykłe grudniowe zachowanie sklepów.
- Branże z co najmniej 5 sklepami: Biżuteria, Dom, Dzieci, Elektronika, Książki, Moda i obuwie, Podróże, Sport, Spożywcze, Uroda. Nazwy branż jak w porównywarce („Moda i obuwie”; `--branza Moda` nadal trafia w tę branżę). Tryb pokazowy (sklep z herbatą) porównuje teraz z branżą Spożywcze, a przy rabacie w temacie — ze wszystkimi sklepami.
- Pełność: plik wygenerowany po skanie 15.12 18:00, który dozbierał wieczór 14.12 (46 maili zamiast 42 z pierwszego skanu); dni 12–13.12 zebrane 14.12 (nadrobione), liczby maili w normie. Po dozbieraniu 14.12 zmieniła się jedna liczba: Podróże, newsletterów tygodniowo 2,5 zamiast 2.
- `porownywarka/generuj_branze_audytu.py`: nowe `--od` i `--do` (jawny okres, obie daty włącznie) zamiast samego „ostatnie N dni” — okres wybiera się przy odświeżeniu; test `test_jawne_okno_od_do`.
- `landing/przykladowy-raport-audyt-mailingu.pdf` wygenerowany na nowo (`--pokaz --dni 90`).

## Porównywarka: dwa przyciski do darmowego audytu — 2026-12-10

Skill audytu bez zmian, wersja bez zmian. Tylko szablon strony porównywarki.

- `porownywarka/wp/page-porownywarka-newsletterow.twig`: linijka z przyciskiem „Sprawdź swój mailing” pod zdaniem wstępu (link `/audyt-mailingu/?zrodlo=porownywarka-gora`) i ramka z przyciskiem „Zrób darmowy audyt” między blokiem „Black Friday w skrzynce” a tabelą branż (`#audyt-od-srodka`, link `/audyt-mailingu/?zrodlo=porownywarka-srodek`). Te same style co dolna ramka „Pełny audyt mailingu”, która zostaje bez zmian. Ramka nie zależy od bloku Black Friday — jest na stronie także bez niego.

## Niewydane — pliki dla współtwórców

Skill audytu bez zmian, wersja bez zmian. Tylko pliki repozytorium.

- Znaczek wyniku testów („Testy” w GitHub Actions) na górze `README.md` i `README.en.md`, obok gwiazdek.
- `CONTRIBUTING.md` (po polsku) i `CONTRIBUTING.en.md` (skrót po angielsku): jak uruchomić testy, zakaz pobierania i dodawania danych osobowych, oba README w zgodzie, wpis w `CHANGELOG.md` przy każdej zmianie.
- Zgłoszenia na GitHubie: nowy formularz „Pomysł na zmianę”, wyłączone puste zgłoszenia, odnośnik do `SECURITY.md` przy problemach z bezpieczeństwem i do strony narzędzia („Zamów audyt”). Formularz „Błąd w audycie” bez zmian.
- `.github/PULL_REQUEST_TEMPLATE.md`: lista do odhaczenia przed zgłoszeniem zmiany (testy, `CHANGELOG.md`, brak danych osobowych, oba README).
- `AGENTS.md`: opis repozytorium, testów i zasad prywatności dla asystentów AI; `CLAUDE.md` odsyła do niego.

## 0.4.0 — 2026-12-09

Nowa sekcja raportu „Twój sklep na tle branży” (GetResponse i MailerLite). Ta wersja niesie też poprawkę cytatu w raporcie PDF (wpis niżej, PR #19).

- Cztery liczby konta na tle innych polskich sklepów z porównywarki newsletterów: newsletterów tygodniowo, maili w serii powitalnej, podwójne potwierdzenie zapisu (tak/nie i odsetek sklepów), odsetek newsletterów z rabatem w temacie. Same liczby zbiorcze i liczba sklepów — bez nazw sklepów. Definicje: `docs/CONCEPTS.md`, „Twój sklep na tle branży”.
- Branża: nowy parametr `--branza` (Claude ustala ją z nazwy sklepu albo domeny i potwierdza z użytkownikiem). Bez branży, z nieznaną albo z mniej niż 5 sklepami w branży — porównanie ze wszystkimi sklepami, napisane wprost w raporcie.
- Okres danych innych sklepów: ostatnie 10 dni obserwacji (teraz 21–30.11.2026, Black Week — raport to zaznacza); liczą się tylko sklepy zapisane przed pierwszym dniem tego okresu (75 sklepów). Newslettery i rabaty konta liczone z tych samych dni, gdy okres audytu je obejmuje; inaczej z okresu audytu i bez porównania słowami.
- Dane innych sklepów są w repozytorium (`scripts/porownanie_branzy.json`, ten sam w obu skillach), więc sekcja działa offline i w trybie pokazowym (sklep z herbatą = branża Spożywcze, za mało sklepów → wszystkie sklepy). Generator: `porownywarka/generuj_branze_audytu.py`; branża z mniej niż 5 sklepami w ogóle nie trafia do pliku (repo jest publiczne).
- GetResponse: lista kontaktów czyta teraz też ustawienie potwierdzenia zapisu (`optinTypes`, przez sito tylko jako kod). MailerLite: podwójnego potwierdzenia API czytane przez audyt nie podaje — „brak danych”. Bez nowych ścieżek API.
- Przed oddaniem liczby i definicje sprawdził niezależny agent (własny przelicznik z surowych danych: liczby zgodne). Po jego uwagach: do newsletterów innych sklepów nie wchodzą maile typu „inne” (automaty), „rabat w temacie” nie łapie samych cen, a łapie PLN, voucher, „1+1”, „taniej”; seria powitalna konta tylko do 14. dnia; kampanie MailerLite bez daty = „brak danych”; nazwy sklepów dopasowane tylko dokładnie; bez liczby sklepów w małej branży w raporcie.
- Testy: `tests/test_v040.py` (definicje metryk, okres i baza, mała branża, „brak danych”, kanarek danych porównawczych: żadna nazwa sklepu, domena, temat ani adres nie trafia do pliku z danymi ani do raportu), atrapa `optinTypes` w teście kanarek.

## Raport PDF: adnotacja pokazowa bez „> ” — 2026-12-01

Wersja bez zmian — zmiana w `raport_pdf.py` trafi do użytkowników z najbliższą wersją wtyczki (0.4.0).

- `raport_pdf.py` (w obu skillach): cytat Markdown (`> …`) zamienia się w ramkę, zamiast drukować surowe „> ” przed „Raport pokazowy — dane zmyślone”.
- `landing/przykladowy-raport-audyt-mailingu.pdf` wygenerowany na nowo (`--pokaz --dni 90`).
- Test `tests/test_raport_pdf_cytat.py`: cytat w HTML i identyczność `raport_pdf.py` w obu skillach.

## 0.3.11 — 2026-12-09

Przygotowanie do zgłoszenia wtyczki do katalogu pluginów Claude Code. Audyt nadal tylko czyta (GET) i nie pobiera danych osobowych; zakres odczytywanych ścieżek API bez zmian.

- Klucz w konfiguracji wtyczki: `userConfig` w `plugin.json` z polami `getresponse_api_key` i `mailerlite_api_key` (`sensitive: true` — wpisywanie ukryte, Claude Code trzyma wartość w bezpiecznym magazynie systemu). Komendy uruchamiane przez Claude nie dostają tych wartości wprost (dokumentacja: trafiają tylko do haków jako `CLAUDE_PLUGIN_OPTION_<KLUCZ>`), więc nowy hak startu sesji `hooks/klucz_z_konfiguracji.py` zapisuje podany klucz do pliku 0600 w katalogu danych wtyczki (kasowanym przy odinstalowaniu), a do środowiska sesji dopisuje tylko ścieżkę katalogu (`AUDYT_MAILINGU_DANE_WTYCZKI`), nigdy klucz. Puste pole = kopia usuwana. Hak niczego nie wypisuje do rozmowy i nie łączy się z siecią.
- Skrypty szukają klucza w kolejności: konfiguracja wtyczki → zmienna `GETRESPONSE_API_KEY` / `MAILERLITE_API_KEY` → plik `~/.config/audyt-mailingu/<system>.key` (dotychczasowe drogi działają jak wcześniej). SKILL.md obu audytów i `audyt-pomoc`: nowa droga, dozwolone sprawdzenie bez wartości, zakaz czytania kopii klucza. README (PL i EN): opis podania klucza w konfiguracji.
- `homepage` w `plugin.json`: https://marketingkrokpokroku.pl/audyt-mailingu/
- GitHub Actions (`.github/workflows/testy.yml`): przy każdym pushu i PR test „tylko GET”, kanarek i wszystkie testy, bez kluczy API.
- Nowy test `tests/test_tylko_get.py`: kontrola statyczna całego kodu wtyczki (jedyne połączenie to `Request(url, headers=…)` bez treści i bez metody, przez otwieracz bez przekierowań; żadnych innych bibliotek sieciowych), atrapa klienta odrzucająca wszystko poza GET, testy haka i kolejności odczytu klucza. Kanarek sprawdza teraz także, że każde zapytanie pełnego audytu to GET bez treści.

## Strona /audyt-mailingu/ — 2026-12-01 (wdrożone na żywo 01.12, WP 3616)

Skill audytu bez zmian, wersja bez zmian. Zmiany w `landing/index.html`, na żywo w treści strony 3616 i w szablonie `page-audyt-mailingu.twig`; PDF w mediach WP. Przycisk „Zrób audyt za mnie” zastąpiony przez „Zamów audyt”.

- Kalkulator „Ile sprzedaży zostawiasz na stole?”: przychód sklepu, obecny udział maili i suwak celu; wynik = przychód × różnica udziałów w zł/mies. Liczy w przeglądarce, nic nie wysyła. Punkty orientacyjne 12% / 27% / 30% z jawnymi źródłami (blog Klaviyo 9.12.2025, raport Klaviyo za IV kw. 2016) i zastrzeżeniem, że to nie prognoza.
- Dwie ścieżki: „Zamów audyt” (formularz „10 audytów za opinię”) wysoko na stronie, „Zrób sam w Claude Code” przy instrukcji. Formularz używa istniejącego mechanizmu WP (`admin-ajax.php`, `action=mkpk_kontakt`, reCAPTCHA v3, Flamingo + mail tylko na wnowak@autilo.eu), `potrzeba=audyt-mailingu`, `zrodlo=audyt-10-za-opinie`.
- Przykładowy raport PDF (`landing/przykladowy-raport-audyt-mailingu.pdf`, tryb `--pokaz`, sklep z herbatą, dane zmyślone) z linkami „Pobierz przykładowy raport”.
- Sekcja „Co znajduję w kontach sklepów”: 6 liczb z audytów i wdrożeń bez nazw sklepów (do zatwierdzenia).
- Zdarzenia GA4: `kalkulator_uzyty` (tylko cel w %), `pdf_pobrany`, `formularz_wyslany` (po sukcesie serwera), `zrob_sam_klik`.

## Porównywarka: blok „Black Friday w skrzynce” — 2026-11-30

Skill audytu bez zmian, wersja bez zmian.

- `generuj_dane.py`: nowy klucz `black_friday` w JSON-ie (funkcja `black_friday()`): maile z piątku 27.11 od sklepów zapisanych przed tym dniem (bez potwierdzeń zapisu, ten sam mail raz), szczyt godzinowy rano i od 15:00, sklepy z 2+ mailami, „Black…”/„BF” i emoji w tematach, najczęstszy i najwyższy rabat w temacie, 4 branże (warianty urody i mody łączone), porównanie z medianą dni 13–18.11 (na sklepach zapisanych do 12.11) i 21–26.11 (zapisanych do 20.11) — każde okno tylko na sklepach zapisanych przed jego pierwszym dniem, bez powitań, weekend 28–29.11 i 2–3 zdania wniosku. Same liczby — bez nazw sklepów i tematów.
- Szablon: sekcja `#black-friday` pod nagłówkiem strony (6 kafelków, branże, weekend, wnioski, podpis z metodą). Brak klucza w pliku = sekcji nie ma.
- `odswiez.sh`: jeśli plik ma blok, sprawdza go też na żywej stronie (sekcja, liczba maili, liczba sklepów w podpisie).

## 0.3.10 — 2026-11-26

Porównywarka newsletterów: blok „Podwójne potwierdzenie zapisu” i odświeżanie automatem. Skill audytu bez zmian.

- Jedna definicja podwójnego potwierdzenia: `generuj_dane.py` wywołuje `podwojne_potwierdzenie()` z `monitor.py` w katalogu danych (bez monitora generator się zatrzymuje). Ta sama liczba w monitorze, w tabeli branż, we wnioskach i w nowym bloku.
- Poprawiona definicja w monitorze: liczy się prośba o kliknięcie albo podziękowanie ZA POTWIERDZENIE; zwykłe „Dziękujemy za zapisanie się” i „we confirm your subscription” już nie. Dotąd generator brał tylko klasyfikację `typ = potwierdzenie` (liczył też zwykłe powitanie, pomijał sklepy z samym podziękowaniem).
- Nowy blok na stronie: odsetek i „x z y”, branże z kartą (co najmniej 3 sklepy), ile sklepów kusi rabatem w temacie prośby (z przykładami marek), poprzedni pomiar z historii, data aktualizacji. Bez nazw sklepów bez potwierdzenia. Kolumna tabeli: „Potwierdzenie zapisu kliknięciem”.
- `--historia`: pomiar dopisywany do JSON-a (jeden na dzień); „poprzedni pomiar” pokazuje się dopiero, gdy jest wpis z innego dnia.
- `odswiez.sh`: bez interakcji (BatchMode SSH, zmienne z `~/.config/mkpk-porownywarka.env`), po wgraniu sprawdza żywą stronę (HTTP 200 + liczby z pliku), dopiero wtedy zapisuje historię i linijkę w dzienniku odświeżeń. Plik JSON: wersja 3, nowy klucz `podwojne`.

## Strona /audyt-mailingu/ — 2026-11-26

Skill audytu bez zmian, wersja bez zmian.

- `landing/index.html` i strona na żywo (WP 3616): blok „Jak mailują polskie sklepy?” z przyciskiem „Zobacz porównywarkę” (link `/porownywarka-newsletterow/?zrodlo=audyt-mailingu`), między sekcją „Bezpieczeństwo” a „Najczęstsze pytania”. Tylko istniejące style strony.

## 0.3.9 — 2026-11-26

Porównywarka newsletterów sklepów — nowa strona na marketingkrokpokroku.pl (szkic). Skill audytu bez zmian.

- `porownywarka/generuj_dane.py`: jeden plik JSON z liczbami strony z danych obserwacji newsletterów (branże, newsletterów tygodniowo, dni i godziny, udział sprzedaży, słowa w tematach, potwierdzenie zapisu, rabat na powitanie, programy do wysyłki, ciekawostki). Bez tematów, treści i adresów.
- `porownywarka/wp/`: szablon strony (Twig, styl jak /audyt-mailingu/) i mu-plugin z formularzem „Dodaj swój sklep” (zapis we Flamingo + powiadomienie do Wojtka, bez automatycznych maili do zgłaszających).
- `porownywarka/odswiez.sh`: odświeżenie liczb jednym poleceniem. Testy: `tests/test_porownywarka.py`.
- `docs/CONCEPTS.md`: pojęcia „zwykły newsletter”, „newsletterów tygodniowo”, „wynik porównania”.
- Przebudowa strony po uwadze „mało przejrzyste”: jedna tabela porównawcza branż (4 kolumny + wiersz „Wszystkie sklepy” jako punkt odniesienia, kolorem najwyższa i najniższa wartość w kolumnie), po kliknięciu branży karta z 3 zdaniami wniosków, najaktywniejszymi markami, dniami wysyłki i jedną linijką programów; lista sklepów schowana. Ciekawostki: 4 zamiast 8, bez powtórzeń z tabeli. Liczby na stronie: pełne, poniżej 2 z jednym miejscem po przecinku. Sekcja „Jak liczę” ukryta flagą `pokaz_metode` w szablonie. W JSON-ie nowe pola: `tabela`, `wyroznienie`, `wnioski`, `systemy_linia`, `ogolem` (wersja pliku 2). Definicje liczb bez zmian.

## 0.3.8 — 2026-11-25

Tylko dokumentacja — zalecenie GetResponse dotyczące klucza API. Kod i raport bez zmian.

- README (PL i EN), `docs/FAQ-bezpieczenstwo.md`, `docs/FAQ-security.en.md`, `SECURITY.md`, `docs/BEZPIECZENSTWO-przeglad.md`, `docs/CONCEPTS.md`, `skills/audyt-getresponse/SKILL.md`: w GetResponse najbezpieczniej wygenerować klucz z konta osobnego użytkownika z ograniczonym dostępem ([zarządzanie zespołem](https://www.getresponse.pl/pomoc/zarzadzanie-zespolem)) — taki klucz ma tylko uprawnienia tego użytkownika. Rada „osobny klucz na czas audytu, usunięty po nim” zostaje.
- Wprost: GetResponse nie oferuje kluczy tylko do odczytu; skrypt i tak wysyła wyłącznie zapytania odczytu (GET). GetResponse potwierdził (odpowiedź działu pomocy z 25.11.2026), że sposób korzystania z API przez narzędzie jest zgodny z ich zasadami korzystania z API.

## 0.3.7 — 2026-11-23

Tylko dokumentacja — angielskie README przed zgłoszeniem do listy awesome-claude-code. Kod i raport bez zmian.

- Nowe: `README.en.md` (pełne tłumaczenie README) i `docs/FAQ-security.en.md` (tłumaczenie FAQ o bezpieczeństwie). Raport nadal jest po polsku — celowo, dla polskich sklepów; angielskiej wersji raportu na razie nie planujemy.
- `README.md` i `docs/FAQ-bezpieczenstwo.md`: na górze odnośnik do wersji angielskiej (i odwrotnie).
- `docs/awesome-claude-code-zgloszenie.md`: wymagania listy awesome-claude-code i gotowy tekst zgłoszenia (do wysłania ręcznie przez formularz na GitHubie).

## 0.3.6 — 2026-11-23

Dowód, że dane klientów nie trafiają do AI — i tryb bez AI na wierzchu.

- **Test „kanarek”** (`python3 tests/test_kanarek.py -v`, bez klucza i internetu): atrapa API dla każdej dozwolonej ścieżki GetResponse i MailerLite wpisuje w każde pole odpowiedzi zmyślone dane osobowe (e-mail, telefon, IP, imię i nazwisko, adres — w różnych zapisach), także w pola nieużywane. Pełny audyt i PDF: żaden e-mail, telefon ani IP nie pojawia się na ekranie, w raporcie, JSON, HTML, PDF, pliku postępu, pamięci na dysku ani w adresach zapytań. Imię i nazwisko — tylko w nazwach i tematach wpisanych przez właściciela konta (wypisane na końcu testu).
- **Niezależny przegląd** (osobny agent bez kontekstu projektu, tylko kod i SKILL.md): 14 znalezisk, 12 prawdziwych i załatanych albo opisanych, 2 fałszywe — tabela w `docs/BEZPIECZENSTWO-przeglad.md`, sekcja 5.
- Ukrywanie: także numery IP (IPv4, IPv6); telefony w dowolnym podziale na grupy, z nawiasami i numerem kraju; e-maile z „＠”, `%40`, `&#64;`, „[at]”, „at … dot”; także nazwy pól i wynik funkcji w sicie.
- Sito: statystyki przepuszczają tylko liczby i krótkie kody (wcześniej całe); pola słownikowe (status, waluta, platforma, typ, daty) tylko jako kod bez spacji; `contactId` zamówień GetResponse od razu jako „jest / nie ma”.
- Pamięć odpowiedzi: przeterminowane (starsze niż 12 h) usuwane przy każdym uruchomieniu, także z `--bez-pamieci`; sprawdzany właściciel obu katalogów.
- Klucz z niedozwolonym znakiem (nowa linia, spacja) — jedno zdanie po polsku zamiast błędu biblioteki z kluczem w treści.
- SKILL.md: zakaz każdego innego połączenia z GetResponse i MailerLite (konektory, MCP, wtyczki — także bez klucza); klucz zapisuje użytkownik do pliku w drugim terminalu, zmienna środowiskowa tylko w trybie bez AI.
- PDF: gdy Chrome zapisze plik, ale zakończy się kodem błędu (np. w czystym środowisku), skrypt nie zgłasza już porażki.
- README: „Tryb bez AI” (zamiast „Bez Claude Code”) z PDF, zdanie z odnośnikiem na górze „Bezpieczeństwa”, „Jak samemu sprawdzić”. Nowe: `docs/FAQ-bezpieczenstwo.md`. `SECURITY.md`: jak zgłosić problem (prywatne zgłoszenie na GitHubie albo formularz), bez obiecywania terminów.
- Testy: `tests/test_kanarek.py`, `tests/test_v036.py`.

## 0.3.5 — 2026-11-23

MailerLite: wracają liczba zamówień i przychód — bez danych kupujących.

- Audyt MailerLite czyta raport zbiorczy sklepu (`/ecommerce/shops/{id}/reports/stats`) za okres audytu: ile zamówień i jaki przychód sklep przesłał do MailerLite, średnie zamówienie i ile z tego przypisano do maili, osobno kampanie i automaty. Raport sklepu obejmuje najwyżej 365 dni (limit API) — przy dłuższym okresie raport to zaznacza.
- Nowy problem w raporcie: „sklep podłączony, ale 0 zamówień w okresie” (tylko włączony sklep zewnętrzny, nie wewnętrzny sklep MailerLite) z rekomendacją „Napraw przesyłanie zamówień ze sklepu”.
- Prywatność: odpowiedź sprawdzona na żywym koncie — najpierw sama struktura (nazwy pól i typy, bez wartości), w niej żadnych pól o kupujących. Sito przepuszcza z tej odpowiedzi wyłącznie liczby. Pojedynczych zamówień (`/orders`) audyt nadal nie czyta.
- Tryb pokazowy: zmyślone liczby sklepu z herbatą.
- Dokumentacja: SKILL.md (nowy sygnał w tabeli), README („Co sprawdza”, „Bezpieczeństwo”), `docs/BEZPIECZENSTWO-przeglad.md`, `docs/CONCEPTS.md`. Testy: `tests/test_v035.py`.
- Strona (`landing/index.html`): akapit „Bez danych osobowych” i zdanie o kluczach zgodne z README i stroną w WordPressie.

## 0.3.4 — 2026-11-22

Prywatność „nawet przypadkiem”: zero danych osobowych kontaktów i kupujących, tylko statystyki.

- Sito odpowiedzi w obu skryptach: z każdej odpowiedzi API od razu zostają tylko pola potrzebne audytowi, a reszta jest odrzucana, zanim trafi do pamięci na dysku, raportu albo na ekran. Dotyczy to też pól, które GetResponse czy MailerLite dodadzą w przyszłości. Z adresu nadawcy w GetResponse zostaje sama domena.
- Adres e-mail i numer telefonu wpisany w nazwę listy, automatu, formularza albo temat maila jest w raporcie i pliku JSON ukryty („[e-mail ukryty]”, „[telefon ukryty]”).
- Błędy API: skrypt nie czyta i nie wypisuje treści odpowiedzi z błędem; zamiast surowych komunikatów Pythona (traceback) — jedno zdanie po polsku.
- MailerLite: klucz idzie tylko pod `https://connect.mailerlite.com` — dodatkowo sprawdzany protokół i host (także w linkach do kolejnej strony).
- Pamięć odpowiedzi: wyłącza się, gdy katalog tymczasowy należy do innego użytkownika; odpowiedzi zapisane przez starszą wersję też przechodzą przez sito.
- PDF: blokada pobierania czegokolwiek z sieci (Content-Security-Policy) i przeglądarka bez usług w tle.
- SKILL.md (oba audyty i pomoc): „Zasady dla Claude — prywatność i klucz” — żadnych wywołań API poza skryptem, żadnych kontaktów ani danych kupujących nawet na prośbę użytkownika (z wyjaśnieniem dlaczego), zakaz czytania klucza (`env`, `printenv`, pliki konfiguracyjne powłoki, `.env`, plik klucza).
- README: nowa sekcja „Bezpieczeństwo” — klucze dają pełny dostęp do konta, „tylko odczyt” dotyczy skryptu; osobny klucz do audytu i usunięcie go zaraz po nim. MailerLite: uczciwie, że API zwraca zamówienie w całości z danymi kupującego, więc audyt zamówień nie czyta.
- `.gitignore`: także PDF, HTML, pliki postępu i pliki kluczy.
- Nowy dokument `docs/BEZPIECZENSTWO-przeglad.md` i testy `tests/test_v034.py` (fikcyjne dane kupującego doklejone do każdej odpowiedzi nie wychodzą poza skrypt; tryb pokazowy nie dotyka sieci ani klucza).

## 0.3.3 — 2026-11-21

- Duże konta: skill uruchamia audyt od razu w tle i co chwilę czyta plik postępu (`<raport>.postep.txt`); domyślny okres 30 dni (90 na prośbę).
- Wznawianie: pamięć odpowiedzi API w katalogu tymczasowym (12 godzin, prawa tylko dla właściciela, bez danych osobowych) — przerwany audyt uruchomiony ponownie nie zaczyna od zera; `--bez-pamieci` wyłącza.
- Postęp: etapy i liczniki (automaty, maile x/y, newslettery, strony zamówień).
- Klucz bez zamykania Claude Code: zapis do `~/.config/audyt-mailingu/<system>.key` w drugim oknie terminala, z komunikatem „Klucz zapisany (N znaków)”; Claude nie pyta drugi raz o system. README: krok `/login` w świeżym Claude Code.
- Powitanie: ✅ tylko gdy działa na największej liście — jeśli tam jest wyłączone, raport mówi to wprost.
- Formularze bez uprawnień klucza: zwykły komunikat, że ta część jest pominięta i gdzie zobaczyć wyniki.
- MailerLite: dodane `--test-polaczenia` (SKILL.md się do niego odwoływał, a skrypt go nie miał).

## 0.3.2 — 2026-11-21

- Porzucony koszyk i maile po zakupie: zanim raport poleci ich budowę, każe zapytać, czy sklep nie wysyła ich już innym systemem (maile transakcyjne sklepu, wtyczka, osobny serwis) — bez dublowania maili. Uwaga pod listą kontrolną w raporcie GetResponse i MailerLite, zasada w SKILL.md i `docs/CONCEPTS.md`.

## 0.3.1 — 2026-11-21

- Raport pokazowy bez klucza i bez internetu: `--pokaz` w obu skryptach („zrób pokazowy audyt”), zmyślony sklep z herbatą, adnotacja „Raport pokazowy — dane zmyślone”.
- Plik `.md` zawsze obok PDF, na końcu sekcja „Dla asystenta AI” (problemy, zadania `- [ ]` z miejscem w panelu, czego audyt nie sprawdził, kontakt). W PDF ta sekcja jest pomijana.
- PDF: wszystkie adresy WWW i e-mail są klikalnymi linkami.
- Nowy skill `audyt-pomoc`: co zrobić samemu, co zlecić, kontakt bez cen, zgłoszenie błędu bez danych z konta; szablon `.github/ISSUE_TEMPLATE/blad.md`.
- Gwiazdka i opinie: odznaka w README, wątek opinii w Discussions, krótka linijka w stopce raportu.
- Poprawka: słowo „ponown” łapało „Witaj ponownie” i fałszywie oznaczało automat drugiego zakupu jako działający.

## 0.3.0 — 2026-11-21

**Zero danych osobowych**
- Lista dozwolonych ścieżek API w obu skryptach — każda inna ścieżka przerywa audyt (test w `tests/`).
- GetResponse: liczba kontaktów na listach ze statystyk list (`/campaigns/statistics/list-size`) zamiast `/contacts`. Zamówienia tylko z polami `orderId, totalPrice, processedAt, contactId, status` i filtrem daty po stronie API.
- MailerLite: zamówienia nie są już pobierane (API zwraca je z danymi kupującego i nie pozwala ograniczyć pól). Raport mówi, czego bez nich nie widać.

**Nowe w raporcie**
- Seria powitalna: maile, dni, wyniki i klasyfikacja sprzedażowy / wartościowy / mieszany (ocena po słowach i elementach maila (kod, procent, ceny, przyciski) — może się pomylić; reguły jawne w kodzie, powód przy każdym mailu).
- Rekomendacje w kolejności wykonania — tylko do wykrytych problemów; gdy seria jest dobra, raport to mówi.
- Formularze zapisu: wyświetlenia, zapisy, konwersja (GetResponse `/forms` — wymaga uprawnień klucza do formularzy; MailerLite `/forms/{typ}`).
- Zdrowie bazy: przyrost, odpływ, źródła zapisów, powody usunięć (GetResponse); stan grup (MailerLite).
- Dostarczalność (GetResponse): status domeny nadawcy, ostrzeżenia DKIM i DMARC.
- Przychód widziany przez GetResponse (`/statistics/ecommerce/revenue`) i opcjonalne porównanie z danymi sklepu (`--przychod-sklepu`, `--zamowienia-sklepu`).
- `--test-polaczenia` — sprawdza klucz jednym zapytaniem.
- `raport_pdf.py` — raport .md do PDF w kolorach strony audytu, bez dodatkowych pakietów.
- Stopka raportu: „To podstawowy audyt. Chcesz pełny audyt albo wdrożenie poprawek? Napisz do mnie” z linkiem do formularza kontaktu.
- Raport i strona bez żargonu (np. zamiast „heurystyka” — „ocena po słowach i elementach maila, może się pomylić”; „okres audytu” zamiast „okna”).

**Dokumentacja**
- `docs/CONCEPTS.md` — słownik pojęć projektu; `CLAUDE.md` i sekcja „Dla współtwórców” w README: przed zmianą przeczytaj słownik.

**Poprawki**
- MailerLite: dzień maila w automacie liczony po drzewie kroków (kolejność w API nie jest kolejnością w automacie).
- GetResponse: automaty o nazwie roboczej („Szkic…”) włączone i działające są oznaczane.
- Puste listy i sklep bez zamówień nie generują już mylących wierszy w raporcie.

## 0.2.1

- Klucz wysyłany tylko do oficjalnego API, przekierowania odrzucane, SECURITY.md.
