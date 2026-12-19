#!/usr/bin/env python3
"""Analytic fixtures for the unchanged pure-result reviewer; never reads a FIT."""
import argparse
import hashlib
import json
import runpy
import sys
from fractions import Fraction as F
from pathlib import Path


def multiply(p, q):
    result = [F(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q): result[i + j] += a * b
    return result


def polynomial(zeros):
    result = [F(1)]
    for z in zeros: result = multiply(result, [-z, F(1)])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewer", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    digest = hashlib.sha256(args.reviewer.read_bytes()).hexdigest()
    assert digest == "81414cc2e0dfcfb6d2efebef10d2cddbe7297f5bfc876513e33f2a60bfe7e431"
    helper = runpy.run_path(str(args.reviewer), run_name="reviewer_boundary_helpers")
    roots, gcd, derivative = (helper[x] for x in ("roots", "gcd", "derivative"))
    cases = [
        ("three_distinct", [F(1, 5), F(1, 2), F(4, 5)]),
        ("double_root", [F(1, 3), F(1, 3), F(2, 3)]),
        ("triple_root", [F(2, 5)] * 3),
        ("endpoint_roots", [F(0), F(1, 3), F(1)]),
        ("subresolution_cluster", [F(1, 2), F(1, 2) + F(1, 1 << 55), F(3, 4)]),
        ("near_zero", [F(1, 1 << 80)]),
        ("interior_tangent", [F(1, 25), F(1, 25), F(41, 500)]),
    ]
    evidence = []
    for name, zeros in cases:
        p = polynomial(zeros)
        for level in (1, 2, 3):
            expected = sorted(z for z in set(zeros) if zeros.count(z) >= level)
            bands = roots(p)
            assert bands is not None and sum(n for _, _, n in bands) == len(expected)
            assert all(any(a <= z <= b for a, b, _ in bands) for z in expected)
            assert all(sum(a <= z <= b for z in expected) == n for a, b, n in bands)
            if level == 1:
                evidence.append({"case": name, "exact_roots_with_multiplicity": zeros, "bands": bands})
            p = gcd(p, derivative(p))
    for name, p in (
        ("constant_positive", [F(1), F(0), F(0), F(0)]),
        ("constant_negative", [F(-1), F(0), F(0), F(0)]),
        ("complex_pair", [F(1), F(0), F(1)]),
        ("complex_pair_and_real_outside", [F(-2), F(1), F(-2), F(1)]),
    ):
        assert roots(p) == []
        evidence.append({"case": name, "power_coefficients": p, "bands": []})
    assert roots([F(0)] * 4) is None
    bounds = helper["regret_bounds"](helper["cells"]([F(0)] * 4, None))
    assert bounds == [F(1, 4), F(1, 4)]
    evidence.append({"case": "identically_zero_tie_safe", "ideal_sup_regret": F(1, 4)})
    gap = helper["gap"]
    assert gap(F(0)) == (F(1, 4), F(1, 4))
    lo, hi = helper["TRUE_ROOT"]
    assert gap(lo)[0] > 0 > gap(hi)[1]
    witnesses = []
    lo, hi = helper["regret_bounds"]([(F(0), F(1), "risky")], True, witnesses)
    assert witnesses and 0 < lo <= hi and hi - lo < F(1, 10**12)
    assert "numpy" not in sys.modules and "fit_model" not in sys.modules
    report = {"schema": "hepta.ce-reviewer-boundary-verification.v1", "reviewer_sha256": digest,
              "boundary_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "analytic_case_count": len(evidence), "cases": evidence, "all_passed": True,
              "true_CE_zero_and_positive_root_bracket_verified": True,
              "represented_endpoint_witness_verified": True,
              "FIT_files_read": False, "training_or_sampling_performed": False}
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, default=str); output.write("\n")
    print(json.dumps({"all_passed": True, "analytic_cases": len(evidence)}))


if __name__ == "__main__": main()
