# Studio jakości i wizualizacji danych

Projekt 2 – Programowanie V. Aplikacja desktopowa (Python 3 + Tkinter/ttk), która prowadzi użytkownika
od wczytania pliku CSV przez diagnozę i czyszczenie danych do wizualizacji i eksportu wyników.

Repozytorium (historia zmian): https://github.com/OstapHarandzha/data-quality-studio

> **Status:** wersja końcowa (Lab 9). Aplikacja okienkowa prowadzi od wczytania CSV przez profil
> i czyszczenie ze śladem zmian i resetem do wykresu w oknie (także przed/po) i zapisu oczyszczonego
> CSV, raportu zmian oraz wykresów PNG/PDF/SVG. Te same operacje wykonuje bez okna pipeline z wiersza
> poleceń. Wyniki dla zbioru referencyjnego: [`wyniki/`](wyniki/README.md); raport testów:
> [`TESTY.md`](TESTY.md).

## Wymagania

- Python 3.10+ (testowane na 3.13, Windows) z modułem Tkinter
- Biblioteki z `requirements.txt`: `pandas`, `matplotlib`, `seaborn`, `pytest`

## Instalacja

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Uruchomienie – aplikacja okienkowa

```powershell
python -m datastudio
```

Opcjonalnie od razu z plikiem: `python -m datastudio california_housing_projekt2.csv`.

| Element | Co robi |
|---|---|
| **Otwórz CSV…** | wybór pliku; błędny plik pokazuje komunikat ze wskazówką, a wcześniej wczytane dane zostają |
| **Przywróć dane surowe** | wraca do danych z pliku bez ponownego wczytywania (operacja trafia do śladu zmian) |
| **Zapisz CSV…** | zapis aktualnych (oczyszczonych) danych do CSV (UTF-8 z BOM – plik otwiera się w Excelu i można go ponownie wczytać) |
| **Zapisz raport…** | zapis `report.txt` (profil przed/po, wykryte problemy, operacje) i `audit_log.csv` (ślad zmian) do wybranego folderu; przed zastąpieniem istniejących plików aplikacja pyta o zgodę |
| zakładka **Podgląd** | pierwsze 200 rekordów aktualnych danych |
| zakładka **Profil** | rozmiar, typy, braki (liczba i %), pełne duplikaty, unikalne wartości, statystyki opisowe, wykryte problemy |
| zakładka **Czyszczenie** | duplikaty, tekst w kolumnach liczbowych, braki, reguła zakresu, outliery IQR, przedziały; tabela śladu zmian |
| zakładka **Wykres** | rodzaj wykresu i kolumny osi X/Y; listy zawierają tylko kolumny pasujące do osi, a odrzucone kolumny są wypisane z powodem. **Rysuj** pokazuje wykres w oknie (opcja „Przed i po czyszczeniu” – dane surowe i aktualne obok siebie); niepoprawny wybór jest blokowany z komunikatem. **Zapisz wykres…** zapisuje wykres z okna do PNG, PDF albo SVG (format według rozszerzenia pliku). Po zmianie danych wykres znika, bo nie pasowałby do danych – trzeba go narysować ponownie |
| pasek stanu | plik, liczba rekordów (aktualne i surowe), kolumny, liczba operacji, ostatnia operacja |

W regule zakresu i outlierach przycisk **Sprawdź** tylko liczy rekordy (dane się nie zmieniają),
a **Zastosuj** wykonuje wybrane działanie. Po każdej operacji wszystkie listy i tabele są odświeżane.
Przykładowa kolejność dla zbioru referencyjnego: usuń duplikaty → zamień błędne wpisy na braki
(4 kolumny) → reguły zakresu (granice jak w poleceniu pipeline poniżej) → uzupełnij braki → przedziały
np. `HouseAge` (wykres słupkowy/pudełkowy) → **Rysuj** (z opcją „Przed i po czyszczeniu”) →
**Zapisz wykres…**, **Zapisz CSV…**, **Zapisz raport…**.
Zapis odbywa się przez plik tymczasowy, więc nieudany zapis (np. plik otwarty w Excelu) nie psuje
istniejącego pliku – aplikacja pokazuje komunikat ze wskazówką i działa dalej. Okna zapisu otwierają się
w katalogu `output/`. Zdarzenia (wczytanie, operacje, zapisy, błędy) są zapisywane w `output/datastudio.log`.

