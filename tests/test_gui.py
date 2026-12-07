"""GUI tests: the window is created hidden and driven through its methods."""

import tkinter as tk
from pathlib import Path

import pytest

from datastudio.gui.app import PREVIEW_ROWS, DataStudioApp

SAMPLES = Path(__file__).parent.parent / "samples"


class FakeDialogs:
    """Answers the file dialogs instead of the user; records what was asked."""

    def __init__(self) -> None:
        self.path: Path | None = None  # answer of open_path / save_path / folder; None = Cancel
        self.answer = True  # answer of confirm
        self.asked: list[str] = []

    def open_path(self, title, types):
        self.asked.append(title)
        return self.path

    def save_path(self, title, initial_name, types):
        self.asked.append(f"{title}: {initial_name}")
        return self.path

    def folder(self, title):
        self.asked.append(title)
        return self.path

    def confirm(self, title, text):
        self.asked.append(text)
        return self.answer


@pytest.fixture
def errors() -> list[tuple[str, str]]:
    return []


@pytest.fixture
def dialogs() -> FakeDialogs:
    return FakeDialogs()


@pytest.fixture(scope="session")
def root():
    # One Tk interpreter for all tests: creating many in one process is unreliable on Windows.
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Tkinter nie ma dostępu do ekranu: {error}")
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def app(root, errors, dialogs):
    window = tk.Toplevel(root)
    window.withdraw()
    yield DataStudioApp(window, show_error=lambda title, text: errors.append((title, text)), dialogs=dialogs)
    window.destroy()


def test_loaded_file_fills_preview_profile_and_status(app):
    assert app.load(SAMPLES / "housing_comma.csv")
    assert len(app.preview.table.rows()) == 14 <= PREVIEW_ROWS
    assert "pełne duplikaty: 1" in app.profile.summary["text"]
    assert [row[0] for row in app.profile.columns_table.rows()][:2] == ["longitude", "latitude"]
    assert "housing_comma.csv" in app.status.get()


@pytest.mark.parametrize(
    ("name", "message"),
    [("broken_row.csv", "Wadliwy wiersz"), ("header_only.csv", "nie zawiera rekordów"), ("missing.csv", "Nie można")],
    ids=["broken_row", "header_only", "missing_file"],
)
def test_bad_file_shows_message_and_keeps_previous_data(app, errors, name, message):
    assert app.load(SAMPLES / "housing_comma.csv")
    assert not app.load(SAMPLES / name)
    title, text = errors[-1]
    assert title == "Błąd" and message in text
    assert app.source.name == "housing_comma.csv"
    assert len(app.preview.table.rows()) == 14


def test_loading_another_file_refreshes_the_views(app):
    app.load(SAMPLES / "housing_comma.csv")
    app.load(SAMPLES / "housing_teacher_format.csv")
    assert [row[0] for row in app.profile.columns_table.rows()][0] == "MedInc"
    findings = app.profile.findings.get(0, "end")
    assert any("Tekst w kolumnie liczbowej MedInc" in line for line in findings)


def test_range_check_counts_without_changing_data_and_apply_logs_it(app):
    app.load(SAMPLES / "housing_comma.csv")
    panel = app.cleaning
    panel.range_column.set("housing_median_age")
    panel.range_min.insert(0, "0")
    panel.range_max.insert(0, "100")
    panel.check_range()
    assert "Poza zakresem: 1" in panel.range_info["text"]
    assert app.session.audit_log == []
    panel.apply_range()
    assert app.session.current["housing_median_age"].isna().sum() == 1
    assert panel.audit_table.rows()[-1][1] == "Reguła zakresu"
    assert "operacje: 1" in app.status.get()


@pytest.mark.parametrize(
    ("minimum", "message"), [("abc", "nie jest liczbą"), ("", "nie ma żadnej granicy")], ids=["text", "no_bounds"]
)
def test_wrong_rule_parameters_show_message(app, errors, minimum, message):
    app.load(SAMPLES / "housing_comma.csv")
    app.cleaning.range_column.set("housing_median_age")
    app.cleaning.range_min.insert(0, minimum)
    app.cleaning.apply_range()
    assert message in errors[-1][1]
    assert app.session.audit_log == []


