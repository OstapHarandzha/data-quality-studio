# Wyniki dla zbioru referencyjnego

Pliki w tym katalogu powstały z pliku prowadzącej `california_housing_projekt2.csv` (20 840 rekordów,
9 kolumn) poleceniem z głównego README:

```powershell
python -m datastudio.pipeline california_housing_projekt2.csv --output wyniki --range MedInc:0:15.0001 --range HouseAge:0:100 --range AveRooms:0:200 --range AveBedrms:0: --range Population:0: --range AveOccup:0:1500 --range Latitude:32:42 --range Longitude:-125:-114 --range MedHouseVal:0: --bin HouseAge:5 --bin MedInc:4 --chart bar:HouseAge_bin:MedHouseVal --chart box:MedInc_bin:MedHouseVal --chart histogram:MedInc --chart scatter:MedInc:MedHouseVal --chart correlation --chart-formats png svg
```

Ponowne uruchomienie daje te same dane; zmieniają się tylko godziny w śladzie zmian.

## Zawartość

| Plik | Co zawiera |
|---|---|
| `cleaned.csv` | oczyszczone dane: 20 640 rekordów, 9 kolumn źródłowych + `HouseAge_bin`, `MedInc_bin` (UTF-8 z BOM, wczytuje się ponownie w aplikacji) |
| `report.txt` | profil przed i po czyszczeniu, wykryte problemy (reguły jakości na danych surowych), lista operacji, najsilniejsze korelacje |
| `audit_log.csv` | ślad zmian: czas, operacja, parametry, rekordy przed/po, liczba dotkniętych rekordów |
| `charts/01_bar_HouseAge_bin_MedHouseVal` | średnia wartość domu w przedziałach wieku budynków – przed/po |
| `charts/02_box_MedInc_bin_MedHouseVal` | rozkład wartości domu w przedziałach dochodu – przed/po |
| `charts/03_histogram_MedInc` | rozkład dochodu – przed/po |
| `charts/04_scatter_MedInc_MedHouseVal` | wartość domu względem dochodu – przed/po |
| `charts/05_correlation` | macierz korelacji Pearsona – przed/po |

Każdy wykres jest zapisany jako PNG i SVG. Na wykresie punktowym same punkty są w SVG obrazem
(osie i opisy pozostają wektorowe) – 20 tys. punktów jako kształty dałoby plik ~7 MB.

## Co zostało zmienione

| Problem w danych surowych | Liczba | Działanie |
|---|---|---|
| pełne duplikaty | 200 | usunięte (zostaje pierwszy rekord) |
| tekst w kolumnach liczbowych (`brak`, `?`, `--`, `error`, `nieznane`, `do sprawdzenia`) | po 6 w `MedInc`, `HouseAge`, `Population`, `MedHouseVal` | zamienione na brak |
| wartości ujemne / współrzędne poza Kalifornią / wiek > 100 | po 10 w każdej z 9 kolumn | zamienione na brak |
| wartości niemożliwe: `MedInc` > 15.0001, `AveRooms` > 200, `AveOccup` > 1500 | po 20 w 3 kolumnach | zamienione na brak |
| braki (z pliku i powstałe w krokach wyżej) | 130–156 w każdej kolumnie | uzupełnione medianą |
| outliery IQR (np. 706 w `MedInc`) | – | tylko policzone w raporcie, bez zmian |

**Dlaczego te trzy granice.** W `MedInc`, `AveRooms` i `AveOccup` jest po 20 wartości w równych odstępach,
zaczynających się od dwukrotności maksimum oryginalnego zbioru California Housing (np. `MedInc` 30, 31.5,
33 … 58.5, a w oryginale dochód jest ucięty na 15.0001 – tak jak `MedHouseVal` na 5.00001). Takich
wartości nie da się wyjaśnić prawdziwymi obszarami spisowymi, więc są traktowane jak błąd pojedynczej
komórki. Granice 200 pokoi i 1500 osób na gospodarstwo leżą ponad największymi prawdziwymi wartościami
(ok. 142 i 1243), dlatego rzadkie, ale prawdziwe obszary (np. ośrodki wypoczynkowe) zostają bez zmian.
Zwykłe outliery IQR nie są usuwane: duży dochód albo drogi dom to prawdziwa obserwacja, a nie błąd.

Wpływ na analizę (korelacja Pearsona po czyszczeniu):

| Para | Bez reguł dla 3 kolumn | Z regułami |
|---|---|---|
| `AveRooms` – `AveBedrms` | 0,15 | 0,85 |
| `MedInc` – `MedHouseVal` | 0,56 | 0,68 |

Korelacja opisuje tylko współzmienność: wyższy dochód w obszarze idzie w parze z droższymi domami, ale
z samych danych nie wynika, co jest przyczyną czego.
