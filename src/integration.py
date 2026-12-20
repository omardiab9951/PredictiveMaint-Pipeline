"""Read-only joins for cleaned maintenance tables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import CLEAN_DIR


def load_clean_tables(clean_dir: Path = CLEAN_DIR) -> dict[str, pd.DataFrame]:
    """Load the three cleaned CSVs without writing to them."""
    return {
        "readings": pd.read_csv(clean_dir / "readings_clean.csv"),
        "units": pd.read_csv(clean_dir / "units_clean.csv"),
        "ground_truth": pd.read_csv(clean_dir / "ground_truth_clean.csv"),
    }


def integrate_clean_tables(readings: pd.DataFrame, units: pd.DataFrame,
                           ground_truth: pd.DataFrame, expected_rows: int = 23118,
                           expected_machines: int = 100) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Join clean tables by declared keys and return integration checks."""
    unit_reference = units[["unit_id", "life_cycles", "split"]].rename(
        columns={"split": "split_from_units"}
    )
    integrated = readings.merge(
        unit_reference, on="unit_id", how="left", validate="many_to_one",
        indicator="_units_join",
    )
    integrated = integrated.merge(
        ground_truth[["unit_id", "cycle", "damage"]],
        on=["unit_id", "cycle"], how="left", validate="one_to_one",
        indicator="_ground_truth_join",
    )
    unmatched_units = set(readings["unit_id"].dropna()) ^ set(units["unit_id"].dropna())
    reading_pairs = set(map(tuple, readings[["unit_id", "cycle"]].dropna().to_numpy()))
    truth_pairs = set(map(tuple, ground_truth[["unit_id", "cycle"]].dropna().to_numpy()))
    split_issues = int(integrated["split"].ne(integrated["split_from_units"]).sum())
    last_join_unmatched = int(integrated["_ground_truth_join"].ne("both").sum())
    merged_rows = len(integrated)
    output_rows = merged_rows
    machine_count = int(integrated["unit_id"].nunique())
    rul_issues = int((integrated["rul_cycles"] != integrated["life_cycles"] - integrated["cycle"]).sum())

    checks = [
        ("I01_ROW_COUNT", "Clean readings join preserves the expected row count",
         abs(len(readings) - expected_rows) + abs(output_rows - expected_rows) + abs(output_rows - len(readings)),
         f"Input rows={len(readings)}; output rows={output_rows}; expected={expected_rows}."),
        ("I02_MACHINE_COUNT", "Integrated data contains the expected machines",
         int(machine_count != expected_machines), f"Observed machines={machine_count}; expected={expected_machines}."),
        ("I03_UNIT_KEYS", "Unit IDs match between readings and units",
         len(unmatched_units), f"Unmatched unit IDs={len(unmatched_units)}."),
        ("I04_CYCLE_KEYS", "Ground-truth unit-cycle keys match readings",
         len(reading_pairs ^ truth_pairs) + last_join_unmatched,
         f"Symmetric key differences={len(reading_pairs ^ truth_pairs)}; unmatched joined rows={last_join_unmatched}."),
        ("I05_SPLIT_ALIGNMENT", "Reading split matches units split",
         split_issues, f"Rows with split mismatch={split_issues}."),
        ("I06_RUL_TARGET", "Existing RUL equals life_cycles minus cycle",
         rul_issues, f"Mismatched target rows={rul_issues}; rul_cycles was not recomputed."),
    ]
    integrated = integrated.drop(columns=["_units_join", "_ground_truth_join"])
    check_frame = pd.DataFrame([
        {"check_id": check_id, "check": label, "issues_found": int(issues),
         "status": "PASS" if issues == 0 else "FAIL", "notes": notes}
        for check_id, label, issues, notes in checks
    ])
    return integrated, check_frame
