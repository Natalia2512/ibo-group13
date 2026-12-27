# Group 13 – Project status

Last updated: 27 December 2026. Read this first before working on the report or the code.

Course: Intelligent Building Optimisation, Politecnico di Torino, 2026/27 (Profs. Chiesa and Bottaccioli).
Model: Res_flat2, Larnaca, EnergyPlus 9.6.

## 1. Deadlines

- **Exam: 19 January 2027.**
- **Report, data, code and VM: 12 January 2027** (one week before the exam).
- Proposed internal deadline: everything merged by **8 January**, to leave time for the final check and the VM.

Grading: written test 40%, exercise (report, data, code, VM) 40%, oral 20% (20 minutes per team).

## 2. What is missing

| Person | To do |
|---|---|
| Zaynab | Sections 2.1–2.3 |
| Mahsa | Sections 1.3.1 and 3. Check the Phase 1 numbers in section 5 below: they are used in the abstract, executive summary and conclusion |
| Pooriya | Sections 1.3.2 and 4. Update `Lab02_Operational_Optimisation.md`, which still shows superseded results |
| Syed | Nothing missing: 1.3.3, 2.4 and 6.1 are merged |
| Natalia | Final check of the report, assembly of the VM |
| Everyone | Read the shared parts (abstract, executive summary, 1.1–1.2, conclusion) and prepare the slides for the oral |

Already written: 1.3.3, 1.3.4, 2.4, 5, 6.1, 6.2 and a draft of all shared parts.

## 3. How to work

- Current report: https://natalia2512.github.io/ibo-group13/report.pdf (rebuilt at every push that touches `report/`).
- Section owners and writing rules: [`report/README.md`](report/README.md). Edit only your own section.
- **Pull before you start.** Commit and push when you finish, or open a pull request.
- Red `[TO CHECK: ...]` marks in the PDF show what is still missing. Delete the `\todo{...}` when you write the text.
- Figures go in `report/figures/` (PNG, at least 150 dpi), references in `report/references.bib`.
- Everything is written in British English.

## 4. Model version: use V3 only

- V1 (wrong): the export forced the shading to AlwaysOn.
- V2 (wrong): natural ventilation only from April to September, and an error in the electricity reporting.
- **V3 (final):** year-round natural ventilation and corrected electricity reporting. V3 rev1 changes only the documentation and the updated Phase 1 KPIs.

## 5. Final numbers

Use these values everywhere, so that all sections agree.

**Phase 1 – design** (typical year, original model → selected design, simulated in EnergyPlus)

| Indicator | Original | Selected design | Change |
|---|---:|---:|---:|
| Primary energy [kWh/m² per year] | 42.39 | 6.63 | −84.4% |
| Net cooling need [kWh] | 5861.9 | 881.1 | −85.0% |
| Discomfort [h] | 1741 | 30 | −98.3% |

**Phase 2 – operation** (2025, 52,560 ten-minute steps per run)

| Indicator | Baseline | Controlled | Change |
|---|---:|---:|---:|
| Sensible heating [kWh] | 2.06 | 3.22 | +1.16 kWh |
| Sensible cooling [kWh] | 1092.67 | 1114.05 | +1.96% |
| Lighting and equipment electricity [kWh] | 1050.59 | 1050.59 | 0% |
| Overheating, whole year [zone-h] | 3322.50 | 2247.67 | −32.35% |
| Overheating, June–September [zone-h] | 3196.50 | 2117.83 | −33.7% |

**Cooling forecast, one hour ahead** (test set: day 22 to the end of each month)

| Model | MAE [W] | RMSE [W] | MAE June–September [W] |
|---|---:|---:|---:|
| Hourly persistence | 32.2 | 123.6 | 83.9 |
| Daily persistence | 16.4 | 42.9 | 30.9 |
| Ridge | 13.6 | 35.5 | 27.2 |
| Gradient boosting | **11.4** | **33.1** | **24.4** |

How to read them:

- The controller improves comfort. It does **not** save energy.
- Do not compare Phase 1 and Phase 2 directly: the weather files and the comfort indicators are different.
- The electricity does not include the cooling compressors. Do not add the thermal demands to it.
- Cooling from October to March is not active cooling. It is the heat removed by the mechanical ventilation, when the outdoor air is colder than the rooms.

## 6. Data conventions

- MQTT topics: `group13/<run>/<point>` and `group13/<run>/setpoint/<zone>`, with run = `baseline` or `controlled`. Payload: `value`, `unit`, `ts`.
- InfluxDB: databases `base_building` and `controlled_building`, measurement `points`, tag `point`, field `value`.
- Timestamps mark the **end** of each 10-minute step, in local standard time stored with a UTC label. Subtract 10 minutes before grouping by hour or day.
- `*_kwh` is cumulative from the start of the run. `*_kw` is the average power of the step.
- Overheating: zone occupied and operative temperature above 28 °C, in zone-hours over the four zones.
- Controller: rule-based, active from June to September only.
