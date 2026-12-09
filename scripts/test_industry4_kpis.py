"""Offline regression checks for the industry-specific evidence summary."""
import json
import unittest

from industry4_kpis import DEFAULT, summarize


class IndustryKpiTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEFAULT.read_text())

    def test_retained_measurements(self):
        result = summarize(self.data)
        self.assertEqual(result["expected_completion_cases_passed"], 3)
        self.assertEqual(result["expected_safe_hold_cases_passed"], 3)
        self.assertEqual(result["total_physical_samples"], 33228)
        self.assertAlmostEqual(result["max_completion_depot_error_m"], .049039524516375686)
        self.assertAlmostEqual(result["cases"]["mid_edge"]["blocked_to_replan_sim_s"], 9.199)
        self.assertAlmostEqual(result["cases"]["scan_loss"]["interruption_to_fault_sim_s"], .363)
        self.assertNotIn("depot_error_m", result["cases"]["unreachable"])

    def test_missing_case(self):
        del self.data["physical_cases"]["normal"]
        with self.assertRaises(ValueError):
            summarize(self.data)

    def test_invalid_result(self):
        self.data["physical_cases"]["detour"]["result"]["passed"] = False
        with self.assertRaises(ValueError):
            summarize(self.data)

    def test_missing_measurement_not_zero(self):
        del self.data["physical_cases"]["normal"]["result"]["depot_error_m"]
        with self.assertRaises(KeyError):
            summarize(self.data)

    def test_nonfinite_measurement(self):
        self.data["physical_cases"]["normal"]["result"]["depot_error_m"] = float("nan")
        with self.assertRaises(ValueError):
            summarize(self.data)

    def test_fault_motion_rejected(self):
        self.data["physical_cases"]["recovery_scan_loss"]["result"]["post_fault_nonzero_commands"] = 1
        with self.assertRaises(ValueError):
            summarize(self.data)

    def test_samples_mismatch(self):
        self.data["total_physical_samples"] -= 1
        with self.assertRaises(ValueError):
            summarize(self.data)


if __name__ == "__main__":
    unittest.main()
