# PredictiveMaint-Pipeline

**A data-cleansing and preparation pipeline for predictive maintenance, ending with a model that estimates Remaining Useful Life (RUL).**

Course project for CET341 Data Cleansing. The main focus is turning unreliable machine sensor data into a clean, validated, model-ready dataset. Every step is documented, tested, and repeatable.

---

## 1. The Problem

A factory runs 100 machines, and each one records sensor readings every cycle (vibration, torque, temperature, rotational speed, tool wear). If wear goes unnoticed, a machine can fail without warning. That causes downtime, expensive emergency repairs, late orders, and safety risks.

Fixed-calendar servicing does not solve this. It services healthy machines too early and misses machines that wear out sooner than expected.

The sensor data itself is also unreliable:

- Sensor readings are missing, in a pattern that depends on the machine's control type.
- Some values are physically impossible (negative tool wear).
- Several tables must be aligned by machine and cycle.
- Leakage is easy to introduce when the data is prepared carelessly for modeling.

## 2. The Solution

A reproducible pipeline that **inspects, cleans, validates, and prepares** the data, then trains a model to estimate how many cycles a machine has left before it fails.

| Goal | How we handle it |
|---|---|
| Find the data problems | Profiling, validation checks, and EDA with evidence for every issue |
| Fix them safely | Documented, per-problem cleaning decisions, with a change log; raw files are never modified |
| Prove the fix worked | 49 pass/fail checks, run on raw and clean data side by side |
| Avoid leakage | Features use only the current and earlier cycles; evaluation splits by machine |
| Estimate RUL | A Random Forest regressor compared against a simple baseline |

## 3. The Dataset

**Machine Degradation** (synthetic, CC0 public domain). Source: [Hugging Face](https://huggingface.co/datasets/rasinmuhammed/predictive-maintenance-remaining-useful-life).

| File | Rows | Columns | Content |
|---|---:|---:|---|
| `readings.csv` | 23,118 | 13 | Sensor readings per machine and cycle, RUL, failure label |
| `units.csv` | 100 | 4 | Machine lifetime, failure mode, train/test assignment |
| `ground_truth.csv` | 23,118 | 3 | Simulated internal damage per machine and cycle |
| **Total** | **46,336** | **20** | Three tables linked by `unit_id` (and `cycle`) |

The dataset is synthetic. Results may not transfer to real factory equipment.

## 4. System Architecture

```text
 data/raw (never edited)
        |
        v
 01_ingest ------> 02_eda ------> 03_cleaning ------> 04_validation
 load + profile    problems +     fix with a          pass/fail checks,
                   validation,    change log          raw vs clean
                   EDA charts           |
                                        v
                               data/clean/*.csv
                                        |
                                        v
                     05_integration_features ------> 06_modeling
                     join tables, RUL target,        Random Forest,
                     past-only features              grouped cross-validation
                                |                            |
                                v                            v
                     data/processed/model_ready.csv   models/ + reports/
```

| Stage | Notebook | What it produces |
|---|---|---|
| Ingestion | `01_ingest` | Shapes, data types, data dictionary, missing values, duplicates |
| EDA and validation | `02_eda` | Integrity checks, problem list (`logs/problem_list.md`), charts |
| Cleaning | `03_cleaning` | Clean CSVs, change log, outlier flags, before/after comparison |
| Validation | `04_validation` | `logs/validation_report.csv` (49 checks, raw vs clean) |
| Integration and features | `05_integration_features` | `data/processed/model_ready.csv` (58 features) |
| Modeling | `06_modeling` | Trained model, `reports/model_results.csv`, charts |

## 5. Key Findings

**Data quality**
- **Structural missingness:** vibration (40.43%), torque (32.45%) and air temperature (27.12%) are each missing for exactly one control type (A, B, C). This is a pattern, not random noise, so it is preserved and not imputed with an average.
- **Invalid values:** 25 negative tool-wear readings, all in the first cycles. They are set to missing and logged.
- **Integrity:** no duplicate records or keys, and all tables align perfectly.
- **Class imbalance:** only 0.43% of rows are failure events (230:1).
- **Outliers:** flagged and kept, because they look like genuine degradation, not sensor errors.

**Validation:** 49 of 49 checks pass on the cleaned data; the raw data fails the tool-wear range check with 25 issues.

## 6. Model and Results

- **Task:** predict RUL (cycles remaining) from past sensor behavior.
- **Model:** Random Forest Regressor (58 past-only features), compared with a baseline that always predicts the training mean.
- **Evaluation:** Group K-Fold (5 folds) by machine on 80 training machines, then one final test on 20 unseen machines.

| | CV RMSE | CV MAE | Test RMSE | Test MAE |
|---|---:|---:|---:|---:|
| **Random Forest** | 22.15 ± 2.17 | 15.94 ± 1.64 | **20.03** | **14.82** |
| Baseline (mean) | 75.84 | 63.61 | 69.86 | 58.87 |

The model is most accurate close to failure, which is when a warning matters most:

| RUL band (cycles) | 0–25 | 25–50 | 50–100 | 100+ |
|---|---:|---:|---:|---:|
| Test RMSE | 8.42 | 11.27 | 12.69 | 25.20 |

## 7. Project Structure

```text
data/raw/         original CSVs and dataset documentation (never modified)
data/clean/       readings_clean.csv, units_clean.csv, ground_truth_clean.csv
data/processed/   model_ready.csv
notebooks/        01_ingest -> 02_eda -> 03_cleaning -> 04_validation
                  -> 05_integration_features -> 06_modeling
src/              reusable code: cleaning, validation, integration, features, modeling
tests/            automated tests for each stage
logs/             problem list, change log, validation and feature reports, run manifest
reports/          before/after comparison, model results, figures
models/           trained Random Forest (random_forest.pkl)
docs/             progress report and Scrum notes
```

## 8. How to Run

```bash
git clone https://github.com/omardiab9951/PredictiveMaint-Pipeline.git
cd PredictiveMaint-Pipeline
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

Run the notebooks in `notebooks/` in numerical order (01 to 06), then run the tests:

```bash
python -m pytest tests/
```

To reuse the trained model:

```python
import joblib
model = joblib.load("models/random_forest.pkl")
```

## 9. Reproducibility and Safeguards

- Raw data is never modified. Hashes are stored in `logs/run_manifest.json`.
- Every cleaning change is recorded in `logs/change_log.csv` with counts and reasons.
- A fixed random seed (2026) is used everywhere.
- Features never use future cycles. Forbidden inputs (`rul_cycles`, `machine_failure`, `failure_mode`, `damage`, `life_cycles`, `split`, `unit_id`) are blocked by tests.

## 10. Limitations

- The dataset is synthetic, so results may not carry over to real machines.
- The test set contains only 20 machines.
- One model is evaluated; vibration is its dominant feature.
- RUL is an estimate for planning, not a guarantee of when a failure will happen.
