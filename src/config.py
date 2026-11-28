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

# Random seed for reproducibility
RANDOM_SEED = 42

# TODO: Column names will be defined from data/raw/schema.yaml
# <machine_id_column> = "machine_id"  # Placeholder
# <sensor_column> = "vibration"  # Placeholder
# <cycle_column> = "cycle"  # Placeholder
# <rul_column> = "RUL"  # Placeholder (to be computed)
# <failure_column> = "failure"  # Placeholder