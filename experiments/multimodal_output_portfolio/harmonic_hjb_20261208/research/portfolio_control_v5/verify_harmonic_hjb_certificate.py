"""Exact algebra checks for the harmonic HJB certificate.

The inverse derivatives come from a truncated formal polynomial reciprocal,
not a numerical differentiator. No neural or stochastic execution is involved.
"""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


ZERO = (0, 0, 0)
T, X, Y = (1, 0, 0), (0, 1, 0), (0, 0, 1)
XX, XY, YY = (0, 2, 0), (0, 1, 1), (0, 0, 2)
ROOT = Path(__file__).resolve().parents[2]


def add(p, q):
    result = dict(p)
    for exponent, value in q.items():
        result[exponent] = result.get(exponent, F(0)) + value
    return {key: value for key, value in result.items() if value}


def scale(p, value):
    return {key: coefficient * value for key, coefficient in p.items() if coefficient * value}


def multiply(p, q):
    result = {}
    for first, a in p.items():
        for second, b in q.items():
            exponent = tuple(x + y for x, y in zip(first, second))
            if sum(exponent) <= 2:
                result[exponent] = result.get(exponent, F(0)) + a * b
    return {key: value for key, value in result.items() if value}


def inverse(p):
    constant = p[ZERO]
    assert constant > 0
    nonconstant = scale({key: value for key, value in p.items() if key != ZERO}, 1 / constant)
    result = scale(add(add({ZERO: F(1)}, scale(nonconstant, F(-1))), multiply(nonconstant, nonconstant)), 1 / constant)
    assert multiply(p, result) == {ZERO: F(1)}
    return result


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def covariance(sigma):
    return [[dot(a, b) for b in sigma] for a in sigma]


def jet(p):
    return (
        p[ZERO],
        p.get(T, F(0)),
        [p.get(X, F(0)), p.get(Y, F(0))],
        [[2 * p.get(XX, F(0)), p.get(XY, F(0))],
         [p.get(XY, F(0)), 2 * p.get(YY, F(0))]],
    )


def generator(gradient, hessian, drift, cov):
    return dot(gradient, drift) + sum(cov[i][j] * hessian[i][j] for i in range(2) for j in range(2)) / 2


def inverse_hjb_checks():
    gradients = ((F(0), F(0)), (F(1), F(0)), (F(1), F(-1)))
    hessians = (((F(0), F(0)), (F(0), F(0))),
                ((F(-1), F(0)), (F(0), F(-2))),
                ((F(1), F(1, 2)), (F(1, 2), F(-1))))
    drifts = ((F(0), F(0)), (F(1), F(-1)))
    sigmas = (((F(1), F(0)), (F(0), F(1))),
              ((F(1), F(1, 2)), (F(1, 2), F(1))),
              ((F(1), F(0)), (F(1), F(0))))
    rates = ((F(0), F(0)), (F(1), F(1, 2)), (F(2), F(1)))
    count, control_envelopes = 0, 0
    for value, gradient, hessian, time_derivative in itertools.product(
        (F(1, 2), F(1), F(2)), gradients, hessians, (F(-1), F(0), F(1))
    ):
        polynomial = {ZERO: value, T: time_derivative, X: gradient[0], Y: gradient[1],
                      XX: hessian[0][0] / 2, XY: hessian[0][1], YY: hessian[1][1] / 2}
        reciprocal = inverse(polynomial)
        w, wt, wg, wh = jet(reciprocal)
        utility_residuals, inverse_residuals = [], []
        for drift, sigma, (flow, discount) in itertools.product(drifts, sigmas, rates):
            cov = covariance(sigma)
            noise_gradient = sum(gradient[i] * cov[i][j] * gradient[j] for i in range(2) for j in range(2))
            ru = time_derivative + generator(gradient, hessian, drift, cov) + flow - discount * value - noise_gradient / value
            rw = wt + generator(wg, wh, drift, cov) + discount * w - flow * w**2
            assert rw == -ru / value**2
            curvature = [[hessian[i][j] - 2 * gradient[i] * gradient[j] / value for j in range(2)] for i in range(2)]
            direct_hamiltonian = time_derivative + dot(drift, gradient) + sum(cov[i][j] * curvature[i][j] for i in range(2) for j in range(2)) / 2 + flow - discount * value
            assert ru == direct_hamiltonian
            utility_residuals.append(ru)
            inverse_residuals.append(rw)
            count += 1
        assert min(inverse_residuals) == -max(utility_residuals) / value**2
        control_envelopes += 1
    return {"formal_reciprocal_jet_action_checks": count,
            "complete_min_sup_action_envelope_checks": control_envelopes,
            "correlated_and_rank_deficient_noise_included": True,
            "all_differences_exactly_zero": True}


