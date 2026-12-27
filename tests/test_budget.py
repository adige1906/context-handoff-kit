import unittest

from examples.usage_adapter import advise
from handoff_kit.budget import evaluate


class BudgetTests(unittest.TestCase):
    def test_absent_usage_cannot_imply_zero_or_provider_access(self):
        result = evaluate(source="provider")
        self.assertEqual(result["level"], "unknown")
        self.assertEqual(result["source"], "unknown")
        for field in ("used", "limit", "percent"):
            self.assertIsNone(result[field])
        self.assertIn("Checkpoint", result["message"])

    def test_exact_boundaries_and_intervals(self):
        cases = [
            (0, "normal"), (6999, "normal"), (7000, "prepare"),
            (8499, "prepare"), (8500, "checkpoint"), (9499, "checkpoint"),
            (9500, "handoff"), (10000, "handoff"),
        ]
        for used, expected in cases:
            with self.subTest(used=used):
                result = evaluate(used, 10000)
                self.assertEqual(result["level"], expected)
                self.assertEqual(result["percent"], used / 100)
                self.assertEqual(result["source"], "manual")
                self.assertEqual(result["thresholds"], [70, 85, 95])
                self.assertTrue(result["message"])

    def test_custom_thresholds_apply_inclusively(self):
        self.assertEqual(evaluate(1, 100, "1, 10, 100")["level"], "prepare")
        self.assertEqual(evaluate(99, 100, "1,10,100")["level"], "checkpoint")
        self.assertEqual(evaluate(100, 100, "1,10,100")["level"], "handoff")

    def test_rounding_never_moves_an_alert_forward(self):
        size = 10**20
        result = evaluate(size * 85 - 1, size * 100)
        self.assertEqual(result["level"], "prepare")
        self.assertEqual(result["percent"], 84.99)

    def test_reject_partial_and_invalid_counters(self):
        for used, limit in [
            (0, None), (None, 1), (0, 0), (-1, 1), (0, -1), (2, 1),
            (True, 1), (0, False), (0.0, 2), (1, "10"),
        ]:
            with self.subTest(used=used, limit=limit), self.assertRaises(ValueError):
                evaluate(used, limit)

    def test_reject_invalid_configuration_even_with_no_snapshot(self):
        for values in [
            "", "10,20", "10,20,30,40", "70,,95", "a,b,c", "1.5,3,4",
            "0,85,95", "70,85,101", "70,70,95", "70,95,85", None,
        ]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                evaluate(thresholds=values)
        with self.assertRaises(ValueError):
            evaluate(source="guessed")

    def test_example_requires_explicit_current_window_measurements(self):
        for snapshot in [
            None, {"input_tokens": 300, "output_tokens": 20},
            {"current_context_limit": 400}, {"current_context_tokens": 140},
        ]:
            self.assertEqual(advise(snapshot), evaluate())
        data = {"current_context_tokens": 19, "current_context_limit": 20}
        self.assertEqual(advise(data), evaluate(19, 20, source="provider"))


if __name__ == "__main__":
    unittest.main()
