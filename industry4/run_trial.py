"""Capture live MQTT telemetry while the existing Gazebo fault trial runs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import threading
import time

import paho.mqtt.client as mqtt

from telemetry_summary import TOPICS, summarize

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    processes = []
    files = []
    ready = threading.Event()
    errors = []
    capture = output / "mqtt.jsonl"
    client = mqtt.Client(client_id="warehouse-independent-observer", clean_session=True)
    started_loop = False

    def start(name, command):
        log = (output / (name + ".log")).open("wb")
        files.append(log)
        p = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                             start_new_session=True, cwd=ROOT)
        processes.append(p)
        return p

    def wait_log(name, text, proc):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited: {proc.returncode}")
            if text in (output / (name + ".log")).read_text(errors="replace"):
                return
            time.sleep(.1)
        raise TimeoutError(f"{name} not ready")

    def connected(c, userdata, flags, rc):
        if rc != 0:
            errors.append(f"MQTT connect failed: {rc}")
            ready.set()
        else:
            c.subscribe([(topic, 1) for topic in TOPICS])

    def subscribed(c, userdata, mid, granted_qos):
        if granted_qos != [1, 1, 1] and tuple(granted_qos) != (1, 1, 1):
            errors.append(f"subscription rejected: {granted_qos}")
        ready.set()

    def disconnected(c, userdata, rc):
        if rc:
            errors.append(f"MQTT disconnect: {rc}")

    with capture.open("w", encoding="utf-8") as stream:
        def message(c, userdata, msg):
            try:
                row = {"received_monotonic_ns": time.monotonic_ns(),
                       "topic": msg.topic, "qos": msg.qos,
                       "retained": bool(msg.retain), "payload": msg.payload.decode("utf-8")}
                stream.write(json.dumps(row, allow_nan=False) + "\n")
                stream.flush()
            except Exception as exc:
                errors.append(repr(exc))

        client.on_connect = connected
        client.on_subscribe = subscribed
        client.on_disconnect = disconnected
        client.on_message = message
        try:
            broker = start("broker", ["mosquitto", "-c", str(ROOT/"industry4/mosquitto.conf"), "-v"])
            wait_log("broker", "mosquitto version 2", broker)
            deadline = time.monotonic() + 15
            while True:
                try:
                    client.connect("127.0.0.1", 1883, 10)
                    break
                except ConnectionRefusedError:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(.1)
            client.loop_start()
            started_loop = True
            if not ready.wait(15) or errors:
                raise RuntimeError(f"subscriber not ready: {errors}")
            bridge = start("bridge", ["ros2", "launch", "mqtt_client", "standalone.launch.xml",
                                      "params_file:=" + str(ROOT/"industry4/mqtt.yaml")])
            wait_log("bridge", "Connected to broker", bridge)
            trial = start("trial", ["python3", "-u", str(ROOT/"scripts/validate_autonomous_obstacles.py"),
                                    "--case", "recovery_scan_loss", "--output", str(output/"physical")])
            if trial.wait(timeout=900) != 0:
                raise RuntimeError("physical trial failed; inspect trial.log")
            time.sleep(.5)
            if bridge.poll() is not None or broker.poll() is not None or errors:
                raise RuntimeError(f"telemetry process or connection failure: {errors}")
        finally:
            if started_loop:
                client.disconnect()
                client.loop_stop()
            for proc in reversed(processes):
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGINT)
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait()
            for log in files:
                log.close()
    if errors:
        raise RuntimeError(str(errors))
    rows = [json.loads(line) for line in capture.read_text().splitlines()]
    result = summarize(rows, json.loads((output/"physical/result.json").read_text()))
    result["mqtt_log_sha256"] = hashlib.sha256(capture.read_bytes()).hexdigest()
    result["passed"] = True
    (output/"summary.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
