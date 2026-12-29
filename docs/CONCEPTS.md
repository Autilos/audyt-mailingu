# Słownik pojęć audytu e-mail marketingu

Każde hasło znaczy w kodzie, raportach i rozmowie dokładnie to, co tu napisano. Przed zmianą skryptu, raportu albo SKILL.md przeczytaj ten plik. Raport i strona po polsku bez żargonu — pisz tak, jak do właściciela sklepu; jeśli zmieniasz znaczenie pojęcia, zmień je najpierw tutaj.

## Dane i bezpieczeństwo

**Tylko odczyt** — skrypty wysyłają wyłącznie zapytania GET do oficjalnego API. Niczego nie zmieniają, nie wysyłają maili i nie kasują kontaktów.

**Dane osobowe** — skill nigdy nie pobiera danych kontaktów ani kupujących (e-mail, imię, adres, telefon), tylko statystyki, ustawienia i treść maili. Claude ma zakaz wywoływania API poza skryptem i pokazywania takich danych, także na prośbę użytkownika (sekcja „Zasady dla Claude” w SKILL.md). Przegląd wszystkich dróg wycieku: `docs/BEZPIECZENSTWO-przeglad.md`. Pilnuje tego lista dozwolonych ścieżek (`DOZWOLONE_SCIEZKI` w obu skryptach): każda inna ścieżka przerywa audyt, a test w `tests/` sprawdza, że w kodzie nie ma zapytań do `/contacts`, `/subscribers`, `/account` ani do pojedynczych zamówień MailerLite.

**Lista dozwolonych ścieżek** — jawny spis endpointów, które skrypt może wywołać. W GetResponse zamówienia (`/shops/{id}/orders`) są dozwolone tylko z polami `orderId, totalPrice, processedAt, contactId, status`. W MailerLite pojedynczych zamówień nie ma na liście; dozwolone są tylko raporty zbiorcze: sklepu (`/ecommerce/shops/{id}/reports/stats`), sprzedaży automatu (`/automations/{id}/monthly-totals/ecommerce`) i kroków automatu (`/automations/{id}/steps/run-counts`) — same liczby. Sąsiednie ścieżki z danymi osób (`/automations/{id}/activity/…/subscribers`, `/automations/{id}/order-activity`) są zablokowane. Nową ścieżkę dodaje się dopiero po sprawdzeniu na żywym API, że odpowiedź nie zawiera danych osobowych.

**Klucz API** — klucz albo token użytkownika, czytany wyłącznie (w tej kolejności) z konfiguracji wtyczki Claude Code (pole `sensitive` w `userConfig`; hak startu sesji kopiuje je do pliku 0600 `<system>.key` w katalogu danych wtyczki i podaje skryptom tylko ścieżkę tego katalogu w zmiennej `AUDYT_MAILINGU_DANE_WTYCZKI`), ze zmiennej środowiskowej albo z pliku `~/.config/audyt-mailingu/<system>.key` i wysyłany tylko do oficjalnego adresu API (https, właściwy host; przekierowania i linki do innych hostów są odrzucane). Klucze GetResponse i MailerLite dają pełny dostęp do konta (panele nie mają kluczy tylko do odczytu) — „tylko odczyt” dotyczy skryptu. Zalecamy osobny klucz do audytu, usunięty zaraz po nim; w GetResponse najlepiej wygenerowany z konta osobnego użytkownika z ograniczonym dostępem (klucz ma uprawnienia tego użytkownika).

**Sito odpowiedzi** — `WZORY_ODPOWIEDZI` w obu skryptach i `wspolne.przytnij`: z każdej odpowiedzi API od razu po odebraniu zostają wyłącznie pola potrzebne audytowi; reszta (np. adres nadawcy, dane dostępowe sklepu, pola dodane przez dostawcę w przyszłości) jest odrzucana, zanim cokolwiek trafi do pamięci na dysku, raportu albo na ekran. Ścieżka bez wzoru = pusta odpowiedź. Całe odpowiedzi przechodzą tylko przy statystykach (`CALOSC`), i to wyłącznie liczby oraz krótkie kody (od v0.3.6). W raporcie sklepu MailerLite sito przepuszcza wyłącznie liczby. Tekst swobodny (`True` we wzorze) zostaje tylko w nazwach i tematach wpisanych przez właściciela konta; pola słownikowe (status, waluta, platforma, typ, daty, identyfikatory) przechodzą jako **kod** (`wspolne.KOD`): krótki napis bez spacji — zdanie, nazwisko czy adres odpadają. `contactId` zamówienia GetResponse zamienia się od razu na „jest / nie ma”.

