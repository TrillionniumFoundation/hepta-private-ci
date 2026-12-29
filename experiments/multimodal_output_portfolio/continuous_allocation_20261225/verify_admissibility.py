"""Exact rational checks for the declared real-arithmetic QVI profile."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time

import allocation as a


def polynomial_value(coefficients, x, order=0):
    c = list(coefficients)
    for _ in range(order):
        c = [(i+1)*c[i+1] for i in range(len(c)-1)]
    return sum((v*x**i for i, v in enumerate(c)), F(0))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    constants = {"LOW": F(-9, 20), "HIGH": F(-1, 20), "SPAN": F(2, 5),
                 "DT": F(1, 80), "RELAXATION": F(3, 2), "MU": F(-1, 2),
                 "DIFFUSION": F(1, 32), "SPACING": F(1, 20), "RESET": F(1, 5),
                 "SIGMA": F(1, 4), "R": F(1, 2), "TAU": F(1, 10)}
    assert all(getattr(a.q, k) == float(v) for k, v in constants.items())
    c = constants
    weight = c["DT"]*c["RELAXATION"]
    velocity = c["RELAXATION"]*c["SPAN"]
    drift = abs(c["MU"])+velocity
    rate = c["DIFFUSION"]/c["SPACING"]**2
    slope = drift/(2*c["SPACING"])
    bounds = {"boundary_target_weight": weight, "velocity_bound": velocity,
              "relative_drift_bound": drift, "minimum_neighbor_rate": rate-slope,
              "internal_stay": 1-2*c["DT"]*rate,
              "minimum_endpoint_stay": 1-c["DT"]*(3*rate+slope)}
    assert 0 < weight < 1
    assert bounds["minimum_neighbor_rate"] == F(3, 2)
    assert bounds["internal_stay"] == F(11, 16)
    assert bounds["minimum_endpoint_stay"] == F(63, 160)
    z_low = (c["RESET"]-c["HIGH"])/c["SPACING"]-F(1, 2)
    z_high = (c["RESET"]-c["LOW"])/c["SPACING"]-F(1, 2)
    support = (z_low.numerator//z_low.denominator-1,
               z_high.numerator//z_high.denominator+2)
    assert (z_low, z_high) == (F(9, 2), F(25, 2))
    assert support == (3, 14) and support[0] >= 0 and support[1] < a.q.ACTIVE
    weights = [[F(1, 6), F(-1, 2), F(1, 2), F(-1, 6)],
               [F(2, 3), F(0), F(-1), F(1, 2)],
               [F(1, 6), F(1, 2), F(1, 2), F(-1, 2)],
               [F(0), F(0), F(0), F(1, 6)]]
    bernstein = [[F(1, 6), F(0), F(0), F(0)],
                 [F(2, 3), F(2, 3), F(1, 3), F(1, 6)],
                 [F(1, 6), F(1, 3), F(2, 3), F(2, 3)],
                 [F(0), F(0), F(0), F(1, 6)]]
    basis = [[F(1), F(-3), F(3), F(-1)],
             [F(0), F(3), F(-6), F(3)],
             [F(0), F(0), F(3), F(-3)],
             [F(0), F(0), F(0), F(1)]]
    for monomial, coefficients in zip(weights, bernstein):
        assert all(x >= 0 for x in coefficients)
        assert [sum((coefficients[j]*basis[j][i] for j in range(4)), F(0))
                for i in range(4)] == monomial
    assert all(sum((row[j] for row in bernstein), F(0)) == 1 for j in range(4))
    joins = []
    zero = [F(0)]*4
    for offset in range(-1, 4):
        left = weights[offset+1] if -1 <= offset <= 2 else zero
        right = weights[offset] if 0 <= offset <= 3 else zero
        for order in range(3):
            lv, rv = polynomial_value(left, F(1), order), polynomial_value(right, F(0), order)
            assert lv == rv
            joins.append({"offset": offset, "order": order, "value": str(lv)})
    report = {"schema": "hepta.continuous-allocation.real-admissibility.v1", "status": "passed",
              "constants": {k: {"nominal_exact": str(v), "implementation_float_hex": getattr(a.q, k).hex()}
                            for k, v in constants.items()},
              "exact_bounds": {k: str(v) for k, v in bounds.items()},
              "reset_coordinate": [str(z_low), str(z_high)], "reset_support": list(support),
              "nonnegative_bernstein_and_partition_unity": True, "c2_join_equalities": joins,
              "benchmark_rows_read": 0, "floating_point_error_proof": False,
              "scope": "rational identities in the declared real-arithmetic profile; analytic proof in ADMISSIBILITY_ZH.md",
              "wall_seconds": time.perf_counter()-started}
    root = Path(__file__).resolve().parent
    report["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [root/"verify_admissibility.py", root/"ADMISSIBILITY_ZH.md", root/"allocation.py"]}
    (args.output/"admissibility.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("constants", "c2_join_equalities", "source_sha256")}, indent=2))


if __name__ == "__main__":
    main()
