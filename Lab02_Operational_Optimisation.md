# Lab 02 — Operational Optimisation

**Group 13 | Res_flat2 | Larnaca, Cyprus | Intelligent Building Optimisation**  
**Technical implementation and local validation — 15 December 2026**

## 1. Objective and scope

Implement and evaluate a closed-loop building control system using the optimised design from Lab 01, EnergyPlus/FMU co-simulation, MQTT and InfluxDB. Compare the native EMS baseline with a rule-based cooling controller over the same 2025 weather year. The implemented controller prioritises reducing overheating while limiting unnecessary cooling; its measured energy–comfort trade-off is reported rather than assumed to be an energy saving.

## 2. Building model and weather

The final model is `Res-Flat2_EMS_Final_2025.idf`, based on the course EMS-enabled Res_flat2 model and the Group 13 Lab 01 design parameters supplied by Mahsa in `optimised_parameters.json`. The four controlled thermal zones are ZONA1–ZONA4; the staircase is excluded from the aggregated zone sensible heating and cooling energy.

The applied design parameters are summarised below (rounded for readability; the JSON is authoritative).

| Parameter | Value |
|---|---:|
| Wall insulation thickness | 0.037287 m |
| Roof insulation thickness | 0.282798 m |
| Shading outdoor temperature threshold | 15.86036 °C |
| Shading solar threshold | 80.064 W/m² |
| Natural ventilation rate | 5.996714 ACH |
| Natural ventilation minimum indoor temperature | 23.1162 °C |
| Natural ventilation minimum temperature difference | 0.006919 K |
| Natural ventilation maximum outdoor temperature | 32.6545 °C |
| Lighting power density | 1.00007 W/m² |
| Window-to-wall ratio multiplier | 0.6000013 |

Triple glazing and the selected shaded constructions were also applied to the relevant flat windows. The Lab 01 application script was used on the EMS-enabled model, retaining its external interface. To avoid competing shading strategies, the three relevant window shading controls were changed to the optimised temperature-and-solar control and six conflicting shading EMS program calling managers were removed. The remaining heating, cooling and mechanical ventilation logic was retained. The final model is consequently an EMS-enabled adaptation, not an identical copy of the Lab 01 operational model.

The weather input is `Larnaca_Airport_2025_era5_openmeteo.epw`, supplied by Syed. It represents 2025 ERA5-based weather rather than direct airport station observations. It contains 8,760 hourly records and uses local standard time (UTC+02:00). The model run period was set to 1 January–31 December 2025. Standalone EnergyPlus 9.6 validation completed with zero severe errors and 33 warnings; this does not imply a warning-free model.

## 3. FMU and EMS interface

Two FMUs were exported from the final model:

- `Res_Flat2_EMS_Final_2025_baseline.fmu`: native EMS operation, no external control inputs.
- `Res_Flat2_EMS_Final_2025.fmu`: controlled operation, four independent cooling inputs.

Both expose 41 outputs: four weather variables; seven indoor measurements per zone (air and operative temperature, humidity, CO₂, occupancy, heating and cooling thermostat setpoints); two sensible energy outputs per zone; and facility electricity. The four controlled inputs are `G13_Cooling_Command_Z1_FMU` through `G13_Cooling_Command_Z4_FMU`. Each input accepts 0 (release override and restore native EMS) or a setpoint between 26 and 28 °C. Zero is not a physical thermostat setpoint. Native heating and mechanical ventilation are not controlled by the external controller.

The native normal-run cooling schedule is:

| Local time | Native cooling setpoint |
|---|---:|
| 00:00–09:00 | 100 °C (effectively disabled) |
| 09:00–14:00 | 28 °C |
| 14:00–22:00 | 26 °C |
| 22:00–24:00 | 28 °C |

## 4. System architecture

```mermaid
flowchart LR
    F[EnergyPlus FMU] <-->|Observations and commands| G[Python gateway]
    G -->|Measurements and clock| M[MQTT broker]
    M --> C[Rule-based controller]
    C -->|Commands and ACK| M
    M --> G
    M --> S[Subscriber]
    S --> D[InfluxDB]
    D --> V[Grafana and analysis notebooks]
```

The platform runs using Docker. The gateway (`gateway.py`) reads the FMU outputs, converts energy values and publishes measurements. The controller (`controller_optimised.py`) consumes the observations and returns commands. The subscriber (`subscriber.py`) stores measurements in separate databases for comparison. The gateway verifies the exact FMU input/output names before starting.

### 4.1 MQTT interface

The broker is `mosquitto:1883` by default inside Docker; host and port are configurable through environment variables. MQTT QoS 1 is used for measurements, subscriptions, commands and acknowledgements.

| Topic | Payload example | Retained |
|---|---|---|
| `group13/baseline/temperature_zona1` | `{"value":25.1,"unit":"degC","ts":"2025-07-15T14:10:00"}` | Yes |
| `group13/controlled/setpoint/zona1` | `{"value":27,"unit":"degC","ts":"2025-07-15T14:10:00"}` | Yes |
| `group13/controlled/clock` | `{"value":"2025-07-15T14:10:00","ts":"2025-07-15T14:10:00"}` | Yes |
| `group13/controlled/cmd/zona1` | `{"value":27,"ts":"2025-07-15T14:10:00"}` | No |
| `group13/controlled/ack` | `{"ts":"2025-07-15T14:10:00"}` | No |