**Maskowanie** — `wspolne.maskuj`: adres e-mail, numer telefonu albo numer IP wpisany w nazwę listy, automatu, formularza czy temat maila jest zamieniany na „[e-mail ukryty]” / „[telefon ukryty]” / „[IP ukryty]” już w sicie (także wynik funkcji we wzorze i nazwy pól) i jeszcze raz przed zapisem raportu i JSON. Tekst jest najpierw sprowadzany do zwykłych znaków (NFKC). E-mail: też `%40`, `&#64;`, „[at]”, „at … dot”. Telefon: 9–13 cyfr w dowolnym podziale na grupy; daty nie. IP: IPv4 i IPv6.

**Test kanarek** — `tests/test_kanarek.py`: dowód szczelności. Atrapa API dla każdej dozwolonej ścieżki wpisuje w każde pole unikalne zmyślone dane osobowe; pełny audyt i PDF nie mogą ich pokazać nigdzie (ekran, raport, JSON, HTML, PDF, plik postępu, pamięć). Nowa ścieżka w `DOZWOLONE_SCIEZKI` = najpierw atrapa w tym teście (inaczej test nie przejdzie). Imię i nazwisko mogą przejść tylko w polach z `GRANICA_NAZW`.

**Treść odpowiedzi z błędem** — przy błędzie API skrypt nie czyta i nie wypisuje treści odpowiedzi (mogłaby zawierać dane), tylko kod błędu i ścieżkę; nie ma też surowych tracebacków z połączeniem.

## Okno i liczby

**Brak danych** — API nie podało liczby (pola nie ma, jest puste albo nie jest liczbą) albo nie dało dostępu do tej części konta. W kodzie `None` (`wspolne.liczba_albo_brak`), w raporcie „brak danych”. **To nie jest zero**: przy braku danych raport nie pisze „nigdy nie wysłany” ani „nikt nie przeszedł”, nie liczy średnich i nie daje rady. Zero znaczy, że API podało 0 albo — przy wynikach maila w GetResponse — pustą listę: tak odpowiada dla maila, który nigdy nie wyszedł. „—” znaczy, że nie ma z czego liczyć (np. odsetek kliknięć przy 0 wysłanych).

**Część dodatkowa** — część raportu, bez której audyt jest nadal pełnoprawny: sprzedaż i kroki automatów (MailerLite), pop-upy i strony zapisu (GetResponse). Brak uprawnień, brak modułu w planie albo awaria tej części kończy się wpisem „Brak danych” z powodem (`wspolne.BrakDodatku`), a nie przerwaniem audytu.

**Okres audytu** — liczba dni wstecz od dnia uruchomienia (`--dni`, domyślnie 30), w którym liczone są newslettery, zamówienia i zdrowie bazy. Wyniki maili z automatów i formularzy obejmują całe ich życie, nie tylko ten okres. Pop-upy i strony zapisu GetResponse oraz sprzedaż automatów MailerLite są liczone z okresu audytu.

**Otwarcia bez botów** — tylko w GetResponse: pole `uniqueHumanOpened` (i `uniqueHumanClicked`), z którego GetResponse odsiewa automatyczne otwarcia, np. Apple Mail. MailerLite podaje otwarcia surowe, dlatego tam oceniamy maile po kliknięciach.

**Próg praktyczny** — orientacyjna granica, od której raport oznacza problem: wypisy powyżej 0,5%, kliknięcia poniżej 0,5%, odbicia powyżej 2%, ocena dopiero od 200 wysyłek. To sygnał do sprawdzenia, nie norma branżowa.

