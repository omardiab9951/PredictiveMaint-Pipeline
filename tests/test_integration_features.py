import numpy as np
import pandas as pd

from src.config import ALLOWED_FEATURES, FORBIDDEN_FEATURES
from src.features import build_model_ready, future_invariance_check
from src.integration import integrate_clean_tables


def mini_tables():
    readings = pd.DataFrame({
        "unit_id": ["U1"] * 3 + ["U2"] * 3,
        "cycle": [1, 2, 3, 1, 2, 3],
        "rul_cycles": [2, 1, 0, 2, 1, 0],
        "machine_failure": [0, 0, 1, 0, 0, 1],
        "failure_mode": ["none", "none", "tool_wear", "none", "none", "power"],
        "tool_wear_min": [0.0, 1.0, 2.0, 5.0, 6.0, 7.0],
        "vibration_mm_s": [np.nan, 2.0, 4.0, 10.0, np.nan, np.nan],
        "torque_nm": [40.0, 41.0, 42.0, 43.0, 44.0, 45.0],
        "process_temperature_k": [310.0, 311.0, 312.0, 310.0, 311.0, 312.0],
        "air_temperature_k": [300.0, 301.0, 302.0, 300.0, 301.0, 302.0],
        "rotational_speed_rpm": [1500.0, 1490.0, 1480.0, 1500.0, 1490.0, 1480.0],
        "control_type": ["A", "B", "C", "A", "B", "C"],
        "split": ["train"] * 3 + ["test"] * 3,
    })
    units = pd.DataFrame({
        "unit_id": ["U1", "U2"], "life_cycles": [3, 3],
        "split": ["train", "test"], "failure_mode": ["tool_wear", "power"],
    })
    ground_truth = pd.DataFrame({
        "unit_id": ["U1"] * 3 + ["U2"] * 3,
        "cycle": [1, 2, 3, 1, 2, 3],
        "damage": [0.2, 0.6, 1.0, 0.1, 0.5, 1.0],
    })
    return readings, units, ground_truth


def integrated_mini():
    return integrate_clean_tables(*mini_tables(), expected_rows=6, expected_machines=2)[0]


def test_join_keeps_input_row_count():
    integrated, checks = integrate_clean_tables(
        *mini_tables(), expected_rows=6, expected_machines=2
    )

    assert len(integrated) == 6
    assert checks.loc[checks.check_id == "I01_ROW_COUNT", "status"].item() == "PASS"


def test_forward_fill_uses_earlier_values_and_never_crosses_machines():
    ready, _ = build_model_ready(integrated_mini())

    u1 = ready.loc[ready.unit_id == "U1", "vibration_mm_s"].to_list()
    u2 = ready.loc[ready.unit_id == "U2", "vibration_mm_s"].to_list()
    assert np.isnan(u1[0])
    assert u1[1:] == [2.0, 4.0]
    assert u2 == [10.0, 10.0, 10.0]


def test_leading_gap_stays_nan():
    ready, _ = build_model_ready(integrated_mini())

    first_u1 = ready.loc[ready.unit_id == "U1"].iloc[0]
    assert pd.isna(first_u1["vibration_mm_s"])
    assert first_u1["was_missing_vibration_mm_s"] == 1


def test_rolling_features_are_invariant_to_future_sensor_changes():
    check = future_invariance_check(integrated_mini())

    assert check["status"] == "PASS"
    assert check["issues_found"] == 0


def test_forbidden_columns_are_excluded_from_allowed_features():
    assert set(FORBIDDEN_FEATURES).isdisjoint(ALLOWED_FEATURES)