In Sync mode, the gateway publishes all measurements and then the clock. The controller uses observations with that clock timestamp, publishes one command per zone and sends an ACK. The gateway applies the commands to the **next** simulation interval. Commands missing at ACK time default to zero; an absent matching ACK within five seconds terminates the run. Retained commands and invalid values are rejected. The initial interval uses native control. Asynchronous gateway commands have a three-step expiry, but the reported controlled experiment uses Sync mode.

### 4.2 Energy and data storage

For each ten-minute interval, the gateway sums the relevant sensible zone energies in joules and converts them to average power and cumulative energy:

- Average power (kW) = interval energy (J) / (600 × 1,000).
- Cumulative energy (kWh) = sum of interval energy (J) / 3,600,000.

Facility electricity is reported separately. Sensible thermal heating/cooling energy must not be added directly to facility electricity as though all three were electrical consumption.

InfluxDB 1.x stores the data in `base_building` and `controlled_building`, measurement `points`, tag `point`, numeric field `value`. The 41 FMU outputs become 38 numeric measurement series after energy aggregation and conversion. Clock, commands and ACK are not stored as numeric measurements. The subscriber ignores retained messages, applies configured range checks, warns rather than discards on large temperature jumps, and batches HTTP writes approximately every two seconds, retaining failed batches for retry. Not every measurement has an explicit physical range rule.

**Timestamp convention:** the MQTT timestamp is the simulated local interval-end time without a timezone. The subscriber labels it UTC without converting it. Therefore the database and full-resolution CSV timestamps are synthetic UTC labels for Larnaca local standard time, not true UTC instants. To produce the hourly baseline CSV, subtract ten minutes to obtain interval-start labels, assign UTC+02:00, resample to hourly average power and convert kW to W. The last annual sample is labelled `2026-01-01T00:00:00Z`, representing the end of the final 2025 simulation interval.

## 5. Rule-based cooling controller

The controller is deterministic, not a trained machine-learning or forecasting model. It uses nine measurements: outdoor dry-bulb temperature and indoor air and operative temperatures for all four zones. Default parameters are LOW = 26 °C, HIGH = 28 °C, comfort limit = 28 °C and margin = 1.5 K. It runs only in June, July, August and September, with the following rules applied independently to each zone:

| Condition | Command |
|---|---|
| Outside active months, native cooling disabled, or any required observation missing/nonfinite | 0 (native EMS) |
| Native setpoint 26 °C and both air and operative temperature at most 26.5 °C | 27 °C (conservative setback) |
| Native setpoint 28 °C, operative temperature above 28 °C, air temperature above 26 °C and outdoor temperature at least 20 °C | 26 °C (comfort recovery) |
| Otherwise | 0 (native EMS) |

The controller rejects retained readings and ignores duplicate clock messages. The policy uses the next interval's start clock for schedule decisions. Occupancy, CO₂ and forecasts are not inputs to this policy; they may be used for subsequent evaluation or future strategies. The two active rules aim to balance cooling savings opportunities with overheating recovery, without intentionally enabling cooling during the native off period.

## 6. Reproduction procedure

Use the course Intelligent Building Educational Platform with its compatible EnergyPlus 9.6/FMU runtime. The delivered FMUs were locally tested in the Docker environment; compatibility and restoration on the group VM still require verification.

1. Start the platform services and create a dedicated session.
2. Upload the final IDF and 2025 EPW. Restore the supplied `fmu_roles.json` or configure equivalent sensor/actuator roles. Verify 41 outputs and four controlled inputs, and export the FMUs if needed.
3. Set start day 0, end day 365, additional FMI warm-up days 0, and six timesteps per hour. EnergyPlus still performs its own internal warm-up.
4. Install `gateway.py` under `devices/`, `subscriber.py` under `iot/`, and `controller_optimised.py` under `ai/` in the BMS workspace. Use the delivered `Field/` configuration. Confirm `parameters.py` matches the FMU names and period.
5. Start the subscriber before the building. For the baseline, select native control and Fast mode; no external controller is required. Preserve/export the baseline results.
6. Stop any previous controller, preserve existing controlled data if needed, and clear only the controlled measurement data before a fresh controlled experiment. Do not clear the baseline database.
7. Start `controller_optimised.py` and ensure it reports readiness. Keep the subscriber running; do not run the default controller concurrently. Select Controlled and Sync mode and start the building.
8. Confirm each run completes 52,560 steps. Allow the subscriber to flush; verify counts, timestamp alignment and final energy before exporting results. Save the session and archive the configuration and datasets.

## 7. Validation and annual results

A seven-day controlled pilot (15–21 July 2025) completed 1,008 steps and demonstrated setpoint changes. Its energy comparison against a slice of the annual baseline is not a fair standalone comparison because of different thermal initial conditions. The annual runs are the primary comparison.

