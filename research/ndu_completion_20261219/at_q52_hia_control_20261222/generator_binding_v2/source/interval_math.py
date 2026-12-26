"""Fixed 160-bit outward dyadic intervals; no host exp/log supplies a bound."""
from dataclasses import dataclass
from fractions import Fraction
from math import factorial, isfinite

BITS = 160
SCALE = 1 << BITS
COUNTS = {}


def tick(name, amount=1):
    COUNTS[name] = COUNTS.get(name, 0) + amount
