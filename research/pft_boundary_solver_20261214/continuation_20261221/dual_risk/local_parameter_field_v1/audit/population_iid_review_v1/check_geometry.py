"""Three bounded synthetic checks of the exact arithmetic, no study inputs."""
from fractions import Fraction
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import sha
from geometry import classify, integer_row, thresholds, SCALE, SQUARED_SCALE, GAMMA130


def main():
    values = [0.0, -0.0, 2.0**-149, -2.0**-149, 1.0, -1.5, (2.0-2.0**-23)*2.0**127]
    decoded = integer_row(values)
    conversion = all(Fraction(integer, SCALE) == Fraction.from_float(value) for integer, value in zip(decoded, values))
    center = integer_row([0.0]*128)
    radius = thresholds([1.0])[0]
    cases = [([2.0]+[0.0]*127, "outside", 1), ([0.0]*127+[2.0], "outside", 128),
             ([0.5]+[0.0]*127, "inside", 128), ([1.0]+[0.0]*127, "rounding_band", 128)]
    outcomes = [classify(integer_row(row), center, radius) == (expected, terms) for row, expected, terms in cases]
    outer, inner = Fraction(SQUARED_SCALE, 1)/(1-GAMMA130), Fraction(SQUARED_SCALE, 1)/(1+GAMMA130)
    rounding = radius[0] <= outer < radius[0]+1 and radius[1]-1 < inner <= radius[1]
    result = {"schema": "pft.population-iid.geometry-preparation.v1", "all_checks_passed": bool(conversion and all(outcomes) and rounding),
              "groups": {"F32_dyadic_conversion": conversion, "four_inside_outside_boundary_cases": all(outcomes),
                         "floor_and_ceiling_directions": rounding},
              "study_input_reads": 0, "model_calls": 0, "sampler_calls": 0,
              "source_sha256": {name: sha(Path(__file__).parent/name) for name in ("check_geometry.py", "geometry.py", "common.py")}}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["all_checks_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
