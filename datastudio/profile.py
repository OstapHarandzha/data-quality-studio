"""Data profile: size, types, missing values, duplicates, uniqueness, statistics,
and a list of detected quality problems (detection only, the data is not changed)."""

from collections.abc import Iterable

import pandas as pd

from datastudio import cleaning


def numeric_columns(frame: pd.DataFrame) -> list[str]:
    return list(frame.select_dtypes("number").columns)


def overview(frame: pd.DataFrame) -> dict[str, int]:
    """Table-level numbers: size, full duplicates and missing cells."""
    return {
        "rows": len(frame),
        "columns": frame.shape[1],
        "duplicates": int(frame.duplicated().sum()),
        "missing_cells": int(frame.isna().sum().sum()),
    }


def column_profile(frame: pd.DataFrame) -> pd.DataFrame:
    """One row per column: type, missing count and percent, unique values."""
    return pd.DataFrame(
        {
            "dtype": frame.dtypes.astype(str),
            "missing": frame.isna().sum(),
            "missing_pct": frame.isna().mean().mul(100).round(2),
            "unique": frame.nunique(dropna=True),
        }
    )


def describe_numeric(frame: pd.DataFrame) -> pd.DataFrame:
    """Descriptive statistics of numeric columns (empty frame if there are none)."""
    numeric = frame[numeric_columns(frame)]
    if numeric.shape[1] == 0:
        return pd.DataFrame()
    return numeric.describe().T.round(3)


def numeric_view(frame: pd.DataFrame) -> pd.DataFrame:
    """Copy of `frame` with text entries of numeric columns read as missing values."""
    for column in cleaning.numeric_text_columns(frame):
        frame = cleaning.to_numeric(frame, column)
    return frame


def quality_findings(
    frame: pd.DataFrame,
    ranges: Iterable[tuple[str, float | None, float | None]] = (),
    iqr_factor: float = 1.5,
) -> list[str]:
    """Problems found in the data: text in numeric columns, range violations, IQR outliers."""
    lines = []
    for column in cleaning.numeric_text_columns(frame):
        mask = cleaning.invalid_number_mask(frame, column)
        invalid = ", ".join(sorted(set(map(str, frame.loc[mask, column]))))
        lines.append(f"Tekst w kolumnie liczbowej {column}: {int(mask.sum())} (wartości: {invalid})")
    numeric = numeric_view(frame)
    for column, minimum, maximum in ranges:
        count = int(cleaning.outside_mask(numeric, column, minimum, maximum).sum())
        lines.append(f"Zakres {column} [{minimum}, {maximum}]: rekordy poza zakresem: {count}")
    for column in numeric_columns(numeric):
        lower, upper = cleaning.iqr_bounds(numeric, column, iqr_factor)
        count = int(cleaning.outside_mask(numeric, column, lower, upper).sum())
        lines.append(f"Outliery IQR (k={iqr_factor}) w {column}: {count}")
    return lines
