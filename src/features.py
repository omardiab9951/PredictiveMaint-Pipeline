"""Past-only, per-machine feature engineering for RUL work."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import (
    ALLOWED_FEATURES, CLEAN_DIR, CONTROL_TYPE_FEATURES, DIFFERENCE_FEATURES,
    FIGURES_DIR, FORBIDDEN_FEATURES, LOGS_DIR, MISSING_INDICATOR_FEATURES,
    PROCESSED_DIR, REFERENCE_COLUMNS, ROLLING_FEATURES, SENSOR_COLUMNS,
    SLOPE_FEATURES,
)
from src.integration import integrate_clean_tables, load_clean_tables


def _linear_slope(values: np.ndarray) -> float:
    """Least-squares slope over the finite values in one trailing window."""
    x = np.arange(len(values), dtype=float)
    valid = np.isfinite(values)
    if int(valid.sum()) < 2:
        return np.nan
    x, y = x[valid], values[valid]
    x_centered = x - x.mean()
    denominator = float(np.dot(x_centered, x_centered))
    if denominator == 0:
        return np.nan
    return float(np.dot(x_centered, y - y.mean()) / denominator)


def build_model_ready(integrated: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build past-only model inputs and a row-per-operation feature log."""
    data = integrated.sort_values(["unit_id", "cycle"], kind="stable").reset_index(drop=True).copy()
    log_rows = []

    def log(step: str, column: str, rows: int, method: str, reason: str) -> None:
        log_rows.append({
            "step": step, "column": column, "rows_affected": int(rows),
            "method": method, "reason": reason,
        })

    for sensor in SENSOR_COLUMNS:
        was_missing = data[sensor].isna()
        indicator = f"was_missing_{sensor}"
        data[indicator] = was_missing.astype("int8")
        log("missing_indicator", indicator, int(was_missing.sum()),
            "Record isna mask before filling", "Preserves where clean input had no reading.")

        filled = data.groupby("unit_id", sort=False)[sensor].ffill()
        filled_count = int((was_missing & filled.notna()).sum())
        data[sensor] = filled
        log("forward_fill", sensor, filled_count,
            "Per-unit forward fill after stable cycle sort", 
            "Uses earlier cycles only; leaves leading gaps as NaN.")

        grouped = data.groupby("unit_id", sort=False)[sensor]
        for window in (5, 10):
            mean_name = f"{sensor}_rolling_mean_{window}"
            std_name = f"{sensor}_rolling_std_{window}"
            data[mean_name] = grouped.transform(
                lambda values, w=window: values.rolling(w, min_periods=1).mean()
            )
            data[std_name] = grouped.transform(
                lambda values, w=window: values.rolling(w, min_periods=2).std()
            )
            log(f"rolling_mean_{window}", mean_name, int(data[mean_name].notna().sum()),
                f"Trailing {window} rows, min_periods=1", "Window contains current and earlier cycles only.")
            log(f"rolling_std_{window}", std_name, int(data[std_name].notna().sum()),
                f"Trailing {window} rows, min_periods=2", "At least two past/current observations are required.")

        for lag in (1, 5):
            name = f"{sensor}_diff_{lag}"
            data[name] = grouped.diff(lag)
            log(f"difference_{lag}", name, int(data[name].notna().sum()),
                f"Per-unit diff({lag})", "Uses current and earlier cycles only.")

        slope_name = f"{sensor}_slope_10"
        data[slope_name] = grouped.transform(
            lambda values: values.rolling(10, min_periods=2).apply(_linear_slope, raw=True)
        )
        log("slope_10", slope_name, int(data[slope_name].notna().sum()),
            "Trailing 10-row least-squares slope, min_periods=2",
            "Uses current and earlier cycles only.")

    controls = pd.get_dummies(data["control_type"], prefix="control_type", dtype="int8")
    for column in CONTROL_TYPE_FEATURES:
        if column not in controls:
            controls[column] = np.int8(0)
        log("one_hot_control_type", column, len(data), "Fixed A/B/C indicator",
            "Allowed current-row operating-mode feature.")
    data = pd.concat([data, controls[CONTROL_TYPE_FEATURES]], axis=1)

    model_ready = data[["unit_id", "split", "rul_cycles", *ALLOWED_FEATURES]].copy()
    model_ready["reference_life_cycles"] = data["life_cycles"].to_numpy()
    model_ready["reference_damage"] = data["damage"].to_numpy()
    log("target_preserved", "rul_cycles", len(data), "Copy existing target unchanged",
        "Target was validated against life_cycles - cycle and not recomputed.")
    for column in REFERENCE_COLUMNS:
        log("reference_preserved", column, len(data), "Retain as clearly named reference",
            "Reference column is not in ALLOWED_FEATURES.")
    return model_ready, pd.DataFrame(log_rows, columns=[
        "step", "column", "rows_affected", "method", "reason",
    ])


