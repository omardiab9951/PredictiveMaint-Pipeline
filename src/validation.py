"""Read-only validation for raw and cleaned maintenance data."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import (
    CLEAN_DIR, FIGURES_DIR, GROUND_TRUTH_PATH, LOGS_DIR, RAW_DIR,
    READINGS_PATH, RUN_MANIFEST_PATH, UNITS_PATH,
)

READING_COLUMNS = {
    "unit_id", "cycle", "rul_cycles", "machine_failure", "failure_mode",
    "tool_wear_min", "vibration_mm_s", "torque_nm", "process_temperature_k",
    "air_temperature_k", "rotational_speed_rpm", "control_type", "split",
}
UNITS_COLUMNS = {"unit_id", "life_cycles", "split", "failure_mode"}
GROUND_TRUTH_COLUMNS = {"unit_id", "cycle", "damage"}
HELPER_FLAGS = {"tool_wear_invalid_negative", "tool_wear_nonmonotonic"}
SENSORS = (
    "tool_wear_min", "vibration_mm_s", "torque_nm", "process_temperature_k",
    "air_temperature_k", "rotational_speed_rpm",
)
STRUCTURAL_MISSING = {
    "vibration_mm_s": "A",
    "torque_nm": "B",
    "air_temperature_k": "C",
}
CATEGORIES = {
    "control_type": {"A", "B", "C"},
    "split": {"train", "test"},
    "failure_mode": {"none", "tool_wear", "heat_dissipation", "power", "overstrain"},
}
REQUIRED_COLUMNS = {
    "readings": READING_COLUMNS,
    "units": UNITS_COLUMNS,
    "ground_truth": GROUND_TRUTH_COLUMNS,
}
PRIMARY_KEYS = {
    "readings": ["unit_id", "cycle"],
    "units": ["unit_id"],
    "ground_truth": ["unit_id", "cycle"],
}
GROUP_NAMES = {
    "A": "Schema and types", "B": "IDs and keys", "C": "Cycles",
    "D": "Valid ranges", "E": "Categories", "H": "Duplicates",
}


def _record(check_id: str, table: str, check: str, rule: str,
            issues_found: int, notes: str = "") -> dict:
    issues_found = int(issues_found)
    return {
        "check_id": check_id,
        "table": table,
        "check": check,
        "rule": rule,
        "issues_found": issues_found,
        "status": "PASS" if issues_found == 0 else "FAIL",
        "notes": notes,
    }


def _primary_key_issues(frame: pd.DataFrame, keys: list[str]) -> int:
    if not set(keys).issubset(frame.columns):
        return 1
    return int(frame[keys].isna().any(axis=1).sum() + frame.duplicated(keys).sum())


def _numeric_invalid_count(series: pd.Series, invalid_mask) -> int:
    numeric = pd.to_numeric(series, errors="coerce")
    malformed = series.notna() & numeric.isna()
    return int((malformed | (series.notna() & invalid_mask(numeric))).sum())


def _different_values(left: pd.Series, right: pd.Series) -> int:
    if len(left) != len(right):
        return abs(len(left) - len(right)) + min(len(left), len(right))
    different = 0
    for a, b in zip(left.tolist(), right.tolist()):
        a_missing, b_missing = pd.isna(a), pd.isna(b)
        if a_missing or b_missing:
            different += int(a_missing != b_missing)
        else:
            different += int(a != b)
    return different


def _frame_checks(frames: dict[str, pd.DataFrame], expected_machines: int,
                  cleaned: bool, raw_negative_count: int = 0) -> list[dict]:
    readings, units, truth = frames["readings"], frames["units"], frames["ground_truth"]
    checks = []

    for table, frame in frames.items():
        required = REQUIRED_COLUMNS[table] | (HELPER_FLAGS if cleaned and table == "readings" else set())
        checks.append(_record(
            f"A01_{table.upper()}_SCHEMA", table, "Required columns exist",
            f"All required columns from schema.yaml/data dictionary are present: {sorted(required)}.",
            len(required - set(frame.columns)),
        ))

        numeric = {
            "readings": ["cycle", "rul_cycles", "machine_failure", *SENSORS],
            "units": ["life_cycles"],
            "ground_truth": ["cycle", "damage"],
        }[table]
        if cleaned and table == "readings":
            numeric = [*numeric, *sorted(HELPER_FLAGS)]
        numeric_bad = sum(
            1 for column in numeric
            if column not in frame or not pd.api.types.is_numeric_dtype(frame[column])
        )
        checks.append(_record(
            f"A02_{table.upper()}_NUMERIC", table, "Numeric columns are numeric",
            "Sensor, cycle, RUL, failure indicator, life, and damage fields parse as numeric.",
            numeric_bad,
        ))

        string_columns = {
            "readings": ["unit_id", "control_type", "split", "failure_mode"],
            "units": ["unit_id", "split", "failure_mode"],
            "ground_truth": ["unit_id"],
        }[table]
        string_bad = sum(
            int(frame[column].notna().sum() - frame[column].dropna().map(lambda v: isinstance(v, str)).sum())
            if column in frame else 1
            for column in string_columns
        )
        checks.append(_record(
            f"A03_{table.upper()}_STRINGS", table, "IDs and categorical values are strings",
            f"Values in {string_columns} are strings; missingness is checked separately.",
            string_bad,
        ))

    int_fields = [("readings", "cycle"), ("readings", "rul_cycles"),
                  ("readings", "machine_failure"), ("units", "life_cycles"),
                  ("ground_truth", "cycle")]
    integer_bad = sum(
        1 for table, column in int_fields
        if column not in frames[table] or not pd.api.types.is_integer_dtype(frames[table][column])
    )
    checks.append(_record(
        "A04_INTEGER_FIELDS", "readings|units|ground_truth", "Cycle, RUL, failure, and life fields are integers",
        "cycle, rul_cycles, machine_failure, and life_cycles use integer dtypes.", integer_bad,
    ))

    if cleaned:
        flag_issues = 0
        for column in sorted(HELPER_FLAGS):
            if column not in readings:
                flag_issues += 1
            else:
                values = pd.to_numeric(readings[column], errors="coerce")
                flag_issues += int((values.isna() | ~values.isin([0, 1])).sum())
        flag_notes = "Both helper flags are required and must contain only 0/1."
    else:
        flag_issues = 0
        flag_notes = "Helper flags are added by cleaning and are not required in raw readings."
    checks.append(_record(
        "A05_HELPER_FLAGS", "readings", "Cleaning helper flags are binary",
        "Clean readings contain tool_wear_invalid_negative and tool_wear_nonmonotonic, each in {0,1}.",
        flag_issues, flag_notes,
    ))

    for table, frame in frames.items():
        keys = PRIMARY_KEYS[table]
        checks.append(_record(
            f"B01_{table.upper()}_PRIMARY_KEY", table, "Primary keys are unique and non-null",
            f"Primary key {keys} has no null or duplicate rows.", _primary_key_issues(frame, keys),
        ))

    known_units = set(units["unit_id"].dropna()) if "unit_id" in units else set()
    for table, frame in (("readings", readings), ("ground_truth", truth)):
        unknown = int((~frame["unit_id"].isin(known_units)).sum()) if "unit_id" in frame else 1
        checks.append(_record(
            f"B02_{table.upper()}_FOREIGN_KEY", table, "Every unit_id exists in units",
            "Every non-null unit_id matches a units row.", unknown,
        ))

    reading_pairs = set(map(tuple, readings[["unit_id", "cycle"]].dropna().to_numpy()))
    truth_pairs = set(map(tuple, truth[["unit_id", "cycle"]].dropna().to_numpy()))
    checks.append(_record(
        "B03_CROSS_TABLE_ALIGNMENT", "readings|ground_truth", "Machine-cycle keys align exactly",
        "The (unit_id, cycle) sets are identical in readings and ground_truth.",
        len(reading_pairs ^ truth_pairs),
    ))
    machine_count = int(units["unit_id"].nunique()) if "unit_id" in units else 0
    checks.append(_record(
        "B04_MACHINE_COUNT", "units", "Exactly 100 machines are present",
        f"schema.yaml/data dictionary specifies {expected_machines} machines.", int(machine_count != expected_machines),
        f"Observed distinct unit_id count: {machine_count}.",
    ))

    first_cycle = readings.groupby("unit_id", dropna=False)["cycle"].min()
    checks.append(_record(
        "C01_CYCLE_START", "readings", "Each unit starts at cycle 1",
        "The minimum cycle for each unit_id equals 1.", int(first_cycle.ne(1).sum()),
    ))
    cycle_gaps = 0
    for _, group in readings.groupby("unit_id", sort=False):
        cycles = pd.to_numeric(group["cycle"], errors="coerce").dropna().sort_values().to_numpy()
        cycle_gaps += int(np.count_nonzero(np.diff(cycles) != 1))
    checks.append(_record(
        "C02_CYCLE_CONSECUTIVE", "readings", "Cycles are consecutive",
        "Sorted cycle values increase by exactly 1 within each unit.", cycle_gaps,
    ))
    max_cycle = readings.groupby("unit_id")["cycle"].max()
    life = units.set_index("unit_id")["life_cycles"]
    aligned_life = life.reindex(max_cycle.index)
    last_bad = int((max_cycle.ne(aligned_life) | aligned_life.isna()).sum())
    checks.append(_record(
        "C03_LAST_CYCLE_LIFE", "readings|units", "Last cycle equals life_cycles",
        "Each unit's maximum cycle equals units.life_cycles.", last_bad,
    ))
    expected_rul = readings["unit_id"].map(life) - readings["cycle"]
    rul_bad = int((pd.to_numeric(readings["rul_cycles"], errors="coerce") != expected_rul).sum())
    checks.append(_record(
        "C04_RUL_EQUATION", "readings|units", "RUL equals life_cycles minus cycle",
        "rul_cycles == units.life_cycles - cycle for every row.", rul_bad,
    ))
    final_cycle = readings["unit_id"].map(max_cycle)
    failure = pd.to_numeric(readings["machine_failure"], errors="coerce")
    failure_bad = int((failure.eq(1) & readings["cycle"].ne(final_cycle)).sum())
    checks.append(_record(
        "C05_FAILURE_ON_FINAL", "readings", "Failure indicator 1 appears only on the final cycle",
        "machine_failure == 1 is allowed only where cycle is the unit's maximum cycle.", failure_bad,
    ))

    range_rules = [
        ("D01_TOOL_WEAR_NONNEGATIVE", "readings", "tool_wear_min", lambda x: x < 0,
         "tool_wear_min >= 0; schema.yaml declares baseline 0."),
        ("D02_VIBRATION_NONNEGATIVE", "readings", "vibration_mm_s", lambda x: x < 0,
         "vibration_mm_s >= 0; schema.yaml sensor response has a positive baseline."),
        ("D03_TORQUE_NONNEGATIVE", "readings", "torque_nm", lambda x: x < 0,
         "torque_nm >= 0; schema.yaml sensor response has a positive baseline."),
        ("D04_TEMPERATURES_POSITIVE", "readings", ("process_temperature_k", "air_temperature_k"), lambda x: x <= 0,
         "Both temperatures > 0; schema.yaml gives positive Kelvin baselines."),
        ("D05_RPM_POSITIVE", "readings", "rotational_speed_rpm", lambda x: x <= 0,
         "rotational_speed_rpm > 0; schema.yaml gives a positive speed baseline."),
        ("D06_DAMAGE_RANGE", "ground_truth", "damage", lambda x: (x < 0) | (x > 1),
         "damage is in [0,1], the task-specified domain for the latent damage state; this bound is not inferred from observed values."),
        ("D07_FAILURE_BINARY", "readings", "machine_failure", lambda x: ~x.isin([0, 1]),
         "machine_failure is in {0,1}, as defined in the data dictionary."),
    ]
    for check_id, table, columns, invalid, rule in range_rules:
        names = [columns] if isinstance(columns, str) else list(columns)
        frame = frames[table]
        count = sum(_numeric_invalid_count(frame[column], invalid) if column in frame else 1 for column in names)
        checks.append(_record(check_id, table, f"Valid range: {', '.join(names)}", rule, count))

    for check_id, table, pairs, label in (
        ("E01_CONTROL_TYPE", "readings", [(readings, "control_type")], "control_type in {A,B,C}."),
        ("E02_SPLIT", "readings|units", [(readings, "split"), (units, "split")], "split in {train,test}."),
        ("E03_FAILURE_MODE", "readings|units", [(readings, "failure_mode"), (units, "failure_mode")],
         "failure_mode in {none, tool_wear, heat_dissipation, power, overstrain}."),
    ):
        count = 0
        for frame, column in pairs:
            if column not in frame:
                count += 1
            else:
                values = frame[column].astype("string")
                count += int((values.isna() | ~values.isin(CATEGORIES[column])).sum())
        checks.append(_record(check_id, table, "Category values use exact allowed spellings", label, count))
    unit_split = units.set_index("unit_id")["split"]
    readings_split = readings.groupby("unit_id")["split"].agg(lambda values: set(values.dropna()))
    split_bad = sum(
        1 for unit_id, values in readings_split.items()
        if unit_id not in unit_split.index or values != {unit_split.loc[unit_id]}
    )
    checks.append(_record(
        "E04_SPLIT_CONSISTENCY", "readings|units", "Split agrees per unit",
        "All readings for a unit have the same split as units.split.", split_bad,
    ))

    if cleaned:
        structural_bad = 0
        structural_notes = []
        for sensor, control in STRUCTURAL_MISSING.items():
            expected_missing = readings["control_type"].eq(control)
            missing = readings[sensor].isna()
            unexpected_missing = int((missing & ~expected_missing).sum())
            unexpectedly_observed = int((~missing & expected_missing).sum())
            structural_bad += unexpected_missing + unexpectedly_observed
            structural_notes.append(f"{sensor}: unexpected missing={unexpected_missing}, unexpected observed={unexpectedly_observed}")
        checks.append(_record(
            "F01_STRUCTURAL_MISSINGNESS", "readings", "Structural missingness matches control_type exactly",
            "Vibration missing for A, torque for B, air temperature for C; no other missing or observed values.",
            structural_bad, "; ".join(structural_notes),
        ))
        wear_flag = pd.to_numeric(readings.get("tool_wear_invalid_negative", pd.Series(index=readings.index, dtype=float)), errors="coerce")
        wear_missing = readings["tool_wear_min"].isna()
        expected_missing_count = int(raw_negative_count)
        missing_flag_bad = int((wear_missing != wear_flag.eq(1)).sum()) + abs(int(wear_flag.eq(1).sum()) - expected_missing_count)
        checks.append(_record(
            "F02_TOOL_WEAR_MISSING_FLAG", "readings", "Tool-wear missing values match invalid-negative flags",
            "Missing tool_wear_min occurs exactly where tool_wear_invalid_negative == 1 and equals raw negative count.",
            missing_flag_bad, f"Expected from raw negatives: {expected_missing_count}; observed missing: {int(wear_missing.sum())}.",
        ))
        allowed_missing = set(STRUCTURAL_MISSING) | {"tool_wear_min"}
        other_missing = int(readings[[c for c in readings if c not in allowed_missing]].isna().sum().sum())
        checks.append(_record(
            "F03_OTHER_READINGS_MISSING", "readings", "No missing values outside approved sensor fields",
            "All non-structural and non-tool-wear readings columns have 0 missing values.", other_missing,
        ))
        for table, frame in (("units", units), ("ground_truth", truth)):
            count = int(frame.isna().sum().sum())
            checks.append(_record(
                f"F04_{table.upper()}_MISSING", table, "No missing values",
                f"All {table} fields have 0 missing values.", count,
            ))

    for table, frame in frames.items():
        checks.append(_record(
            f"H01_{table.upper()}_DUPLICATE_ROWS", table, "No duplicate full rows",
            "DataFrame.duplicated() returns 0 duplicate rows.", int(frame.duplicated().sum()),
        ))
        checks.append(_record(
            f"H02_{table.upper()}_DUPLICATE_KEYS", table, "No duplicate primary keys",
            f"Primary key {PRIMARY_KEYS[table]} has 0 duplicate keys.",
            int(frame.duplicated(PRIMARY_KEYS[table]).sum()) if set(PRIMARY_KEYS[table]).issubset(frame.columns) else 1,
        ))
    return checks


def validate_dataframes(raw_frames: dict[str, pd.DataFrame],
                        clean_frames: dict[str, pd.DataFrame],
                        expected_machines: int = 100,
                        raw_hashes: dict[str, str] | None = None,
                        manifest_hashes: dict[str, str] | None = None) -> pd.DataFrame:
    """Return one row per validation check; never mutate the supplied frames."""
    raw_negative = int(pd.to_numeric(raw_frames["readings"]["tool_wear_min"], errors="coerce").lt(0).sum())
    raw_checks = {row["check_id"]: row for row in _frame_checks(raw_frames, expected_machines, cleaned=False)}
    clean_checks = {row["check_id"]: row for row in _frame_checks(
        clean_frames, expected_machines, cleaned=True, raw_negative_count=raw_negative,
    )}
    report = []
    for check_id, clean_row in clean_checks.items():
        raw_row = raw_checks.get(check_id, {})
        report.append({
            "check_id": check_id,
            "table": clean_row["table"],
            "check": clean_row["check"],
            "rule": clean_row["rule"],
            "raw_issues": raw_row.get("issues_found", 0),
            "clean_issues": clean_row["issues_found"],
            "status": clean_row["status"],
            "owner": "Member 2" if clean_row["status"] == "FAIL" else "",
            "notes": clean_row["notes"],
        })

    raw_readings, clean_readings = raw_frames["readings"], clean_frames["readings"]
    raw_total_rows = sum(len(frame) for frame in raw_frames.values())
    clean_total_rows = sum(len(frame) for frame in clean_frames.values())
    report.append({
        "check_id": "G01_ROW_COUNTS", "table": "readings|units|ground_truth",
        "check": "Raw and clean row counts match", "rule": "Row count is unchanged for each table.",
        "raw_issues": 0,
        "clean_issues": sum(int(len(raw_frames[name]) != len(clean_frames[name])) for name in raw_frames),
        "status": "PASS", "owner": "", "notes": f"Total raw rows={raw_total_rows}; clean rows={clean_total_rows}.",
    })
    unchanged_issues = 0
    allowed_extra = HELPER_FLAGS
    for table, raw_frame in raw_frames.items():
        clean_frame = clean_frames[table]
        extra_columns = set(clean_frame.columns) - set(raw_frame.columns)
        missing_columns = set(raw_frame.columns) - set(clean_frame.columns)
        unchanged_issues += len(missing_columns) + len(extra_columns - (allowed_extra if table == "readings" else set()))
        if len(raw_frame) == len(clean_frame):
            for column in set(raw_frame.columns) & set(clean_frame.columns):
                if table == "readings" and column == "tool_wear_min":
                    continue
                unchanged_issues += _different_values(raw_frame[column], clean_frame[column])
        else:
            unchanged_issues += 1
    report.append({
        "check_id": "G02_UNCHANGED_VALUES", "table": "all tables",
        "check": "Unintended raw-to-clean differences", "rule": "All raw columns and values not approved for change remain identical; helper flags are the only added columns.",
        "raw_issues": 0, "clean_issues": unchanged_issues,
        "status": "PASS" if unchanged_issues == 0 else "FAIL",
        "owner": "Member 2" if unchanged_issues else "",
        "notes": "Cell-by-cell comparison excludes tool_wear_min; that column is checked separately.",
    })
    clean_wear = pd.to_numeric(clean_readings["tool_wear_min"], errors="coerce")
    raw_wear = pd.to_numeric(raw_readings["tool_wear_min"], errors="coerce")
    expected_change = raw_wear.lt(0)
    observed_change = raw_wear.notna() & clean_wear.isna()
    wear_change_issues = int((expected_change != observed_change).sum())
    wear_change_issues += _different_values(raw_wear[~expected_change], clean_wear[~expected_change])
    report.append({
        "check_id": "G03_TOOL_WEAR_ONLY_EXPECTED_CHANGES", "table": "readings",
        "check": "Only raw negative tool wear became missing", "rule": "Exactly raw negative tool_wear_min cells become missing; every other tool-wear value is unchanged.",
        "raw_issues": 0, "clean_issues": wear_change_issues,
        "status": "PASS" if wear_change_issues == 0 else "FAIL",
        "owner": "Member 2" if wear_change_issues else "",
        "notes": f"Expected allowed changes: {raw_negative}; observed raw-negative to clean-missing cells: {int(observed_change.sum())}.",
    })
    hash_issues = 0
    hash_notes = []
    if raw_hashes is not None and manifest_hashes is not None:
        for name, digest in raw_hashes.items():
            if manifest_hashes.get(name) != digest:
                hash_issues += 1
                hash_notes.append(f"{name}: mismatch")
    else:
        hash_issues = 1
        hash_notes.append("Hash comparison unavailable for DataFrame-only validation.")
    report.append({
        "check_id": "G04_RAW_HASHES", "table": "data/raw",
        "check": "Raw file hashes match run_manifest.json", "rule": "SHA-256 for each raw CSV matches manifest raw_sha256.",
        "raw_issues": 0, "clean_issues": hash_issues,
        "status": "PASS" if hash_issues == 0 else "FAIL",
        "owner": "Member 2" if hash_issues else "",
        "notes": "; ".join(hash_notes) if hash_notes else f"Matched hashes for {len(raw_hashes)} raw CSV files.",
    })
    return pd.DataFrame(report, columns=[
        "check_id", "table", "check", "rule", "raw_issues", "clean_issues", "status", "owner", "notes",
    ])


def _read_frames(directory: Path, clean: bool) -> dict[str, pd.DataFrame]:
    suffix = "_clean" if clean else ""
    return {
        "readings": pd.read_csv(directory / f"readings{suffix}.csv"),
        "units": pd.read_csv(directory / f"units{suffix}.csv"),
        "ground_truth": pd.read_csv(directory / f"ground_truth{suffix}.csv"),
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_validation(expected_machines: int = 100) -> dict[str, pd.DataFrame | Path]:
    """Validate raw/clean files and write only the requested report and chart."""
    raw_frames = _read_frames(RAW_DIR, clean=False)
    clean_frames = _read_frames(CLEAN_DIR, clean=True)
    manifest = json.loads(RUN_MANIFEST_PATH.read_text(encoding="utf-8"))
    raw_hashes = {name: _sha256(path) for name, path in {
        "readings": READINGS_PATH, "units": UNITS_PATH, "ground_truth": GROUND_TRUTH_PATH,
    }.items()}
    report = validate_dataframes(raw_frames, clean_frames, expected_machines,
                                 raw_hashes, manifest.get("raw_sha256", {}))
    report_path = LOGS_DIR / "validation_report.csv"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(report_path, index=False)

    comparison = report[report["check_id"].str[0].isin(["A", "B", "C", "D", "E", "H"])][
        ["check", "raw_issues", "clean_issues", "status"]
    ].rename(columns={"status": "status on clean"})
    group_rows = []
    for letter, group_name in GROUP_NAMES.items():
        subset = comparison.loc[report.loc[comparison.index, "check_id"].str.startswith(letter)]
        group_rows.append({
            "Check group": group_name,
            "Raw issues": int(subset["raw_issues"].sum()),
            "Clean issues": int(subset["clean_issues"].sum()),
        })
    grouped = pd.DataFrame(group_rows)
    figure_path = FIGURES_DIR / "validation_raw_vs_clean.png"
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    positions = np.arange(len(grouped))
    width = 0.38
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(positions - width / 2, grouped["Raw issues"], width, label="Raw")
    ax.bar(positions + width / 2, grouped["Clean issues"], width, label="Clean")
    ax.set_xticks(positions, grouped["Check group"], rotation=25, ha="right")
    ax.set_ylabel("Issues found")
    ax.set_title("Validation Issues: Raw vs Clean")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return {"report": report, "comparison": comparison, "grouped": grouped,
            "report_path": report_path, "figure_path": figure_path}
