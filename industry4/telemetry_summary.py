"""Analyze independently received MQTT messages; not a motion controller."""
import json
from collections import Counter
from math import isfinite

STATE = "warehouse/telemetry/state"
ODOM = "warehouse/telemetry/odometry"
COMMAND = "warehouse/telemetry/command"
TOPICS = (STATE, ODOM, COMMAND)


def finite(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("nonfinite telemetry")
    return value


def summarize(rows, physical):
    """Check observable recovery-fault behavior against independent simulation evidence."""
    if (physical["case"] != "recovery_scan_loss" or physical["passed"] is not True
            or physical["launch_exit"] != 0 or physical["single_velocity_publisher"] is not True
            or physical["scan_restored_after_fault"] is not True
            or physical["recovery_motion_confirmed"] is not True
            or physical["post_fault_nonzero_commands"] != 0):
        raise ValueError("independent physical acceptance missing")
    counts = Counter()
    states, stamps, commands = [], [], []
    previous = -1
    for row in rows:
        t, topic, payload = row["received_monotonic_ns"], row["topic"], row["payload"]
        if type(t) is not int or t < previous or topic not in TOPICS or row["retained"]:
            raise ValueError("unexpected capture metadata")
        previous = t
        counts[topic] += 1
        if topic == STATE:
            if row["qos"] != 1:
                raise ValueError("state QoS mismatch")
            if not states or states[-1][1] != payload:
                states.append((t, payload))
        elif topic == ODOM:
            data = json.loads(payload)
            stamp = data["header"]["stamp"]
            sec, ns = stamp["sec"], stamp["nanosec"]
            if type(sec) is not int or type(ns) is not int or sec < 0 or not 0 <= ns < 10**9:
                raise ValueError("invalid source stamp")
            for axis in ("x", "y"):
                finite(data["pose"]["pose"]["position"][axis])
            stamps.append(sec*10**9 + ns)
        else:
            if row["qos"] != 1:
                raise ValueError("command QoS mismatch")
            data = json.loads(payload)
            commands.append((t, finite(data["linear"]["x"]), finite(data["angular"]["z"])))
    if not all(counts[t] for t in TOPICS) or len(set(stamps)) < 10:
        raise ValueError("missing telemetry coverage")
    expected = [s for _, s in physical["states"] if not s.startswith("WAIT_SCAN")]
    observed = [s for _, s in states if not s.startswith("WAIT_SCAN")]
    if observed != expected:
        raise ValueError(f"state stream mismatch: {observed!r} != {expected!r}")
    recovery = next(t for t, s in states if s.startswith("RECOVERING:"))
    fault = next(t for t, s in states if s.startswith("FAULT:"))
    if not any(recovery <= t < fault and (v != 0 or w != 0) for t,v,w in commands):
        raise ValueError("no observed recovery motion")
    after = [(t,v,w) for t,v,w in commands if t >= fault]
    zero = next((i for i,(_,v,w) in enumerate(after) if v == w == 0), None)
    if zero is None or len(after[zero:]) < 10 or any(v or w for _,v,w in after[zero:]):
        raise ValueError("post-fault stop stream not demonstrated")
    return {
        "scope": "MQTT receipt observations, independent physical validator; not complete delivery or transport latency",
        "counts": dict(counts),
        "unique_odometry_stamps": len(set(stamps)),
        "observed_states": [s for _,s in states],
        "zero_commands_after_first_observed_post_fault_stop": len(after[zero:]),
        "nonzero_commands_after_first_observed_post_fault_stop": 0,
        "physical_rest_sim_s": physical["stop"]["rest_seconds"],
        "physical_samples": physical["stop"]["physical_samples"],
        "sampled_collisions": physical["stop"]["sampled_collision_count"],
    }
