# Problem Tracking Log

| Issue ID | File | Field | Evidence | Question or next action |
|----------|------|-------|----------|-------------------------|
| P01 | readings.csv | vibration_mm_s | 9,347 missing (40.43%); 02_eda.ipynb, Part A missingness analysis, confirms 9,347 missing when control_type=A. | Structural missingness confirmed in the saved cross-tab. Decide the missing-value strategy during cleaning; no decision has been made. |
| P02 | readings.csv | torque_nm | 7,501 missing (32.45%); 02_eda.ipynb, Part A missingness analysis, confirms 7,501 missing when control_type=B. | Structural missingness confirmed in the saved cross-tab. Decide the missing-value strategy during cleaning; no decision has been made. |
| P03 | readings.csv | air_temperature_k | 6,270 missing (27.12%); 02_eda.ipynb, Part A missingness analysis, confirms 6,270 missing when control_type=C. | Structural missingness confirmed in the saved cross-tab. Decide the missing-value strategy during cleaning; no decision has been made. |
| P04 | readings.csv | tool_wear_min | 25 negative values across 23 machines; minimum -2.0; cycles 1–2; all 25 occur in cycles 1–5; branch detail: 23 at cycle 1 and 2 at cycle 2, all 25 in cycles 1–3; 02_eda.ipynb, Part A negative-value checks. | Physically inconsistent with accumulated usage. Investigate whether these are initialization artifacts and decide how to handle them; no correction has been applied. |
| P05 | readings.csv | process_temperature_k | All 100 machines: 2,323 IQR flags (10.05%); 02_eda.ipynb, Part B, all-100-machine IQR table, using the 1.5*IQR rule. Training-only (80 training machines): 1,748 flags (9.30%). | Highest IQR flag rate. Check whether extreme values correspond to failure modes; these are statistical flags, not confirmed errors. |
| P06 | readings.csv | vibration_mm_s | All 100 machines: 647 IQR flags (4.70%); 02_eda.ipynb, Part B, all-100-machine IQR table, using the 1.5*IQR rule. Training-only (80 training machines): 536 flags (4.79%). | Review whether the flags align with tool_wear or overstrain failure modes; no correction has been applied. |
| P07 | readings.csv | torque_nm | All 100 machines: 65 IQR flags (0.42%); 02_eda.ipynb, Part B, all-100-machine IQR table, using the 1.5*IQR rule. Training-only (80 training machines): 56 flags (0.44%). | Check association with the power failure mode; no correction has been applied. |
| P08 | readings.csv | air_temperature_k | All 100 machines: 98 IQR flags (0.58%); 02_eda.ipynb, Part B, all-100-machine IQR table, using the 1.5*IQR rule. Training-only (80 training machines): 93 flags (0.68%). | Check sensor limits; these are statistical flags, not confirmed errors. |
| P09 | readings.csv | rotational_speed_rpm | All 100 machines: 170 IQR flags (0.74%); 02_eda.ipynb, Part B, all-100-machine IQR table, using the 1.5*IQR rule. Training-only (80 training machines): 140 flags (0.74%). | Check whether the flags relate to power or overstrain failure modes; no correction has been applied. |
| P10 | readings.csv | tool_wear_min | All 100 machines: 33 IQR flags (0.14%); 02_eda.ipynb, Part B, all-100-machine IQR table, using the 1.5*IQR rule. Training-only (80 training machines): 28 flags (0.15%). | Review the flags alongside the monotonicity result; these are statistical flags, not confirmed errors. |
| P11 | all | failure flag | 100 failure rows and 23,018 non-failure rows; 01_ingest.ipynb, categorical failure-flag distribution; 02_eda.ipynb, Part A validation (one failure row per machine). Failure modes: tool_wear 38, heat_dissipation 29, power 20, overstrain 13. | Severe class imbalance. Assess its effect on later evaluation; do not infer a modeling treatment yet. |
| P12 | synthetic dataset | general | 02_eda.ipynb, final synthetic-data note, states that the dataset is synthetic. | Disclose the synthetic-data limitation in later reporting and presentation. |
| P13 | readings.csv | control_type and missing sensors | 02_eda.ipynb, Part A missingness analysis: A has 9,347 missing vibration values, B has 7,501 missing torque values, C has 6,270 missing air-temperature values; all 23,118 rows have exactly one missing sensor. All 100 machines contain all 3 control types; distinct-type minimum, median, and maximum are all 3. | Investigate how control-type switching affects per-machine treatment. Decide the missing-value strategy during cleaning; no decision has been made. |
| P14 | readings.csv | sensor outlier bounds | 02_eda.ipynb, Part B outlier-bound comparison: IQR bounds from all 100 machines differ from bounds from 80 training machines for all six sensors; the largest lower-bound difference is 1.532% for vibration and the largest upper-bound difference is 0.721% for vibration. | If bounds are reused during cleaning, derive them from training machines only. No thresholds were applied. |
| P15 | readings.csv | sensor missingness runs | 02_eda.ipynb, Part A missingness analysis: longest missing runs per machine are vibration 5/10, torque 4/9, and air temperature 4/10 median/max cycles. | Assess these run lengths when selecting a missing-value strategy; no treatment decision has been made. |
| P16 | readings.csv | sensor volatility | Across all 100 machines, volatility ratios are 0.992 for air temperature, 0.399 for torque, and 0.392 for rotational speed. After a centered 7-cycle per-unit rolling-median detrend, residual-standard-deviation ratios are 0.003 (tool wear), 0.037 (vibration), 0.326 (torque), 0.077 (process temperature), 0.823 (air temperature), and 0.333 (rotational speed). | The volatility ratio includes degradation trends and is not pure noise. Distinguish local variation from degradation before choosing any downstream smoothing or feature method. |

## Checks that passed (no issue found)

The branch validation table reports 19 checks, all passed, including exact lifetime/RUL equality, expected category domains, and split agreement between `readings` and `units`.

Source: `02_eda.ipynb`, Part A validation and System integrity audit tables.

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

- Team rule for later stages: do not use `rul_cycles` (the target), `machine_failure` or `failure_mode` (labels that reveal the failure), or `damage` (ground-truth reference) as model inputs. Basis: column roles in the `01_ingest.ipynb` data dictionary; `02_eda.ipynb`, Part B damage progression note states that damage is a reference label, not an input feature.
- The dataset is synthetic. Source: `02_eda.ipynb`, final synthetic-data note.
