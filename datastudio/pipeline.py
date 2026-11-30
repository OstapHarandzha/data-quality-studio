"""Command-line cleaning pipeline: python -m datastudio.pipeline FILE [options].

Writes cleaned.csv, report.txt (before/after, with correlations) and
audit_log.csv to the output directory; with --chart also before/after charts in
output/charts. Order of steps: full duplicates -> text in numeric columns ->
range rules -> missing values -> outliers -> ranges (--bin). Text entries in a
numeric column (e.g. "brak", "?") and range violations become missing values by
default, so the missing-value step can fill them. Outliers are only counted unless
columns are named explicitly.
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from datastudio import charts, cleaning, profile
from datastudio.charts import ChartSpec
from datastudio.errors import ColumnError, DataStudioError, RuleError
from datastudio.session import BOUND_ACTIONS, DataSession

MISSING_STRATEGIES = ("median", "mean", "mode", "drop")


@dataclass(frozen=True)
class RangeRule:
    column: str
    minimum: float | None
    maximum: float | None


@dataclass(frozen=True)
class BinRule:
    column: str
    bins: int


@dataclass(frozen=True)
class PipelineConfig:
    missing: str = "median"
    ranges: tuple[RangeRule, ...] = ()
    range_action: str = "missing"
    outlier_columns: tuple[str, ...] = ()
    outlier_action: str = "flag"
    iqr_factor: float = 1.5
    bins: tuple[BinRule, ...] = ()
    charts: tuple[ChartSpec, ...] = ()
    chart_formats: tuple[str, ...] = ("png",)


def parse_range(text: str) -> RangeRule:
    """Parse COLUMN:MIN:MAX; an empty MIN or MAX means no bound on that side."""
    parts = text.rsplit(":", 2)
    try:
        column, low, high = parts
        return RangeRule(column, float(low) if low else None, float(high) if high else None)
    except ValueError as error:
        raise RuleError(
            f"Niepoprawna reguła zakresu: {text}",
            "Użyj formatu KOLUMNA:MIN:MAX, np. housing_median_age:0:100.",
        ) from error


def parse_bin(text: str) -> BinRule:
    """Parse COLUMN:N (N = number of ranges)."""
    column, _, count = text.rpartition(":")
    if not column or not count.isdigit():
        raise RuleError(f"Niepoprawny podział na przedziały: {text}", "Użyj formatu KOLUMNA:N, np. HouseAge:5.")
    return BinRule(column, int(count))


def parse_chart(text: str) -> ChartSpec:
    """Parse KIND[:X[:Y]]; an empty X or Y means no column on that axis."""
    kind, *columns = text.split(":")
    if len(columns) > 2:
        raise RuleError(
            f"Niepoprawny opis wykresu: {text}",
            "Użyj formatu RODZAJ:X:Y, np. scatter:median_income:median_house_value.",
        )
    charts.get_chart_type(kind)
    x, y = (columns + [""] * 2)[:2]
    return ChartSpec(kind, x or None, y or None)


def numeric_view(frame: pd.DataFrame) -> pd.DataFrame:
    """Copy of `frame` with text entries of numeric columns read as missing values."""
    for column in cleaning.numeric_text_columns(frame):
        frame = cleaning.to_numeric(frame, column)
    return frame


def quality_findings(frame: pd.DataFrame, config: PipelineConfig) -> list[str]:
    """Describe detected problems without changing the data."""
    lines = []
    for column in cleaning.numeric_text_columns(frame):
        mask = cleaning.invalid_number_mask(frame, column)
        invalid = ", ".join(sorted(set(map(str, frame.loc[mask, column]))))
        lines.append(f"Tekst w kolumnie liczbowej {column}: {int(mask.sum())} (wartości: {invalid})")
    numeric = numeric_view(frame)
    for rule in config.ranges:
        count = int(cleaning.outside_mask(numeric, rule.column, rule.minimum, rule.maximum).sum())
        lines.append(f"Zakres {rule.column} [{rule.minimum}, {rule.maximum}]: rekordy poza zakresem: {count}")
    for column in profile.numeric_columns(numeric):
        lower, upper = cleaning.iqr_bounds(numeric, column, config.iqr_factor)
        count = int(cleaning.outside_mask(numeric, column, lower, upper).sum())
        lines.append(f"Outliery IQR (k={config.iqr_factor}) w {column}: {count}")
    return lines


def handle_missing(session: DataSession, strategy: str) -> None:
    if strategy == "drop":
        session.drop_missing()
        return
    numeric = profile.numeric_columns(session.current)
    for column in session.current.columns:
        if session.current[column].isna().any():
            # Mean and median do not exist for text, so text columns use the mode.
            session.fill_missing(column, strategy if column in numeric else "mode")


def clean(session: DataSession, config: PipelineConfig) -> None:
    session.drop_duplicates()
    for column in cleaning.numeric_text_columns(session.current):
        session.convert_to_numeric(column)
    for rule in config.ranges:
        session.handle_out_of_range(rule.column, rule.minimum, rule.maximum, config.range_action)
    handle_missing(session, config.missing)
    for column in config.outlier_columns:
        session.handle_outliers(column, config.outlier_action, config.iqr_factor)
    for rule in config.bins:
        session.bin_column(rule.column, rule.bins)


def before_view(session: DataSession, config: PipelineConfig) -> pd.DataFrame:
    """Raw data for the "before" panel of a chart: numbers read as numbers, same ranges as after."""
    frame = numeric_view(session.raw)
    for rule in config.bins:
        edges = cleaning.quantile_edges(session.current, rule.column, rule.bins)
        frame = cleaning.bin_column(frame, rule.column, edges)
    return frame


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


def correlation_lines(frame: pd.DataFrame) -> list[str]:
    try:
        return charts.correlation_summary(frame)
    except ColumnError as error:
        return [error.message]


def chart_name(index: int, spec: ChartSpec) -> str:
    parts = [f"{index:02d}", spec.kind, spec.x or "", spec.y or ""]
    return re.sub(r"[^\w-]+", "_", "_".join(part for part in parts if part))


def build_report(source: Path, session: DataSession, findings: list[str]) -> str:
    lines = ["RAPORT JAKOŚCI DANYCH", f"Plik: {source.name}", ""]
    lines += table_section("Przed czyszczeniem", session.raw)
    lines += ["== Reguły jakości (dane surowe) ==", *findings, ""]
    lines += ["== Wykonane operacje ==", session.audit_frame().to_string(index=False), ""]
    lines += table_section("Po czyszczeniu", session.current)
    return "\n".join(lines)


def run(source: Path, output: Path, config: PipelineConfig) -> DataSession:
    if config.missing not in MISSING_STRATEGIES:
        raise RuleError(
            f"Nieznana strategia braków: {config.missing}",
            f"Dostępne strategie: {', '.join(MISSING_STRATEGIES)}.",
        )
    session = DataSession.from_csv(source)
    findings = quality_findings(session.raw, config)
    clean(session, config)
    # Charts are built before anything is written, so a wrong chart leaves no partial output.
    before = before_view(session, config) if config.charts else session.raw
    figures = [
        (chart_name(index, spec), charts.before_after_chart(before, session.current, spec))
        for index, spec in enumerate(config.charts, start=1)
    ]
    try:
        output.mkdir(parents=True, exist_ok=True)
        session.current.to_csv(output / "cleaned.csv", index=False, encoding="utf-8-sig")
        session.audit_frame().to_csv(output / "audit_log.csv", index=False, encoding="utf-8-sig")
        (output / "report.txt").write_text(build_report(source, session, findings), encoding="utf-8")
    except OSError as error:
        raise DataStudioError(
            f"Nie można zapisać wyników w {output}: {error}",
            "Zamknij pliki otwarte w innym programie albo wybierz inny katalog.",
        ) from error
    for name, figure in figures:
        for fmt in config.chart_formats:
            charts.save_figure(figure, output / "charts" / f"{name}.{fmt}")
    return session


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m datastudio.pipeline", description="Czyszczenie pliku CSV.")
    parser.add_argument("source", type=Path, help="plik CSV")
    parser.add_argument("--output", type=Path, default=Path("output"), help="katalog wyników")
    parser.add_argument("--missing", choices=MISSING_STRATEGIES, default="median", help="strategia braków")
    parser.add_argument("--range", action="append", default=[], metavar="KOLUMNA:MIN:MAX", help="reguła zakresu")
    parser.add_argument("--range-action", choices=BOUND_ACTIONS, default="missing")
    parser.add_argument("--outlier-columns", nargs="*", default=[], help="kolumny, w których obsłużyć outliery")
    parser.add_argument("--outlier-action", choices=BOUND_ACTIONS, default="flag")
    parser.add_argument("--iqr-factor", type=float, default=1.5)
    parser.add_argument(
        "--bin", action="append", default=[], metavar="KOLUMNA:N", help="podział kolumny na N przedziałów kwantylowych"
    )
    parser.add_argument(
        "--chart", action="append", default=[], metavar="RODZAJ:X:Y", help="wykres przed/po (można podać kilka)"
    )
    parser.add_argument("--chart-formats", nargs="+", choices=charts.EXPORT_FORMATS, default=["png"])
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        config = PipelineConfig(
            missing=args.missing,
            ranges=tuple(parse_range(text) for text in args.range),
            range_action=args.range_action,
            outlier_columns=tuple(args.outlier_columns),
            outlier_action=args.outlier_action,
            iqr_factor=args.iqr_factor,
            bins=tuple(parse_bin(text) for text in args.bin),
            charts=tuple(parse_chart(text) for text in args.chart),
            chart_formats=tuple(args.chart_formats),
        )
        session = run(args.source, args.output, config)
    except DataStudioError as error:
        print(f"Błąd: {error.message}", file=sys.stderr)
        if error.hint:
            print(error.hint, file=sys.stderr)
        return 1
    print(session.audit_frame().to_string(index=False))
    print(f"Rekordy: {len(session.raw)} -> {len(session.current)}. Wyniki zapisano w: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
