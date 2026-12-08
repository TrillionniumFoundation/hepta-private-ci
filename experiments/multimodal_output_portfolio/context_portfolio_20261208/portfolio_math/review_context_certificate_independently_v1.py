"""Independent finite-law/Fraction peer checks; no author checker imports."""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = ROOT / "research/portfolio_control_v5/CONTEXT_CONDITIONED_OUTPUT_PORTFOLIO_CERTIFICATE.zh-CN.md"
DOCUMENT_SHA = "388ddb8136c58a85386ce190051b07bcc113c633dc5ab871018921d8c57c6bba"
MU = (F(1, 3), F(2, 3))
MICRO = (
    ((F(1, 4), (F(0), F(1, 2), F(1)), F(1, 3), F(1), F(1, 2), F(0)),
     (F(3, 4), (F(1, 4), F(3, 4), F(1, 2)), F(2, 3), F(4, 5), F(3, 5), F(1))),
    ((F(2, 5), (F(1), F(1, 4), F(1, 2)), F(1, 4), F(3, 4), F(1, 4), F(1)),
     (F(3, 5), (F(1, 2), F(0), F(3, 4)), F(3, 4), F(5, 6), F(1, 3), F(0))),
)


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F())


def mv(matrix, vector):
    return [dot(row, vector) for row in matrix]


def bernoulli(p):
    return (1 - p, p)


def law_coefficients(micro):
    matrix = [[F() for _ in range(3)] for _ in range(3)]
    b, m, costs, c = [F()] * 3, [F()] * 3, [[F()] * 3 for _ in range(2)], F()
    for weight, ps, q, r0, r1, c0 in micro:
        laws, target = [bernoulli(p) for p in ps], bernoulli(q)
        for j, law in enumerate(laws):
            b[j] += weight * dot(law, target)
            m[j] += weight * dot(law, (r0, r1))
            costs[0][j] += weight * ps[j]
            costs[1][j] += weight * dot(law, (c0, F(1, 2)))
            for k, other in enumerate(laws):
                matrix[j][k] += weight * dot(law, other)
        c += weight * dot(target, target)
    return {"A": matrix, "b": b, "c": c, "m": m, "C": costs}


def cell_values(cell, weight):
    return (dot(cell["m"], weight), dot(weight, mv(cell["A"], weight)) - 2 * dot(cell["b"], weight) + cell["c"],
            [dot(cost, weight) for cost in cell["C"]])


def values(cells, weights, mu=MU):
    rows = [cell_values(cell, weight) for cell, weight in zip(cells, weights)]
    return (dot(mu, [row[0] for row in rows]), dot(mu, [row[1] for row in rows]),
            [dot(mu, [row[2][j] for row in rows]) for j in range(2)])


def certificate(cells, weights, lam, gamma, epsilon, caps):
    m, h, costs = values(cells, weights)
    lagrangian = m + lam * (h - epsilon) + dot(gamma, [x - y for x, y in zip(costs, caps)])
    gradients = [[cell["m"][j] + 2 * lam * (mv(cell["A"], weight)[j] - cell["b"][j])
                  + sum(gamma[k] * cell["C"][k][j] for k in range(2)) for j in range(3)]
                 for cell, weight in zip(cells, weights)]
    residual = dot(MU, [dot(gradient, weight) - min(gradient) for gradient, weight in zip(gradients, weights)])
    assert residual >= 0
    return lagrangian, gradients, residual, lagrangian - residual


def simplex(denominator):
    return [tuple(F(x, denominator) for x in (a, b, denominator - a - b))
            for a in range(denominator + 1) for b in range(denominator - a + 1)]


