# Dane testowe

Małe, ręcznie przygotowane pliki. Polecenia uruchamiaj z katalogu projektu.

| Plik | Co sprawdza | Polecenie | Oczekiwany wynik |
|---|---|---|---|
| `housing_comma.csv` | separator „,”; 1 pełny duplikat, 2 braki liczbowe (`total_bedrooms`), 1 brak tekstowy (`ocean_proximity`), wiek `-5` poza zakresem, dochód `95.0` jako outlier | `python -m datastudio.pipeline samples/housing_comma.csv --range housing_median_age:0:100 --outlier-columns median_income` | 14 → 13 rekordów; 1 duplikat usunięty; 1 wartość poza zakresem zamieniona na brak; braki uzupełnione (3 medianą, 1 dominantą); 1 outlier oznaczony w kolumnie `median_income_outlier` |
| `housing_semicolon.csv` | te same dane z separatorem „;” | `python -m datastudio.pipeline samples/housing_semicolon.csv` | 10 kolumn, wynik jak wyżej (bez reguły zakresu i oznaczania outlierów) |
| `housing_comma.csv` (wykresy) | wykresy przed/po i korelacja | `python -m datastudio.pipeline samples/housing_comma.csv --chart histogram:median_income --chart bar:ocean_proximity --chart correlation` | w `output/charts/` 3 pliki PNG, każdy z dwoma panelami (przed: 14 rekordów, po: 13); w `report.txt` sekcja „Najsilniejsze korelacje” z uwagą o przyczynowości |
| `housing_comma.csv` (błędny wykres) | kolumna tekstowa w histogramie | `python -m datastudio.pipeline samples/housing_comma.csv --chart histogram:ocean_proximity` | `Błąd: Kolumna ocean_proximity nie jest liczbowa...`, kod wyjścia 1, brak plików wynikowych |
| `housing_teacher_format.csv` | układ kolumn zbioru od prowadzącej (bez kolumny tekstowej); 1 pełny duplikat, `brak` w `MedInc` i `?` w `Population`, pusty `HouseAge`, wiek `-5`, szerokość geograficzna `95` | `python -m datastudio.pipeline samples/housing_teacher_format.csv --range HouseAge:0:100 --range Latitude:32:42 --bin MedInc:3 --chart bar:MedInc_bin:MedHouseVal` | 13 → 12 rekordów; `MedInc` i `Population` wczytane jako liczby (po 1 wpisie tekstowym zamienionym na brak); 2 wartości spoza zakresu zamienione na brak; wszystkie braki uzupełnione medianą; nowa kolumna `MedInc_bin` z 3 przedziałami; wykres słupkowy w `output/charts/` |
| `broken_row.csv` | wiersz z nadmiarowym polem | `python -m datastudio.pipeline samples/broken_row.csv` | `Błąd: Wadliwy wiersz...` z numerem wiersza, kod wyjścia 1, brak plików wynikowych |
| `header_only.csv` | sam nagłówek, bez danych | `python -m datastudio.pipeline samples/header_only.csv` | `Błąd: Plik nie zawiera rekordów...`, kod wyjścia 1 |

Wyniki (`cleaned.csv`, `report.txt`, `audit_log.csv`, `charts/`) trafiają do katalogu `output/`.

## Test ręczny GUI

Uruchom `python -m datastudio` i wykonaj kroki po kolei. Część z nich sprawdza też automatycznie
`tests/test_gui.py` (okna wyboru plików są tam zastępowane odpowiedziami – kroki 16 i 19–22 sprawdzają
prawdziwe okna Windows). Przed testem usuń stare wyniki: `Remove-Item -Recurse output`, a potem utwórz
pusty katalog: `New-Item -ItemType Directory output`.

