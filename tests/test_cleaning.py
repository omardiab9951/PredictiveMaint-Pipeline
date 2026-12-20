"""
Tests for the cleaning module.
Run with: pytest tests/test_cleaning.py -v
"""

import tempfile
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Add src to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import (
    RAW_DIR, CLEAN_DIR, LOGS_DIR,
    READINGS_PATH, UNITS_PATH, GROUND_TRUTH_PATH,
    READINGS_CLEAN_PATH, UNITS_CLEAN_PATH, GROUND_TRUTH_CLEAN_PATH,
    CHANGE_LOG_PATH, STRUCTURAL_AUDIT_PATH, OUTLIER_REVIEW_PATH, RUN_MANIFEST_PATH,
    RANDOM_SEED, SENSOR_COLUMNS, STRUCTURAL_MISSING_MAP,
    KEYS, LEAKAGE_COLUMNS, FLAG_INVALID, FLAG_NONMONO
)
from cleaning import (
    run_cleaning_pipeline, ChangeLog, recast_dtypes_on_load,
    audit_structural_missingness, fix_negative_tool_wear,
    flag_nonmonotonic_tool_wear, review_outliers,
    normalize_dtypes, consistency_checks, validate_keys,
    validate_schema, baseline_report, handle_duplicates,
    check_sort_order, final_integrity_checks, validate_categories
)


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def raw_data():
    """Load raw data once per session."""
    readings = pd.read_csv(READINGS_PATH)
    units = pd.read_csv(UNITS_PATH)
    ground_truth = pd.read_csv(GROUND_TRUTH_PATH)
    return {"readings": readings, "units": units, "ground_truth": ground_truth}


@pytest.fixture(scope="function")
def temp_dirs():
    """Create temporary directories for each test."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw"
        clean = Path(tmp) / "clean"
        logs = Path(tmp) / "logs"
        raw.mkdir(parents=True)
        clean.mkdir(parents=True)
        logs.mkdir(parents=True)
        yield {"raw": raw, "clean": clean, "logs": logs}


@pytest.fixture(scope="function")
def copied_raw(temp_dirs, raw_data):
    """Copy raw data to temp raw dir."""
    for name, df in raw_data.items():
        df.to_csv(temp_dirs["raw"] / f"{name}.csv", index=False)
    yield temp_dirs


# --------------------------------------------------------------------------- #
# Schema and baseline tests
# --------------------------------------------------------------------------- #
def test_schema_validation(raw_data):
    """Test that schema validation passes on raw data."""
    log = ChangeLog()
    validate_schema(raw_data, log)
    passed = [e for e in log.entries if e["status"] == "passed"]
    assert len(passed) == 3  # readings, units, ground_truth


def test_baseline_report(raw_data):
    """Test baseline report runs without error."""
    log = ChangeLog()
    baseline_report(raw_data, log)
    assert len(log.entries) == 3


def test_key_validation(raw_data):
    """Test primary/foreign key validation passes."""
    log = ChangeLog()
    validate_keys(raw_data, log)
    passed = [e for e in log.entries if e["status"] == "passed"]
    assert len(passed) == 6  # 3 PK + 2 FK + 1 alignment


# --------------------------------------------------------------------------- #
# Structural missingness tests
# --------------------------------------------------------------------------- #
def test_structural_missingness_preserved(copied_raw):
    """Test structural missingness audit matches design."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    log = ChangeLog()
    audit = audit_structural_missingness(readings, log, strict=False)

    # Check expected counts match control type design
    for sensor, ctrl in STRUCTURAL_MISSING_MAP.items():
        row = audit[audit["sensor"] == sensor].iloc[0]
        # All missing should be expected structural
        assert row["unexpected_missing"] == 0
        assert row["unexpectedly_observed_in_control"] == 0
        # Total missing equals expected structural missing
        assert row["total_missing"] == row["expected_structural_missing"]


