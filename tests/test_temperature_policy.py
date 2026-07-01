import sys
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai.ai_detector import assess_temperature


class TemperaturePolicyTest(unittest.TestCase):
    def test_temperature_inside_rule_is_sellable(self):
        assessment = assess_temperature("Siêu thị", 7)

        self.assertEqual(assessment["temperature_level"], "normal")
        self.assertTrue(assessment["sale_allowed"])
        self.assertEqual(assessment["temperature_deviation"], 0)

    def test_temperature_deviation_up_to_two_degrees_warns_but_remains_sellable(self):
        low_assessment = assess_temperature("Siêu thị", 4)
        high_assessment = assess_temperature("Siêu thị", 10)

        self.assertEqual(low_assessment["temperature_level"], "warning")
        self.assertTrue(low_assessment["sale_allowed"])
        self.assertEqual(low_assessment["temperature_deviation"], 2)
        self.assertEqual(high_assessment["temperature_level"], "warning")
        self.assertTrue(high_assessment["sale_allowed"])
        self.assertEqual(high_assessment["temperature_deviation"], 2)

    def test_temperature_deviation_over_two_degrees_blocks_sale(self):
        low_assessment = assess_temperature("Siêu thị", 3.5)
        high_assessment = assess_temperature("Siêu thị", 10.5)

        self.assertEqual(low_assessment["temperature_level"], "blocked")
        self.assertFalse(low_assessment["sale_allowed"])
        self.assertEqual(high_assessment["temperature_level"], "blocked")
        self.assertFalse(high_assessment["sale_allowed"])


if __name__ == "__main__":
    unittest.main()
