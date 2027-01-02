#!/usr/bin/env python3
"""Independent finite-law checks; not a second HCSN compiler or a rollout."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from fractions import Fraction
import hashlib
import itertools
import mpmath as mp
# Reuse the sole canonical implementation. Do not vendor a research snapshot.
CORE = Path(__file__).resolve().parents[3] / "tools/hcsn/stateful_linear_operator_20261231_r19"
sys.path.insert(0, str(CORE))
from count_potential import CountPotential

def M(value):
    if isinstance(value, Fraction):
        return mp.mpf(value.numerator) / value.denominator
    return mp.mpf(str(value))

def normalized(weights):
    total = mp.fsum(weights)
    if total <= 0 or any(w <= 0 for w in weights):
        raise ValueError("All path classes must have positive mass")
    return [w / total for w in weights]

def tilt(p, cost, temperature):
    if max(cost) == min(cost):
        # Exact algebraic identity: a common cost has no effect on a law.
        return list(p), -cost[0] / temperature
    logs = [mp.log(prob) - value / temperature for prob, value in zip(p, cost)]
    shift = max(logs)
    weights = [mp.exp(value - shift) for value in logs]
    zshift = mp.fsum(weights)
    return [w / zshift for w in weights], shift + mp.log(zshift)

def kl(p, q):
    return mp.fsum(a * mp.log(a / b) for a, b in zip(p, q))

def expectation(p, f):
    return mp.fsum(a * b for a, b in zip(p, f))

CASES = [
    dict(name="symmetric_small_edit_near_sharp", p=[1, 1], cost=[0, 0],
         delta=["-0.000001", "0.000001"], implementation=[0, 0], lam=1),
    dict(name="combined_errors_near_sharp", p=[1, 1], cost=[0, 0],
         delta=["-0.000001", "0.000001"],
         implementation=["-0.000002", "0.000002"], lam=1),
    dict(name="constant_edit_changes_no_policy", p=[1, 3, 7], cost=[1, -2, 3],
         delta=["100000000000000000000"] * 3, implementation=[0, 0, 0], lam="0.7"),
    dict(name="no_field_edit_only_execution_error", p=[2, 5, 11], cost=[2, -3, 1],
         delta=[0, 0, 0], implementation=["0.07", "-0.12", "0.3"], lam="1.3"),
    dict(name="rare_path_retained", p=["1e-45", 1, 2], cost=[-3, 0, 2],
         delta=[-4, 1, -2], implementation=[2, -1, 3], lam="0.2"),
    dict(name="negative_interactions_full_support", p=[2, 3, 5, 7, 11, 13],
         cost=[0, 2, -3, 1, -4, 7], delta=["0.3", "-0.8", "1.2", "-2.1", "0.4", "0.9"],
         implementation=["-0.2", "0.1", "-0.3", "0.4", "-0.5", "0.6"], lam="1.7"),
    dict(name="large_edit_opposing_execution", p=[1, 9, 81, 729], cost=[4, 1, -2, -5],
         delta=[-12, 6, -3, 8], implementation=[9, -4, 2, -7], lam="0.35"),
]

def count_potential_cases():
    # The existing CountPotential requires at least one cell.  The zero-node
    # case below checks the empty probability product, not a claimed extension
    # of that source's input contract.
    yield dict(name="empty_probability_product", nodes=0, p=[1], cost=[0],
               delta=[0], implementation=[0], lam=1)
    for size in range(1, 5):
        prior = [i % 3 for i in range(size)]
        probs = [[Fraction(1, 3), Fraction(2, 3)] if i % 2 == 0
                 else [Fraction(1, 6), Fraction(1, 2), Fraction(1, 3)] for i in range(size)]
        edges = [(i, j) for i in range(size) for j in range(i + 1, size)
                 if size == 4 or j == i + 1]
        base = CountPotential([(-1) ** i * (i + 1) / 4 for i in range(size)],
            [(i, j, (-1) ** (i + j) / 8) for i, j in edges], prior, 1.0)
        edit = CountPotential([(-1) ** (i + 1) / 16 for i in range(size)],
            [(i, j, (-1) ** j / 32) for i, j in edges], prior, 1.0)
        implementation = CountPotential([(-1) ** i / 64 for i in range(size)],
            [(i, j, (-1) ** i / 128) for i, j in edges], prior, 1.0)
        grid = list(itertools.product(*(range(len(p)) for p in probs)))
        probability = [mp.fprod(M(probs[i][n]) for i, n in enumerate(row)) for row in grid]
        bound = (sum(abs(edit.linear[i]) * (len(probs[i]) - 1) for i in range(size))
                 + sum(abs(fee) * (prior[i] * (len(probs[j]) - 1)
                    + prior[j] * (len(probs[i]) - 1)
                    + (len(probs[i]) - 1) * (len(probs[j]) - 1))
                    for i, j, fee in edit.pairs))
        yield dict(name=f"existing_count_potential_{size}_nodes", nodes=size,
            prior=prior, edge_count=len(edges), grid=[list(row) for row in grid],
            p=probability, cost=[base.delta(row) for row in grid],
            delta=[edit.delta(row) for row in grid],
            implementation=[implementation.delta(row) for row in grid], lam=1,
            envelope=bound)

def run_case(case):
    p = normalized([M(x) for x in case["p"]])
    c = [M(x) for x in case["cost"]]
    d = [M(x) for x in case["delta"]]
    e = [M(x) for x in case["implementation"]]
    lam = M(case["lam"])
    q0, log_z0 = tilt(p, c, lam)
    q1, _ = tilt(q0, d, lam)
    qhat, _ = tilt(q1, e, lam)
    v0 = -lam * log_z0
    direct_gap1 = expectation(q1, c) + lam * kl(q1, p) - v0
    direct_gap_hat = expectation(qhat, c) + lam * kl(qhat, p) - v0
    range_d = max(d) - min(d)
    bound1 = range_d ** 2 / (8 * lam)
    implementation_kl = kl(qhat, q1)
    if implementation_kl < 0:
        raise ArithmeticError("Implementation KL is numerically negative")
    bound_combined = (mp.sqrt(lam * implementation_kl)
                      + range_d / mp.sqrt(8 * lam)) ** 2
    logratio = [mp.log(a / b) for a, b in zip(q1, q0)]
    decomposition = (kl(qhat, q1) + kl(q1, q0)
                     + expectation(qhat, logratio) - expectation(q1, logratio))
    tolerance = M("1e-70") * max(M(1), abs(v0), bound_combined)
    checks = {
        "same_objective_kl_identity": abs(direct_gap1 - lam * kl(q1, q0)) <= tolerance,
        "edited_regret_nonnegative": direct_gap1 >= -tolerance,
        "finite_edit_bound": direct_gap1 <= bound1 + tolerance,
        "reverse_kl_bound": lam * kl(q0, q1) <= bound1 + tolerance,
        "exact_kl_decomposition": abs(kl(qhat, q0) - decomposition) <= tolerance,
        "implemented_regret_nonnegative": direct_gap_hat >= -tolerance,
        "combined_bound": direct_gap_hat <= bound_combined + tolerance,
        "logratio_oscillation": abs(max(logratio) - min(logratio) - range_d / lam) <= tolerance,
        "positive_mass_all_classes": min(q0 + q1 + qhat) > 0,
    }
    if "envelope" in case:
        checks["count_feature_envelope"] = range_d <= M(case["envelope"]) + tolerance
    if not all(checks.values()):
        raise AssertionError((case["name"], checks))
    def number(x):
        return mp.nstr(x, 35)
    return {
        "name": case["name"], "nodes": case.get("nodes"), "path_classes": len(p), "temperature": str(lam),
        "existing_count_potential": "nodes" in case and case["nodes"] > 0,
        "declared_prior": case.get("prior"), "edge_count": case.get("edge_count"),
        "edit_range": number(range_d),
        "direct_original_objective_gap": number(direct_gap1),
        "finite_edit_upper_bound": number(bound1),
        "implementation_kl": number(implementation_kl),
        "implemented_original_objective_gap": number(direct_gap_hat),
        "combined_upper_bound": number(bound_combined),
        "finite_edit_bound_ratio": number(direct_gap1 / bound1) if bound1 else None,
        "combined_bound_ratio": number(direct_gap_hat / bound_combined) if bound_combined else None,
        "checks": checks,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="Fresh result path; existing files are never overwritten")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Refusing to replace existing evidence: {args.output}")
    mp.mp.dps = 100
    source = (CORE / "count_potential.py").read_bytes()
    blob_sha = hashlib.sha1(b"blob " + str(len(source)).encode() + b"\0" + source).hexdigest()
    if blob_sha != "3296bdcc1d5b56fb491e41ed03634f15ab452b9f":
        raise AssertionError("Frozen original CountPotential source changed")
    cases = [run_case(case) for case in CASES + list(count_potential_cases())]
    ratio = M("1.25")
    discrete_kl = [{"increments": n,
                    "variance_ratio": str(ratio),
                    "gaussian_path_kl": mp.nstr(M(n) / 2 * (ratio - 1 - mp.log(ratio)), 35)}
                   for n in (10, 100, 1000, 10000)]
    single_increment_kl = mp.quad(lambda x: mp.exp(-x*x/(2*ratio))/mp.sqrt(2*mp.pi*ratio)
        * (-mp.log(ratio)/2 + x*x*(1-1/ratio)/2), [-mp.inf, 0, mp.inf])
    single_formula = (ratio - 1 - mp.log(ratio))/2
    if abs(single_increment_kl-single_formula) > M("1e-85"):
        raise AssertionError("Independent Gaussian integral disagrees")
    if not all(M(a["gaussian_path_kl"]) < M(b["gaussian_path_kl"])
               for a, b in zip(discrete_kl, discrete_kl[1:])):
        raise AssertionError("Discrete diffusion KL did not grow with refinement")
    # Distinct reset positions give disjoint release labels. The first release
    # probability comes from the analytic first-hit CDF before either reset.
    x, beta, diffusion, delay, horizon = map(M, ["0.6", "0.5", "0.25", "0.2", "1"])
    remaining = horizon - delay
    scale = mp.sqrt(2*diffusion*remaining)
    phi_cdf = lambda z: mp.erfc(-z/mp.sqrt(2))/2
    release_probability = (phi_cdf((beta*remaining-x)/scale)
        + mp.exp(beta*x/diffusion)*phi_cdf(-(beta*remaining+x)/scale))
    if not 0 < release_probability < 1:
        raise AssertionError("Reset support example must have positive common and singular mass")
    reset_example = {
        "old_reset_position": "1", "new_reset_position": "2",
        "release_probability": mp.nstr(release_probability, 40),
        "event": "First release occurs by T and its active position is 2",
        "old_law_probability": "0",
        "new_law_probability": mp.nstr(release_probability, 40),
        "new_law_not_absolutely_continuous": True,
        "whole_laws_mutually_singular": False,
        "reason": "No-release paths retain common mass; release paths contain a singular component",
    }
    result = {
        "status": "PASS", "precision_decimal_digits": mp.mp.dps,
        "cases": cases, "case_count": len(cases),
        "assertion_count": sum(len(c["checks"]) for c in cases) + 4,
        "original_count_potential_blob_sha": blob_sha,
        "original_count_potential_sha256": hashlib.sha256(source).hexdigest(),
        "diffusion_edit_discrete_kl_demonstration": discrete_kl,
        "independent_gaussian_kl_integral": mp.nstr(single_increment_kl, 40),
        "reset_support_counterexample": reset_example,
        "scope": "Finite complete-support law checks of analytic finite-edit bounds; no HCSN rollout, device execution, or all-domain floating-point claim",
    }
    output = args.output
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "case_count": result["case_count"],
                      "assertion_count": result["assertion_count"], "output": str(output)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