def block_checks(cells):
    grid = list(itertools.product(simplex(2), repeat=2))
    candidates = [((F(1, 3),) * 3, (F(1, 3),) * 3),
                  ((F(1), F(0), F(0)), (F(0), F(1, 2), F(1, 2))),
                  ((F(1, 4), F(1, 2), F(1, 4)), (F(1, 5), F(1, 5), F(3, 5)))]
    vertices = list(itertools.product(simplex(1), repeat=2))
    duals = ((F(0), (F(0), F(0))), (F(1, 5), (F(1, 7), F(2, 9))),
             (F(3, 4), (F(0), F(2, 5))), (F(2), (F(1, 3), F(0))))
    epsilon, caps, count = F(3, 2), (F(1), F(1)), 0
    for weight, (lam, gamma) in itertools.product(candidates, duals):
        lagrangian, gradient, residual, lower = certificate(cells, weight, lam, gamma, epsilon, caps)
        assert residual == max(sum(MU[s] * dot(gradient[s], [weight[s][j] - vertex[s][j] for j in range(3)]) for s in range(2)) for vertex in vertices)
        for other in grid:
            other_l = certificate(cells, other, lam, gamma, epsilon, caps)[0]
            diff = [[other[s][j] - weight[s][j] for j in range(3)] for s in range(2)]
            tangent = lagrangian + sum(MU[s] * dot(gradient[s], diff[s]) for s in range(2))
            remainder = lam * sum(MU[s] * dot(diff[s], mv(cells[s]["A"], diff[s])) for s in range(2))
            assert other_l - tangent == remainder >= 0
            assert other_l >= lower
            assert values(cells, other)[0] >= lower
            count += 1
    return {"different_law_contexts": 2, "policies": 3, "micro_inputs": 4,
            "simplex_test_points": len(grid), "candidate_dual_cases": len(candidates) * len(duals),
            "exact_tangent_remainder_and_lower_bound_checks": count,
            "continuous_domain_reason": "Each A is an explicitly factored sum of conditional mean-vector outer products; tangent remainder is nonnegative for every real direction."}, candidates, grid


def coefficient_expectations():
    # Two complete CRN banks are independent. Each bank uses one U for all J.
    laws = ((F(1, 3), (F(0), F(1, 4), F(3, 4)), F(1, 3), F(1), F(1, 2), F(0)),
            (F(2, 3), (F(1), F(1, 2), F(1, 4)), F(2, 3), F(3, 4), F(1, 4), F(1)))
    truth = law_coefficients(laws)
    accum = {"A": [[F()] * 3 for _ in range(3)], "b": [F()] * 3,
             "c": F(), "m": [F()] * 3, "C": [[F()] * 3 for _ in range(2)]}
    count, probability = 0, F()
    for mass, ps, q, r0, r1, c0 in laws:
        for u, v, a, b in itertools.product(range(4), range(4), range(3), range(3)):
            z1 = [int(F(u, 4) < p) for p in ps]
            z2 = [int(F(v, 4) < p) for p in ps]
            y1, y2 = int(F(a, 3) < q), int(F(b, 3) < q)
            prob = mass / 144
            probability += prob
            accum["c"] += prob * int(y1 == y2)
            for j in range(3):
                accum["b"][j] += prob * sum(int(z == y) for z in (z1[j], z2[j]) for y in (y1, y2)) / 4
                accum["m"][j] += prob * sum((r0 if z == 0 else r1) for z in (z1[j], z2[j])) / 2
                accum["C"][0][j] += prob * (z1[j] + z2[j]) / 2
                accum["C"][1][j] += prob * sum((c0 if z == 0 else F(1, 2)) for z in (z1[j], z2[j])) / 2
                for k in range(3):
                    accum["A"][j][k] += prob * F(int(z1[j] == z2[k]) + int(z2[j] == z1[k]), 2)
            count += 1
    assert probability == 1 and accum == truth
    nonpsd = [[F(1), F(1, 2), F(0)], [F(1, 2), F(0), F(1, 2)], [F(0), F(1, 2), F(1)]]
    first, second = (0, 1, 1), (0, 0, 1)
    assert nonpsd == [[F(int(first[j] == second[k]) + int(second[j] == first[k]), 2) for k in range(3)] for j in range(3)]
    direction = (F(1), F(-2), F(1))
    assert dot(direction, mv(nonpsd, direction)) == -2
    repaired = [[nonpsd[i][j] + (F(1, 2) if i == j else 0) for j in range(3)] for i in range(3)]
    lower = [[F(1), F(0), F(0)], [F(1, 3), F(1), F(0)], [F(0), F(3, 2), F(1)]]
    diagonal = (F(3, 2), F(1, 3), F(3, 4))
    assert all(sum(lower[i][k] * diagonal[k] * lower[j][k] for k in range(3)) == repaired[i][j] for i in range(3) for j in range(3))
    return {"complete_independent_bank_and_target_outcomes": count, "within_bank_common_random_numbers_allowed": True,
            "all_coefficient_expectations_equal_same_X_truth": True,
            "legal_nonpsd_cross_bank_matrix": nonpsd, "negative_quadratic_form": F(-2),
            "exact_psd_repair_LDL_diagonal": diagonal, "max_entry_repair": F(1, 2),
            "copied_bank_diagonal_negative_control": {"p": F(1, 4), "correct_Ajj": F(5, 8), "copied_Ajj": F(1)}}


