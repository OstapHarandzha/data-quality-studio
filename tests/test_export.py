from pathlib import Path

import pandas as pd
import pytest

from datastudio import export
from datastudio.errors import DataStudioError
from datastudio.loading import load_csv
from datastudio.report import build_report
from datastudio.session import DataSession


def make_session() -> DataSession:
    raw = pd.DataFrame(
        {
            "city": ["Kraków", "Łódź", "Łódź", None],
            "value": [1.5, 2.0, 2.0, None],
        }
    )
    session = DataSession(raw)
    session.drop_duplicates()
    session.fill_missing("value", "median")
    return session


def test_saved_csv_loads_again_with_the_same_data(tmp_path):
    frame = make_session().current
    path = export.save_csv(frame, tmp_path / "wyniki" / "cleaned.csv")

    loaded = load_csv(path)
    assert loaded.shape == frame.shape
    assert list(loaded.columns) == list(frame.columns)
    assert list(loaded["city"].iloc[:2]) == ["Kraków", "Łódź"]  # Polish characters survive
    assert loaded["value"].tolist() == frame["value"].tolist()
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")  # BOM, so Excel shows Polish characters


def test_report_and_audit_log_describe_every_operation(tmp_path):
    session = make_session()
    text = build_report(Path("dane.csv"), session, ["Outliery IQR (k=1.5) w value: 0"])

    report_path, audit_path = export.save_report(tmp_path, text, session.audit_frame())

    report = report_path.read_text(encoding="utf-8")
    for section in ("Plik: dane.csv", "== Przed czyszczeniem ==", "== Wykonane operacje ==", "== Po czyszczeniu =="):
        assert section in report
    assert "Rekordy: 4" in report and "Rekordy: 3" in report
    audit = pd.read_csv(audit_path)
    assert list(audit["operation"]) == [entry.operation for entry in session.audit_log]
    assert list(audit["affected"]) == [1, 1]


def test_failed_write_gives_error_with_hint_and_leaves_no_temporary_file(tmp_path):
    target = tmp_path / "cleaned.csv"
    target.mkdir()  # a directory in place of the file cannot be replaced

    with pytest.raises(DataStudioError, match="Nie można zapisać pliku") as error:
        export.save_csv(pd.DataFrame({"a": [1]}), target)

    assert "inny katalog" in error.value.hint
    assert [path.name for path in tmp_path.iterdir()] == ["cleaned.csv"]


def test_existing_file_is_kept_when_the_write_fails(tmp_path):
    target = export.save_text("stara wersja", tmp_path / "report.txt")

    def broken_write(path: Path) -> None:
        path.write_text("niepełny", encoding="utf-8")
        raise OSError("dysk pełny")

    with pytest.raises(DataStudioError):
        export.safe_write(target, broken_write)

    assert target.read_text(encoding="utf-8") == "stara wersja"
    assert [path.name for path in tmp_path.iterdir()] == ["report.txt"]
