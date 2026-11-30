"""GUI tests: the window is created hidden and driven through its methods."""

import tkinter as tk
from pathlib import Path

import pytest

from datastudio.gui.app import PREVIEW_ROWS, DataStudioApp

SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.fixture
def errors() -> list[tuple[str, str]]:
    return []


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
def app(root, errors):
    window = tk.Toplevel(root)
    window.withdraw()
    yield DataStudioApp(window, show_error=lambda title, text: errors.append((title, text)))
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