Both annual simulations used the same final building model, weather year and 600-second step size. Each database contained 38 measurement series with exactly 52,560 values per series (1,997,280 numeric values per run). The exported frames had identical expected ten-minute timestamp indices and no missing values. The last cumulative energy values matched the gateway logs. The recorded setpoints changed in all four zones; the final annual command-by-command feedback replay has not been performed.

### 7.1 Energy

| Metric | Baseline (kWh) | Controlled (kWh) | Change |
|---|---:|---:|---:|
| Sensible heating | 27.719940 | 28.971201 | +4.51% |
| Sensible cooling | 1270.230517 | 1283.612430 | +1.05% |
| Facility electricity | 1278.229404 | 1347.509135 | +5.42% |

The electricity increase is 69.28 kWh. The tested controller does not demonstrate annual energy savings.

### 7.2 Thermal comfort

Overheating is defined here as an occupied zone with operative temperature strictly greater than 28 °C. Each qualifying ten-minute interval contributes one-sixth of a zone-hour. Summing across four zones yields zone-hours, not unique building-level hours. This is a simplified fixed-threshold metric, not a complete EN 16798 adaptive comfort assessment.

| Zone | Baseline mean operative temperature (°C) | Controlled mean (°C) | Baseline overheating (h) | Controlled overheating (h) |
|---|---:|---:|---:|---:|
| ZONA1 | 25.05 | 25.02 | 1587.50 | 1331.17 |
| ZONA2 | 24.47 | 24.44 | 855.00 | 591.33 |
| ZONA3 | 24.67 | 24.65 | 517.50 | 340.00 |
| ZONA4 | 24.72 | 24.69 | 749.33 | 516.67 |
| Total | — | — | 3709.33 | 2779.17 |

Overheating decreased in every zone: approximately 930.17 zone-hours avoided (25.08%). Small differences in displayed sums arise from rounding.

### 7.3 Indoor CO₂ and control activity

| Zone | Baseline mean CO₂ (ppm) | Controlled mean CO₂ (ppm) | Raised setpoint steps | Lowered setpoint steps |
|---|---:|---:|---:|---:|
| ZONA1 | 905.38 | 906.18 | 486 | 1185 |
| ZONA2 | 912.74 | 913.88 | 540 | 1338 |
| ZONA3 | 915.77 | 916.29 | 898 | 537 |
| ZONA4 | 910.14 | 911.42 | 644 | 848 |
| Total | — | — | 2568 | 3908 |

Setpoint counts compare recorded thermostat values against the baseline at matching timestamps; they are not counts of distinct MQTT commands. Annual mean CO₂ was approximately unchanged, but mean values alone do not establish indoor air quality compliance. Exceedance duration and peak concentrations have not been evaluated here.

## 8. Interpretation and limitations

The annual experiment demonstrates a functioning closed-loop control and data pipeline and a comfort-oriented energy–comfort trade-off: 25.08% fewer occupied overheating zone-hours with 5.42% more facility electricity. The comfort recovery rule is a plausible contributor to additional cooling, but the simulation does not isolate the causal contribution of each rule or individual electrical loads.

The strategy should not be presented as a proven energy-saving solution or a globally optimal controller. If energy minimisation is an explicit group acceptance criterion, additional candidate policies should be tested under identical annual conditions. Other useful follow-up work includes threshold sensitivity, overheating degree-hours, CO₂ exceedances, exact command-feedback verification, and comparison against an appropriate adaptive comfort model. Lab 01 design optimisation and Lab 02 operational effects are distinct and their energy metrics should not be mixed.

## 9. Handover and reproducibility status

The delivery archive `Group13_Lab02_Delivery.zip` was integrity-tested and sent to Natalia. It contains the final IDF, EPW, design JSON, both FMUs and Field configuration, FMU roles, gateway, subscriber, controller, both ten-minute annual CSVs and the hourly baseline CSV. Syed received the hourly baseline CSV separately. The hourly CSV contains `interval_start_local`, `outdoor_temp_C`, `flat_total_heating_W` and `flat_total_cooling_W`.

Code is available in [Pull Request #1](https://github.com/Natalia2512/ibo-group13/pull/1), branch `pooriya/gateway-subscriber-integration`, commit `5e7fee3`. The source was reviewed for this document; the controller's original candidate-status docstring and the subscriber's old jump-filter description remain stale comments, not descriptions of the final observed behaviour. The local annual validation is complete. Group VM restoration, dashboard/notebook integration, final review and merge remain pending. The archive is not a direct InfluxDB database backup or a complete Docker image backup.

### Reference files

- `gateway.py`, `subscriber.py`, `controller_optimised.py` at commit `5e7fee3`.
- `Res-Flat2_EMS_Final_2025.idf`, `optimised_parameters.json`, `Larnaca_Airport_2025_era5_openmeteo.epw` from the delivery package.
- `Group13_Final_Baseline_2025_10min.csv`, `Group13_Final_Controlled_2025_10min.csv`, `Group13_Final_Baseline_2025_hourly.csv`.

Model configuration and numerical results in this document follow the recorded local implementation and validation logs; the final IDF, JSON and CSV files were not independently reopened during preparation of this document.