## Uruchomienie – pipeline czyszczenia

Zbiór referencyjny od prowadzącej (`california_housing_projekt2.csv`) nie jest w repozytorium –
skopiuj go do katalogu projektu. Przykład dla tego zbioru (granice zakresów: wartości nie mogą być
ujemne, współrzędne muszą leżeć w Kalifornii, a `MedInc`, `AveRooms` i `AveOccup` mają górne granice
wartości możliwych – uzasadnienie w „Regułach czyszczenia”):

```powershell
python -m datastudio.pipeline california_housing_projekt2.csv --range MedInc:0:15.0001 --range HouseAge:0:100 --range AveRooms:0:200 --range AveBedrms:0: --range Population:0: --range AveOccup:0:1500 --range Latitude:32:42 --range Longitude:-125:-114 --range MedHouseVal:0: --bin HouseAge:5 --bin MedInc:4 --chart bar:HouseAge_bin:MedHouseVal --chart box:MedInc_bin:MedHouseVal --chart histogram:MedInc --chart scatter:MedInc:MedHouseVal --chart correlation --chart-formats png svg
```

Wynik: 20 840 → 20 640 rekordów (200 pełnych duplikatów), po 6 wpisów tekstowych zamienionych na brak
w 4 kolumnach, po 10 wartości spoza zakresu w każdej kolumnie (w `MedInc`, `AveRooms`, `AveOccup` po 30:
10 ujemnych + 20 niemożliwie dużych), wszystkie braki uzupełnione medianą. Wyniki tego polecenia
(z `--output wyniki`) są w repozytorium w katalogu [`wyniki/`](wyniki/README.md) – razem z opisem zmian.

Przykład dla małego pliku testowego:

```powershell
python -m datastudio.pipeline samples/housing_comma.csv --range housing_median_age:0:100 --outlier-columns median_income
```

W katalogu `output/` powstają: `cleaned.csv` (oczyszczone dane), `report.txt` (profil przed i po,
najsilniejsze korelacje, wykryte problemy, lista operacji) oraz `audit_log.csv` (ślad zmian).

Z wykresami przed/po (pliki w `output/charts/`):

```powershell
python -m datastudio.pipeline samples/housing_comma.csv --range housing_median_age:0:100 --outlier-columns median_income --chart histogram:median_income --chart scatter:median_income:median_house_value --chart box:ocean_proximity:median_house_value --chart bar:ocean_proximity --chart correlation --chart-formats png svg
```

| Opcja | Znaczenie | Domyślnie |
|---|---|---|
| `--output KATALOG` | katalog wyników | `output` |
| `--missing` | strategia braków: `median`, `mean`, `mode`, `drop` | `median` |
| `--range KOLUMNA:MIN:MAX` | reguła zakresu (można podać kilka; pusta granica = brak ograniczenia) | brak |
| `--range-action` | co zrobić z wartością poza zakresem: `missing`, `clip`, `remove`, `flag` | `missing` |
| `--outlier-columns K1 K2` | kolumny, w których outliery mają zostać obsłużone | brak |
| `--outlier-action` | co zrobić z outlierem: `flag`, `clip`, `remove`, `missing` | `flag` |
| `--iqr-factor` | współczynnik k w regule IQR | `1.5` |
| `--bin KOLUMNA:N` | podział kolumny liczbowej na N przedziałów kwantylowych (nowa kolumna `KOLUMNA_bin`) | brak |
| `--chart RODZAJ:X:Y` | wykres przed/po (można podać kilka; pusta oś = brak kolumny) | brak |
| `--chart-formats` | formaty plików wykresów: `png`, `pdf`, `svg` | `png` |

