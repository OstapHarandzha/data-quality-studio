"""Text report of a cleaning session: profile before, quality findings, operations, profile after.

The same report is written by the command-line pipeline and saved from the GUI.
"""

from pathlib import Path

import pandas as pd

from datastudio import charts, profile
from datastudio.errors import ColumnError
from datastudio.session import DataSession


def correlation_lines(frame: pd.DataFrame) -> list[str]:
    try:
        return charts.correlation_summary(frame)
    except ColumnError as error:
        return [error.message]


def table_section(title: str, frame: pd.DataFrame) -> list[str]:
    stats = profile.overview(frame)
    return [
        f"== {title} ==",
        f"Rekordy: {stats['rows']}, kolumny: {stats['columns']}, "
        f"pełne duplikaty: {stats['duplicates']}, brakujące komórki: {stats['missing_cells']}",
        "",
        profile.column_profile(frame).to_string(),
        "",
        profile.describe_numeric(frame).to_string(),
        "",
        "Najsilniejsze korelacje (Pearson):",
        *correlation_lines(frame),
        "",
    ]


def build_report(source: Path, session: DataSession, findings: list[str]) -> str:
    lines = ["RAPORT JAKOŚCI DANYCH", f"Plik: {source.name}", ""]
    lines += table_section("Przed czyszczeniem", session.raw)
    lines += ["== Reguły jakości (dane surowe) ==", *findings, ""]
    lines += ["== Wykonane operacje ==", session.audit_frame().to_string(index=False), ""]
    lines += table_section("Po czyszczeniu", session.current)
    return "\n".join(lines)
