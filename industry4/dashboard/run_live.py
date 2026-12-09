"""Qualify the optional Node-RED supervisor alongside the actual physical trial."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
URL = "http://127.0.0.1:1880"


def read_snapshot():
    with urlopen(URL + "/api/snapshot", timeout=1) as response:
        return json.load(response)


def wait_until(predicate, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                return value
        except (OSError, ValueError):
            pass
        time.sleep(.1)
    raise RuntimeError("supervision readiness or disconnect timeout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    processes = []
    with tempfile.TemporaryDirectory(prefix="warehouse-dashboard-") as work, \
            (output / "node-red.log").open("wb") as node_log, \
            (output / "trial.log").open("wb") as trial_log, \
            (output / "snapshots.jsonl").open("w") as snapshots:
        directory = Path(work)
        for name in ("flows.json", "supervision.js", "settings.js", "package.json"):
            shutil.copyfile(ROOT / "industry4/dashboard" / name, directory / name)
        (directory / "node_modules").symlink_to("/opt/warehouse-dashboard/node_modules")
        try:
            env = dict(os.environ, WAREHOUSE_DASHBOARD_BIND="0.0.0.0",
                       WAREHOUSE_DASHBOARD_PORT="1880")
            node = subprocess.Popen(
                ["node", "/opt/warehouse-dashboard/node_modules/node-red/red.js",
                 "--userDir", work, "--settings", str(directory / "settings.js")],
                env=env, stdout=node_log, stderr=subprocess.STDOUT, start_new_session=True)
            processes.append(node)
            initial = wait_until(read_snapshot, 30)
            if initial["connected"] or initial["state"] is not None:
                raise RuntimeError("unexpected broker or data before trial")
            with urlopen(URL + "/dashboard/overview", timeout=5) as response:
                if response.status != 200:
                    raise RuntimeError("dashboard route unavailable")
            trial = subprocess.Popen(
                ["python3", "-u", str(ROOT / "industry4/run_trial.py"),
                 "--output", str(output / "mqtt-trial")],
                stdout=trial_log, stderr=subprocess.STDOUT, start_new_session=True)
            processes.append(trial)
            deadline = time.monotonic() + 910
            fault = None
            observed_states = set()
            count = 0
            while trial.poll() is None:
                if node.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("supervisor exited or trial timed out")
                s = read_snapshot()
                snapshots.write(json.dumps({"monotonic_ns": time.monotonic_ns(),
                                            "snapshot": s}, allow_nan=False) + "\n")
                snapshots.flush()
                count += 1
                observed_states.update(e["state"] for e in s["events"])
                if (s["freshness"] == "LIVE" and (s["state"] or "").startswith("FAULT:")
                        and s["command"] == {"linear": 0, "angular": 0} and s["position"]):
                    fault = s
                time.sleep(.1)
            if trial.returncode != 0:
                raise RuntimeError("independent physical/MQTT trial failed")
            final = wait_until(lambda: (s if not (s := read_snapshot())["connected"] else None), 15)
            expected = json.loads((output / "mqtt-trial/summary.json").read_text())
            expected_states = [s for s in expected["observed_states"] if s != "WAIT_SCAN"]
            if not expected["passed"] or not fault:
                raise RuntimeError("missing live fault observation")
            observed = [e["state"] for e in final["events"] if e["state"] != "WAIT_SCAN"]
            if observed != expected_states or not set(expected_states) <= observed_states:
                raise RuntimeError(f"dashboard state mismatch: {observed!r} vs {expected_states!r}")
            if any(final[key] is not None for key in ("position", "command", "state")):
                raise RuntimeError("disconnect leaves stale data current")
            if final["freshness"] != "DISCONNECTED" or final["rejected"] != 0:
                raise RuntimeError("unexpected disconnect/rejected telemetry")
            if any(final["counts"][key] < 1 for key in ("state", "odometry", "command")):
                raise RuntimeError("missing topic")
            report = {"scope": "Concurrent Gazebo, ROS 2, mqtt_client, Mosquitto, Paho and Node-RED; HTTP snapshot, not live browser rendering",
                      "passed": True, "trial_exit": trial.returncode, "snapshots": count,
                      "observed_states": observed, "fault_snapshot": fault,
                      "disconnected_snapshot": final,
                      "independent_summary": expected}
            snapshots.flush()
            report["snapshots_sha256"] = hashlib.sha256((output / "snapshots.jsonl").read_bytes()).hexdigest()
            (output / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
            print(json.dumps({k: report[k] for k in ("passed", "snapshots", "observed_states")}))
        finally:
            for proc in reversed(processes):
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait()


if __name__ == "__main__":
    main()