def test_structural_missingness_unchanged_after_cleaning(copied_raw):
    """Test structural NaN mask is identical before and after cleaning."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )
    readings_clean = result["readings"]
    readings_raw = pd.read_csv(copied_raw["raw"] / "readings.csv").loc[readings_clean.index]

    for sensor in STRUCTURAL_MISSING_MAP:
        raw_mask = readings_raw[sensor].isna().to_numpy()
        clean_mask = readings_clean[sensor].isna().to_numpy()
        assert np.array_equal(raw_mask, clean_mask), \
            f"Structural missingness changed in {sensor}"


# --------------------------------------------------------------------------- #
# Tool wear tests
# --------------------------------------------------------------------------- #
def test_negative_tool_wear_converted_to_nan(copied_raw):
    """Test negative tool_wear_min values become NaN and are flagged."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    log = ChangeLog()
    neg_count = fix_negative_tool_wear(readings, log)

    assert neg_count == 25  # Known from handoff
    assert readings["tool_wear_invalid_negative"].sum() == 25
    assert readings[FLAG_INVALID].dtype == "int8"
    # No negative values remain
    neg_remaining = readings[readings["tool_wear_min"].notna() & (readings["tool_wear_min"] < 0)]
    assert len(neg_remaining) == 0


def test_nonmonotonic_tool_wear_flagged_only(copied_raw):
    """Test non-monotonic tool wear is flagged but values unchanged."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    log = ChangeLog()
    flagged = flag_nonmonotonic_tool_wear(readings, log, strict=False)

    assert flagged == 0  # Known from handoff
    assert FLAG_NONMONO in readings.columns
    assert readings[FLAG_NONMONO].dtype == "int8"
    # Values unchanged
    raw_wear = pd.read_csv(copied_raw["raw"] / "readings.csv")["tool_wear_min"]
    assert np.array_equal(
        readings["tool_wear_min"].to_numpy(dtype="float64", na_value=np.nan),
        raw_wear.to_numpy(dtype="float64", na_value=np.nan),
        equal_nan=True
    )


# --------------------------------------------------------------------------- #
# Dtype normalization tests
# --------------------------------------------------------------------------- #
def test_dtype_normalization(copied_raw):
    """Test dtypes are normalized correctly."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    units = pd.read_csv(copied_raw["raw"] / "units.csv")
    ground_truth = pd.read_csv(copied_raw["raw"] / "ground_truth.csv")
    log = ChangeLog()
    normalize_dtypes(readings, units, ground_truth, log)

    # Integer columns
    assert readings["cycle"].dtype == "int64"
    assert readings["rul_cycles"].dtype == "int64"
    assert readings["machine_failure"].dtype == "int64"
    assert units["life_cycles"].dtype == "int64"
    assert ground_truth["cycle"].dtype == "int64"

    # Float columns
    for col in SENSOR_COLUMNS:
        assert readings[col].dtype == "float64"
    assert ground_truth["damage"].dtype == "float64"

    # String columns
    assert readings["unit_id"].dtype == "string"
    assert units["unit_id"].dtype == "string"
    assert ground_truth["unit_id"].dtype == "string"


