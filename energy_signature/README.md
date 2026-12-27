# Larnaca weather and energy signatures · V3 revision 1

[Run the V3 notebook](energy_signature_v3.ipynb) to reproduce Sections 2.4 and 6.1 of the Group 13 report. Both annual simulations use the optimised flat, the 2025 weather file and temperature-dependent natural ventilation available throughout the year. The baseline uses native controls. The controlled run adds external cooling control from June to September.

The two hourly CSVs supply the outdoor temperatures and sensible powers for the weekly signatures. Ten-minute data are used for independent verification, indoor temperatures, energy meters, overheating and controller timing. Lab 01 revalidated the selected design with year-round ventilation availability. Its typical-year design indicators are kept separate from the operational results.

## Reproduce the analysis

1. Open this directory in Jupyter with Python 3, NumPy, pandas, Matplotlib and IPython.
2. Place the original private `Group13_Lab02_Delivery_v3_rev1.zip` beside the notebook. Alternatively set `DATA` to the archive path or the extracted directory containing the CSVs, weather file, model files and design settings.
3. For the design comparison, also place the course file `Larnaca_Larnax_Airp_-hour.epw` beside the notebook. Without it, the 2025 analysis runs and the comparison with the typical meteorological year is skipped.
4. Select **Restart Kernel and Run All**. The notebook reads saved simulations offline and writes tables and charts to `results_v3/`. It verifies input hashes and model settings, checks the hourly exports against the ten-minute readings and reconciles the energy meters. The original V3 archive has an older JSON file. Use the revision 1 archive so its checksum matches. No live database or FMU execution is needed.

## Interpreting the results

Occupied overheating fell by 32.35% and sensible cooling rose by 1.96%. The electricity channel records lighting and equipment only. It cannot establish the change in total electricity consumption. Section 6.1 documents the small October difference outside the control period.

The V2 notebook is retained for historical comparison. The earlier notebook and hourly CSV at the repository root describe a separate preliminary simulation. Use only V3 for the operational results in the report.

The published figures are in [report/figures](../report/figures). Keep the course weather file and team delivery files local. The operational EPW in [weather](../weather) was converted from [Open-Meteo ERA5 reanalysis](https://open-meteo.com/en/docs/historical-weather-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It contains modified Copernicus Climate Change Service information (2026). Neither the European Commission nor ECMWF is responsible for use of the Copernicus information.
