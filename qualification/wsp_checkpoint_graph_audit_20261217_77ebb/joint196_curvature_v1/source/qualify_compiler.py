#!/usr/bin/env python3
"""Small deterministic convex/compiler fixtures; never loads a model or world."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from joint_curvature_compiler import (
    compile_problem, exact_check, numerical_functions, NUMERICAL_GUARD,
)

def main():
    H = np.zeros((3, 49))
    H[:, -1] = 1
    H[1, 0] = 1
    H[2, 1] = 1
    masks = np.ones((3, 6), dtype=bool)
    choices = [
        {"group": 0, "members": [0], "safe": [0, 4, 5], "witness": 0},
        {"group": 1, "members": [1], "safe": [1], "witness": 1},
        {"group": 2, "members": [2], "safe": [4], "witness": 4},
    ]
    ref = np.zeros(196)
    ref[48] = ref[97] = ref[146] = -1
    ref[0] = 2
    ref[147] = .5
    ref[148] = -2
    p = compile_problem(H, masks, choices, ref, np.zeros(196), 3, 3)
    assert any(abs(r["beta"]) == 2 for r in p["rows"])
    assert p["constraint_order"]["radius"] == len(p["rows"]) + 6
    count = len(p["rows"]) + 7
    check = exact_check(p, ref, np.zeros(count))
    assert check["primal_pass"]
    # lambda=0: strong convexity returns the unconstrained objective lower bound 0.
    assert F(check["dual_lower_bound_exact"]) == 0
    assert F(check["objective_gap_upper_exact"]) == F(check["objective_exact"])
    f, jac, con, cjac = numerical_functions(p)
    x = np.zeros(196)
    x[147] = 1/8
    x[148] = -1/8
    x[0] = 1/16
    # For a quadratic polynomial, centered differences have no truncation error.
    # The tolerance here checks only its binary64 proposal Jacobian.
    eps = 2.0**-10
    maxerr = 0.
    for j in (0, 1, 48, 49, 97, 146, 147, 148, 195):
        e = np.zeros(196); e[j] = eps
        observed = (con(x + e) - con(x - e)) / (2 * eps)
        maxerr = max(maxerr, float(np.max(np.abs(observed - cjac(x)[:, j]))))
    assert maxerr <= 1e-10
    # Reject a point outside its exact per-group trust region.
    bad = ref.copy(); bad[147] += 2
    bad_result = exact_check(p, bad)
    assert not bad_result["all_trust_constraints_exact"]
    # Unsafe lower action id requires positive margin; opposite terminal doubles curvature.
    r = next(r for r in p["rows"] if r["witness"] == 4 and r["unsafe"] == 0)
    assert F(r["margin"]) == F(1, 1 << 20)
    r2 = next(r for r in p["rows"] if r["witness"] == 4 and r["unsafe"] == 5)
    assert r2["beta"] == -2 and F(r2["margin"]) == 0
    # Empty unsafe set has no score constraints, and does not force terminal tie z=0.
    p2 = compile_problem(H[:1], masks[:1],
        [{"group": 0, "members": [0], "safe": list(range(6)), "witness": 0}],
        ref, np.zeros(196), 1, 1)
    assert not p2["rows"]
    source = {}
    for name in ("joint_curvature_compiler.py", "rigorous_tanh.py", Path(__file__).name):
        b = (Path(__file__).parent/name).read_bytes()
        source[name] = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    print(json.dumps({
        "schema": "hepta-joint-curvature-compiler-fixture-v1", "status": "PASS",
        "scope": "synthetic coefficient/derivative/dual identity; zero Actor/world/seed",
        "comparison_rows": len(p["rows"]), "trust_rows": 6,
        "maximum_proposal_jacobian_difference": maxerr,
        "positive_lower_id_margin_checked": True,
        "opposite_terminal_beta_magnitude_two_checked": True,
        "trust_rejection_checked": True, "empty_unsafe_no_comparisons_checked": True,
        "zero_dual_unconstrained_lower_bound_exact": True,
        "source": source,
    }, sort_keys=True, indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