**Skarga na spam — próg 0,3%** — Google wymaga od nadawców masowych, żeby odsetek skarg był poniżej 0,3%, i zaleca poniżej 0,1% (wytyczne dla nadawców Gmaila, „Email sender guidelines”, Google, 2024). Raport oznacza 0,3% i więcej jako przekroczenie, a powyżej 0,1% jako ostrzeżenie.

**Wynik kampanii MailerLite** — zbiorczy wynik całej kampanii (`stats` kampanii), także gdy ma kilka wersji maila (test A/B, wersje językowe). Gdy MailerLite go nie poda: kampania z jedną wersją dostaje wynik tej wersji (raport to zaznacza), a z kilkoma — „brak danych”, bo wynik jednej wersji nie jest wynikiem kampanii. W JSON: `zrodlo_wyniku` („kampania”, „jedyny mail”, „brak”).

## Automaty

**Automat działa** — automat jest włączony **i** ktoś przez niego przechodzi (zakończyli albo są w trakcie, w MailerLite także wysłane maile). Włączony automat, przez który nikt nie przeszedł, to „włączony, ale nikt nie przechodzi” — zwykle zły warunek startu.

**Przejścia przez kroki** (MailerLite) — ile razy odbiorcy przeszli przez dany krok automatu i ile osób teraz przy nim czeka. To przejścia, nie osoby: ta sama osoba może przejść automat kilka razy. Kolejność kroków liczona po drzewie `parent_id`. Dużo osób przy kroku „czekanie” jest normalne. Za jaki okres MailerLite liczy przejścia, dokumentacja nie mówi; na żywym koncie (automaty młodsze niż 90 dni) liczba przejść przez krok z mailem była równa liczbie wszystkich wysłanych maili. Dłużej działających automatów nie sprawdzono.

**Lista kontrolna automatów** — pięć–sześć automatów, które powinien mieć sklep: powitanie, porzucony koszyk, po zakupie, porzucone przeglądanie (tylko GetResponse), drugi zakup, reaktywacja. W GetResponse rozpoznawane po nazwie (API nie pokazuje wyzwalaczy), więc „nie znaleziono” znaczy „sprawdź w panelu”, a nie „na pewno brak”.

**Automat wysyłany przez sklep** — porzucony koszyk i maile po zakupie może wysyłać sam sklep albo osobny serwis (maile transakcyjne, wtyczka). Wtedy brak takiego automatu w systemie mailowym nie jest problemem, a jego budowa dublowałaby maile — rekomendacja najpierw o to pyta.

**Seria powitalna** — maile wysyłane nowej osobie po zapisie: w GetResponse klasyczne autorespondery (grupowane po liście, z dniem cyklu) oraz maile z automatów o nazwie lub temacie powitalnym; w MailerLite automat rozpoznany jako powitanie, z dniem liczonym po drzewie kroków. Oceniane są maile, które realnie wychodzą; mail włączony, ale nigdy niewysłany, nie poprawia oceny serii.

**Mail sprzedażowy / wartościowy / mieszany** — ocena po słowach i elementach maila, z tematu i treści (`seria_powitalna.py`); może się pomylić: sprzedażowy ma sygnały oferty (kod, procent, kwota, „kup”, „zamów”, link do produktu lub koszyka), wartościowy ma treść bez oferty (poradnik, historia marki, opinie, dłuższy tekst), mieszany ma jedno i drugie. Stopka jest odcinana; mail z samych obrazków wychodzi jako „nieokreślony”. W raporcie zawsze piszemy, że to ocena po słowach i elementach maila, która może się pomylić — bez słowa „heurystyka”.

## Sklep i sprzedaż

**Zamówienie bez kontaktu** — zamówienie w GetResponse bez przypisanego kontaktu (`contactId`). Nie musi być błędem: zwykle to klient bez zgody na maile. W raporcie to „do sprawdzenia” na kilku zamówieniach z zaznaczoną zgodą, a nie wniosek.

**Sklep bez zamówień** — sklep jest podłączony, ale API nie zwraca zamówień z okresu audytu (w MailerLite: raport zbiorczy sklepu pokazuje 0 zamówień; dotyczy tylko włączonego sklepu zewnętrznego, nie wewnętrznego sklepu MailerLite). Jeśli sklep w tym czasie sprzedawał, integracja najpewniej nie przesyła zamówień; potwierdza to dopiero porównanie z danymi sklepu.