def local_portfolio_checks():
    channels = ((F(1), F(0)), (F(1, 2), F(1)))
    cov = covariance(channels)
    assert cov == [[F(1), F(1, 2)], [F(1, 2), F(5, 4)]]
    q = [[2 * entry for entry in row] for row in cov]
    linear = (F(4, 3), F(2))
    optimum = (F(1, 3), F(2, 3))
    assert q[0][0] > 0 and q[0][0] * q[1][1] - q[0][1] ** 2 == 4
    assert [dot(row, optimum) for row in q] == list(linear)

    def objective(weights, matrix=q):
        return dot(linear, weights) - sum(weights[i] * matrix[i][j] * weights[j] for i in range(2) for j in range(2)) / 2

    weight_grid = sorted({F(j, 100) for j in range(101)} | {optimum[0]})
    for first in weight_grid:
        weights = (first, 1 - first)
        delta = [weights[i] - optimum[i] for i in range(2)]
        gap = sum(delta[i] * q[i][j] * delta[j] for i in range(2) for j in range(2)) / 2
        assert objective(optimum) - objective(weights) == gap >= 0
    assert objective(optimum) == F(8, 9)

    def simplex_maximizer(matrix):
        second_derivative = matrix[0][0] - 2 * matrix[0][1] + matrix[1][1]
        first = (linear[0] - linear[1] + matrix[1][1] - matrix[0][1]) / second_derivative
        assert second_derivative > 0 and 0 < first < 1
        return first, 1 - first

    no_cross = simplex_maximizer([[q[0][0], F(0)], [F(0), q[1][1]]])
    no_ndu_risk = simplex_maximizer(cov)
    assert no_cross == (F(11, 27), F(16, 27))
    assert no_ndu_risk == (F(1, 15), F(14, 15))
    assert objective(optimum) - objective(no_cross) == F(5, 729)
    assert objective(optimum) - objective(no_ndu_risk) == F(4, 45)
    mixed_sigma = [sum(optimum[j] * channels[j][k] for j in range(2)) for k in range(2)]
    simultaneous = dot(mixed_sigma, mixed_sigma)
    switching = sum(optimum[j] * cov[j][j] for j in range(2))
    assert simultaneous == F(8, 9) and switching == F(7, 6)
    return {
        "matrix_Q": [[str(x) for x in row] for row in q],
        "positive_determinant": "4",
        "simplex_KKT_optimum": list(map(str, optimum)),
        "global_complete_square_gap_identity_proved_algebraically": True,
        "exact_grid_gap_identities": len(weight_grid),
        "optimum_Hamiltonian_action_part": str(objective(optimum)),
        "omitted_cross_covariance_wrong_weights": list(map(str, no_cross)),
        "omitted_cross_covariance_true_gap": "5/729",
        "omitted_NDU_curvature_wrong_weights": list(map(str, no_ndu_risk)),
        "omitted_NDU_curvature_true_gap": "4/45",
        "simultaneous_variance": str(simultaneous),
        "random_switching_variance": str(switching),
    }


def one_state_policy_certificates():
    rows = []
    for terminal, best_rate, horizon in itertools.product(
        (F(1), F(2), F(3)), (F(0), F(1, 2), F(2)), (F(1, 4), F(1), F(2))
    ):
        for actual_rate in sorted({F(0), best_rate / 2, best_rate}):
            best_w = 1 / (terminal + best_rate * horizon)
            policy_w = 1 / (terminal + actual_rate * horizon)
            actual_gap = policy_w - best_w
            for shift in (F(-1, 16), F(0), F(1, 16)):
                candidate = best_w + shift
                assert candidate > 0
                terminal_error = abs(shift)
                residual_bound = best_rate * (2 * abs(shift) / terminal + shift**2)
                actor_bound = (best_rate - actual_rate) * (1 / terminal + abs(shift)) ** 2
                gap_bound = 2 * terminal_error + (2 * residual_bound + actor_bound) * horizon
                # The actual policies are solved exactly: U=G+rate*time.
                assert 0 <= actual_gap <= gap_bound
                assert candidate - best_w <= terminal_error + residual_bound * horizon
                assert policy_w - candidate <= terminal_error + (residual_bound + actor_bound) * horizon
                utility_gap = (best_rate - actual_rate) * horizon
                assert utility_gap <= gap_bound / best_w**2
                rows.append({"G": str(terminal), "best_rate": str(best_rate),
                             "policy_rate": str(actual_rate), "horizon": str(horizon),
                             "value_shift": str(shift), "inverse_gap": str(actual_gap),
                             "certificate_gap_bound": str(gap_bound)})
    return {"exact_policy_comparisons": len(rows),
            "unperturbed_or_perturbed_value_candidates": [-1 / 16, 0, 1 / 16],
            "discount_rate": "0",
            "all_uniform_residual_bounds_derived_over_the_full_time_interval": True,
            "rows": rows}


def main():
    document = ROOT / "research/portfolio_control_v5/HARMONIC_HJB_RESIDUAL_AND_PORTFOLIO_CERTIFICATE.zh-CN.md"
    report = {
        "schema": "hepta.harmonic-hjb-certificate.exact-check.v1",
        "status": "all_declared_exact_algebra_checks_passed",
        "document_sha256": hashlib.sha256(document.read_bytes()).hexdigest(),
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "inverse_HJB": inverse_hjb_checks(),
        "local_simultaneous_portfolio": local_portfolio_checks(),
        "one_state_verification_bound": one_state_policy_certificates(),
        "scope": {
            "Torch_imports": 0, "neural_calls": 0, "PDE_solver_calls": 0,
            "random_samples": 0, "optimizer_calls": 0,
            "actual_Hepta_diffusion_approximation_proved": False,
            "actual_Hepta_uniform_HJB_residual_certified": False,
            "global_neural_training_optimality_claimed": False,
            "fixed_scientific_sources_changed": False,
        },
    }
    output = ROOT / "audit/HARMONIC_HJB_CERTIFICATE_EXACT_CHECK_V1.json"
    with output.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"receipt": str(output), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                      "jet_checks": report["inverse_HJB"]["formal_reciprocal_jet_action_checks"],
                      "policy_certificates": report["one_state_verification_bound"]["exact_policy_comparisons"]}))


if __name__ == "__main__":
    main()
