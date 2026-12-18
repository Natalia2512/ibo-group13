# Larnaca weather and energy signatures

[Run the v2 notebook](energy_signature_v2_reviewed.ipynb) to reproduce Sections 2.4 and 6.1 of the Group 13 report. Both runs use the optimised flat, corrected shading and 2025 weather. The baseline uses native controls. The controlled run adds external cooling control from June to September. The earlier notebook and hourly CSV at the repository root describe a separate preliminary simulation.

## Reproduce the analysis

1. Open this directory in Jupyter with Python 3, NumPy, pandas, Matplotlib and IPython.
2. Copy the private Group 13 delivery archive `Group13_Lab02_Delivery_v2.zip` beside the notebook. Alternatively, copy the complete `analysis/data/` directory from the team's reviewed analysis bundle here as `data/`.
3. If using the delivery archive, add the course design file `Larnaca_Larnax_Airp_-hour.epw` beside the notebook for the comparison with the typical meteorological year. Without it, the 2025 analysis runs and the two-year comparison is skipped.
4. Select **Restart Kernel and Run All**. The notebook reads the saved simulations offline and writes tables and charts to `results/`. It checks input hashes, verifies the shading configuration and reconciles the ten-minute data with the hourly exports.

The published figures are in [report/figures](../report/figures). Keep the course weather file and team delivery files local. The operational EPW in [weather](../weather) was converted from [Open-Meteo ERA5 reanalysis](https://open-meteo.com/en/docs/historical-weather-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It contains modified Copernicus Climate Change Service information (2026). Neither the European Commission nor ECMWF is responsible for use of the Copernicus information.
