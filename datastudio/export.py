"""Saving results to files: cleaned CSV, change report, audit log (and charts via charts.py).

Every file is written to a temporary file next to the target first and moved into
place with os.replace only after the write succeeded, so a failed save never leaves
a half-written file. CSV files are written in UTF-8 with BOM: Excel opens them with
Polish characters and load_csv reads them back. A failed write raises
DataStudioError with a hint, so the CLI and the GUI can show it to the user.
"""

import os
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from datastudio.errors import DataStudioError

REPORT_NAME = "report.txt"
AUDIT_NAME = "audit_log.csv"


def safe_write(path: Path, write: Callable[[Path], None]) -> Path:
    """Call `write` with a temporary path, then move the result to `path`."""
    temporary = path.with_name(f"{path.stem}.tmp{path.suffix}")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write(temporary)
        os.replace(temporary, path)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise DataStudioError(
            f"Nie można zapisać pliku {path}: {error.strerror or error}",
            "Zamknij plik, jeśli jest otwarty w innym programie (np. w Excelu), albo wybierz inny katalog.",
        ) from error
    return path


def save_csv(frame: pd.DataFrame, path: Path) -> Path:
    return safe_write(path, lambda target: frame.to_csv(target, index=False, encoding="utf-8-sig"))


def save_text(text: str, path: Path) -> Path:
    return safe_write(path, lambda target: target.write_text(text, encoding="utf-8"))


def save_report(folder: Path, report: str, audit: pd.DataFrame) -> list[Path]:
    """Write the change report and the audit log to `folder` (report.txt, audit_log.csv)."""
    return [save_text(report, folder / REPORT_NAME), save_csv(audit, folder / AUDIT_NAME)]
