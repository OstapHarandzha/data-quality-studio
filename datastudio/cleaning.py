"""Cleaning operations as pure functions.

Every function returns a new DataFrame or a boolean mask and never changes its
input, so the raw data of a session stays intact. Detection (masks) is separate
from the decision what to do with the detected rows.

Outliers use the IQR rule: a value is an outlier when it lies below
Q1 - k * IQR or above Q3 + k * IQR (k = 1.5 by default). Missing values are
never reported as out of range or as outliers.

Invalid values: a text column in which at least NUMERIC_SHARE of the filled cells
are numbers is a numeric column with invalid entries (e.g. "brak", "?", "error").
Converting it turns those entries into missing values; nothing else changes.

Ranges: a numeric column can be grouped into quantile ranges (about the same
number of records in each) stored in a new ordered category column <column>_bin,
so that bar and box charts can use it. The source column is not changed.
"""

import math

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_numeric_dtype

from datastudio.errors import ColumnError, RuleError

FILL_STRATEGIES = ("mean", "median", "mode")
NUMERIC_SHARE = 0.9
MIN_BINS, MAX_BINS = 2, 20


def require_column(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        raise ColumnError(
            f"Brak kolumny: {column}",
            f"Wybierz jedną z kolumn: {', '.join(map(str, frame.columns))}.",
        )
    return frame[column]


def require_numeric(frame: pd.DataFrame, column: str) -> pd.Series:
    series = require_column(frame, column)
    if not is_numeric_dtype(series) or is_bool_dtype(series):
        raise ColumnError(
            f"Kolumna {column} nie jest liczbowa (typ: {series.dtype})",
            "Wybierz kolumnę liczbową.",
        )
    return series


def drop_duplicates(frame: pd.DataFrame, subset: list[str] | None = None) -> pd.DataFrame:
    """Remove repeated rows, keeping the first one. `subset` = key columns, None = full rows."""
    for column in subset or []:
        require_column(frame, column)
    return frame.drop_duplicates(subset=subset).copy()


def drop_missing(frame: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """Remove rows with a missing value in `columns` (None = in any column)."""
    for column in columns or []:
        require_column(frame, column)
    return frame.dropna(subset=columns).copy()


def fill_value(frame: pd.DataFrame, column: str, strategy: str):
    """Value used to fill missing cells of a column: mean, median or mode."""
    if strategy not in FILL_STRATEGIES:
        raise RuleError(
            f"Nieznana strategia uzupełniania: {strategy}",
            f"Dostępne strategie: {', '.join(FILL_STRATEGIES)}.",
        )
    series = require_column(frame, column) if strategy == "mode" else require_numeric(frame, column)
    if series.dropna().empty:
        raise RuleError(
            f"Kolumna {column} nie zawiera żadnej wartości",
            "Usuń tę kolumnę z operacji albo usuń rekordy z brakami.",
        )
    if strategy == "mean":
        return series.mean()
    if strategy == "median":
        return series.median()
    return series.mode().iloc[0]


def fill_missing(frame: pd.DataFrame, column: str, value) -> pd.DataFrame:
    result = frame.copy()
    result[column] = result[column].fillna(value)
    return result


def validate_bounds(lower: float | None, upper: float | None) -> None:
    if lower is None and upper is None:
        raise RuleError("Reguła zakresu nie ma żadnej granicy", "Podaj minimum, maksimum albo obie wartości.")
    if any(bound is not None and math.isnan(bound) for bound in (lower, upper)):
        raise RuleError("Granica zakresu nie jest liczbą", "Podaj granice jako liczby, np. 0 i 100.")
    if lower is not None and upper is not None and lower > upper:
        raise RuleError(
            f"Minimum ({lower}) jest większe od maksimum ({upper})",
            "Zamień granice miejscami.",
        )


def outside_mask(frame: pd.DataFrame, column: str, lower: float | None, upper: float | None) -> pd.Series:
    """True for rows whose value lies below `lower` or above `upper`."""
    validate_bounds(lower, upper)
    values = require_numeric(frame, column)
    mask = pd.Series(False, index=frame.index)
    if lower is not None:
        mask |= values < lower
    if upper is not None:
        mask |= values > upper
    return mask


def iqr_bounds(frame: pd.DataFrame, column: str, factor: float = 1.5) -> tuple[float, float]:
    """Outlier fences of a column. A constant or empty column gets infinite fences (no outliers)."""
    if not factor > 0:
        raise RuleError(f"Współczynnik IQR musi być dodatni (podano {factor})", "Użyj np. 1.5 albo 3.")
    values = require_numeric(frame, column)
    q1, q3 = values.quantile(0.25), values.quantile(0.75)
    iqr = q3 - q1
    if pd.isna(iqr) or iqr == 0:
        return -math.inf, math.inf
    return float(q1 - factor * iqr), float(q3 + factor * iqr)


def remove_rows(frame: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    return frame[~mask].copy()


def set_missing(frame: pd.DataFrame, column: str, mask: pd.Series) -> pd.DataFrame:
    result = frame.copy()
    result[column] = result[column].mask(mask)
    return result


def clip_column(frame: pd.DataFrame, column: str, lower: float | None, upper: float | None) -> pd.DataFrame:
    result = frame.copy()
    result[column] = result[column].clip(lower, upper)
    return result


def flag_rows(frame: pd.DataFrame, mask: pd.Series, flag_column: str) -> pd.DataFrame:
    result = frame.copy()
    result[flag_column] = mask
    return result


def _is_numeric(series: pd.Series) -> bool:
    return is_numeric_dtype(series) and not is_bool_dtype(series)


def invalid_number_mask(frame: pd.DataFrame, column: str) -> pd.Series:
    """True for filled cells of `column` that cannot be read as numbers."""
    series = require_column(frame, column)
    if _is_numeric(series):
        return pd.Series(False, index=frame.index)
    return series.notna() & pd.to_numeric(series, errors="coerce").isna()


def is_numeric_text(series: pd.Series) -> bool:
    """A text column whose filled cells are mostly numbers (see NUMERIC_SHARE)."""
    filled = series.dropna()
    if _is_numeric(series) or is_bool_dtype(series) or filled.empty or isinstance(filled.dtype, pd.CategoricalDtype):
        return False
    return bool(pd.to_numeric(filled, errors="coerce").notna().mean() >= NUMERIC_SHARE)


def numeric_text_columns(frame: pd.DataFrame) -> list[str]:
    """Text columns that hold numbers with a few invalid entries."""
    return [column for column in frame.columns if is_numeric_text(frame[column])]


def to_numeric(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    """Read `column` as numbers; entries that are not numbers become missing values."""
    result = frame.copy()
    result[column] = pd.to_numeric(require_column(frame, column), errors="coerce")
    return result


def quantile_edges(frame: pd.DataFrame, column: str, bins: int) -> list[float]:
    """Edges of `bins` quantile ranges (fewer when many values repeat)."""
    if not MIN_BINS <= bins <= MAX_BINS:
        raise RuleError(
            f"Liczba przedziałów musi być od {MIN_BINS} do {MAX_BINS} (podano {bins})", "Użyj np. 4 albo 5."
        )
    values = require_numeric(frame, column).dropna()
    edges = sorted(set(values.quantile(np.linspace(0, 1, bins + 1)).tolist()))
    if len(edges) < MIN_BINS + 1:
        raise RuleError(
            f"Kolumna {column} ma za mało różnych wartości, by podzielić ją na przedziały",
            "Wybierz kolumnę liczbową o większej liczbie różnych wartości.",
        )
    return edges


def _edge_labels(edges: list[float]) -> list[str]:
    """Range labels such as "1–17"; more digits only when needed to keep them distinct."""
    for digits in range(4, 12):
        labels = [f"{low:.{digits}g}–{high:.{digits}g}" for low, high in zip(edges, edges[1:])]
        if len(set(labels)) == len(labels):
            return labels
    return [f"{low!r}–{high!r}" for low, high in zip(edges, edges[1:])]


def bin_column(frame: pd.DataFrame, column: str, edges: list[float]) -> pd.DataFrame:
    """Add <column>_bin: the range of each value (values outside the edges stay missing)."""
    values = require_numeric(frame, column)
    codes = pd.cut(values, edges, include_lowest=True, labels=False)
    result = frame.copy()
    result[f"{column}_bin"] = pd.Categorical.from_codes(
        codes.fillna(-1).astype(int), categories=_edge_labels(edges), ordered=True
    )
    return result