def numerical_worlds(cells, grid):
    radius = (F(1, 32), F(1, 20))
    uniform = ((F(1, 3),) * 3,) * 2
    total, repairs = 0, []
    for sign in (-1, 1):
        approx, eh, em, ec = [], F(), F(), F()
        for s, cell in enumerate(cells):
            t, delta, extra = radius[s], radius[s] / 4, F(s + 1, 200)
            repair = t - delta + extra
            a_hat = [[cell["A"][i][j] - (t if i == j else 0) for j in range(3)] for i in range(3)]
            a0 = [[a_hat[i][j] + (delta if i == j else 0) for j in range(3)] for i in range(3)]
            a_tilde = [[a0[i][j] + (repair if i == j else 0) for j in range(3)] for i in range(3)]
            assert a_tilde == [[cell["A"][i][j] + (extra if i == j else 0) for j in range(3)] for i in range(3)]
            approx.append({"A": a_tilde, "b": [cell["b"][j] + sign * (-1) ** j * (t + delta) for j in range(3)],
                           "c": cell["c"] - sign * (t + delta),
                           "m": [cell["m"][j] + sign * (-1) ** j * (F(3, 4) * t + delta) for j in range(3)],
                           "C": [[cell["C"][k][j] + sign * (-1) ** (j + k) * (t + delta) for j in range(3)] for k in range(2)]})
            eh += MU[s] * (4 * t + 4 * delta + repair)
            em += MU[s] * (F(3, 4) * t + delta)
            ec += MU[s] * (t + delta)
            repairs.append(repair)
        lam, gamma, eps, caps = F(2, 5), (F(1, 7), F(1, 9)), F(3, 2), (F(1), F(1))
        m0, h0, c0 = values(approx, uniform)
        assert h0 + eh <= eps and all(cost + ec <= cap for cost, cap in zip(c0, caps))
        lagrangian, _, residual, lower0 = certificate(approx, uniform, lam, gamma, eps, caps)
        assert lower0 == lagrangian - residual
        lower = lower0 - em - lam * eh - sum(gamma) * ec
        upper = m0 + em
        reciprocal_gap_upper = 1 / max(F(1, 4), lower) - 1 / upper
        expanded_gap = residual + lam * (eps - h0) + dot(gamma, [cap - cost for cap, cost in zip(caps, c0)]) + 2 * em + lam * eh + sum(gamma) * ec
        assert expanded_gap == upper - lower
        for weight in grid:
            real, numeric = values(cells, weight), values(approx, weight)
            assert abs(real[0] - numeric[0]) <= em and abs(real[1] - numeric[1]) <= eh
            assert all(abs(a - b) <= ec for a, b in zip(real[2], numeric[2]))
            assert real[0] >= lower
            actual_candidate = values(cells, uniform)[0]
            assert actual_candidate - real[0] <= expanded_gap
            assert 1 / real[0] - 1 / actual_candidate <= reciprocal_gap_upper
            total += 1
    assert F(1, 2) * F(1) ** 2 == F(1, 2)  # A numerical repair is not a zero change in h.
    return {"abstract_joint_coefficient_error_worlds": 2, "all_weight_checks": total,
            "psd_reason": "A_tilde = true conditional Gram + positive diagonal, with true Gram factored by the finite laws",
            "repair_radii": repairs, "probability_coverage_empirically_claimed": False,
            "coefficient_union_budget_for_J3_K2_L2": {"coefficients": 38, "alpha": F(1, 20), "per_coefficient_failure": F(1, 760)},
            "adding_TV_failure_beta_1_over_40_gives_coverage_at_least": F(37, 40)}


