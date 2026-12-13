"""Summarize the retained physical qualification without claiming plant KPIs."""
import argparse
import hashlib
import json
from math import isfinite
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "docs/evidence/full-ci-validation-20261209.json"
COMPLETION = ("normal", "detour", "mid_edge")
SAFE_HOLD = ("unreachable", "scan_loss", "recovery_scan_loss")
CASES = COMPLETION + SAFE_HOLD


def number(value):
    """Reject missing, nonfinite or negative measurements."""
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        raise ValueError(f"invalid nonnegative measurement: {value!r}")
    return value


def first_state(states, prefix, after=0):
    """Select the first observed state matching a transition after a timestamp."""
    for stamp, state in states:
        if stamp >= after and state.split(":", 1)[0] == prefix:
            return stamp
    raise ValueError(f"missing state {prefix}")


def summarize(record):
    """Require the complete successful six-case experiment and retain its scope."""
    if (record["full_simulation"] is not True or record["runner_exit"] != 0
            or set(record["physical_cases"]) != set(CASES)):
        raise ValueError("complete successful six-case qualification required")
    rows = {}
    for case in CASES:
        result = record["physical_cases"][case]["result"]
        stop = result["stop"]
        if (result["case"] != case or result["passed"] is not True
                or result["launch_exit"] != 0 or stop["stopped"] is not True
                or result["single_velocity_publisher"] is not True):
            raise ValueError(f"invalid qualification: {case}")
        samples = stop["physical_samples"]
        if type(samples) is not int or samples <= 0:
            raise ValueError(f"missing physical samples: {case}")
        collisions = number(stop["sampled_collision_count"])
        fixtures = number(result["unexpected_fixture_collision_count"])
        if collisions != 0 or fixtures != 0:
            raise ValueError(f"collision detected: {case}")
        rest = number(stop["rest_seconds"])
        if rest < 5:
            raise ValueError(f"insufficient rest: {case}")
        row = {
            "outcome": "depot_return" if case in COMPLETION else "expected_safe_hold",
            "physical_samples": samples,
            "verified_rest_sim_s": rest,
            "sampled_collisions": collisions,
        }
        states = result["states"]
        if case in COMPLETION:
            row["depot_error_m"] = number(result["depot_error_m"])
            if row["depot_error_m"] > .1:
                raise ValueError(f"depot outside acceptance tolerance: {case}")
        if case in ("detour", "mid_edge"):
            blocked = first_state(states, "BLOCKED")
            row["blocked_to_replan_sim_s"] = round(
                number(first_state(states, "REPLANNED", blocked) - blocked), 6)
        if case == "unreachable":
            first_state(states, "HOLD")
        if case in ("scan_loss", "recovery_scan_loss"):
            loss = number(result["scan_loss_sim"])
            if result["scan_restored_after_fault"] is not True:
                raise ValueError("scan restoration not confirmed")
            row["interruption_to_fault_sim_s"] = round(
                number(first_state(states, "FAULT", loss) - loss), 6)
        if case == "recovery_scan_loss":
            if (result["recovery_motion_confirmed"] is not True
                    or result["post_fault_nonzero_commands"] != 0):
                raise ValueError("recovery fault did not pass")
            row["post_fault_nonzero_commands"] = 0
        rows[case] = row
    total = sum(row["physical_samples"] for row in rows.values())
    if total != record["total_physical_samples"]:
        raise ValueError("physical sample count mismatch")
    return {
        "source_commit": record["source_commit"],
        "source_run": record["run_url"],
        "measurement_scope": "Historical Gazebo qualification; not a production workload",
        "expected_completion_cases_passed": len(COMPLETION),
        "expected_safe_hold_cases_passed": len(SAFE_HOLD),
        "total_physical_samples": total,
        "max_completion_depot_error_m": max(rows[c]["depot_error_m"] for c in COMPLETION),
        "cases": rows,
        "not_measured": ["plant throughput", "OEE", "energy", "cost savings", "hardware safety"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=DEFAULT)
    args = parser.parse_args()
    raw = args.evidence.read_bytes()
    result = summarize(json.loads(raw))
    result["evidence_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