def test_operations_refresh_lists_and_reset_restores_raw_data(app):
    app.load(SAMPLES / "housing_teacher_format.csv")
    panel = app.cleaning
    assert list(panel.text_column["values"]) == ["MedInc", "Population"]
    panel.text_column.set("MedInc")
    panel.convert_to_numeric()
    assert list(panel.text_column["values"]) == ["Population"]
    assert "MedInc" in panel.outlier_column["values"]
    panel.drop_duplicates()
    assert len(app.session.current) == 12
    app.reset()
    assert len(app.session.current) == 13
    assert list(panel.text_column["values"]) == ["MedInc", "Population"]
    assert panel.audit_table.rows()[-1][1] == "Przywrócenie danych surowych"


def test_chart_lists_offer_only_valid_columns(app):
    app.load(SAMPLES / "housing_comma.csv")
    chart = app.chart
    chart.kind.set("Histogram")
    chart.update_columns()
    assert "ocean_proximity" not in chart.x_column["values"]
    assert chart.y_column.instate(["disabled"])
    assert any("ocean_proximity nie jest liczbowa" in line for line in chart.rejected.get(0, "end"))
    chart.kind.set("Wykres punktowy")
    chart.update_columns()
    assert chart.x_column.get() != chart.y_column.get()
    chart.check()
    assert "parametry poprawne" in chart.result["text"]


def test_bar_chart_without_category_column_is_blocked_until_ranges_exist(app, errors):
    app.load(SAMPLES / "housing_teacher_format.csv")
    chart = app.chart
    chart.kind.set("Wykres słupkowy")
    chart.update_columns()
    assert list(chart.x_column["values"]) == []  # numbers stored as text are not categories
    assert any("MedInc zawiera liczby zapisane jako tekst" in line for line in chart.rejected.get(0, "end"))
    app.cleaning.text_column.set("MedInc")
    app.cleaning.convert_to_numeric()
    app.cleaning.bin_column.set("MedInc")
    app.cleaning.bin_count.set(3)
    app.cleaning.make_bins()
    assert "MedInc_bin" in chart.x_column["values"]


def canvases(panel) -> list[tk.Canvas]:
    return [widget for widget in panel.chart_area.winfo_children() if isinstance(widget, tk.Canvas)]


def choose_chart(panel, kind: str, x: str | None = None, y: str | None = None) -> None:
    panel.kind.set(kind)
    panel.update_columns()
    if x is not None:
        panel.x_column.set(x)
    if y is not None:
        panel.y_column.set(y)


def test_drawing_again_replaces_the_previous_chart(app):
    app.load(SAMPLES / "housing_comma.csv")
    panel = app.chart
    choose_chart(panel, "Histogram", "median_income")
    panel.draw()
    first = panel.figure
    assert first.axes[0].get_xlabel() == "median_income"
    assert "Narysowano: Histogram (X=median_income)" in panel.result["text"]

    choose_chart(panel, "Wykres punktowy", "median_income", "median_house_value")
    panel.draw()
    assert len(canvases(panel)) == 1
    assert panel.figure is not first
    assert panel.figure.axes[0].get_ylabel() == "median_house_value"


def test_invalid_chart_is_blocked_with_message_and_previous_chart_stays(app, errors):
    app.load(SAMPLES / "housing_comma.csv")
    panel = app.chart
    choose_chart(panel, "Histogram", "median_income")
    panel.draw()
    shown = panel.figure

    choose_chart(panel, "Histogram", "ocean_proximity")  # text column forced past the list
    panel.draw()
    assert "ocean_proximity" in errors[-1][1] and "liczbowa" in errors[-1][1]
    assert panel.figure is shown and len(canvases(panel)) == 1
    assert "nie został narysowany" in panel.result["text"]


def test_constant_column_is_not_offered_and_blocks_the_chart(app, errors):
    app.load(SAMPLES / "housing_comma.csv")
    app.apply(lambda session: session.handle_out_of_range("median_income", 5, 5, "clip"))  # every value is 5
    panel = app.chart
    choose_chart(panel, "Histogram")
    assert "median_income" not in panel.x_column["values"]
    assert any("median_income jest stała" in line for line in panel.rejected.get(0, "end"))

    panel.x_column.set("median_income")  # forced past the list
    panel.draw()
    assert "median_income jest stała" in errors[-1][1]
    assert "wartości się różnią" in errors[-1][1]  # the hint says what to do
    assert panel.figure is None


