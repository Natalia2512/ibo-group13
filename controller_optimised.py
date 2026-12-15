#!/usr/bin/env python3
"""Group 13 candidate rule-based cooling controller; not yet simulation validated."""
import json
import math
import os
import queue
import threading
from datetime import datetime

ROOT = 'group13/controlled'
ZONES = tuple(f'zona{i}' for i in range(1, 5))
LOW = float(os.getenv('G13_MIN_SP', '26'))
HIGH = float(os.getenv('G13_MAX_SP', '28'))
LIMIT = float(os.getenv('G13_COMFORT_LIMIT', '28'))
MARGIN = float(os.getenv('G13_COMFORT_MARGIN', '1.5'))
MONTHS = {6, 7, 8, 9}
POINTS = {'outdoor_temperature'} | {f'{p}_{z}' for z in ZONES for p in ('temperature', 'operative_temperature')}
if not (26 <= LOW <= HIGH <= 28 and 26 <= LIMIT <= 30 and 0 < MARGIN <= 4):
    raise ValueError('Invalid controller configuration')


def native_setpoint(t):
    # Clock is end of previous interval, start of the next one.
    # Verified against 2025 baseline and existing EMS. Recheck after Lab 1.
    if t.hour < 9:
        return 100.0
    return 26.0 if 14 <= t.hour < 22 else 28.0


def control_policy(t, values):
    commands = dict.fromkeys(ZONES, 0.0)
    native = native_setpoint(t)
    if t.month not in MONTHS or native == 100 or not POINTS <= values.keys():
        return commands
    if not all(math.isfinite(values[p]) for p in POINTS):
        return commands
    for z in ZONES:
        air = values[f'temperature_{z}']
        operative = values[f'operative_temperature_{z}']
        # Conservative setback; release override as comfort margin shrinks.
        if native == 26 and max(air, operative) <= LIMIT - MARGIN:
            commands[z] = min(HIGH, max(LOW, native + 1.0))
        # Comfort recovery during native 28 C hours, not during OFF hours.
        elif native == 28 and operative > LIMIT and air > LOW and values['outdoor_temperature'] >= 20:
            commands[z] = LOW
    return commands


def main():
    import paho.mqtt.client as mqtt
    inbox = queue.Queue()
    ready = threading.Event()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='group13-controller')

    def on_connect(c, u, flags, reason, props):
        if not reason.is_failure:
            c.subscribe([(ROOT + '/' + p, 1) for p in sorted(POINTS | {'clock'})])

    def on_subscribe(c, u, mid, reasons, props):
        if all(not r.is_failure for r in reasons):
            ready.set()

    def on_message(c, u, msg):
        if msg.retain or not msg.payload:
            return
        try:
            p = msg.topic[len(ROOT)+1:]
            d = json.loads(msg.payload)
            ts = d['ts']
            datetime.fromisoformat(ts)
            if p == 'clock':
                inbox.put((p, ts, None))
            elif p in POINTS and isinstance(d['value'], (int, float)) and not isinstance(d['value'], bool) and math.isfinite(d['value']):
                inbox.put((p, ts, float(d['value'])))
        except (ValueError, KeyError, TypeError, OverflowError):
            print('Ignored malformed message', flush=True)

    def publish(p, d):
        info = client.publish(ROOT + '/' + p, json.dumps(d, allow_nan=False), qos=1, retain=False)
        info.wait_for_publish(timeout=3)
        if not info.is_published():
            raise RuntimeError('MQTT publish timeout')

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_disconnect = lambda *args: ready.clear()
    client.on_message = on_message
    client.connect(os.getenv('MQTT_BROKER_URL', 'mosquitto'), int(os.getenv('MQTT_BROKER_PORT', '1883')))
    client.loop_start()
    readings, last, steps = {}, None, 0
    try:
        if not ready.wait(15):
            raise RuntimeError('MQTT subscription failed')
        print('Candidate cooling controller ready; use Sync mode', flush=True)
        while True:
            p, ts, value = inbox.get()
            if p != 'clock':
                readings.setdefault(ts, {})[p] = value
                if len(readings) > 4:
                    readings.pop(next(iter(readings)))
                continue
            if ts == last:
                continue
            if last is not None and ts < last:
                steps = 0
            last = ts
            values = readings.pop(ts, {})
            readings.clear()
            commands = control_policy(datetime.fromisoformat(ts), values)
            for z, value in commands.items():
                publish('cmd/' + z, {'value': value, 'ts': ts})
            publish('ack', {'ts': ts})
            steps += 1
            if not POINTS <= values.keys():
                print('Missing sensors; native EMS:', ts, flush=True)
            if steps % 144 == 0:
                print('Steps:', steps, 'clock:', ts, 'commands:', commands, flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == '__main__':
    main()
