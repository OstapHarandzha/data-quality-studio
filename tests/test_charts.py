import pandas as pd
import pytest

from datastudio import charts, cleaning
from datastudio.charts import CATEGORY, NUMERIC, ChartSpec
from datastudio.errors import ColumnError, RuleError


def make_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "income": [1.0, 2.0, 3.0, 4.0, 5.0, None],
            "value": [12.0, 19.0, 31.0, 42.0, 50.0, 60.0],
            "city": ["Kraków", "Gdańsk", "Kraków", "Lublin", "Gdańsk", "Kraków"],
            "constant": [7.0] * 6,
            "rooms": [1, 2, 2, 3, 3, 3],
        }
    )


@pytest.mark.parametrize(
    "spec",
    [
        ChartSpec("histogram", x="income"),
        ChartSpec("scatter", x="income", y="value"),
        ChartSpec("box", x="city", y="value"),
        ChartSpec("bar", x="city"),
    ],
    ids=["histogram", "scatter", "box", "bar"],
)
def test_chart_has_title_and_axis_labels(spec):
    ax = charts.build_chart(make_frame(), spec).axes[0]
    assert ax.get_title() and ax.get_xlabel() and ax.get_ylabel()


@pytest.mark.parametrize(
    ("spec", "error", "message"),
    [
        (ChartSpec("histogram", x="city"), ColumnError, "nie jest liczbowa"),
        (ChartSpec("histogram", x="constant"), ColumnError, "jest stała"),
        (ChartSpec("scatter", x="income"), RuleError, "Nie wybrano kolumny"),
    ],
    ids=["text_column", "constant_column", "no_selection"],
)
def test_invalid_chart_is_blocked_with_message_and_hint(spec, error, message):
    with pytest.raises(error, match=message) as info:
        charts.build_chart(make_frame(), spec)
    assert info.value.hint


def test_column_lists_match_chart_roles():
    frame = make_frame()
    assert charts.columns_for(frame, NUMERIC) == ["income", "value", "rooms"]
    assert charts.columns_for(frame, CATEGORY) == ["city", "rooms"]


def test_correlation_summary_starts_with_strongest_pair_and_warns_about_causation():
    lines = charts.correlation_summary(make_frame())
    assert lines[0].startswith("income – value")
    assert "Nie oznacza" in lines[-1]


def test_saved_chart_files_have_the_right_format(tmp_path):
    figure = charts.build_chart(make_frame(), ChartSpec("correlation"))
    for fmt, magic in [("png", b"\x89PNG"), ("pdf", b"%PDF"), ("svg", b"<?xml")]:
        assert charts.save_figure(figure, tmp_path / f"corr.{fmt}").read_bytes().startswith(magic)



def test_bar_chart_keeps_the_order_of_ranges():
    frame = cleaning.bin_column(pd.DataFrame({"value": [float(v) for v in range(2, 13)]}), "value", [2.0, 9.0, 10.0, 12.0])
    figure = charts.build_chart(frame, ChartSpec("bar", x="value_bin"))
    labels = [label.get_text() for label in figure.axes[0].get_xticklabels()]
    assert labels == ["2–9", "9–10", "10–12"]  # numeric order, not text order ("10–12" first)


def test_scatter_with_many_points_gives_a_small_svg(tmp_path):
    frame = pd.DataFrame({"x": range(20_000), "y": [value % 97 for value in range(20_000)]})
    figure = charts.build_chart(frame, ChartSpec("scatter", x="x", y="y"))
    path = charts.save_figure(figure, tmp_path / "scatter.svg")
    assert path.stat().st_size < 500_000  # points as one image; as vector shapes this is about 7 MB
    svg = path.read_text(encoding="utf-8")
    assert "<image" in svg  # the points
    assert "#DejaVuSans-" in svg  # labels stay vector text


def test_titles_of_the_before_after_correlation_fit_inside_the_figure():
    frame = make_frame()
    figure = charts.before_after_chart(frame, frame, ChartSpec("correlation"))
    figure.set_size_inches(7.2, 5.7)  # the chart area in the window: much narrower than the saved figure
    figure.draw_without_rendering()
    titled = [ax for ax in figure.axes if ax.get_title()]
    (colorbar,) = [ax for ax in figure.axes if not ax.get_title()]  # one colorbar shared by both matrices
    assert len(titled) == 2
    left, right = (ax.title.get_window_extent() for ax in titled)
    assert max(left.y1, right.y1) <= figure.bbox.y1  # the title is not cut off at the top
    assert left.x1 < right.x0  # the titles do not touch
    assert right.x1 < colorbar.get_window_extent().x0  # the colorbar does not cover a title
