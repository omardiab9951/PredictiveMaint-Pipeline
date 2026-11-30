# Problem Tracking Log

| Issue ID | File | Field | Evidence | Question or next action |
|----------|------|-------|----------|-------------------------|
| P01 | readings.csv | vibration_mm_s | 9,347 missing (40.43%); 02_eda.ipynb, section 5.6, confirms 9,347 missing when control_type=A. | Structural missingness confirmed in the saved cross-tab. Decide the missing-value strategy during cleaning; no decision has been made. |
| P02 | readings.csv | torque_nm | 7,501 missing (32.45%); 02_eda.ipynb, section 5.6, confirms 7,501 missing when control_type=B. | Structural missingness confirmed in the saved cross-tab. Decide the missing-value strategy during cleaning; no decision has been made. |
| P03 | readings.csv | air_temperature_k | 6,270 missing (27.12%); 02_eda.ipynb, section 5.6, confirms 6,270 missing when control_type=C. | Structural missingness confirmed in the saved cross-tab. Decide the missing-value strategy during cleaning; no decision has been made. |
| P04 | readings.csv | tool_wear_min | 25 negative values across 23 machines; minimum -2.0; cycles 1–2; all 25 occur in cycles 1–5; 02_eda.ipynb, section 5.5. | Physically inconsistent with accumulated usage. Investigate whether these are initialization artifacts and decide how to handle them; no correction has been applied. |
| P05 | readings.csv | process_temperature_k | 2,323 IQR flags (10.05%); 02_eda.ipynb, cell 6, using the 1.5*IQR rule. | Highest IQR flag rate. Check whether extreme values correspond to failure modes; these are statistical flags, not confirmed errors. |
| P06 | readings.csv | vibration_mm_s | 647 IQR flags (4.70%); 02_eda.ipynb, cell 6, using the 1.5*IQR rule. | Review whether the flags align with tool_wear or overstrain failure modes; no correction has been applied. |
| P07 | readings.csv | torque_nm | 65 IQR flags (0.42%); 02_eda.ipynb, cell 6, using the 1.5*IQR rule. | Check association with the power failure mode; no correction has been applied. |
| P08 | readings.csv | air_temperature_k | 98 IQR flags (0.58%); 02_eda.ipynb, cell 6, using the 1.5*IQR rule. | Check sensor limits; these are statistical flags, not confirmed errors. |
| P09 | readings.csv | rotational_speed_rpm | 170 IQR flags (0.74%); 02_eda.ipynb, cell 6, using the 1.5*IQR rule. | Check whether the flags relate to power or overstrain failure modes; no correction has been applied. |
| P10 | readings.csv | tool_wear_min | 33 IQR flags (0.14%); 02_eda.ipynb, cell 6, using the 1.5*IQR rule. | Review the flags alongside the monotonicity result; these are statistical flags, not confirmed errors. |
| P11 | all | failure flag | 100 failure rows and 23,018 non-failure rows; 01_ingest.ipynb, cell 18 (failure_mode and machine_failure counts); 02_eda.ipynb, section 5.4 (one failure row per machine). Failure modes: tool_wear 38, heat_dissipation 29, power 20, overstrain 13. | Severe class imbalance. Assess its effect on later evaluation; do not infer a modeling treatment yet. |
| P12 | synthetic dataset | general | 02_eda.ipynb, final findings cell, states that the dataset is synthetic. | Disclose the synthetic-data limitation in later reporting and presentation. |
| P13 | readings.csv | control_type and missing sensors | 02_eda.ipynb, section 5.6: A has 9,347 missing vibration values, B has 7,501 missing torque values, C has 6,270 missing air-temperature values; all 23,118 rows have exactly one missing sensor. All 100 machines contain all 3 control types; distinct-type minimum, median, and maximum are all 3. | Investigate how control-type switching affects per-machine treatment. Decide the missing-value strategy during cleaning; no decision has been made. |
| P14 | readings.csv | sensor outlier bounds | 02_eda.ipynb, section 5.7: training-only bounds differ from all-machine bounds for all six sensors; largest lower-bound difference is 1.532% for vibration and largest upper-bound difference is 0.721% for vibration. | If bounds are reused during cleaning, derive them from training machines only. No thresholds were applied. |
| P15 | readings.csv | sensor missingness runs | 02_eda.ipynb, section 5.6: longest missing runs per machine are vibration 5/10, torque 4/9, and air temperature 4/10 median/max cycles. | Assess these run lengths when selecting a missing-value strategy; no treatment decision has been made. |

## Checks that passed (no issue found)

Source: `02_eda.ipynb`, sections 5.1–5.5.

- No duplicate `(unit_id, cycle)` pairs or duplicate `unit_id` values.
- Cycles start at 1, are consecutive, and are sorted in file order.
- Unit-ID sets and `(unit_id, cycle)` pairs align across readings, units, and ground truth.
- Split and failure-mode values agree with `units.csv`.
- Maximum cycle equals `life_cycles`.
- `rul_cycles` equals `life_cycles - cycle`.
- Each machine has exactly one failure row at the last cycle with `rul_cycles == 0`.
- Sum of `life_cycles` equals 23,118, the readings row count.
- Process temperature is never less than or equal to air temperature where both exist.
- `tool_wear_min` never decreases.

## Notes for later stages

- Team rule for later stages: do not use `rul_cycles` (the target), `machine_failure` or `failure_mode` (labels that reveal the failure), or `damage` (ground-truth reference) as model inputs. Basis: column roles in the `01_ingest.ipynb` data dictionary, cell 13; `02_eda.ipynb`, cell 19 states that damage is a reference label, not an input feature.
- The dataset is synthetic. Source: `02_eda.ipynb`, final findings markdown cell.
