# Report – how to work on it

The PDF is compiled automatically by GitHub at every push.
Read it online (always the latest version): https://natalia2512.github.io/ibo-group13/report.pdf
To download it: **Actions** tab → latest "Build report" run → **Artifacts** → `report-pdf`.

## Who writes what

| Section | Content | Owner |
|---|---|---|
| Abstract, Keywords, Executive Summary (`00_abstract.tex`) | written last, from all sections | all (merged by the editor) |
| **1 Introduction** (`01_introduction.tex`) | 1.1 Background · 1.2 Objectives and project workflow (one pipeline figure of the whole project) | all (merged by the editor) |
| | 1.3 State of the Art: 1.3.1 Surrogate modelling and design optimisation · 1.3.2 BMS and real-time control · 1.3.3 Energy signature · 1.3.4 Data-driven energy prediction | each person writes the subsection on their own topic (min. 3 papers in total) |
| **2 Building model and data** (`02_building_model.tex`) | 2.1 Res_flat2 IDF description (3D view of the model with the thermal zones; zones, materials, windows, HVAC, ventilation, lighting, schedules) · 2.2 IDF objects modified · 2.3 KPIs and energy conversion (J→kWh, COP/EER, primary energy) | Zaynab |
| | 2.4 Weather files: Larnaca TMY (design) and Larnaca 2025 ERA5/Open-Meteo EPW (operation) | Syed |
| **3 Phase 1 – Design optimisation** (`03_design_optimisation.tex`) | 3.1 Design of experiment (Eppy/BESOS) · 3.2 Surrogate model · 3.3 Optimisation · 3.4 Optimal IDF and physical validation | Mahsa |
| **4 Phase 2 – Virtual BMS and control** (`04_vbms_control.tex`) | 4.1 Architecture (FMU → gateway → MQTT → subscriber → InfluxDB → Grafana) · 4.2 EMS sensors and actuators · 4.3 FMU export and gateway · 4.4 Controller logic · 4.5 Baseline vs controlled results | Pooriya |
| **5 Data management and visualisation** (`05_data_visualisation.tex`) | 5.1 Subscriber and data checks · 5.2 InfluxDB schema · 5.3 Grafana dashboards · 5.4 Data access queries | Natalia |
| **6 Post-simulation analysis** (`06_analysis.tex`) | 6.1 Energy signature | Syed |
| | 6.2 Energy prediction model (target, features, split by days, persistence baseline, models, MAE/RMSE) | Natalia |
| **7 Discussion and Conclusion** (`07_conclusion.tex`) | main results, limitations, future work | all (merged by the editor) |
| References · Annex | `references.bib`, code links, extra figures | all |

The **editor** (Natalia) only merges the shared parts, checks consistency of numbers and style, and keeps `main.tex` compiling.

Edit **only your own file or subsection**. This avoids merge conflicts.

## Rules

1. Write in British English, in the third person and mostly passive voice, with no bullet lists in the main text (see the shared template prompt).
2. Put figures in `report/figures/` as PNG (at least 150 dpi). Name and label them `fig:<name>_<what>`, e.g. `fig:natalia_dashboard`.
3. Add citations to `references.bib` with the key `firstauthorYEARword`, and cite them with `\cite{key}`.
4. Mark anything you still need to check with `\todo{...}`: it shows in red in the PDF.
5. Before you start working, **pull** (GitHub Desktop → Fetch origin → Pull). When you finish, commit and **push**.
6. Final numbers come from the validated **V3** annual FMU runs (2025: shading control fixed, year-round natural ventilation, corrected electricity reporting; see Pooriya's Delivery V3 rev1). Do not use V1 or V2 numbers.

## Compile locally (optional)

Use any LaTeX distribution: `latexmk -pdf main.tex` inside `report/`.