**Przychód z `/statistics/ecommerce/revenue`** — przychód przypisany do maili (zakup po kliknięciu w mail), a nie cały przychód sklepu. Do porównania ze sklepem służy suma zamówień z `/shops/{id}/orders` i opcjonalne `--przychod-sklepu` / `--zamowienia-sklepu`.

**Raport sprzedaży sklepu MailerLite** — `/ecommerce/shops/{id}/reports/stats` za okres audytu (najwyżej 365 dni, limit API): liczba zamówień i przychód, które sklep przesłał do MailerLite, oraz ile z nich przypisano do maili — osobno kampanie i automaty (zakup po kliknięciu w mail, w czasie przypisania z ustawień e-commerce). Brak raportu = „nieznane”, nie „0”.

**Sprzedaż automatu MailerLite** — zamówienia i przychód przypisane do maili jednego automatu w okresie audytu (te same daty co raport sprzedaży sklepu), osobno dla każdego podłączonego, włączonego sklepu. Automat z wyłączonym liczeniem sprzedaży i zerem zamówień = „brak danych”: MailerLite zwraca wtedy zera, choć niczego nie mierzył.

**Śledzenie e-commerce** — ustawienie w wiadomości (GetResponse) albo ustawienie liczenia sprzedaży (MailerLite). Bez niej sprzedaż z danego maila najpewniej nie jest przypisywana.

## Baza i dostarczalność

**Pop-upy i strony zapisu** (GetResponse) — wyniki z listy pop-upów (`/popups`) i stron docelowych (`/lps`) za okres audytu. „Zapisy na 100 wyświetleń” i „na 100 wizyt” liczymy sami z podanych liczb. „Mało zapisów” = poniżej 1 na 100 przy co najmniej 200 odsłonach lub wizytach (jak przy formularzach), tylko dla opublikowanych. **Pop-up z samym przyciskiem** (zero zapisów, ale są kliknięcia) nie zbiera zapisów, więc nie dostaje tej uwagi — ocenia się go po kliknięciach. W pop-upach z zapisem GetResponse podaje 0 kliknięć, dlatego raport pokazuje tam „—”.

**Zdrowie bazy** — w GetResponse przyrost i odpływ kontaktów w okresie audytu (`/campaigns/statistics/list-size`), źródła zapisów (`/subscriptions`) i powody usunięć (`/removals`); w MailerLite tylko stan grup na dziś (aktywni, wypisani, odbicia, spam), bo API nie daje historii.

**Adres nadawcy** — dane firmy, nie klientów. W GetResponse raport pokazuje tylko domenę, status domeny oraz ostrzeżenia DKIM i DMARC (`/from-fields`); adres w darmowej poczcie (np. gmail.com) dostaje osobną radę, bo nie da się go uwierzytelnić.

## Raport

**Rekomendacja** — konkretna rada tylko do wykrytego problemu, ułożona w kolejności: dane, dostarczalność, automaty (`rekomendacje.py`). Bez obietnic wzrostu w procentach i bez czasu wdrożenia; gdy seria powitalna jest dobra, raport mówi, że jest dobra, a gdy nie rozpoznał w niej maila z treścią — że nie umiał jej ocenić. „Wznów regularne wysyłki” tylko wtedy, gdy w ostatnich 30 dniach wyszedł najwyżej jeden newsletter. Automat, który jest, ale nie działa: rada, żeby go sprawdzić i włączyć, a nie budować nowy.

