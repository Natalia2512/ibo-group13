#!/usr/bin/env python3
"""
subscriber.py -- Group 13 (Res_flat2, Larnaca). Based on the demo subscriber of the course platform.

    gateway --MQTT--> broker --MQTT--> this script --HTTP--> InfluxDB 1.x --> Grafana, data notebooks

Topics (agreed with the gateway):
    group13/<run>/<point>              e.g. group13/controlled/temperature_zona1
    group13/<run>/setpoint/<zone>      e.g. group13/controlled/setpoint/zona1   -> point setpoint_zona1
    run = baseline | controlled
Payload:
    {"value": 21.3, "unit": "degC", "ts": "2026-01-01T00:10:00"}      ts = SIMULATED time, no time zone

Schema in InfluxDB (same as the demo):
    database     base_building (baseline run) / controlled_building (controlled run)
    measurement  points
    tag          point = name of the sensor or actuator (temperature_zona1, heating_kw, ...)
    field        value = the number (float)
    timestamp    simulated instant of the reading, in seconds
    e.g.  points,point=temperature_zona1 value=24.3 1767226200
    Query: SELECT value FROM points WHERE point = 'temperature_zona1'

Checks before storing (section 2):
    - range:  a value outside the physical range of its point is dropped
    - jump:   a change faster than the max allowed per step is dropped
    - stuck:  a sensor that repeats the same value for too long is flagged in the log (still stored)

Run it from BMS > Control room > Start, BEFORE the building.
"""
import json
import os
import threading
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
import requests

HOST = os.getenv("MQTT_BROKER_URL", "mosquitto")
PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
INFLUX = os.getenv("INFLUX_URL", "http://influxdb:8086")
AUTH = {"u": os.getenv("INFLUX_USERNAME", ""), "p": os.getenv("INFLUX_PASSWORD", "")}
FLUSH_EVERY = 2.0                                   # s between two writes to InfluxDB
PREFIX = "group13"


# ===========================================================================
# 1. What we listen to
# ===========================================================================
DATABASE = {"baseline": "base_building", "controlled": "controlled_building"}
pending = {run: [] for run in DATABASE}            # run -> lines waiting for the next write
lock = threading.Lock()


# ===========================================================================
# 2. Clean and check
# ===========================================================================
# A name ending in "_" is a family (temperature_ covers temperature_zona1...4). Any other name is exact.
RANGE = {"temperature_": (-40, 60), "outdoor_temperature": (-40, 60), "outdoor_humidity": (0, 100),
         "wind_speed": (0, 80), "solar_direct": (0, 1500), "solar_diffuse": (0, 1000),
         "heating_kw": (0, 1e4), "cooling_kw": (0, 1e4), "electricity_kw": (0, 1e4),
         "setpoint_": (0, 40), "occupancy": (0, 50), "shading_": (0, 1)}

# Max plausible change between two consecutive readings of the same point (one simulation step).
MAX_JUMP = {"temperature_": 5.0, "outdoor_temperature": 5.0}

# A sensor repeating exactly the same value this many times in a row is suspicious (only for "live" quantities).
STUCK_AFTER = 36                                    # 36 readings = 6 h with a 10-min step
CHECK_STUCK = ("temperature_", "outdoor_temperature", "outdoor_humidity")

last = {}                                           # (run, point) -> (last value, how many times repeated)


def _rule(table, point):
    for name, rule in table.items():
        if point == name or (name.endswith("_") and point.startswith(name)):
            return rule
    return None


def check(run, point, value):
    """True if the value can be stored. Cumulative energies (..._kwh) have no range: they only grow."""
    rng = _rule(RANGE, point)
    if rng and not (rng[0] <= value <= rng[1]):
        print(f"dropped (out of range {rng}): {run}/{point} = {value}", flush=True)
        return False

    prev = last.get((run, point))
    jump = _rule(MAX_JUMP, point)
    if prev and jump is not None and abs(value - prev[0]) > jump:
        print(f"dropped (jump > {jump}): {run}/{point} {prev[0]} -> {value}", flush=True)
        return False

    repeats = prev[1] + 1 if prev and value == prev[0] else 1
    last[(run, point)] = (value, repeats)
    if repeats == STUCK_AFTER and point.startswith(CHECK_STUCK):
        print(f"warning (stuck?): {run}/{point} = {value} for {STUCK_AFTER} readings", flush=True)
    return True


# ===========================================================================
# 3. Store
# ===========================================================================
MEASUREMENT, TAG_KEY, FIELD_KEY = "points", "point", "value"


def to_line(point, value, ts):
    return f"{MEASUREMENT},{TAG_KEY}={point} {FIELD_KEY}={value} {int(ts.timestamp())}"


def flusher():
    """Every FLUSH_EVERY s: one POST per run to its database. If InfluxDB does not answer, keep the batch."""
    while True:
        time.sleep(FLUSH_EVERY)
        for run, database in DATABASE.items():
            with lock:
                lines, pending[run] = pending[run], []
            if not lines:
                continue
            try:
                requests.post(f"{INFLUX}/write", params={**AUTH, "db": database, "precision": "s"},
                              data="\n".join(lines), timeout=10).raise_for_status()
                print(f"stored {len(lines)} points in {database}", flush=True)
            except requests.RequestException as e:
                print("InfluxDB did not answer, batch kept:", e, flush=True)
                with lock:
                    pending[run] = lines + pending[run]


# ===========================================================================
# 4. Republish
# ===========================================================================
# Not needed: the gateway already publishes clean names and units, and openHAB / the controller can read
# group13/... directly. If later the gateway publishes raw FMU names or joules, convert here and publish on
# group13clean/<run>/<point> with retain=True.


# ===========================================================================
# 5. The service
# ===========================================================================
def on_message(client, userdata, msg):
    if not msg.payload:                             # empty retained message: an old value being cleared
        return
    try:
        parts = msg.topic.split("/")                # group13/<run>/<point>  or  group13/<run>/setpoint/<zone>
        run, point = parts[1], "_".join(parts[2:])
        if run not in DATABASE or point in ("clock", "ack") or parts[2] == "cmd":
            return                                  # ticks, answers and commands are not measurements
        data = json.loads(msg.payload)
        value = float(data["value"])
        ts = datetime.fromisoformat(data["ts"]).replace(tzinfo=timezone.utc)
        if not check(run, point, value):
            return
        with lock:
            pending[run].append(to_line(point, value, ts))
    except (KeyError, IndexError, ValueError, TypeError):
        print("not stored:", msg.topic, msg.payload[:80], flush=True)


def main():
    threading.Thread(target=flusher, daemon=True).start()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="subscriber_group13")
    client.on_connect = lambda c, u, flags, rc, props: (c.subscribe([(f"{PREFIX}/+/#", 0)]),
                                                       print(f"connected, listening to {PREFIX}/+/#", flush=True))
    client.on_message = on_message
    client.connect(HOST, PORT)
    client.loop_forever()


if __name__ == "__main__":
    main()