## Reguły czyszczenia

Kolejność kroków: duplikaty → tekst w kolumnach liczbowych → reguły zakresu → braki → outliery →
przedziały.

- **Wczytywanie:** separator (`,` `;` lub tabulator) jest wybierany po liczbie wystąpień w nagłówku;
  kodowanie UTF-8, a gdy się nie uda – Windows-1250. Wiersz z nadmiarowym polem przerywa wczytywanie
  z komunikatem; wiersz z brakującymi polami jest uzupełniany brakami.
- **Duplikaty:** usuwane są tylko pełne duplikaty (zostaje pierwszy rekord).
- **Tekst w kolumnie liczbowej:** kolumna, w której co najmniej 90% wypełnionych komórek to liczby,
  jest liczbowa z błędnymi wpisami (np. `brak`, `?`, `--`, `error`). Takie wpisy są wartościami błędnymi:
  pipeline zamienia je na braki (raport podaje kolumnę, liczbę i listę wpisów), a następny krok je uzupełnia.
  Bez tego cała kolumna byłaby traktowana jako tekst i nie dałoby się do niej zastosować reguł ani wykresów.
- **Zakres:** wartość poza zakresem jest błędem pojedynczej komórki, dlatego domyślnie staje się brakiem
  i jest uzupełniana w następnym kroku – reszta rekordu zostaje.
- **Braki:** kolumny liczbowe są uzupełniane medianą (odporna na wartości skrajne), średnią albo
  dominantą; kolumny tekstowe zawsze dominantą. `drop` usuwa rekordy z jakimkolwiek brakiem.
- **Outliery:** reguła IQR – wartość poniżej Q1 − k·IQR lub powyżej Q3 + k·IQR. Wartość odstająca nie
  musi być błędem, więc pipeline tylko je zlicza w raporcie. Zmiana następuje wyłącznie w kolumnach
  wskazanych w `--outlier-columns`, domyślnie przez oznaczenie w kolumnie `<kolumna>_outlier`.
- **Przedziały:** `--bin KOLUMNA:N` dzieli kolumnę liczbową na N przedziałów kwantylowych (w każdym
  podobna liczba rekordów; przy wielu powtórzonych wartościach przedziałów może być mniej). Wynik trafia do
  nowej kolumny `KOLUMNA_bin` (np. `1–17`), kolumna źródłowa się nie zmienia. Dzięki temu wykres słupkowy
  i pudełkowy działają też dla zbioru bez kolumn tekstowych.
- **Wartości nietypowe, ale poprawne:** w zbiorze referencyjnym `MedHouseVal = 5.00001` i `HouseAge = 52`
  to górne ograniczenia z oryginalnego spisu (wartości większe zapisano jako limit), a nie błędy – są
  zostawiane bez zmian.
- **Wartości niemożliwe:** w `MedInc`, `AveRooms` i `AveOccup` jest po 20 wartości w równych odstępach,
  zaczynających się od dwukrotności maksimum oryginalnego zbioru (np. dochód 30–58.5 przy limicie spisu
  15.0001). To błędy, nie outliery, więc obsługuje je reguła zakresu (`MedInc` ≤ 15.0001, `AveRooms` ≤ 200,
  `AveOccup` ≤ 1500), a nie reguła IQR, która oznaczyłaby też setki prawdziwych obserwacji. Granice leżą
  ponad największymi prawdziwymi wartościami, więc te zostają. Bez tych reguł korelacja
  `AveRooms`–`AveBedrms` spada z 0,85 do 0,15, a `MedInc`–`MedHouseVal` z 0,68 do 0,56.
