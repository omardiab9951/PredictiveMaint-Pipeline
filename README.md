# PredictiveMaint-Pipeline

CET341 data-cleansing project using a synthetic machine-degradation dataset. The pipeline validates and prepares data for RUL estimation; modeling is complete, while final report, presentation, review, and submission work remain.

## Project structure

```text
.gitignore
requirements.txt
data/raw/       provided immutable CSVs and dataset documentation
data/clean/     readings_clean.csv, units_clean.csv, ground_truth_clean.csv
data/processed/ model_ready.csv
docs/           scrum_notes.md, master_progress_report_v1.3.md, master_progress_report_v1.4.md
logs/           problem_list.md, change_log.csv, run_manifest.json, structural_audit.csv,
                outlier_review.csv, outlier_flags.csv, validation_report.csv,
                feature_log.csv, feature_validation_report.csv
models/         random_forest.pkl
notebooks/      01_ingest -> 02_eda -> 03_cleaning -> 04_validation -> 05_integration_features -> 06_modeling
reports/        before_after_comparison.csv, model_results.csv, figures/
src/            ingestion, cleaning, validation, integration, features, and modeling modules
tests/          cleaning, validation, integration/features, and modeling tests
```

## How to run

The pipeline entry points are notebooks `01_ingest` through `06_modeling`, run in order. Then run:

```bash
python -m pytest tests/
```

## Results

The Random Forest has grouped-CV RMSE **22.15 ± 2.17** and MAE **15.94 ± 1.64** cycles. On the held-out test split, its RMSE is **20.03** and MAE **14.82**; the mean dummy yardstick scores **69.86** RMSE and **58.87** MAE. Test RMSE by RUL band is **8.42** (0–25), **11.27** (25–50), **12.69** (50–100), and **25.20** (100+).

## Limitations

The dataset is synthetic, so results may not transfer to real machines. The test set has 20 machines, and the project evaluates one predictive model. RUL is an estimate for planning, not a guarantee.

## Planning Board

<img width="1964" height="1145" alt="Miro_Board" src="https://github.com/user-attachments/assets/4d04c124-e53f-420a-b854-bf66dac38985" />
