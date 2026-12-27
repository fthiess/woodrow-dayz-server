#!/usr/bin/env python3
"""Estimate how often it rains with the settings in server/config/weather.xml.

DayZ picks a new target for the clouds, moves to it, and repeats. It does the same for
rain while the clouds are above a threshold; below it, rain fades away. How it picks
targets was measured on a test server (DECISIONS.md, D18).
"""

import argparse
import math
import random
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

WEATHER = Path(__file__).resolve().parents[1] / "server/config/weather.xml"
STEP = 2.0  # seconds
RAINING = 0.05  # less than this is hard to notice
HEAVY = 0.5
GAP = 300  # seconds without rain that separate two showers


class Phenomenon:
    def __init__(self, settings: ElementTree.Element, rng: random.Random):
        self.low, self.high = self.pair(settings, "limits")
        self.change = self.pair(settings, "changelimits")
        self.times = self.pair(settings, "timelimits")
        self.rng = rng
        self.value = self.low
        self.retarget()

    @staticmethod
    def pair(settings: ElementTree.Element, name: str) -> tuple[float, float]:
        element = settings.find(name)
        return float(element.get("min")), float(element.get("max"))

    def retarget(self) -> None:
        self.start = self.value
        target = self.value + self.rng.choice((-1, 1)) * self.rng.uniform(*self.change)
        self.target = min(self.high, max(self.low, target))
        self.duration = self.rng.uniform(*self.times)
        self.elapsed = 0.0

    def step(self) -> None:
        self.elapsed += STEP
        if self.elapsed >= self.duration:
            self.value = self.target
            self.retarget()
        else:
            self.value = self.start + (self.target - self.start) * self.elapsed / self.duration


def simulate(weather: ElementTree.Element, hours: float, seed: int) -> dict[str, float]:
    rng = random.Random(seed)
    clouds = Phenomenon(weather.find("overcast"), rng)
    rain = Phenomenon(weather.find("rain"), rng)
    thresholds = weather.find("rain/thresholds")
    threshold = float(thresholds.get("min"))
    fade = math.exp(-STEP / float(thresholds.get("end")))
    steps = int(hours * 3600 / STEP)
    wet = heavy = showers = 0
    dry_for = math.inf
    for _ in range(steps):
        clouds.step()
        if clouds.value >= threshold:
            rain.step()
        else:
            rain.value *= fade
            rain.retarget()
        if rain.value > RAINING:
            showers += dry_for > GAP
            dry_for = 0
            wet += 1
            heavy += rain.value > HEAVY
        else:
            dry_for += STEP
    return {
        "raining": wet / steps,
        "heavy": heavy / steps,
        "showers_per_6_hours": showers / hours * 6,
        "minutes_per_shower": wet * STEP / 60 / max(showers, 1),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--weather", type=Path, default=WEATHER, help="weather file to simulate")
    parser.add_argument("--hours", type=float, default=2000, help="hours to simulate (default: 2000)")
    parser.add_argument("--seed", type=int, default=1, help="random seed (default: 1)")
    args = parser.parse_args()
    try:
        weather = ElementTree.parse(args.weather).getroot()
    except (OSError, ElementTree.ParseError) as error:
        print(f"Error: cannot read {args.weather}: {error}", file=sys.stderr)
        return 1
    result = simulate(weather, args.hours, args.seed)
    print(f"Raining:            {result['raining']:.1%} of the time")
    print(f"Raining heavily:    {result['heavy']:.1%} of the time")
    print(f"Showers per 6 h:    {result['showers_per_6_hours']:.1f}")
    print(f"Minutes per shower: {result['minutes_per_shower']:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
