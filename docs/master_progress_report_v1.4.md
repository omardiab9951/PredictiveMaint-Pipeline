# Master Progress Report v1.4

**Project:** PredictiveMaint-Pipeline  
**Issue date:** 20 December 2026  
**Development status:** In Progress

Pipeline entry points are notebooks `01_ingest` through `06_modeling`, run in order.

## Status key

- **Completed (deliverable done; peer review and Git merge pending):** deliverable evidence is recorded; review and merge evidence remain pending.
- **In Progress:** work is underway.
- **To Do:** work has not started.

## Tracker

| Stage | Status | Evidence |
|---|---|---|
| Sprint 1: ingestion, EDA, and cleaning (01_ingest, 02_eda, 03_cleaning) | Completed (deliverable done; peer review and Git merge pending) | Notebooks 01/02 have 19 passing validation checks and P01-P16 in `logs/problem_list.md`. The outlier review reports 3,336 potential flags for all 100 machines and 2,601 for the 80 training machines. Notebook 03 has 11 code cells and 0 errors. It sets 25 negative `tool_wear_min` values to missing while keeping rows; structural missingness is preserved: vibration 9,347, torque 7,501, air temperature 6,270. Clean readings has 15 columns, including 2 helper flags. The before/after table and 2 charts, `change_log.csv`, `outlier_review.csv`, `outlier_flags.csv`, and `run_manifest.json` record the work. |
| Validation (04_validation) | Completed (deliverable done; peer review and Git merge pending) | 49 checks pass on clean data. Raw data fails the tool-wear range check with 25 issues. |
| Integration and features (05_integration_features) | Completed (deliverable done; peer review and Git merge pending) | `model_ready.csv` has 23,118 rows, 58 allowed features, and 63 columns. All 16 checks pass. Its 6,792 NaNs occur at history starts or before rolling windows have enough history; sensor forward-fill uses earlier cycles only. |
| Modeling (06_modeling) | Completed (deliverable done; peer review and Git merge pending) | One Random Forest Regressor is evaluated against a mean `DummyRegressor` yardstick. The existing split is unchanged: train 18,801 rows / 80 machines; test 4,317 rows / 20 machines. GroupKFold(5) groups by `unit_id`. Random Forest CV RMSE is 22.15 ± 2.17 and MAE 15.94 ± 1.64; dummy CV RMSE is 75.84 and MAE 63.61. Test Random Forest RMSE is 20.03 and MAE 14.82; dummy test RMSE is 69.86 and MAE 58.87. Test RMSE by RUL band: 0–25 8.42; 25–50 11.27; 50–100 12.69; 100+ 25.20. Leading features are `vibration_mm_s_rolling_mean_5` 0.488, `vibration_mm_s` 0.256, and `tool_wear_min_rolling_std_10` 0.101. The full project test run passed 38 tests. |
| Final report (PDF/Word) | To Do | Not started. |
| Presentation | To Do | Not started. |
| Final cleanup and submission | To Do | Pending. |

## Decisions

- Modeling scope was reduced from the earlier plan of Linear Regression and Random Forest to **one model**, Random Forest, with DummyRegressor used only as a mean yardstick. The team decision was based on Random Forest handling nonlinear degradation and correlated features without scaling. **Vote record: to be filled by the team.**
- The before/after comparison shows missing cells rising by 25 on purpose because the 25 negative tool-wear values were set to missing; rows were kept.

## Limitations

The dataset is synthetic. The test set contains only 20 machines, and only one predictive model is used. Vibration is the dominant feature and is mostly forward-filled for control types B and C. Impurity importance can favour features with many distinct values. RUL is an estimate for planning, not a guarantee.

## Open items

- Confirm with the professor whether XGBoost or a second model is required.
- Confirm the real submission date; the original plan ended 14 December 2026.
- Write the final report and presentation.
- Delete `_backup_before_merge/` before submission.
- Complete peer review and record Git merge evidence.
- Check ID numbering in Notebook 05 (`F05` used twice; `F07` missing); cosmetic only.

## Version history

| Version | Date | History |
|---|---|---|
| 1.3 | 20 December 2026 | Recorded verified ingestion, cleaning, validation, and integration/features state; documented leakage controls, remaining NaNs, tests, and open items. |
| 1.4 | 20 December 2026 | Added verified modeling results, updated stage tracking, decisions, limitations, and submission open items. |