**Twój sklep na tle branży** — sekcja raportu (`porownanie_branzy.py`, identyczny w obu skillach): cztery liczby konta na tle sklepów z porównywarki newsletterów. Dane innych sklepów są w `porownanie_branzy.json` obok skryptu (wersjonowany, ten sam w obu skillach; generator `porownywarka/generuj_branze_audytu.py`), więc sekcja działa offline i w trybie pokazowym. W pliku są wyłącznie liczby zbiorcze na branżę i liczba sklepów — bez nazw sklepów, domen, tematów i adresów. Repozytorium jest publiczne, więc branża z mniej niż 5 sklepami w ogóle nie trafia do pliku (ani nazwa, ani liczba), a liczba z mniej niż 5 sklepów w branży — też nie (pojedynczy sklep byłby widoczny). Plik odświeżamy przy wydaniu wersji, nie codziennie. Branża: `--branza` (Claude ustala ją z nazwy sklepu albo domeny i potwierdza z użytkownikiem); brak, nieznana albo w branży mniej niż 5 sklepów = porównanie ze wszystkimi sklepami, napisane wprost. Czego nie da się policzyć z API, jest „brak danych”, bez zgadywania. Raport podaje okres danych innych sklepów i zaznacza, że liczby konta są z okresu audytu.

- **Okres danych porównywarki i baza** — okres wybrany przy odświeżeniu pliku (`--od`/`--do` w generatorze; bez nich ostatnie 10 dni danych): pełne tygodnie, czyli każdy dzień tygodnia tyle samo razy, bez Black Weeku i bez dnia, którego skan nie zebrał w całości. Teraz 01.12–14.12.2026 (14 dni, wtorek–poniedziałek, bo 30.11 to jeszcze Cyber Monday). Liczą się tylko sklepy zapisane do newslettera **przed** pierwszym dniem tego okresu, które przysłały choć jeden mail. Sklep zapisany w trakcie okresu zaniżałby częstotliwość (obserwowany krócej) i zawyżałby serię powitalną; ta sama baza dla wszystkich czterech liczb.
- **Typowy sklep** — mediana sklepów z bazy (w raporcie: „połowa sklepów ma mniej, połowa więcej”, bez słowa „mediana”).
- **Te same dni** — gdy okres audytu obejmuje okres danych innych sklepów, newslettery i rabaty konta liczymy z tych samych dni. Inaczej z okresu audytu i bez porównania słowami („częściej/rzadziej”), bo to inne dni (np. Black Week u innych, zwykły tydzień u Ciebie).
- **Newsletterów tygodniowo** — konto: newslettery (GetResponse) albo kampanie (MailerLite) wysłane w tych dniach / liczba dni × 7; kampania MailerLite bez daty w API = „brak danych”. Inne sklepy: newslettery w okresie danych / liczba dni okresu × 7, bez maili startowych **i bez typu „inne”** (wypis, maile po wizycie, transakcyjne — konto liczy tylko kampanie), czyli węziej niż „zwykły newsletter” na stronie porównywarki; sklep, który nic nie wysłał, liczy się jako 0. Gdy typowy sklep wychodzi 0 (co najmniej połowa sklepów w grupie nic w tych dniach nie wysłała — np. Spożywcze i Biżuteria w danych 01–14.12.2026), raport zamiast „typowy sklep: 0” pisze „za mało danych” i nie porównuje słowami; liczba w pliku danych się nie zmienia. Dotyczy tylko tej miary: 0 maili powitalnych albo 0% rabatów to prawdziwy zwyczaj sklepów.
- **Maili w serii powitalnej** — konto: maile serii powitalnej (tej z największą liczbą wysłanych), które są włączone, naprawdę wyszły i wychodzą w pierwszych 14 dniach po zapisie (albo dzień jest nieznany) — późniejszy autoresponder to już nie powitanie; nie znaleziono serii = „brak danych”. Inne sklepy: maile powitalne i przypomnienia kodu powitalnego (`typ` z klasyfikacji), bez prośby o potwierdzenie zapisu; sklep bez powitania = 0.
- **Podwójne potwierdzenie zapisu (konto)** — GetResponse: ustawienie `optinTypes.webform` największej listy (zapis przez formularze; `double` = tak, `single` = nie, brak pola = „brak danych”); pole przechodzi przez sito wyłącznie jako kod. MailerLite: zawsze „brak danych” — API, które czyta audyt, tego ustawienia nie podaje. Inne sklepy: odsetek bazy z podwójnym potwierdzeniem według `podwojne_potwierdzenie()` z `monitor.py` (ta sama definicja co na stronie porównywarki, inna baza sklepów, więc odsetek może się różnić od strony); sklep bez prośby o kliknięcie ani podziękowania za potwierdzenie liczy się jako „bez”. Konto to ustawienie, inne sklepy to obserwacja maili — raport to mówi.
- **Rabat w temacie** — `rabat_w_temacie()`: w temacie słowo rabat, zniżka, kupon, voucher, kod albo „taniej”, procent, „1+1”, albo kwota podana jako obniżka („−50 zł”, „50 zł taniej”, „odbierz 15 PLN”). Sama cena („od 199 zł”, „0 zł za wysyłkę”) się nie liczy. Konto: odsetek newsletterów z tych samych dni (od 3 newsletterów, mniej = „brak danych”). Inne sklepy: odsetek zwykłych newsletterów sklepu w okresie danych, typowy sklep spośród sklepów z co najmniej 3 newsletterami. Ta sama funkcja liczy konto i inne sklepy.
- **Porównanie słowami** — newslettery: rzadziej poniżej 0,75, częściej powyżej 1,33 wartości typowego sklepu; rabat: różnica ponad 10 punktów procentowych; seria: mniej / więcej / tyle samo maili. Raport mówi „jak robią inni”, nie „jak trzeba”.

