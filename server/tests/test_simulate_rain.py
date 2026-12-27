"""Tests for scripts/simulate_rain.py."""

import sys
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import simulate_rain  # noqa: E402


class SimulateRainTest(unittest.TestCase):
    def setUp(self):
        self.weather = ElementTree.parse(simulate_rain.WEATHER).getroot()

    def test_our_settings_give_about_8_percent(self):
        self.assertAlmostEqual(simulate_rain.simulate(self.weather, 500, 1)["raining"], 0.08, delta=0.02)

    def test_no_rain_when_clouds_never_reach_the_threshold(self):
        self.weather.find("overcast/limits").set("max", "0.5")
        self.assertEqual(simulate_rain.simulate(self.weather, 50, 1)["raining"], 0)


if __name__ == "__main__":
    unittest.main()
