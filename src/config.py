"""
Configuration constants for the PredictiveMaint-Pipeline project.
Path constants are relative to the project root; raw data must remain untouched.
"""

from pathlib import Path

# Root of the project
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

# Raw data directory (read-only)
RAW_DIR = PROJECT_ROOT / "data" / "raw"

# Cleaned data directory
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"

# Processed data directory
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# Logs directory
LOGS_DIR = PROJECT_ROOT / "logs"

# Models directory
MODELS_DIR = PROJECT_ROOT / "models"

# Reports directory
REPORTS_DIR = PROJECT_ROOT / "reports"

# Figures directory
FIGURES_DIR = REPORTS_DIR / "figures"

# Raw data file paths
READINGS_PATH = RAW_DIR / "readings.csv"
UNITS_PATH = RAW_DIR / "units.csv"
GROUND_TRUTH_PATH = RAW_DIR / "ground_truth.csv"
README_PATH = RAW_DIR / "README.md"
SCHEMA_PATH = RAW_DIR / "schema.yaml"

# Cleaned data file paths
READINGS_CLEAN_PATH = CLEAN_DIR / "readings_clean.csv"
UNITS_CLEAN_PATH = CLEAN_DIR / "units_clean.csv"
GROUND_TRUTH_CLEAN_PATH = CLEAN_DIR / "ground_truth_clean.csv"

# Cleaning logs
CHANGE_LOG_PATH = LOGS_DIR / "change_log.csv"
STRUCTURAL_AUDIT_PATH = LOGS_DIR / "structural_audit.csv"
OUTLIER_REVIEW_PATH = LOGS_DIR / "outlier_review.csv"
RUN_MANIFEST_PATH = LOGS_DIR / "run_manifest.json"

# Random seed for reproducibility (2026 to match cleaning pipeline)
RANDOM_SEED = 2026

# Column name constants
UNIT_ID_COL = "unit_id"
CYCLE_COL = "cycle"
RUL_COL = "rul_cycles"
FAILURE_COL = "machine_failure"
FAILURE_MODE_COL = "failure_mode"
TOOL_WEAR_COL = "tool_wear_min"
CONTROL_TYPE_COL = "control_type"
SPLIT_COL = "split"
LIFE_CYCLES_COL = "life_cycles"
DAMAGE_COL = "damage"

# Sensor columns
SENSOR_COLUMNS = [
    TOOL_WEAR_COL, "vibration_mm_s", "torque_nm",
    "process_temperature_k", "air_temperature_k", "rotational_speed_rpm",
]

# Leakage columns (must be kept out of RUL input features)
LEAKAGE_COLUMNS = {
    "readings": [RUL_COL, FAILURE_MODE_COL, FAILURE_COL],
    "units": [LIFE_CYCLES_COL, FAILURE_MODE_COL],
    "ground_truth": [DAMAGE_COL],
}

# Structural missingness map (sensor -> control_type that never acquires it)
STRUCTURAL_MISSING_MAP = {
    "vibration_mm_s": "A",
    "torque_nm": "B",
    "air_temperature_k": "C",
}

# Key columns per table
KEYS = {
    "readings": [UNIT_ID_COL, CYCLE_COL],
    "units": [UNIT_ID_COL],
    "ground_truth": [UNIT_ID_COL, CYCLE_COL],
}

# Flag columns added during cleaning
FLAG_INVALID = "tool_wear_invalid_negative"
FLAG_NONMONO = "tool_wear_nonmonotonic"