- **Ślad zmian:** każda operacja zapisuje czas, parametry, liczbę rekordów przed i po oraz liczbę
  rekordów, których dotyczyła. Dane surowe nie są modyfikowane.

## Wykresy

Każdy wykres powstaje z parametrów (rodzaj, kolumna X, kolumna Y) i przed narysowaniem jest
sprawdzany. Kolumna **liczbowa** musi mieć typ liczbowy i co najmniej dwie różne wartości.
**Kategoria** to kolumna tekstowa, logiczna albo całkowita z 2–20 różnymi wartościami (kolumna
z liczbami ciągłymi nie jest traktowana jako kategorie – można ją najpierw podzielić na przedziały
opcją `--bin`; przedziały są rysowane w kolejności liczbowej). Kolumna stała, tekstowa w miejscu liczbowej,
brak wyboru albo ta sama kolumna na obu osiach blokują wykres z komunikatem i wskazówką.

| Rodzaj | Oś X | Oś Y | Co pokazuje |
|---|---|---|---|
| `histogram` | liczbowa | – | rozkład wartości (`bins="auto"`) |
| `scatter` | liczbowa | liczbowa | zależność dwóch kolumn |
| `box` | kategoria (opcjonalnie) | liczbowa | mediana, kwartyle, wąsy 1,5·IQR – ta sama reguła co outliery |
| `bar` | kategoria | liczbowa (opcjonalnie) | bez Y: liczba rekordów w kategorii; z Y: średnia Y |
| `correlation` | – | – | macierz korelacji Pearsona wszystkich niestałych kolumn liczbowych |

Braki danych są pomijane tylko na wykresie (rysowane są rekordy kompletne w wybranych kolumnach).
Wykres przed/po pokazuje obok siebie dane surowe i oczyszczone, z liczbą rekordów w tytule.

**Korelacja:** raport podaje 5 par o największym |r| (słaba < 0,3 ≤ umiarkowana < 0,7 ≤ silna).
Korelacja opisuje tylko współzmienność – nie oznacza, że jedna wielkość powoduje drugą. Przykład
z danych: `total_bedrooms`, `population` i `households` są silnie skorelowane, bo wszystkie rosną
z wielkością obszaru spisowego, a nie dlatego, że jedna wpływa na drugą.

## Testy

```powershell
python -m pytest
```

64 testy (ok. 20 s). Działają na małych, ręcznie przygotowanych tabelach i plikach z katalogu
`samples/` (opis plików i oczekiwanych wyników: `samples/README.md`). `tests/test_gui.py` tworzy ukryte
okno aplikacji i sprawdza wczytywanie, komunikaty błędów, odświeżanie list, operacje, reset, wykres
w oknie i zapis plików (okna wyboru plików są zastępowane odpowiedziami). Ręczna lista kontrolna GUI
(24 kroki, także prawdziwe okna zapisu) znajduje się w `samples/README.md`. Raport testów z macierzą
testów z instrukcji i listą obsłużonych błędów: [`TESTY.md`](TESTY.md).

## Struktura projektu

```
datastudio/
  errors.py     # model błędów: przyczyna + wskazówka
  loading.py    # wczytywanie CSV
  profile.py    # profil danych
  cleaning.py   # operacje czyszczenia (czyste funkcje)
  session.py    # sesja: dane surowe, dane aktualne, ślad zmian
  charts.py     # wykresy z parametrów, walidacja kolumn, korelacja, zapis PNG/PDF/SVG
  report.py     # raport zmian: profil przed/po, reguły jakości, operacje
  export.py     # bezpieczny zapis plików (plik tymczasowy → podmiana), CSV z BOM
  pipeline.py   # pipeline uruchamiany z wiersza poleceń
  app_logging.py  # log aplikacji do pliku
  __main__.py   # start aplikacji: python -m datastudio
  gui/
    app.py            # okno główne: sesja, wczytywanie, obsługa błędów, odświeżanie, podgląd, profil
    cleaning_panel.py # zakładka Czyszczenie i ślad zmian
    chart_panel.py    # zakładka Wykres: parametry, wykres w oknie, zapis wykresu
    tables.py         # tabela (Treeview) pokazująca DataFrame
    widgets.py        # wspólne pomocniki: listy wyboru, odczyt liczb
    dialogs.py        # okna wyboru plików (w testach zastępowane odpowiedziami)
samples/        # dane testowe
wyniki/         # wyniki pipeline dla zbioru referencyjnego: cleaned.csv, raport, ślad zmian, wykresy
tests/          # testy pytest
```

