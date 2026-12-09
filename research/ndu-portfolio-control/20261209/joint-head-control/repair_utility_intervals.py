"""Verify both floating-point reciprocal endpoints against their exact rational values."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path


def verify_profile(profile):
    low, high = profile["W_interval"]
    if not 0 < low <= high < math.inf:
        raise ValueError("The inverse-value interval must be positive and finite")
    actual_low = 1 / Fraction.from_float(high)
    actual_high = 1 / Fraction.from_float(low)
    bounds = [math.nextafter(1 / high, -math.inf), math.nextafter(1 / low, math.inf)]
    if not Fraction.from_float(bounds[0]) <= actual_low <= actual_high <= Fraction.from_float(bounds[1]):
        raise ArithmeticError("Reciprocal interval failed the rational inclusion check")
    original = profile["U_interval"]
    return {
        "W": [low, high], "original_U": original, "outward_U": bounds,
        "original_lower_outward": Fraction.from_float(original[0]) <= actual_low,
        "original_upper_outward": Fraction.from_float(original[1]) >= actual_high,
        "rational_inclusion": True,
    }


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("fit", type=Path)
    parser.add_argument("test", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = {}
    for fold, path in [("fit", args.fit), ("test", args.test)]:
        data = path.read_bytes()
        profiles = json.loads(data)
        if fold == "fit":
            profiles = profiles["fit"]
        result[fold] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "profiles": {name: verify_profile(profile) for name, profile in profiles.items()},
        }
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")


if __name__ == "__main__":
    main()
