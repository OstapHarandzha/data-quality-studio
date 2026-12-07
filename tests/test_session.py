import pandas as pd
import pytest

from datastudio import cleaning, profile
from datastudio.errors import RuleError
from datastudio.session import DataSession


def make_session() -> DataSession:
    return DataSession(
        pd.DataFrame(
            {
                "id": [1, 2, 2, 3, 4, 5],
                "age": [10.0, 20.0, 20.0, None, 30.0, 200.0],
                "city": ["Kraków", "Gdańsk", "Gdańsk", "Kraków", None, "Kraków"],
            }
        )
    )


def test_only_full_duplicates_are_removed_and_logged():
    session = make_session()
    assert session.drop_duplicates() == 1
    assert list(session.current["id"]) == [1, 2, 3, 4, 5]
    entry = session.audit_log[-1]
    assert (entry.rows_before, entry.rows_after, entry.affected) == (6, 5, 1)


@pytest.mark.parametrize(
    ("column", "strategy", "expected"),
    [("age", "median", 20.0), ("city", "mode", "Kraków")],
    ids=["numeric_median", "text_mode"],
)
def test_missing_values_are_filled_only_in_the_chosen_column(column, strategy, expected):
    session = make_session()
    assert session.fill_missing(column, strategy) == 1
    assert session.current[column].isna().sum() == 0
    assert expected in list(session.current[column])
    others = session.raw.columns.drop(column)
    pd.testing.assert_frame_equal(session.current[others], session.raw[others])


def test_rows_with_missing_values_are_removed_and_counted():
    session = make_session()
    assert session.drop_missing() == 2  # one missing age, one missing city
    assert list(session.current["id"]) == [1, 2, 2, 5]
    entry = session.audit_log[-1]
    assert (entry.rows_before, entry.rows_after, entry.affected) == (6, 4, 2)


@pytest.mark.parametrize(
    ("action", "expected_age"),
    [
        ("missing", [10.0, 20.0, 20.0, None, 30.0, None]),
        ("clip", [10.0, 20.0, 20.0, None, 30.0, 100.0]),
        ("remove", [10.0, 20.0, 20.0, None, 30.0]),
    ],
    ids=["missing", "clip", "remove"],
)
def test_range_action_changes_only_the_value_outside_the_range(action, expected_age):
    session = make_session()
    assert session.handle_out_of_range("age", 0, 100, action) == 1
    actual = session.current["age"].reset_index(drop=True)
    pd.testing.assert_series_equal(actual, pd.Series(expected_age, dtype=float, name="age"))
    kept = session.current.index
    pd.testing.assert_frame_equal(session.current[["id", "city"]], session.raw.loc[kept, ["id", "city"]])


def test_range_rule_is_detected_without_changing_data():
    session = make_session()
    assert session.count_out_of_range("age", 0, 100) == 1
    pd.testing.assert_frame_equal(session.current, session.raw)
    assert session.audit_log == []


def test_iqr_outlier_is_flagged_and_its_value_is_kept():
    session = DataSession(pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 5.0, 100.0]}))
    assert session.handle_outliers("x", "flag") == 1  # fences: [-1.5, 8.5]
    assert list(session.current["x_outlier"]) == [False] * 5 + [True]
    assert list(session.current["x"]) == list(session.raw["x"])
    # the True/False flag column is not taken for a numeric column with text in it
    assert cleaning.numeric_text_columns(session.current) == []
    assert not any(line.startswith("Tekst") for line in profile.quality_findings(session.current))


def test_reset_restores_raw_data():
    session = make_session()
    session.drop_duplicates()
    session.handle_out_of_range("age", 0, 100, "remove")
    session.reset()
    pd.testing.assert_frame_equal(session.current, make_session().raw)


def test_text_in_numeric_column_becomes_missing_and_is_logged():
    session = DataSession(pd.DataFrame({"x": ["1.5", "brak", "2", None, "?"] + ["3"] * 25, "city": ["A"] * 30}))
    assert cleaning.numeric_text_columns(session.current) == ["x"]  # "city" is real text
    assert session.invalid_numbers("x") == ["?", "brak"]
    assert session.convert_to_numeric("x") == 2
    assert session.current["x"].isna().sum() == 3
    assert session.current["x"].iloc[0] == 1.5
    assert "brak" in session.audit_log[-1].parameters
    assert session.raw["x"].iloc[1] == "brak"  # raw data stays as loaded


def test_numeric_column_is_grouped_into_ordered_ranges():
    session = DataSession(pd.DataFrame({"age": [1.0, 5.0, 10.0, 20.0, 30.0, 40.0, 50.0, None]}))
    assert session.bin_column("age", 2) == 7
    ranges = session.current["age_bin"]
    assert list(ranges.cat.categories) == ["1–20", "20–50"]
    assert ranges.cat.ordered
    assert list(ranges.iloc[:2]) == ["1–20", "1–20"]
    assert pd.isna(ranges.iloc[-1])
    pd.testing.assert_series_equal(session.current["age"], session.raw["age"])


@pytest.mark.parametrize("bins", [1, 21], ids=["too_few", "too_many"])
def test_wrong_number_of_ranges_is_rejected(bins):
    session = DataSession(pd.DataFrame({"age": [1.0, 2.0, 3.0]}))
    with pytest.raises(RuleError, match="przedziałów"):
        session.bin_column("age", bins)


def make_income_session() -> DataSession:
    income = ["1.0", "2.0", "3.0", "4.0", "5.0", "6.0", "7.0", "8.0", "9.0", "10.0", "brak", "500.0"]
    return DataSession(pd.DataFrame({"income": income, "value": list(range(12))}))


def test_before_view_uses_the_same_ranges_as_the_current_data():
    session = make_income_session()
    session.convert_to_numeric("income")
    session.handle_out_of_range("income", 0, 100, "remove")
    session.bin_column("income", 2)

    before = session.before_view()

    assert len(before) == 12 and before["income"].dtype == "float64"  # raw rows, numbers read as numbers
    pd.testing.assert_index_equal(before["income_bin"].cat.categories, session.current["income_bin"].cat.categories)
    assert list(before["income_bin"].iloc[:2]) == list(session.current["income_bin"].iloc[:2])
    assert before["income_bin"].isna().sum() == 2  # "brak" and 500 are outside the edges of the current data
    assert session.raw["income"].iloc[10] == "brak" and "income_bin" not in session.raw.columns


def test_before_view_has_no_ranges_after_reset():
    session = make_income_session()
    session.convert_to_numeric("income")
    session.bin_column("income", 2)
    session.reset()

    assert "income_bin" not in session.before_view().columns
