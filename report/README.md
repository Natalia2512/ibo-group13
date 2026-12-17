# Report – how to work on it

The PDF is compiled automatically by GitHub at every push.
Read it online (always the latest version): https://natalia2512.github.io/ibo-group13/report.pdf
To download it: **Actions** tab → latest "Build report" run → **Artifacts** → `report-pdf`.

## Who edits what

| File | Owner |
|---|---|
| `sections/00_abstract.tex`, `07_conclusion.tex`, `main.tex` | Natalia (editor) |
| `sections/01_introduction.tex` | Natalia (1.1–1.2); everyone writes their own State-of-the-Art subsection |
| `sections/02_building_model.tex` | Zaynab (2.1–2.3), Syed (2.4 Weather) |
| `sections/03_design_optimisation.tex` | Mahsa |
| `sections/04_vbms_control.tex` | Pooriya |
| `sections/05_data_visualisation.tex` | Natalia |
| `sections/06_analysis.tex` | Syed (6.1), Natalia (6.2) |

Edit **only your own file or subsection**. This avoids merge conflicts.

## Rules

1. Write in British English, in the third person and mostly passive voice, with no bullet lists in the main text (see the shared template prompt).
2. Put figures in `report/figures/` as PNG (at least 150 dpi). Name and label them `fig:<name>_<what>`, e.g. `fig:natalia_dashboard`.
3. Add citations to `references.bib` with the key `firstauthorYEARword`, and cite them with `\cite{key}`.
4. Mark anything you still need to check with `\todo{...}`: it shows in red in the PDF.
5. Before you start working, **pull** (GitHub Desktop → Fetch origin → Pull). When you finish, commit and **push**.
6. Final numbers come from the corrected annual FMU runs (2025).

## Compile locally (optional)

Use any LaTeX distribution: `latexmk -pdf main.tex` inside `report/`.
