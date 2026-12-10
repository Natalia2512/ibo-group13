#!/usr/bin/env python3
"""Group 13 field gateway for the Intelligent Building Educational Platform.

Baseline: native EMS. Controlled: four cooling override schedules.
Measurements: group13/<run>/<point>, JSON value/unit/ts, retained.
Commands (proposed controller contract):
  group13/controlled/cmd/zonaN  {"value": 0 or 26..28, "ts": "<last clock>"}
  group13/controlled/ack        {"ts": "<last clock>"}
Commands and ACKs must NOT be retained. In sync mode both refer to the
current clock; commands are applied to the NEXT step, not the completed one.
Missing commands revert to native EMS in sync; async commands expire after 3 steps.
"""
import json
import math
import os
import queue
import threading
import time

ZONES = (1, 2, 3, 4)
YEAR = 2025
ACK_TIMEOUT = 5.0
TTL_STEPS = 3
ACTUATORS = {f"zona{z}": f"G13_Cooling_Command_Z{z}_FMU" for z in ZONES}
SENSORS = {
    "outdoor_temperature": ("Site_Outdoor_Air_Drybulb_Temperature", "degC"),
    "outdoor_humidity": ("Site_Outdoor_Air_Relative_Humidity", "%"),
    "wind_speed": ("Site_Wind_Speed", "m/s"),
    "solar_direct": ("Site_Direct_Solar_Radiation_Rate_per_Area", "W/m2"),
}
for z in ZONES:
    for point, prefix, unit in (
        ("temperature", "Zone_Mean_Air_Temperature", "degC"),
        ("operative_temperature", "Zone_Operative_Temperature", "degC"),
        ("humidity", "Zone_Air_Relative_Humidity", "%"),
        ("co2", "Zone_Air_CO2_Concentration", "ppm"),
        ("occupancy", "Zone_People_Occupant_Count", "people"),
    ):
        SENSORS[f"{point}_zona{z}"] = (f"{prefix}_ZONA{z}", unit)
    SENSORS[f"setpoint/zona{z}"] = (
        f"Zone_Thermostat_Cooling_Setpoint_Temperature_ZONA{z}", "degC")
    SENSORS[f"heating_setpoint/zona{z}"] = (
        f"Zone_Thermostat_Heating_Setpoint_Temperature_ZONA{z}", "degC")

ENERGY = {
    "heating": [f"Zone_Air_System_Sensible_Heating_Energy_ZONA{z}" for z in ZONES],
    "cooling": [f"Zone_Air_System_Sensible_Cooling_Energy_ZONA{z}" for z in ZONES],
    "electricity": ["Electricity_Facility"],
}
REQUIRED = {name for name, _ in SENSORS.values()} | {
    name for names in ENERGY.values() for name in names
}


def readings(values, seconds, totals):
    """Return all measurement points; totals are cumulative from this run only."""
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Invalid timestep")
    result = {}
    for point, (name, unit) in SENSORS.items():
        value = float(values[name])
        if not math.isfinite(value):
            raise ValueError(f"Nonfinite output: {name}")
        result[point] = (value, unit)
    increments = {}
    for kind, names in ENERGY.items():
        raw = [float(values[name]) for name in names]
        if any(not math.isfinite(x) or x < -1e-6 for x in raw):
            raise ValueError(f"Invalid energy output: {kind}: {raw}")
        joules = sum(max(0.0, x) for x in raw)
        increments[kind] = joules / 3.6e6
        result[f"{kind}_kw"] = (joules / seconds / 1000, "kW")
    for kind, delta in increments.items():
        totals[kind] += delta
        result[f"{kind}_kwh"] = (totals[kind], "kWh")
    return result


def decode_command(topic, payload, retained=False):
    """Reject invalid or retained commands instead of silently clamping them."""
    if retained:
        raise ValueError("retained command or ACK")
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("payload must be an object")
    stamp = data.get("ts")
    if stamp is not None and not isinstance(stamp, str):
        raise ValueError("invalid timestamp")
    if topic == "group13/controlled/ack":
        if not stamp:
            raise ValueError("ACK needs a timestamp")
        return ("ack", stamp, None)
    prefix = "group13/controlled/cmd/"
    if not topic.startswith(prefix):
        raise ValueError("unexpected topic")
    zone = topic[len(prefix):]
    value = data.get("value")
    if zone not in ACTUATORS or isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("invalid zone or command")
    if not math.isfinite(value) or not (value == 0 or 26 <= value <= 28):
        raise ValueError("command must be 0 or within 26..28 degC")
    return (zone, stamp, float(value))