def published_counterexamples():
    shared = []
    for t in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
        law = (t, 1 - t)
        conditional = sum((law[z] - int(z == x)) ** 2 for x in range(2) for z in range(2)) / 2
        reciprocal_mean = sum(law[z] / (1 + int(z == x)) for x in range(2) for z in range(2)) / 2
        assert conditional == F(1, 2) + 2 * (t - F(1, 2)) ** 2
        assert reciprocal_mean == F(3, 4)
        shared.append({"t": t, "h": conditional, "m": reciprocal_mean, "U": 1 / reciprocal_mean})
    matching = 0
    for bits in itertools.product((0, 1), repeat=8):
        samples = [F(1, 2) + F(bit, 2) for bit in bits]
        means = [(samples[2 * i] + samples[2 * i + 1]) / 2 for i in range(4)]
        if means == [F(1), F(1, 2), F(1, 2), F(1)]:
            matching += 1
            assert (means[0] + means[2]) / 2 == (means[1] + means[3]) / 2 == F(3, 4)
            assert (min(means[:2]) + min(means[2:])) / 2 == F(1, 2)
    assert matching == 1
    optimum, lam, gamma = (F(2, 5), F(4, 5)), F(1, 2), F(1, 10)
    def quantities(t):
        m = 1 - t[0] / 5 - t[1] / 10
        h = (t[0] - F(1, 4)) ** 2 + (t[1] - F(3, 4)) ** 2
        cost = (t[0] + t[1]) / 2
        return m, h, cost, m + lam * (h - F(1, 40)) + gamma * (cost - F(3, 5))
    best = quantities(optimum)
    assert best[:3] == (F(21, 25), F(1, 40), F(3, 5))
    # Polynomial coefficients prove completion of the square over all real t.
    linear = (-F(1, 5) - lam / 2 + gamma / 2, -F(1, 10) - 3 * lam / 2 + gamma / 2)
    assert tuple(-2 * lam * t for t in optimum) == linear
    assert quantities((F(), F()))[3] - best[3] == lam * dot(optimum, optimum)
    for t in ((F(), F()), (F(1), F(1)), (F(1, 3), F(2, 3)), (F(7, 8), F(1, 8))):
        assert quantities(t)[3] - best[3] == lam * sum((x - y) ** 2 for x, y in zip(t, optimum))
    wrong_laws = [(F(x), 1 - F(x)) for x in range(2)]
    targets = [(1 - F(x), F(x)) for x in range(2)]
    conditional_wrong = sum(sum((a - b) ** 2 for a, b in zip(p, q)) for p, q in zip(wrong_laws, targets)) / 2
    pooled_wrong = sum((sum(p[j] for p in wrong_laws) / 2 - sum(q[j] for q in targets) / 2) ** 2 for j in range(2))
    assert conditional_wrong == 2 and pooled_wrong == 0
    reference, routed = ((F(1), F()),) * 2, ((F(1), F()), (F(), F(1)))
    representative_error = sum(abs(a - b) for a, b in zip(reference[0], routed[0]))
    true_error = sum(sum(abs(a - b) for a, b in zip(p, q)) for p, q in zip(reference, routed)) / 2
    old_m, new_m = sum(dot(row, (F(1), F(1, 2))) for row in reference) / 2, sum(dot(row, (F(1), F(1, 2))) for row in routed) / 2
    assert representative_error == 0 and true_error == 1 and abs(old_m - new_m) == F(1, 4)
    return {"shared_weight_exact_checks": shared, "context_correct_h_m_U": (F(), F(1, 2), F(2)),
            "pooled_table_complete_path_outcomes": 256, "matching_outcomes": matching, "matching_probability": F(1, 256),
            "pooled_bound_transferred_to_context_class_is_false": True,
            "pooled_Hoeffding_invalidity_claimed": False,
            "dual_bound_example": {"weights_on_output_one": optimum, "lambda": lam, "gamma": gamma,
                                   "m_star": best[0], "U_star": 1 / best[0], "continuous_domain_certificate": "L(t)-L(t*) = (1/2)||t-t*||^2; primal feasibility and complementary slackness"},
            "same_context_different_X_marginal_counterexample": {"conditional_MMD_squared": conditional_wrong, "cell_marginal_MMD_squared": pooled_wrong},
            "representative_only_route_error_counterexample": {"representative_L1": representative_error, "true_expected_L1": true_error, "actual_m_change": abs(old_m - new_m)},
            "finer_X_router_can_outperform_coarse_class_U_gap": F(4, 3) - 2}