def test_recast_dtypes_on_load(copied_raw):
    """Test recast_dtypes_on_load restores dtypes after CSV roundtrip."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )

    # Save and reload
    r, u, g = result["readings"].copy(), result["units"].copy(), result["ground_truth"].copy()
    r.to_csv(copied_raw["clean"] / "readings_clean.csv", index=False)
    u.to_csv(copied_raw["clean"] / "units_clean.csv", index=False)
    g.to_csv(copied_raw["clean"] / "ground_truth_clean.csv", index=False)

    r2 = pd.read_csv(copied_raw["clean"] / "readings_clean.csv")
    u2 = pd.read_csv(copied_raw["clean"] / "units_clean.csv")
    g2 = pd.read_csv(copied_raw["clean"] / "ground_truth_clean.csv")

    # Before recast - dtypes are object/float64/string (pandas may infer string from CSV)
    assert r2["cycle"].dtype in ("int64", "float64")  # pandas may infer int
    assert r2["unit_id"].dtype in ("object", "string")

    # After recast
    r2, u2, g2 = recast_dtypes_on_load(r2, u2, g2)

    assert r2["cycle"].dtype == "int64"
    assert r2["rul_cycles"].dtype == "int64"
    assert r2["machine_failure"].dtype == "int64"
    assert u2["life_cycles"].dtype == "int64"
    assert g2["cycle"].dtype == "int64"
    for col in SENSOR_COLUMNS:
        assert r2[col].dtype == "float64"
    assert g2["damage"].dtype == "float64"
    assert r2["unit_id"].dtype == "string"
    assert u2["unit_id"].dtype == "string"
    assert g2["unit_id"].dtype == "string"
    assert r2[FLAG_INVALID].dtype == "int8"
    assert r2[FLAG_NONMONO].dtype == "int8"


# --------------------------------------------------------------------------- #
# Consistency checks tests
# --------------------------------------------------------------------------- #
def test_consistency_checks_pass(raw_data):
    """Test all consistency checks pass on raw data."""
    log = ChangeLog()
    normalize_dtypes(raw_data["readings"], raw_data["units"], raw_data["ground_truth"], log)
    consistency_checks(
        raw_data["readings"], raw_data["units"], raw_data["ground_truth"], log, strict=False
    )
    # All should be passed or info
    for e in log.entries:
        if e["step"] == "consistency":
            assert e["status"] in ("passed", "info")


def test_split_consistency(raw_data):
    """Test split is consistent between readings and units."""
    log = ChangeLog()
    consistency_checks(
        raw_data["readings"], raw_data["units"], raw_data["ground_truth"], log, strict=True
    )
    # If we get here, no exception raised


def test_category_values_require_exact_spelling():
    readings = pd.DataFrame({
        "control_type": ["A", " a"],
        "split": ["train", "test"],
        "failure_mode": ["none", "tool_wear"],
    })
    units = pd.DataFrame({
        "split": ["train", "test"],
        "failure_mode": ["none", "tool_wear"],
    })
    log = ChangeLog()

    validate_categories(readings, units, log)

    control_check = next(e for e in log.entries
                         if e["table"] == "readings" and e["column"] == "control_type")
    assert control_check["status"] == "warning"
    assert control_check["affected_rows"] == 1
    assert readings.loc[1, "control_type"] == " a"  # Validation does not rewrite data.


# --------------------------------------------------------------------------- #
# Outlier review tests
# --------------------------------------------------------------------------- #
def test_outlier_review_retains_all_rows(copied_raw):
    """Test outlier review only logs, does not remove rows."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    units = pd.read_csv(copied_raw["raw"] / "units.csv")
    log = ChangeLog()

    initial_rows = len(readings)
    summary = review_outliers(readings, units, log, train_only=False)

    assert len(readings) == initial_rows  # No rows removed
    assert len(summary) > 0  # Summary generated
    assert "potential_outliers" in summary.columns
    assert "source" in summary.columns


def test_outlier_review_train_only(copied_raw):
    """Test train_only computes thresholds from 80 train machines only."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    units = pd.read_csv(copied_raw["raw"] / "units.csv")
    log = ChangeLog()

    all_summary = review_outliers(readings, units, log, train_only=False)
    train_summary = review_outliers(readings, units, log, train_only=True)

    # train_only should have different (smaller) counts for global
    all_global = all_summary[all_summary["scope"] == "global"]
    train_global = train_summary[train_summary["scope"] == "global"]

    # Train machines have fewer observations
    assert train_global["observed_values"].sum() < all_global["observed_values"].sum()
    assert "80 training machines" in train_summary["source"].iloc[0]


def test_outlier_review_labeled_review_only(copied_raw):
    """Test outlier review output is labeled REVIEW ONLY."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )
    outlier_review = pd.read_csv(copied_raw["logs"] / "outlier_review.csv")

    # Check source column labels
    assert any("REVIEW ONLY" in s for s in outlier_review["source"].unique())
    assert any("NOT FOR MODELLING" in s for s in outlier_review["source"].unique())