## Znane ograniczenia

- Liczby z przecinkiem dziesiętnym (np. `3,14` w pliku ze średnikami) są wczytywane jako tekst.
- Wykres słupkowy i pudełkowy przyjmują najwyżej 20 kategorii.
- Podgląd pokazuje 200 pierwszych rekordów (pełne dane są w profilu i w eksporcie).
- W GUI duplikaty są usuwane tylko jako pełne rekordy (klucz kolumn jest dostępny w kodzie sesji).
- Raport zapisany z GUI w sekcji „Reguły jakości” pokazuje problemy wykryte automatycznie (tekst
  w kolumnach liczbowych, outliery IQR); reguły zakresu użyte w GUI są w sekcji „Wykonane operacje”.
- Wykres zapisany z GUI ma rozmiar, jaki ma w oknie (PNG w rozdzielczości ekranu); większy wykres daje
  powiększenie okna przed zapisem albo pipeline (stały rozmiar).
- Na wykresie punktowym w PDF/SVG punkty są obrazem (osie i opisy pozostają wektorowe), żeby plik
  z 20 tys. punktów nie zajmował kilku MB.

## Historia pracy

Każdy etap to kilka osobnych commitów, w większości z prefiksem `Lab N:` (`git log --oneline`):

| Etap | Zakres |
|---|---|
| Lab 6 | wczytywanie CSV, profil danych, operacje czyszczenia ze śladem zmian, pipeline z raportem przed/po |
| Lab 7 | cztery typy wykresów i korelacja, walidacja kolumn, wykresy przed/po |
| Lab 8 | okno Tkinter/ttk: wczytywanie, podgląd, profil, czyszczenie, reset, wybór parametrów wykresu; obsługa tekstu w kolumnach liczbowych i przedziałów dla zbioru referencyjnego |
| Lab 9 | bezpieczny zapis plików, wykres osadzony w oknie, zapis CSV/raportu/wykresu z GUI, wyniki dla zbioru referencyjnego, raport testów |

## Źródła, biblioteki i narzędzia AI

- Biblioteka standardowa Pythona (pathlib, argparse, logging, dataclasses, os, re, tkinter/ttk)
- pandas (https://pandas.pydata.org/docs/) – wczytywanie CSV, profil i czyszczenie danych
- Matplotlib (https://matplotlib.org/stable/) – wykresy, zapis PNG/PDF/SVG, osadzanie w Tkinter
  (FigureCanvasTkAgg: https://matplotlib.org/stable/gallery/user_interfaces/embedding_in_tk_sgskip.html)
- seaborn (https://seaborn.pydata.org/tutorial.html) – histogram, wykres punktowy, pudełkowy, słupkowy
  i mapa korelacji
- pytest (https://docs.pytest.org/) – testy automatyczne
- Wzorzec sesji (dane surowe i aktualne, ślad zmian) oraz funkcji zwracających Figure – na podstawie
  kodu inspiracyjnego z instrukcji projektu
- Narzędzia AI: Claude (Anthropic) – szkice wybranych funkcji (następnie poprawione i przetestowane),
  wyjaśnienia działania bibliotek (pandas, Matplotlib, tkinter), pomoc przy testach i dokumentacji.

## Autor

Ostap Harandzha