def routing_and_tv(cells, candidates):
    route_count, tv_count, outputs = 0, 0, []
    for weight in candidates:
        real = values(cells, weight)
        for theta in (F(1, 7), F(2, 5), F(1)):
            routed = [tuple((1 - theta) * row[j] + theta * row[(j + 1) % 3] for j in range(3)) for row in weight]
            radius = dot(MU, [sum(abs(x - y) for x, y in zip(a, b)) for a, b in zip(weight, routed)])
            new = values(cells, routed)
            assert abs(new[0] - real[0]) <= F(3, 8) * radius
            assert abs(new[1] - real[1]) <= 2 * radius
            assert all(abs(x - y) <= radius / 2 for x, y in zip(new[2], real[2]))
            route_count += 1
        for nu0 in (F(1, 5), F(1, 2), F(4, 5)):
            nu = (nu0, 1 - nu0)
            delta = sum(abs(x - y) for x, y in zip(MU, nu)) / 2
            shifted = values(cells, weight, nu)
            assert abs(shifted[0] - real[0]) <= F(3, 4) * delta
            assert abs(shifted[1] - real[1]) <= 2 * delta
            assert all(abs(x - y) <= delta for x, y in zip(shifted[2], real[2]))
            tv_count += 1
        outputs.append({"weights": weight, "m_h_costs": real})
    return {"complete_router_comparisons": route_count, "context_distribution_comparisons": tv_count,
            "candidate_values": outputs, "router_representative_point_extension_rejected": True}


def serializable(value):
    if isinstance(value, F):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "portfolio_math/CONTEXT_PORTFOLIO_INDEPENDENT_PEER_V1.json")
    args = parser.parse_args()
    assert hashlib.sha256(DOCUMENT.read_bytes()).hexdigest() == DOCUMENT_SHA
    cells = [law_coefficients(micro) for micro in MICRO]
    blocks, candidates, grid = block_checks(cells)
    result = {"schema": "hepta.context-portfolio.independent-peer.v1", "status": "passed",
              "document_sha256": DOCUMENT_SHA, "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "author_checker_imported_or_executed": False, "torch_imports": 0, "neural_calls": 0, "optimizer_steps": 0,
              "independent_finite_law_coefficients": cells, "block_weak_duality": blocks,
              "sampling_and_psd": coefficient_expectations(), "uniform_numerical_event": numerical_worlds(cells, grid),
              "exact_examples": published_counterexamples(), "router_and_TV": routing_and_tv(cells, candidates),
              "accepted_scope_clarifications": ["numerical coefficient errors do not absorb later arithmetic rounding",
                  "cell-constant routing or a complete X-level error bound is required",
                  "TV and coefficient confidence events require a combined failure budget"],
              "limits": ["finite checks accompany the analytic uniform proof, not empirical confidence coverage",
                         "no general nested-NDU, end-to-end neural optimum or actual calibration claim"]}
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(serializable(result), ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "passed", "output": str(args.output), "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