| # | Krok | Oczekiwany wynik |
|---|---|---|
| 1 | Otwórz `broken_row.csv` | komunikat „Wadliwy wiersz…” ze wskazówką; okno działa dalej |
| 2 | Otwórz `header_only.csv` | komunikat „Plik nie zawiera rekordów…”; okno działa dalej |
| 3 | Otwórz `housing_comma.csv` | Podgląd: 14 rekordów; Profil: 1 pełny duplikat, braki w `total_bedrooms` i `ocean_proximity`; pasek stanu z nazwą pliku |
| 4 | Otwórz `broken_row.csv` jeszcze raz | komunikat błędu; nadal widać dane z `housing_comma.csv` |
| 5 | Czyszczenie → Reguła zakresu: `housing_median_age`, 0–100, **Sprawdź** | „Poza zakresem: 1 rekordów. Dane nie zostały zmienione.”; ślad zmian pusty |
| 6 | Minimum = `abc`, **Zastosuj** | komunikat „Minimum nie jest liczbą: abc” ze wskazówką; dane bez zmian |
| 7 | Minimum = `0`, **Zastosuj** | w śladzie zmian „Reguła zakresu”, dotknięte: 1; pasek stanu: operacje: 1 |
| 8 | Usuń pełne duplikaty | rekordy 14 → 13; Profil: pełne duplikaty 0 |
| 9 | Wykres → Histogram | lista osi X bez `ocean_proximity`; w „Kolumny niedostępne” powód odrzucenia; oś Y wyłączona |
| 10 | Wykres punktowy, **Sprawdź wybór** | różne kolumny na osiach, „parametry poprawne” |
| 11 | **Przywróć dane surowe** | 14 rekordów; w śladzie zmian „Przywrócenie danych surowych” |
| 12 | Otwórz `housing_teacher_format.csv` | listy kolumn w zakładkach Czyszczenie i Wykres zmieniają się na nowe kolumny; w „Tekst w kolumnie liczbowej” są `MedInc` i `Population` |
| 13 | Wykres słupkowy, **Rysuj** | lista osi X pusta (liczby zapisane jako tekst nie są kategoriami); komunikat „Nie wybrano kolumny dla osi X” ze wskazówką „Wybierz kolumnę typu: kategoria”; wykres się nie pojawia |
| 14 | Zamień błędne wpisy na braki w `MedInc`, potem Przedziały: `MedInc`, 3 | w liście osi X wykresu słupkowego pojawia się `MedInc_bin` |
| 15 | Wykres słupkowy: X = `MedInc_bin`, Y = `MedHouseVal`, **Rysuj** | wykres w oknie: tytuł „Średnia MedHouseVal według MedInc_bin”, opisy obu osi; pod przyciskami „Narysowano: …, aktualne dane.” |
| 16 | **Zapisz wykres…** – zapisz jako `.png`, potem drugi raz jako `.svg` | okno zapisu otwiera się w `output/` z nazwą `bar_MedInc_bin_MedHouseVal.png`; pasek stanu „zapisano wykres”; oba pliki otwierają się (PNG w przeglądarce zdjęć, SVG w przeglądarce internetowej) |
| 17 | Czyszczenie → **Usuń pełne duplikaty**, wróć do zakładki Wykres | wykres zniknął, komunikat „Dane zmieniły się po narysowaniu wykresu…”; **Zapisz wykres…** nieaktywny |
| 18 | Zaznacz „Przed i po czyszczeniu”, **Rysuj** | dwa panele: „przed czyszczeniem, rekordy: 13” i „po czyszczeniu, rekordy: 12”, te same przedziały na osi X |
| 19 | **Zapisz CSV…** – najpierw **Anuluj**, potem zapisz jako `output/cleaned.csv` | po Anuluj nic się nie dzieje (bez komunikatu); po zapisie pasek stanu „zapisano dane: cleaned.csv” |
| 20 | **Zapisz raport…**, wybierz folder `output` | powstają `report.txt` i `audit_log.csv`; w raporcie operacje z kroków 14 i 17 (tekst w kolumnie liczbowej, przedziały, duplikaty) |
| 21 | **Zapisz raport…** jeszcze raz do `output`, odpowiedz **Nie** | pytanie „…są już pliki: report.txt, audit_log.csv. Zastąpić je?”; po „Nie” pliki bez zmian |
| 22 | Otwórz `output/cleaned.csv` w Excelu, w aplikacji **Zapisz CSV…** na ten sam plik (potwierdź zastąpienie) | komunikat „Nie można zapisać pliku…” ze wskazówką o zamknięciu pliku; okno działa dalej. Zamknij Excel |
| 23 | Czyszczenie → Reguła zakresu: `HouseAge`, minimum 5, maksimum 5, działanie „przytnij do granicy”, **Zastosuj**; potem Wykres → Histogram | `HouseAge` nie ma na liście osi X; w „Kolumny niedostępne”: „Kolumna HouseAge jest stała (jedyna wartość: 5.0) – wykres nic nie pokaże” |
| 24 | **Otwórz CSV…** → `output/cleaned.csv` | 12 rekordów; Profil: `MedInc` typu liczbowego; `MedInc_bin` dostępna jako kategoria na osi X wykresu słupkowego |
