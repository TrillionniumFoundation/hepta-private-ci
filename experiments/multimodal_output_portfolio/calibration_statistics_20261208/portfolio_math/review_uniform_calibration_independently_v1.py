"""Independent Fraction checks for the uniform conditional-calibration proof.

Does not import/execute the author's verifier, a repository science module,
Torch, model code, or a confidence-bound implementation.
"""

import argparse
from fractions import Fraction as Q
import hashlib
from itertools import product
import json
from pathlib import Path


def dot(left, right):
    return sum((a * b for a, b in zip(left, right)), Q(0))


def mv(matrix, vector):
    return [dot(row, vector) for row in matrix]


def quad(matrix, vector):
    return dot(vector, mv(matrix, vector))


def kernel(left, right):
    return Q(left == right)


def prob(bit, p):
    return p if bit else 1 - p


def show(value):
    if isinstance(value, Q):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, dict):
        return {str(k): show(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [show(v) for v in value]
    return value


def check():
    weights = [Q(1, 3), Q(2, 3)]
    policy = [[Q(1, 4), Q(2, 3)], [Q(3, 4), Q(1, 3)]]
    target = [Q(2, 5), Q(3, 5)]
    means = {"A": [[Q(0), Q(0)] for _ in range(2)],
             "b": [Q(0), Q(0)], "c": Q(0),
             "m": [Q(0), Q(0)], "C": [Q(0), Q(0)]}
    mass_total, cells = Q(0), 0
    for x in range(2):
        for bits in product((0, 1), repeat=6):
            z = [[bits[0], bits[1]], [bits[2], bits[3]]]
            y = [bits[4], bits[5]]
            mass = weights[x]
            for bank in range(2):
                for j in range(2):
                    mass *= prob(z[bank][j], policy[x][j])
                mass *= prob(y[bank], target[x])
            mass_total += mass
            cells += 1
            for j in range(2):
                for k in range(2):
                    sample = (kernel(z[0][j], z[1][k]) + kernel(z[1][j], z[0][k])) / 2
                    means["A"][j][k] += mass * sample
                means["b"][j] += mass * (kernel(z[0][j], y[1]) + kernel(z[1][j], y[0])) / 2
                # G=1/(1+1[Z!=Y]); 1/G is bounded by 1 and 2.
                means["m"][j] += mass * (2 + int(z[0][j] != y[0]) + int(z[1][j] != y[1])) / 2
                means["C"][j] += mass * (2 + 2 * x + z[0][j] + z[1][j]) / 2
            means["c"] += mass * kernel(y[0], y[1])
    assert mass_total == 1 and cells == 128
    expected = {"A": [[Q(0), Q(0)] for _ in range(2)],
                "b": [Q(0), Q(0)], "c": Q(0),
                "m": [Q(0), Q(0)], "C": [Q(0), Q(0)]}
    for x in range(2):
        px, qx, weight = policy[x], target[x], weights[x]
        for j in range(2):
            for k in range(2):
                expected["A"][j][k] += weight * (px[j] * px[k] + (1 - px[j]) * (1 - px[k]))
            expected["b"][j] += weight * (px[j] * qx + (1 - px[j]) * (1 - qx))
            expected["m"][j] += weight * (1 + px[j] + qx - 2 * px[j] * qx)
            expected["C"][j] += weight * (1 + x + px[j])
        expected["c"] += weight * (qx ** 2 + (1 - qx) ** 2)
    assert means == expected

    indefinite = [[Q(0), Q(1)], [Q(1), Q(0)]]
    direction = [Q(1), Q(-1)]
    assert quad(indefinite, direction) == -2
    repaired = [[Q(1), Q(1)], [Q(1), Q(1)]]
    assert quad(repaired, direction) == 0
    assert max(abs(repaired[j][k] - indefinite[j][k]) for j in range(2) for k in range(2)) == 1
    # If a positive shift is omitted from the error ledger, even an exact
    # original matrix gives a false zero-error claim.
    vertex = [Q(1), Q(0)]
    identity = [[Q(1), Q(0)], [Q(0), Q(1)]]
    shifted = [[Q(2), Q(0)], [Q(0), Q(2)]]
    assert quad(shifted, vertex) - quad(identity, vertex) == 1

    # A complete one-dimensional true problem. h=2(w1-1/2)^2,
    # C=1+w1 <=7/4, m=2-w1. Thus the full feasible interval is
    # [1/4,3/4] and the global optimum is w1=3/4, m*=5/4.
    candidate = [Q(2, 3), Q(1, 3)]
    m = [Q(1), Q(2)]
    cost = [Q(2), Q(1)]
    b, c = [Q(1, 2), Q(1, 2)], Q(1, 2)
    cap, budget, optimum = Q(1, 8), Q(7, 4), Q(5, 4)
    candidate_m = dot(m, candidate)
    true_h = quad(identity, candidate) - 2 * dot(b, candidate) + c
    e_h, e_m, e_cost = Q(1, 100), Q(1, 100), Q(1, 100)
    approximate_A = [[Q(101, 100), Q(0)], [Q(0), Q(101, 100)]]
    approximate_m = [Q(101, 100), Q(199, 100)]
    approximate_cost = [Q(201, 100), Q(101, 100)]
    approximate_h = quad(approximate_A, candidate) - 2 * dot(b, candidate) + c
    assert true_h <= cap and dot(cost, candidate) <= budget
    assert approximate_h + e_h <= cap
    assert dot(approximate_cost, candidate) + e_cost <= budget
    residual_rows = []
    for lam, gam in ((Q(0), Q(0)), (Q(1), Q(0)), (Q(2), Q(1, 3))):
        gradient = [approximate_m[j] + 2 * lam * (mv(approximate_A, candidate)[j] - b[j])
                    + gam * approximate_cost[j] for j in range(2)]
        rho = dot(gradient, candidate) - min(gradient)
        lagrangian = (dot(approximate_m, candidate) + lam * (approximate_h - cap)
                      + gam * (dot(approximate_cost, candidate) - budget))
        lower = lagrangian - rho - e_m - lam * e_h - gam * e_cost
        gap = (rho + lam * (cap - approximate_h)
               + gam * (budget - dot(approximate_cost, candidate))
               + 2 * e_m + lam * e_h + gam * e_cost)
        upper = dot(approximate_m, candidate) + e_m
        assert lower <= optimum
        assert candidate_m - optimum <= gap
        assert gap == upper - lower
        positive_lower = max(Q(1), lower)
        utility_gap_bound = 1 / positive_lower - 1 / upper
        assert 0 < positive_lower <= optimum <= candidate_m <= upper
        assert 0 <= 1 / optimum - 1 / candidate_m <= utility_gap_bound
        residual_rows.append({"lambda": lam, "gamma": gam, "rho": rho,
                              "true_m_gap": candidate_m - optimum,
                              "certified_m_lower": lower, "certified_m_gap": gap,
                              "true_U_gap": 1 / optimum - 1 / candidate_m,
                              "certified_U_gap": utility_gap_bound})

    # Same-X and marginal target constants differ: X fair, Y=X, Z=1-X.
    conditional_h = sum(Q(1, 2) * (1 + 1 - 2 * kernel(1 - x, x)) for x in range(2))
    marginal_h = Q(1, 2) + Q(1, 2) - 2 * Q(1, 2)
    assert conditional_h == 2 and marginal_h == 0
    single_target_diagonal, true_target_constant = Q(1), Q(1, 2)
    assert single_target_diagonal != true_target_constant
    # Reusing a single random bit as both policy replicas replaces A_jj=.5 by 1.
    assert Q(1) != Q(1, 2)

    # Independent, preallocated two-stratum clusters.
    allocation = [2, 3]
    sum_squared_weights = sum(
        (weights[x] / allocation[x]) ** 2
        for x in range(2) for _ in range(allocation[x])
    )
    asserted_expression = sum(weights[x] ** 2 / allocation[x] for x in range(2))
    assert sum_squared_weights == asserted_expression == Q(11, 54)
    return {"complete_conditional_cohort_outcomes": cells,
            "means_match_independent_closed_form": True, "true_coefficients": means,
            "negative_simplex_curvature_witness": Q(-2),
            "recorded_psd_shift_entrywise_error": Q(1),
            "ignored_repair_can_falsely_claim_zero_error": True,
            "residual_certificate_rows": residual_rows,
            "conditional_error_witness": conditional_h, "marginal_error_witness": marginal_h,
            "single_target_diagonal": single_target_diagonal,
            "true_conditionally_independent_target_constant": true_target_constant,
            "duplicate_policy_replica_is_biased": True,
            "stratified_sum_squared_cluster_weights": asserted_expression,
            "stratified_effective_n": 1 / asserted_expression}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--document", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = {"schema": "hepta.uniform-calibration.independent-math-peer.v1",
              "status": "passed_exact_checks_and_analytical_review",
              "document_sha256": hashlib.sha256(args.document.read_bytes()).hexdigest(),
              "independent_checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "checks": show(check()),
              "author_module_imports_or_executions": 0, "torch_imports": 0,
              "neural_paths_or_media_calls": 0, "optimizer_steps": 0,
              "proof_review": [
                  "Per-coordinate Hoeffding and finite union event cover the entire simplex, not a weight grid.",
                  "Numerical scalar and PSD-repair errors enter the same uniform deterministic event.",
                  "Data-dependent nonnegative multipliers preserve weak duality on that event.",
                  "No strong-duality assumption is needed for the residual lower bound.",
                  "The inverse-utility gap uses a strictly positive true-moment lower bound.",
                  "A baseline-relative certificate requires a separate absolute baseline certificate.",
                  "Stratified sample counts must be positive on positive-mass strata and fixed independently of their outcomes.",
                  "Audit-data-adaptive weights are frozen before fresh deployment input; these are distinct information times."],
              "scope": "Finite algebra checks plus written proof review; not an independent empirical probability calibration or neural certificate."}
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"output": str(args.output.resolve()),
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "complete_cohort_outcomes": report["checks"]["complete_conditional_cohort_outcomes"]}))


if __name__ == "__main__":
    main()
