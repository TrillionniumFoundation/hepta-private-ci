"""Expose binary64 half-tie transport and check conservative error guards.

Finite qualification only; the rounding-error proof is in the utility note.
This reads no dataset, checkpoint, validation or confirmation rows.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def verify():
    ideal = F(1, 510)
    physical_guard = ideal + F(1, 2**46 * 255)
    decoded_guard = physical_guard + F(1, 2**53)
    exceedances = []
    maximum_physical, maximum_decoded = F(0), F(0)
    for boundary in range(255):
        value = float(F(2 * boundary + 1, 510))
        for x in (np.nextafter(value, -np.inf), value, np.nextafter(value, np.inf)):
            code = int(np.rint(255 * x))
            exact_input = F(float(x))
            physical_error = abs(F(code, 255) - exact_input)
            decoded_error = abs(F(float(code / 255.)) - exact_input)
            assert physical_error <= physical_guard and decoded_error <= decoded_guard
            maximum_physical = max(maximum_physical, physical_error)
            maximum_decoded = max(maximum_decoded, decoded_error)
            if physical_error > ideal:
                excess = physical_error - ideal
                exceedances.append({"boundary": boundary, "x_hex": float(x).hex(), "u8": code,
                                    "excess": str(excess), "excess_float": float(excess)})
    assert exceedances, "expected reproducible failure of the unguarded ideal implementation claim"
    return {"schema": "hepta.quantizer-f64-tie-review.v2", "passed": True,
            "tested_points": 765, "ideal_bound_exceedances": len(exceedances),
            "maximum_ideal_excess": max(v["excess_float"] for v in exceedances),
            "maximum_physical_error": str(maximum_physical), "maximum_decoded_error": str(maximum_decoded),
            "physical_guard": str(physical_guard), "decoded_guard": str(decoded_guard),
            "examples": exceedances[:5], "dataset_rows_read": 0,
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "python": sys.version.split()[0], "numpy": np.__version__,
            "scope": "Finite binary64 tie-neighborhood qualification; no MSE, exp or log rounding guarantee."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("passed", "tested_points", "ideal_bound_exceedances", "maximum_ideal_excess")}))
