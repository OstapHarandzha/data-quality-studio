import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

from datastudio.loading import load_csv
from datastudio.pipeline import main

SAMPLES = Path(__file__).parent.parent / "samples"


def test_pipeline_writes_cleaned_csv_and_audit_log(tmp_path):
    source = SAMPLES / "housing_comma.csv"
    assert main([str(source), "--output", str(tmp_path), "--range", "housing_median_age:0:100"]) == 0

    cleaned = load_csv(tmp_path / "cleaned.csv")  # the export can be loaded again
    assert cleaned.shape == (13, 10)
    assert cleaned.isna().sum().sum() == 0
    assert cleaned["housing_median_age"].min() >= 0

    audit = pd.read_csv(tmp_path / "audit_log.csv")
    assert list(audit["affected"]) == [1, 1, 1, 2, 1]


def test_pipeline_saves_before_after_charts(tmp_path):
    source = SAMPLES / "housing_comma.csv"
    assert main([str(source), "--output", str(tmp_path), "--chart", "histogram:median_income"]) == 0
    assert (tmp_path / "charts" / "01_histogram_median_income.png").exists()


def test_pipeline_handles_teacher_format_with_text_in_numeric_columns(tmp_path):
    source = SAMPLES / "housing_teacher_format.csv"
    arguments = ["--range", "HouseAge:0:100", "--range", "Latitude:32:42", "--bin", "MedInc:3"]
    assert main([str(source), "--output", str(tmp_path), *arguments, "--chart", "bar:MedInc_bin:MedHouseVal"]) == 0

    cleaned = load_csv(tmp_path / "cleaned.csv")
    assert cleaned.shape == (12, 10)
    assert cleaned.isna().sum().sum() == 0
    assert cleaned["MedInc"].dtype == "float64" and cleaned["Population"].dtype == "float64"
    assert cleaned["HouseAge"].min() >= 0 and cleaned["Latitude"].max() <= 42

    audit = pd.read_csv(tmp_path / "audit_log.csv")
    converted = audit[audit["operation"] == "Tekst w kolumnie liczbowej"]
    assert list(converted["affected"]) == [1, 1]
    assert (tmp_path / "charts" / "01_bar_MedInc_bin_MedHouseVal.png").exists()


def test_redirected_output_with_polish_letters_does_not_crash(tmp_path):
    # Run as a separate process: only then stdout is a pipe with the Windows ANSI code page.
    environment = {key: value for key, value in os.environ.items() if key not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    command = [sys.executable, "-m", "datastudio.pipeline", str(SAMPLES / "housing_comma.csv"), "--output", str(tmp_path)]
    result = subprocess.run(command, capture_output=True, cwd=SAMPLES.parent, env=environment, timeout=120)

    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    assert "Usunięcie duplikatów" in result.stdout.decode("utf-8")