def test_before_after_chart_shows_raw_and_current_data_side_by_side(app):
    app.load(SAMPLES / "housing_comma.csv")
    app.cleaning.drop_duplicates()
    panel = app.chart
    choose_chart(panel, "Histogram", "median_income")
    panel.before_after.set(True)
    panel.draw()
    titles = [ax.get_title() for ax in panel.figure.axes]
    assert "przed czyszczeniem, rekordy: 14" in titles[0]
    assert "po czyszczeniu, rekordy: 13" in titles[1]


def test_chart_is_removed_when_the_data_changes(app):
    app.load(SAMPLES / "housing_comma.csv")
    panel = app.chart
    choose_chart(panel, "Histogram", "median_income")
    panel.draw()
    app.cleaning.drop_duplicates()
    assert panel.figure is None and canvases(panel) == []
    assert "Dane zmieniły się" in panel.placeholder["text"]


def test_saved_csv_loads_again_in_the_window(app, dialogs, tmp_path):
    assert app.save_csv_button.instate(["disabled"])  # nothing to save before loading
    app.load(SAMPLES / "housing_comma.csv")
    app.cleaning.drop_duplicates()
    dialogs.path = tmp_path / "cleaned.csv"

    assert app.save_csv()
    assert "zapisano dane: cleaned.csv" in app.status.get()
    assert app.load(dialogs.path)  # the export opens like any other CSV
    assert len(app.session.current) == 13 and app.source == dialogs.path


def test_report_contains_the_operations_and_asks_before_replacing(app, dialogs, tmp_path):
    app.load(SAMPLES / "housing_comma.csv")
    app.cleaning.drop_duplicates()
    dialogs.path = tmp_path

    assert app.save_report()
    report = (tmp_path / "report.txt").read_text(encoding="utf-8")
    assert "Plik: housing_comma.csv" in report and "Usunięcie duplikatów" in report
    assert (tmp_path / "audit_log.csv").exists()

    dialogs.answer = False  # the user does not want to replace the files
    (tmp_path / "report.txt").write_text("poprzedni raport", encoding="utf-8")
    assert not app.save_report()
    assert "report.txt, audit_log.csv" in dialogs.asked[-1]
    assert (tmp_path / "report.txt").read_text(encoding="utf-8") == "poprzedni raport"


@pytest.mark.parametrize(
    ("extension", "magic"), [("png", b"\x89PNG"), ("pdf", b"%PDF"), ("svg", b"<?xml")], ids=["png", "pdf", "svg"]
)
def test_chart_on_screen_is_saved_in_the_chosen_format(app, dialogs, tmp_path, extension, magic):
    app.load(SAMPLES / "housing_comma.csv")
    panel = app.chart
    assert panel.save_button.instate(["disabled"])  # no chart yet
    choose_chart(panel, "Wykres punktowy", "median_income", "median_house_value")
    panel.draw()
    dialogs.path = tmp_path / f"wykres.{extension}"

    assert panel.save_chart()
    assert dialogs.asked[-1] == "Zapisz wykres: scatter_median_income_median_house_value.png"
    assert dialogs.path.read_bytes().startswith(magic)
    assert panel.figure is not None  # the chart stays on screen


def test_failed_save_shows_message_and_window_keeps_working(app, dialogs, errors, tmp_path):
    app.load(SAMPLES / "housing_comma.csv")
    dialogs.path = tmp_path / "cleaned.csv"
    dialogs.path.mkdir()  # a folder in place of the file cannot be replaced

    assert not app.save_csv()
    title, text = errors[-1]
    assert title == "Błąd" and "Nie można zapisać pliku" in text and "inny katalog" in text
    assert "zapisano" not in app.status.get()
    app.cleaning.drop_duplicates()  # the window still works
    assert len(app.session.current) == 13


def test_cancelled_dialog_saves_nothing(app, dialogs, errors, tmp_path):
    app.load(SAMPLES / "housing_comma.csv")
    dialogs.path = None
    assert not app.save_csv() and not app.save_report()
    assert errors == [] and list(tmp_path.iterdir()) == []
