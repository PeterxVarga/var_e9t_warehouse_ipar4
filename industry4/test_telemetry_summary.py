"""Synthetic negative controls for the MQTT evidence acceptance gates."""
import json
import unittest

from telemetry_summary import STATE, ODOM, COMMAND, summarize


class SummaryTest(unittest.TestCase):
    def setUp(self):
        states = ["WAIT_SCAN", "TRACKING", "BLOCKED: edge", "RECOVERING: node", "FAULT: stale"]
        self.physical = {
            "case": "recovery_scan_loss", "passed": True, "launch_exit": 0,
            "single_velocity_publisher": True, "scan_restored_after_fault": True,
            "recovery_motion_confirmed": True, "post_fault_nonzero_commands": 0,
            "states": list(enumerate(states)), "stop": {
                "rest_seconds": 5.01, "physical_samples": 100, "sampled_collision_count": 0
            }
        }
        self.rows = []
        def add(topic, payload, qos=1):
            self.rows.append({"received_monotonic_ns": len(self.rows)*10,
                              "topic": topic, "payload": payload, "qos": qos,
                              "retained": False})
        for i in range(10):
            add(ODOM, json.dumps({"header": {"stamp": {"sec": i, "nanosec": 0}},
                                  "pose": {"pose": {"position": {"x": 0, "y": i}}}}), 0)
        for state in states[:-1]:
            add(STATE, state)
        add(COMMAND, '{"linear":{"x":0.1},"angular":{"z":0}}')
        add(STATE, states[-1])
        for _ in range(10):
            add(COMMAND, '{"linear":{"x":0},"angular":{"z":0}}')

    def test_valid(self):
        self.assertEqual(summarize(self.rows, self.physical)["unique_odometry_stamps"], 10)

    def test_missing_state(self):
        self.rows = [r for r in self.rows if r["payload"] != "RECOVERING: node"]
        with self.assertRaises(ValueError):
            summarize(self.rows, self.physical)

    def test_missing_odometry(self):
        self.rows = [r for r in self.rows if r["topic"] != ODOM]
        with self.assertRaises(ValueError):
            summarize(self.rows, self.physical)

    def test_post_fault_motion(self):
        self.rows[-1]["payload"] = '{"linear":{"x":0.1},"angular":{"z":0}}'
        with self.assertRaises(ValueError):
            summarize(self.rows, self.physical)

    def test_retained_not_fresh(self):
        self.rows[0]["retained"] = True
        with self.assertRaises(ValueError):
            summarize(self.rows, self.physical)

    def test_physical_fault_not_passed(self):
        self.physical["passed"] = False
        with self.assertRaises(ValueError):
            summarize(self.rows, self.physical)

    def test_no_recovery_motion(self):
        for row in self.rows:
            if row["topic"] == COMMAND:
                row["payload"] = '{"linear":{"x":0},"angular":{"z":0}}'
        with self.assertRaises(ValueError):
            summarize(self.rows, self.physical)


if __name__ == "__main__":
    unittest.main()