def future_invariance_check(integrated: pd.DataFrame,
                            allowed_features: list[str] = ALLOWED_FEATURES) -> dict:
    """Perturb post-t sensor values and compare all features through t."""
    ordered = integrated.sort_values(["unit_id", "cycle"], kind="stable").reset_index(drop=True)
    first_unit = ordered["unit_id"].iloc[0]
    unit_rows = ordered.loc[ordered["unit_id"] == first_unit]
    cycles = sorted(unit_rows["cycle"].unique())
    cutoff = cycles[(len(cycles) - 1) // 2]
    baseline, _ = build_model_ready(ordered)
    perturbed = ordered.copy()
    future = perturbed["unit_id"].eq(first_unit) & perturbed["cycle"].gt(cutoff)
    for sensor in SENSOR_COLUMNS:
        numeric = pd.to_numeric(perturbed.loc[future, sensor], errors="coerce")
        observed = pd.to_numeric(perturbed[sensor], errors="coerce").dropna()
        replacement = (float(observed.max()) if not observed.empty else 0.0) + 1.0
        perturbed.loc[future, sensor] = numeric.fillna(replacement) + 1.0
    changed, _ = build_model_ready(perturbed)
    history = baseline["unit_id"].eq(first_unit) & baseline["cycle"].le(cutoff)
    left = baseline.loc[history, allowed_features].to_numpy(dtype=float)
    right = changed.loc[history, allowed_features].to_numpy(dtype=float)
    equal = np.isclose(left, right, rtol=0, atol=0, equal_nan=True)
    issues = int((~equal).sum())
    return {
        "check_id": "F05_FUTURE_INVARIANCE",
        "check": "Changing sensor values after t does not change features through t",
        "issues_found": issues,
        "status": "PASS" if issues == 0 else "FAIL",
        "notes": f"Perturbed future sensors for one unit after cycle {cutoff}; compared {int(history.sum())} earlier rows.",
    }


def validate_feature_output(integrated: pd.DataFrame, model_ready: pd.DataFrame,
                            expected_rows: int = 23118,
                            expected_machines: int = 100) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate exported feature table and report per-column remaining NaNs."""
    issues = []

    def add(check_id: str, check: str, count: int, notes: str) -> None:
        issues.append({
            "check_id": check_id, "check": check, "issues_found": int(count),
            "status": "PASS" if count == 0 else "FAIL", "notes": notes,
        })

    add("F01_ROW_COUNT", "Output row count matches integrated rows and expected size",
        int(len(model_ready) != len(integrated)) + int(len(model_ready) != expected_rows),
        f"Rows in={len(integrated)}; rows out={len(model_ready)}; expected={expected_rows}.")
    add("F02_UNIQUE_KEYS", "unit_id and cycle are unique",
        int(model_ready.duplicated(["unit_id", "cycle"]).sum()), "Checks model-ready keys.")
    add("F03_MACHINE_COUNT", "Expected number of machines is retained",
        int(model_ready["unit_id"].nunique() != expected_machines),
        f"Observed machines={model_ready['unit_id'].nunique()}; expected={expected_machines}.")
    integrated_split = integrated.set_index(["unit_id", "cycle"])["split"]
    output_index = pd.MultiIndex.from_frame(model_ready[["unit_id", "cycle"]])
    expected_split = integrated_split.reindex(output_index).to_numpy()
    split_mismatch = int(model_ready["split"].ne(expected_split).sum())
    add("F04_SPLIT_ALIGNMENT", "Split metadata is unchanged from integrated data",
        split_mismatch, f"Rows with split mismatch={split_mismatch}.")
    starts = integrated.groupby("unit_id")["cycle"].min()
    add("F05_CYCLE_START", "Every machine starts at cycle 1",
        int(starts.ne(1).sum()), f"Machines not starting at 1={int(starts.ne(1).sum())}.")
    target_bad = int((model_ready["rul_cycles"].to_numpy() != integrated["rul_cycles"].to_numpy()).sum())
    target_bad += int((integrated["rul_cycles"] != integrated["life_cycles"] - integrated["cycle"]).sum())
    add("F06_RUL_TARGET", "Existing target is preserved and equals life_cycles - cycle",
        target_bad, f"Target mismatches={target_bad}; no alternate target was calculated.")
    future = future_invariance_check(integrated)
    add(future["check_id"], future["check"], future["issues_found"], future["notes"])
    infinite = int(np.isinf(model_ready[ALLOWED_FEATURES].select_dtypes(include=[np.number])).sum().sum())
    add("F08_NO_INFINITIES", "No feature values are infinite", infinite,
        f"Infinite values in allowed features={infinite}.")
    forbidden = sorted(set(ALLOWED_FEATURES) & set(FORBIDDEN_FEATURES))
    missing_features = sorted(set(ALLOWED_FEATURES) - set(model_ready.columns))
    leakage_issues = len(forbidden) + len(missing_features)
    add("F09_FEATURE_ALLOWLIST", "Allowed list contains no forbidden or missing features",
        leakage_issues, f"Forbidden in allowed list={forbidden}; missing generated features={missing_features}.")

    nan_rows = []
    nan_after_first = 0
    ordered = model_ready.sort_values(["unit_id", "cycle"], kind="stable")
    for column in model_ready.columns:
        count = int(model_ready[column].isna().sum())
        late_missing = 0
        for _, group in ordered.groupby("unit_id", sort=False):
            missing = group[column].isna()
            seen_value = (~missing).cummax()
            late_missing += int((missing & seen_value).sum())
        nan_after_first += late_missing
        if count == 0:
            explanation = "No remaining NaNs."
        elif late_missing:
            explanation = f"{late_missing} missing value(s) occur after a value was available; unexpected."
        else:
            explanation = "Leading history gap or insufficient trailing window; intentionally left NaN."
        nan_rows.append({"column": column, "remaining_nan_count": count,
                         "unexpected_late_nan_count": late_missing, "explanation": explanation})
    add("F10_LEADING_NANS_ONLY", "Remaining NaNs occur only before history/window availability",
        nan_after_first, f"Unexpected NaNs after first available value={nan_after_first}.")
    return pd.DataFrame(issues), pd.DataFrame(nan_rows)


def _save_feature_charts(integrated: pd.DataFrame, model_ready: pd.DataFrame,
                         nan_counts: pd.DataFrame, feature_log: pd.DataFrame,
                         figures_dir: Path = FIGURES_DIR) -> dict[str, Path | str]:
    figures_dir.mkdir(parents=True, exist_ok=True)
    ordered = integrated.sort_values(["unit_id", "cycle"], kind="stable")
    selected = None
    for unit_id, group in ordered.groupby("unit_id", sort=False):
        for sensor in SENSOR_COLUMNS:
            filled_series = group[sensor].ffill()
            actually_filled = group[sensor].isna() & filled_series.notna()
            if bool(actually_filled.any()):
                selected = unit_id, sensor, group
                break
        if selected:
            break
    if selected is None:
        unit_id, sensor = ordered.iloc[0]["unit_id"], SENSOR_COLUMNS[0]
        group = ordered.loc[ordered["unit_id"] == unit_id]
    else:
        unit_id, sensor, group = selected
    filled_values = model_ready.loc[model_ready["unit_id"].eq(unit_id), sensor].to_numpy()
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(group["cycle"], group[sensor], marker="o", markersize=2, label="Clean input")
    ax.plot(group["cycle"], filled_values, marker=".", markersize=2, label="Forward-filled")
    ax.set(xlabel="Cycle", ylabel=sensor, title=f"Past-only forward fill: {unit_id}, {sensor}")
    ax.legend()
    fig.tight_layout()
    series_path = figures_dir / "forward_fill_example.png"
    fig.savefig(series_path, dpi=140, bbox_inches="tight")
    plt.close(fig)

    nonzero = nan_counts.loc[nan_counts["remaining_nan_count"].gt(0)].nlargest(
        12, "remaining_nan_count"
    ).sort_values("remaining_nan_count")
    fig, ax = plt.subplots(figsize=(10, 5))
    if nonzero.empty:
        ax.text(0.5, 0.5, "No remaining NaNs", ha="center", va="center")
        ax.set_axis_off()
    else:
        ax.barh(nonzero["column"], nonzero["remaining_nan_count"], color="#397C9D")
        ax.set_xlabel("Remaining NaN values")
        ax.set_title("Largest Remaining NaN Counts by Feature")
    fig.tight_layout()
    nan_path = figures_dir / "remaining_feature_nans.png"
    fig.savefig(nan_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    selected_fills = int((group[sensor].isna() & group[sensor].ffill().notna()).sum())
    return {"forward_fill_chart": series_path, "nan_chart": nan_path,
            "unit_id": unit_id, "sensor": sensor, "filled_rows": selected_fills}


def run_integration_features(expected_rows: int = 23118,
                             expected_machines: int = 100) -> dict:
    """Integrate cleaned tables, build past-only features, validate, and export."""
    tables = load_clean_tables(CLEAN_DIR)
    integrated, integration_checks = integrate_clean_tables(
        tables["readings"], tables["units"], tables["ground_truth"],
        expected_rows=expected_rows, expected_machines=expected_machines,
    )
    model_ready, feature_log = build_model_ready(integrated)
    integration_log = pd.DataFrame([
        {"step": "integration_join", "column": "unit_id + life_cycles + split",
         "rows_affected": len(integrated), "method": "Readings left join units many-to-one",
         "reason": "Adds life and split reference fields without row multiplication."},
        {"step": "integration_join", "column": "unit_id + cycle + damage",
         "rows_affected": len(integrated), "method": "Readings left join ground truth one-to-one",
         "reason": "Adds damage as a reference column without row multiplication."},
        {"step": "target_check", "column": "rul_cycles",
         "rows_affected": len(integrated), "method": "Compare existing target to life_cycles - cycle",
         "reason": "Validates but does not recompute the RUL target."},
    ])
    feature_log = pd.concat([integration_log, feature_log], ignore_index=True)
    feature_checks, nan_counts = validate_feature_output(
        integrated, model_ready, expected_rows=expected_rows,
        expected_machines=expected_machines,
    )
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    model_path = PROCESSED_DIR / "model_ready.csv"
    feature_log_path = LOGS_DIR / "feature_log.csv"
    validation_path = LOGS_DIR / "feature_validation_report.csv"
    model_ready.to_csv(model_path, index=False)
    feature_log.loc[len(feature_log)] = {
        "step": "export", "column": str(model_path.name),
        "rows_affected": len(model_ready), "method": "CSV export", 
        "reason": "Writes only to data/processed; input clean tables are read-only.",
    }
    feature_log.to_csv(feature_log_path, index=False)
    all_checks = pd.concat([
        integration_checks.assign(stage="integration"),
        feature_checks.assign(stage="features"),
    ], ignore_index=True)
    all_checks.to_csv(validation_path, index=False)
    charts = _save_feature_charts(integrated, model_ready, nan_counts, feature_log)
    return {
        "integrated": integrated,
        "model_ready": model_ready,
        "integration_checks": integration_checks,
        "feature_checks": feature_checks,
        "checks": all_checks,
        "nan_counts": nan_counts,
        "feature_log": feature_log,
        "charts": charts,
        "model_path": model_path,
        "feature_log_path": feature_log_path,
        "validation_path": validation_path,
    }
