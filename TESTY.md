# Raport testów

Środowisko: Windows 11, Python 3.13, pandas 3.1, Matplotlib 3.11, seaborn 0.13, pytest 9.2.

## Testy automatyczne

```powershell
python -m pytest
```

Wynik: **64 testy zaliczone** (ok. 20 s). Testy działają na małych, ręcznie przygotowanych tabelach
i plikach z `samples/` (opis plików i oczekiwanych wyników: [`samples/README.md`](samples/README.md)),
a nie na dużym zbiorze referencyjnym.

| Plik | Testy | Co sprawdza |
|---|---|---|
| `tests/test_loading.py` | 3 | separator „,” i „;”, wadliwy wiersz |
| `tests/test_profile.py` | 1 | rozmiar, duplikaty, braki (liczba i %), unikalne wartości |
| `tests/test_session.py` | 16 | duplikaty, strategie braków, reguła zakresu i jej działania, outliery IQR, tekst w kolumnie liczbowej (kolumna-oznaczenie nie jest brana za tekst), przedziały, reset, dane „przed” do wykresu |
| `tests/test_charts.py` | 13 | tytuły i opisy osi czterech wykresów, tytuły mieszczą się na wykresie, blokowanie złych kolumn, listy kolumn, korelacja, zapis PNG/PDF/SVG |
| `tests/test_export.py` | 4 | ponowny odczyt CSV, raport i ślad zmian, nieudany zapis |
| `tests/test_pipeline.py` | 4 | pipeline z wiersza poleceń: `cleaned.csv`, ślad zmian, wykresy, układ zbioru referencyjnego, polskie litery w przekierowanym wyjściu |
| `tests/test_gui.py` | 23 | okno (ukryte, okna plików zastąpione odpowiedziami): wczytywanie i błędy, odświeżanie list, operacje i reset, wykres w oknie, zapis CSV/raportu/wykresu, błąd zapisu |

## Minimalna macierz testów z instrukcji

| Przypadek | Oczekiwany rezultat | Dowód |
|---|---|---|
| CSV z przecinkiem i średnikiem | dane wczytują się do poprawnej liczby kolumn | `test_separator_is_detected_and_gives_all_columns[comma]`, `[semicolon]` – oba pliki: 14 × 10; pliki `samples/housing_comma.csv`, `samples/housing_semicolon.csv` |
| Braki liczbowe i tekstowe | wybrana strategia działa, raport podaje liczbę zmian | `test_missing_values_are_filled_only_in_the_chosen_column[numeric_median]`, `[text_mode]` (imputacja), `test_rows_with_missing_values_are_removed_and_counted` (usunięcie); liczby zmian w `wyniki/audit_log.csv` i w sekcji „Wykonane operacje” w `wyniki/report.txt` |
| Duplikaty | usuwane są tylko pełne duplikaty | `test_only_full_duplicates_are_removed_and_logged` – kontrolowana para rekordów, 6 → 5 |
| Wartość poza zakresem | reguła wykrywa rekord i nie zmienia danych bez decyzji użytkownika | `test_range_rule_is_detected_without_changing_data`, `test_range_check_counts_without_changing_data_and_apply_logs_it` (GUI: „Sprawdź” tylko liczy, zmienia dopiero „Zastosuj”), `test_range_action_changes_only_the_value_outside_the_range`; sekcja „Reguły jakości” w `wyniki/report.txt` |
| Stała lub nienumeryczna kolumna | niepoprawny wykres jest blokowany z komunikatem | `test_invalid_chart_is_blocked_with_message_and_hint`, `test_constant_column_is_not_offered_and_blocks_the_chart`, `test_invalid_chart_is_blocked_with_message_and_previous_chart_stays`; demonstracja GUI: kroki 9, 13 i 23 testu ręcznego |
| Eksport | CSV można ponownie wczytać, a PNG/PDF/SVG otworzyć | `test_saved_csv_loads_again_with_the_same_data`, `test_saved_csv_loads_again_in_the_window`, `test_chart_on_screen_is_saved_in_the_chosen_format[png]`, `[pdf]`, `[svg]`; pliki w `wyniki/`; kroki 16 i 24 testu ręcznego |

## Walidacja i obsługa błędów

Każdy błąd pokazuje przyczynę i wskazówkę, co zrobić; okno aplikacji się nie zamyka.

| Scenariusz | Test |
|---|---|
| błędny plik (wadliwy wiersz, brak pliku) | `test_broken_row_gives_controlled_error_with_hint`, `test_bad_file_shows_message_and_keeps_previous_data[broken_row]`, `[missing_file]` |
| puste dane (sam nagłówek) | `test_bad_file_shows_message_and_keeps_previous_data[header_only]` |
| zły typ kolumny | `test_invalid_chart_is_blocked_with_message_and_hint[text_column]`, `[constant_column]` |
| brak wyboru | `test_invalid_chart_is_blocked_with_message_and_hint[no_selection]` |
| błąd zapisu | `test_failed_write_gives_error_with_hint_and_leaves_no_temporary_file`, `test_existing_file_is_kept_when_the_write_fails`, `test_failed_save_shows_message_and_window_keeps_working` |
| niepoprawne parametry reguły | `test_wrong_rule_parameters_show_message[text]`, `[no_bounds]`, `test_wrong_number_of_ranges_is_rejected` |

## Test ręczny GUI

Lista kontrolna: [`samples/README.md`](samples/README.md#test-ręczny-gui), kroki 1–24 (wczytywanie i błędy,
profil, czyszczenie ze śladem zmian i resetem, wykres w oknie, przed/po, zapis CSV, raportu i wykresu,
błąd zapisu przy pliku otwartym w Excelu, ponowne wczytanie eksportu). Kroki 16 i 19–22 sprawdzają
prawdziwe okna wyboru plików Windows, których testy automatyczne nie obejmują.

Wykonany 7 grudnia 2026 r.: wszystkie kroki zgodne z oczekiwanym wynikiem.
