"""Synthetic independent Decimal checks; no digits or saved solver inputs."""
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from core import GATE_SCALE, SCALE, negative_exp_bounds, gradient_bounds


def decimal_fraction(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def main():
    start = time.monotonic()
    checks = []
    cases = [Fraction(0), Fraction(1, 8), Fraction(1, 7), Fraction(1, 2),
             Fraction(1), Fraction(64), Fraction(1000), Fraction(1024),
             Fraction(1, 2**80), Fraction(1024) - Fraction(1, 256)]
    with localcontext() as context:
        context.prec = 120
        for value in cases:
            lo, hi = negative_exp_bounds(value.numerator, value.denominator)
            reference = (-decimal_fraction(value)).exp()
            passed = Decimal(lo) / SCALE <= reference <= Decimal(hi) / SCALE
            checks.append({"kind": "exp", "x": str(value), "passed": passed})
        gates = np.array([[GATE_SCALE//2, GATE_SCALE//2], [GATE_SCALE, 0],
                          [GATE_SCALE//4, 3*GATE_SCALE//4]], dtype=np.int64)
        labels = np.array([0, 1, 2], dtype=np.int64)
        coefficients = np.array([[.25, -.5, .125], [1.25, -.75, .5]])
        actual = gradient_bounds(gates, labels, coefficients)
        reference = [[Decimal(0)]*3 for _ in range(2)]
        for row in range(3):
            phi = [Decimal(int(unit)) / GATE_SCALE for unit in gates[row]]
            logits = [sum(phi[k] * Decimal.from_float(float(coefficients[k,j]))
                          for k in range(2)) for j in range(3)]
            exps = [value.exp() for value in logits]
            total = sum(exps)
            for k in range(2):
                for j in range(3):
                    reference[k][j] += phi[k] * (exps[j]/total - int(j == labels[row]))
        for k in range(2):
            for j in range(3):
                expected = (reference[k][j] + Decimal.from_float(float(coefficients[k,j]))) / 3
                index = 3*k+j
                passed = decimal_fraction(actual["lower"][index]) <= expected <= decimal_fraction(actual["upper"][index])
                checks.append({"kind": "gradient", "coordinate": [k,j], "passed": passed})
    zero = gradient_bounds(np.array([[GATE_SCALE],[GATE_SCALE]], dtype=np.int64),
                           np.array([0,1], dtype=np.int64), np.zeros((1,2)))
    checks.append({"kind": "balanced_exact_stationary", "passed": zero["objective_gap_upper"] == 0})
    for numerator, denominator in [(-1,1), (1,0), (1025,1)]:
        rejected = False
        try:
            negative_exp_bounds(numerator, denominator)
        except ValueError:
            rejected = True
        checks.append({"kind": "invalid_domain", "input": [numerator,denominator], "passed": rejected})
    result = {"schema": "hepta.strict-gradient-tiny.v1", "checks": checks,
              "passed": all(check["passed"] for check in checks),
              "actual_data_evaluations": 0, "new_fits": 0,
              "wall_seconds": time.monotonic()-start,
              "core_sha256": hashlib.sha256(Path(__file__).with_name("core.py").read_bytes()).hexdigest()}
    target = Path(__file__).with_name("TINY_RESULT.json")
    with target.open("x") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