**Pewne / do sprawdzenia** — pewne jest to, co API podaje wprost albo co potwierdza niezależne źródło (np. dane sklepu). „Do sprawdzenia” to interpretacja, której API nie rozstrzyga (przyczyna braku kontaktu, klasyfikacja maili, brak automatu „nie znaleziono po nazwie”).

## Porównywarka newsletterów (strona /porownywarka-newsletterow/)

**Zwykły newsletter** — mail ze skrzynki obserwacyjnej, który nie jest potwierdzeniem zapisu, powitaniem ani przypomnieniem kodu powitalnego. Tylko z takich maili liczymy częstotliwość, dni, godziny, udział sprzedaży i słowa w tematach — maile startowe przychodzą wszystkie w dniu zapisu i zafałszowałyby rozkład.

**Newsletterów tygodniowo** — zwykłe newslettery sklepu podzielone przez liczbę dni obserwacji (od zapisu do końca danych) razy 7; tylko sklepy obserwowane co najmniej 7 dni. „Typowy sklep” na stronie = mediana.

**Tabela porównawcza** — cztery liczby na branżę: maili w tygodniu (typowy sklep), ile to oferty i rabaty (%), ile sklepów ma podwójne potwierdzenie zapisu, ile sklepów z mailem powitalnym daje w nim rabat. Wiersz „Wszystkie sklepy” to punkt odniesienia. Kolorem najwyższa i najniższa wartość w kolumnie, porównana po zaokrągleniu (remisy razem); bez branż z małą liczbą maili i bez „x z y” przy y < 3. Na stronie liczby pełne, poniżej 2 z jednym miejscem po przecinku.

**Podwójne potwierdzenie zapisu** — sklep po zapisie każe kliknąć w link w mailu, zanim zacznie wysyłać newsletter. Liczy się prośba o kliknięcie albo podziękowanie za potwierdzenie (prośba przyszła przed startem zbierania); zwykłe „Dziękujemy za zapisanie się” nie. Jedna definicja: `podwojne_potwierdzenie()` w `monitor.py` przy danych obserwacji — z niej korzysta też strona (tabela, wnioski i blok). Mianownik: sklepy, od których przyszedł choć jeden mail. „Z rabatem w temacie” = rabat, %, kwota albo kupon w temacie prośby. „Poprzedni pomiar” = ostatni wpis historii z innego dnia.

**Wnioski branży** — trzy zdania porównujące branżę z wszystkimi sklepami (rzadziej/częściej: poniżej 0,75 albo powyżej 1,33 typowej wartości ogółu; oferty: różnica ponad 5 punktów procentowych). Nie wprowadzają nowych liczb — wszystko jest w tabeli.

**Wynik porównania** — mail z liczbami newslettera zgłoszonego sklepu na tle branży, wysyłany ręcznie przez Wojtka po około 14 dniach obserwacji. Formularz nie wysyła nic automatycznie do zgłaszającego.

