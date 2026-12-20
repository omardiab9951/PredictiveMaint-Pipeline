import numpy as np
import pandas as pd

from src.validation import validate_dataframes


def mini_frames():
    readings = pd.DataFrame({
        "unit_id": ["M01", "M01", "M02", "M02"],
        "cycle": [1, 2, 1, 2],
        "rul_cycles": [1, 0, 1, 0],
        "machine_failure": [0, 1, 0, 1],
        "failure_mode": ["none", "tool_wear", "none", "power"],
        "tool_wear_min": [0.0, 10.0, 0.0, 10.0],
        "vibration_mm_s": [np.nan, np.nan, 1.0, 1.1],
        "torque_nm": [40.0, 41.0, np.nan, np.nan],
        "process_temperature_k": [310.0, 311.0, 310.0, 311.0],
        "air_temperature_k": [300.0, 300.1, 300.0, 300.1],
        "rotational_speed_rpm": [1500.0, 1490.0, 1500.0, 1490.0],
        "control_type": ["A", "A", "B", "B"],
        "split": ["train", "train", "test", "test"],
    })
    units = pd.DataFrame({
        "unit_id": ["M01", "M02"],
        "life_cycles": [2, 2],
        "split": ["train", "test"],
        "failure_mode": ["tool_wear", "power"],
    })
    ground_truth = pd.DataFrame({
        "unit_id": ["M01", "M01", "M02", "M02"],
        "cycle": [1, 2, 1, 2],
        "damage": [0.4, 1.0, 0.3, 1.0],
    })
    clean_readings = readings.assign(
        tool_wear_invalid_negative=np.zeros(4, dtype="int8"),
        tool_wear_nonmonotonic=np.zeros(4, dtype="int8"),
    )
    raw = {"readings": readings.copy(), "units": units.copy(), "ground_truth": ground_truth.copy()}
    clean = {"readings": clean_readings, "units": units.copy(), "ground_truth": ground_truth.copy()}
    return raw, clean


def check_row(report, check_id):
    return report.loc[report["check_id"] == check_id].iloc[0]


def test_negative_tool_wear_fails_range_check():
    raw, clean = mini_frames()
    raw["readings"].loc[0, "tool_wear_min"] = -1.0
    clean["readings"].loc[0, "tool_wear_min"] = -1.0

    report = validate_dataframes(raw, clean, expected_machines=2)

    assert check_row(report, "D01_TOOL_WEAR_NONNEGATIVE")["clean_issues"] == 1
    assert check_row(report, "D01_TOOL_WEAR_NONNEGATIVE")["status"] == "FAIL"


def test_cycle_gap_fails_cycle_check():
    raw, clean = mini_frames()
    raw["readings"].loc[1, "cycle"] = 3
    clean["readings"].loc[1, "cycle"] = 3

    report = validate_dataframes(raw, clean, expected_machines=2)

    assert check_row(report, "C02_CYCLE_CONSECUTIVE")["clean_issues"] == 1
    assert check_row(report, "C02_CYCLE_CONSECUTIVE")["status"] == "FAIL"


def test_unexpected_structural_missing_value_fails_check():
    raw, clean = mini_frames()
    raw["readings"].loc[2, "vibration_mm_s"] = np.nan
    clean["readings"].loc[2, "vibration_mm_s"] = np.nan

    report = validate_dataframes(raw, clean, expected_machines=2)

    assert check_row(report, "F01_STRUCTURAL_MISSINGNESS")["clean_issues"] == 1
    assert check_row(report, "F01_STRUCTURAL_MISSINGNESS")["status"] == "FAIL"


def test_valid_mini_dataset_passes_every_check():
    raw, clean = mini_frames()

    digests = {name: name for name in raw}
    report = validate_dataframes(raw, clean, expected_machines=2,
                                 raw_hashes=digests, manifest_hashes=digests)

    assert set(report["status"]) == {"PASS"}
    assert report["clean_issues"].sum() == 0