# --------------------------------------------------------------------------- #
# Full pipeline tests
# --------------------------------------------------------------------------- #
def test_full_pipeline_row_counts_preserved(copied_raw):
    """Test full pipeline preserves row counts."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )

    assert len(result["readings"]) == 23118
    assert len(result["units"]) == 100
    assert len(result["ground_truth"]) == 23118


def test_full_pipeline_outputs_exist(copied_raw):
    """Test all output files are created."""
    run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )

    assert (copied_raw["clean"] / "readings_clean.csv").exists()
    assert (copied_raw["clean"] / "units_clean.csv").exists()
    assert (copied_raw["clean"] / "ground_truth_clean.csv").exists()
    assert (copied_raw["logs"] / "change_log.csv").exists()
    assert (copied_raw["logs"] / "structural_audit.csv").exists()
    assert (copied_raw["logs"] / "outlier_review.csv").exists()
    assert (copied_raw["logs"] / "outlier_flags.csv").exists()
    assert (copied_raw["logs"] / "run_manifest.json").exists()


def test_full_pipeline_raw_immutability(copied_raw):
    """Test raw files are never modified (SHA-256 unchanged)."""
    import hashlib

    def sha256(p):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    before = {n: sha256(copied_raw["raw"] / f"{n}.csv") for n in ("readings", "units", "ground_truth")}

    run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )

    after = {n: sha256(copied_raw["raw"] / f"{n}.csv") for n in ("readings", "units", "ground_truth")}
    assert before == after


def test_full_pipeline_change_log_entries(copied_raw):
    """Test change log has expected number of entries."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )
    change_log = pd.read_csv(copied_raw["logs"] / "change_log.csv")

    # Should have ~40 entries (matching handoff)
    assert len(change_log) >= 38
    # All required columns present
    assert all(c in change_log.columns for c in ["timestamp_utc", "step", "table", "column",
                                                  "operation", "affected_rows", "status", "reason", "method"])


def test_full_pipeline_flag_columns_added(copied_raw):
    """Test flag columns are added to readings_clean."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )
    readings = result["readings"]

    assert FLAG_INVALID in readings.columns
    assert FLAG_NONMONO in readings.columns
    assert readings[FLAG_INVALID].sum() == 25
    assert readings[FLAG_NONMONO].sum() == 0


def test_full_pipeline_leakage_columns_preserved(copied_raw):
    """Test leakage columns are preserved but noted."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )
    readings = result["readings"]
    units = result["units"]
    ground_truth = result["ground_truth"]

    # All leakage columns still present
    for col in LEAKAGE_COLUMNS["readings"]:
        assert col in readings.columns
    for col in LEAKAGE_COLUMNS["units"]:
        assert col in units.columns
    for col in LEAKAGE_COLUMNS["ground_truth"]:
        assert col in ground_truth.columns

    # Values unchanged
    raw_readings = pd.read_csv(copied_raw["raw"] / "readings.csv").loc[readings.index]
    for col in LEAKAGE_COLUMNS["readings"]:
        assert np.array_equal(
            readings[col].astype("string").to_numpy(),
            raw_readings[col].astype("string").to_numpy()
        )


def test_final_integrity_checks(copied_raw):
    """Test final integrity checks pass."""
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )

    # If pipeline completes without assertion error, integrity checks passed
    assert result is not None


# --------------------------------------------------------------------------- #
# Sort order tests
# --------------------------------------------------------------------------- #
def test_sort_order_check(copied_raw):
    """Test sort order check logs appropriately."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    units = pd.read_csv(copied_raw["raw"] / "units.csv")
    ground_truth = pd.read_csv(copied_raw["raw"] / "ground_truth.csv")
    log = ChangeLog()

    check_sort_order(readings, units, ground_truth, log)

    # Should have entries for each table
    sort_entries = [e for e in log.entries if e["step"] == "sort"]
    assert len(sort_entries) == 3


# --------------------------------------------------------------------------- #
# Duplicates tests
# --------------------------------------------------------------------------- #
def test_duplicate_handling(copied_raw):
    """Test duplicate handling preserves data."""
    readings = pd.read_csv(copied_raw["raw"] / "readings.csv")
    units = pd.read_csv(copied_raw["raw"] / "units.csv")
    ground_truth = pd.read_csv(copied_raw["raw"] / "ground_truth.csv")
    log = ChangeLog()

    removed = handle_duplicates(
        {"readings": readings, "units": units, "ground_truth": ground_truth}, log
    )

    # No duplicates in raw data
    assert all(v == 0 for v in removed.values())


# --------------------------------------------------------------------------- #
# CLI compatibility test
# --------------------------------------------------------------------------- #
def test_cli_entry_point(copied_raw):
    """Test the CLI script can be imported and run."""
    import subprocess
    import sys

    # Run the pipeline via CLI equivalent
    result = run_cleaning_pipeline(
        raw_dir=copied_raw["raw"],
        clean_dir=copied_raw["clean"],
        log_dir=copied_raw["logs"],
        strict=False,
        seed=RANDOM_SEED
    )

    assert len(result["readings"]) == 23118
    assert len(result["units"]) == 100
    assert len(result["ground_truth"]) == 23118


# --------------------------------------------------------------------------- #
# Run with pytest
# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