class Gateway:
    def __init__(self, run, mode, pace):
        import paho.mqtt.client as mqtt
        self.mqtt = mqtt
        self.run = run
        self.mode = mode
        self.pace = pace
        self.inbox = queue.Queue()
        self.connected = threading.Event()
        self.ready = threading.Event()
        self.totals = dict.fromkeys(ENERGY, 0.0)
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"group13-gateway-{run}-{os.getpid()}")
        self.client.on_connect = self.on_connect
        self.client.on_subscribe = self.on_subscribe
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message

    def on_connect(self, client, userdata, flags, reason, properties):
        if reason.is_failure:
            print(f"MQTT connection refused: {reason}", flush=True)
            return
        self.connected.set()
        if self.run == "controlled":
            rc, _ = client.subscribe([("group13/controlled/cmd/+", 1),
                                       ("group13/controlled/ack", 1)])
            if rc != self.mqtt.MQTT_ERR_SUCCESS:
                print(f"MQTT subscribe failed: {rc}", flush=True)
        else:
            self.ready.set()

    def on_subscribe(self, client, userdata, mid, reasons, properties):
        if all(not r.is_failure for r in reasons):
            self.ready.set()

    def on_disconnect(self, client, userdata, flags, reason, properties):
        self.connected.clear()
        self.ready.clear()

    def on_message(self, client, userdata, msg):
        try:
            self.inbox.put(decode_command(msg.topic, msg.payload, msg.retain))
        except (ValueError, KeyError, TypeError, OverflowError) as exc:
            print(f"ignored {msg.topic}: {exc}", flush=True)

    def publish_step(self, r, seconds):
        if not self.ready.is_set():
            raise RuntimeError("MQTT not ready")
        ts = r["ts"]
        points = readings(r["values"], seconds, self.totals)
        messages = [(point, {"value": round(value, 6), "unit": unit, "ts": ts})
                    for point, (value, unit) in points.items()]
        messages.append(("clock", {"value": ts, "ts": ts}))
        pending = []
        for point, payload in messages:
            info = self.client.publish(f"group13/{self.run}/{point}",
                                       json.dumps(payload, allow_nan=False),
                                       qos=1, retain=True)
            if info.rc != self.mqtt.MQTT_ERR_SUCCESS:
                raise RuntimeError(f"Publish failed: {point}: {info.rc}")
            pending.append(info)
        # Wait after queueing the whole batch, not once per outgoing message.
        for info in pending:
            info.wait_for_publish(timeout=10)
            if not info.is_published():
                raise RuntimeError("MQTT publish timeout")

    def sync_commands(self, ts):
        """Collect this tick's commands until its ACK arrives."""
        commands = {}
        deadline = time.monotonic() + ACK_TIMEOUT
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError(f"no ack for {ts}")
            try:
                zone, stamp, value = self.inbox.get(timeout=remaining)
            except queue.Empty as exc:
                raise RuntimeError(f"no ack for {ts}") from exc
            if stamp != ts:
                continue
            if zone == "ack":
                return commands
            commands[zone] = value

    def execute(self):
        from building import Building
        host = os.getenv("MQTT_BROKER_URL", "mosquitto")
        port = int(os.getenv("MQTT_BROKER_PORT", "1883"))
        self.client.connect(host, port)
        self.client.loop_start()
        try:
            if not self.ready.wait(timeout=15):
                raise RuntimeError("MQTT connection/subscription not ready")
            with Building(self.run, year=YEAR) as b:
                expected = set(ACTUATORS.values()) if self.run == "controlled" else set()
                if set(b.inputs) != expected or len(b.inputs) != len(expected):
                    raise RuntimeError(f"Unexpected FMU inputs: {b.inputs}")
                if set(b.outputs) != REQUIRED or len(b.outputs) != len(REQUIRED):
                    raise RuntimeError(f"FMU outputs mismatch: missing={REQUIRED-set(b.outputs)}, "
                                       f"extra={set(b.outputs)-REQUIRED}")
                print(f"Group13 {self.run}/{self.mode}: {b.steps_total} steps of "
                      f"{b.step_size:g} s; {len(b.outputs)} outputs, {len(b.inputs)} inputs",
                      flush=True)
                b.start(dict.fromkeys(expected, 0.0) if expected else None)
                commands = {}
                async_active = {}
                last_ts = None
                while not b.done:
                    if expected:
                        if self.mode == "sync":
                            applied = {z: commands.get(z, 0.0) for z in ACTUATORS}
                        else:
                            while True:
                                try:
                                    zone, stamp, value = self.inbox.get_nowait()
                                except queue.Empty:
                                    break
                                if zone != "ack" and (stamp is None or stamp == last_ts):
                                    async_active[zone] = (value, b.step_no + TTL_STEPS)
                            applied = {z: async_active[z][0] if z in async_active
                                       and b.step_no < async_active[z][1] else 0.0
                                       for z in ACTUATORS}
                        b.set_many({ACTUATORS[z]: v for z, v in applied.items()})
                    r = b.step()
                    self.publish_step(r, b.step_size)
                    last_ts = r["ts"]
                    if self.mode == "sync" and expected:
                        commands = self.sync_commands(last_ts)
                    elif self.mode == "scaled" and not b.done:
                        time.sleep(self.pace)
                    if r["step"] % 144 == 0 or b.done:
                        print(f"step {r['step']}/{b.steps_total} {last_ts} "
                              f"cooling={self.totals['cooling']:.3f} kWh", flush=True)
                print(f"done: {b.steps_total} steps", flush=True)
                for name, total in self.totals.items():
                    print(f"{name}_kwh={total:.6f}", flush=True)
        finally:
            self.client.disconnect()
            self.client.loop_stop()


def main():
    run = os.getenv("SBEP_RUN", "baseline")
    mode = os.getenv("SBEP_MODE", "fast")
    pace = float(os.getenv("SBEP_STEP_SECONDS", "1.0"))
    if run not in ("baseline", "controlled") or mode not in ("fast", "scaled", "sync"):
        raise ValueError("Invalid SBEP_RUN or SBEP_MODE")
    if not math.isfinite(pace) or pace < 0:
        raise ValueError("Invalid SBEP_STEP_SECONDS")
    Gateway(run, mode, pace).execute()


if __name__ == "__main__":
    main()
