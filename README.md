# PredictiveMaint-Pipeline

University data-cleansing project for the synthetic "Machine Degradation" dataset. The project cleans and validates readings, units, and ground truth data, then estimates Remaining Useful Life (RUL).

This dataset is synthetic and for educational purposes only.

## Project Structure

```
System/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── raw/            (read-only, provided externally)
│   ├── clean/
│   └── processed/
├── notebooks/
│   ├── 01_ingest.ipynb
│   ├── 02_eda.ipynb
│   ├── 03_cleaning.ipynb
│   ├── 04_validation.ipynb
│   ├── 05_integration_features.ipynb
│   └── 06_modeling.ipynb
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── ingest.py
│   ├── cleaning.py
│   ├── validation.py
│   ├── integration.py
│   ├── features.py
│   ├── modeling.py
│   └── run_pipeline.py
├── tests/
│   └── test_cleaning.py
├── logs/problem_list.md
├── models/
└── reports/
    └── figures/
```

## Setup

1. Create a virtual environment (your choice of name):
   ```bash
   python -m venv .venv
   ```

2. Activate the virtual environment:
   - Windows: `.venv\Scripts\activate`
   - macOS/Linux: `source .venv/bin/activate`

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## How to run

Run notebooks in sequence: `ingest → eda → cleaning → validation → integration_features → modeling`.

### Running the cleaning pipeline

**Option 1: Notebook (recommended for exploration)**
```bash
jupyter notebook notebooks/03_cleaning.ipynb
```

**Option 2: Python module (for automation)**
```bash
python -c "from src.cleaning import run_cleaning_pipeline; from config import RAW_DIR, CLEAN_DIR, LOGS_DIR, RANDOM_SEED; run_cleaning_pipeline(RAW_DIR, CLEAN_DIR, LOGS_DIR, seed=RANDOM_SEED)"
```

### Running tests
```bash
pytest tests/test_cleaning.py -v
```

---

### Important notes for downstream modelling

**CSV does not store dtypes.** When reloading cleaned data from CSV, dtypes will default to `object`/`float64`/`int64` as inferred by pandas. Use the helper function to restore the correct dtypes:

```python
from src.cleaning import recast_dtypes_on_load
readings = pd.read_csv("data/clean/readings_clean.csv")
units = pd.read_csv("data/clean/units_clean.csv")
ground_truth = pd.read_csv("data/clean/ground_truth_clean.csv")
readings, units, ground_truth = recast_dtypes_on_load(readings, units, ground_truth)
```

This restores:
- `int64`: `cycle`, `rul_cycles`, `machine_failure`, `life_cycles`
- `float64`: all sensor columns, `damage`
- `string`: `unit_id`, `failure_mode`, `control_type`, `split`
- `int8`: `tool_wear_invalid_negative`, `tool_wear_nonmonotonic`

**Outlier thresholds:** The `outlier_review.csv` global thresholds are labelled **REVIEW ONLY - NOT FOR MODELLING**. Modelling thresholds must be computed from the 80 train machines only (use `review_outliers(..., train_only=True)`).

**Leakage prevention:** Keep `failure_mode`, `machine_failure`, `life_cycles` and `damage` out of RUL input features. Split by `unit_id`, never by random cycles.

**Structural missingness:** Vibration/torque/air temperature missingness follows `control_type` by design. Do NOT impute with global means or zeros.

## Ingestion and EDA

Run `notebooks/01_ingest.ipynb` to load and profile the raw tables. `notebooks/02_eda.ipynb` has two parts: validation and missingness, then exploratory data analysis. Both parts inspect the raw data without changing it; cleaning decisions and changes belong to `03_cleaning.ipynb`. The saved findings and evidence are recorded in `logs/problem_list.md`.
