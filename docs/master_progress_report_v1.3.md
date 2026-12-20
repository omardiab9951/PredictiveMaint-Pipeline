# Master Progress Report v1.3

**Project:** PredictiveMaint-Pipeline  
**Updated:** 20 December 2026

## Status Key

- **Completed (deliverable done; peer review and Git merge pending)** — deliverable and its recorded checks are done; review and merge remain.
- **In Progress** — the current stage has verified work but still awaits the remaining project work or review.
- **Not Started** — work has not begun.

## Project Status

| Stage | Status | Evidence |
|---|---|---|
| Planning | Complete | Planning work is finished. |
| Sprint 1: ingestion and EDA | Completed (deliverable done; peer review and Git merge pending) | Branch work is merged into `01_ingest.ipynb` and `02_eda.ipynb`. Notebook 02 contains Part A: Validation and Missingness and Part B: Exploratory Data Analysis, with 19 validation checks. `logs/problem_list.md` contains P01-P16. The review reports 3,336 potential sensor outlier flags for all 100 machines and 2,601 for the 80 training machines. |
| Sprint 1: cleaning | Completed (deliverable done; peer review and Git merge pending) | `03_cleaning.ipynb` ran with 11 code cells and 0 errors. It contains the Cleaning Decisions table and Before vs After table/charts; category checks; per-row outlier flags; `change_log.csv`, `run_manifest.json`, and the clean CSVs. The 25 negative `tool_wear_min` values were set to missing; structural missingness was preserved. The readings CSV has 15 columns, including `tool_wear_invalid_negative` and `tool_wear_nonmonotonic`, versus 13 raw columns. The comparison records 25 additional missing cells by design. The cleaning-stage test run had 25 passing tests. |
| Validation | Completed (deliverable done; peer review and Git merge pending) | `04_validation.ipynb` and `logs/validation_report.csv` show 49 checks, all PASS on clean data. Raw data has 25 issues on the negative tool-wear range check; clean data has 0. The validation-stage run had 29 passing tests before Notebook 05. |
| Integration and features | In Progress | `05_integration_features.ipynb` ran with 0 errors. The join preserves 23,118 rows across 100 machines. The existing `rul_cycles` target matches `life_cycles - cycle` and was not recomputed. The output has 58 allowed features, with life and damage retained as reference columns. All 16 integration/feature checks passed. |
| Modeling | Not Started | `06_modeling.ipynb` remains a placeholder. No model has been trained. |

## Notebook 05 Output

`data/processed/model_ready.csv` contains 23,118 rows, 58 allowed feature columns, and 63 total columns including target, metadata, and references. Feature creation is per machine and past-only. The output has 6,792 remaining NaNs across 42 columns; the validation check confirms they occur only before history or rolling-window availability. They are intentionally visible for later training-fold imputation.

The current full test run passed 34 tests. Raw and clean CSV hashes were unchanged during Notebook 05 verification. Integration feature checks are recorded separately in `logs/feature_validation_report.csv`, preserving the 49 validation rows in `logs/validation_report.csv`.

## Open Items

- Ask the professor whether XGBoost is required.
- Confirm the actual submission date; the original plan ended 14 December 2026.
- Delete `_backup_before_merge/` before submission.
- Complete peer review, then commit and push the work.

## Version History

| Version | Date | History |
|---|---|---|
| 1.3 | 20 December 2026 | Recorded verified ingestion, cleaning, validation, and integration/features state; documented leakage controls, remaining NaNs, tests, and open items. |
