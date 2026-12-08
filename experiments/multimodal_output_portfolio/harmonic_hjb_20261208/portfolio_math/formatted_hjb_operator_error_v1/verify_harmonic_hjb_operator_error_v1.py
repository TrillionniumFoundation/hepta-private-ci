"""Exact finite witnesses for a separately stated operator-error theorem.

No neural model, author HJB verifier, numerical PDE solver or optimizer is used.
The finite probes check the declared algebra, not empirical model-error bounds.
"""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


DOCUMENT_SHA256 = "161e432d05282ab55f512e4fbbd0e711242aa27d9f47305fe2255f2d63965df4"
BASE_DOCUMENT_SHA256 = (
    "1e29de6562c94f3e6d56b03e9a51b3b786a63da4796208fa43d09cfe894e84e6"
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dot(left, right):
    return sum((x * y for x, y in zip(left, right, strict=True)), F(0))


def covariance(sigma):
    return tuple(tuple(dot(left, right) for right in sigma) for left in sigma)


def operator(value, gradient, hessian, drift, sigma, flow, discount):
    cov = covariance(sigma)
    return (
        dot(gradient, drift)
        + sum(cov[i][j] * hessian[i][j] for i in range(2) for j in range(2)) / 2
        + discount * value
        - flow * value**2
    )


def coefficient_checks():
    values = (F(1, 2), F(1), F(2))
    gradients = ((F(0), F(0)), (F(1), F(-2)), (F(-1, 2), F(3, 2)))
    hessians = (
        ((F(0), F(0)), (F(0), F(0))),
        ((F(1), F(0)), (F(0), F(-1))),
        ((F(-1), F(1, 2)), (F(1, 2), F(2))),
    )
    drift_pairs = (
        ((F(0), F(0)), (F(0), F(0))),
        ((F(1), F(-1)), (F(1, 2), F(1, 4))),
        ((F(-2), F(1)), (F(1), F(-1))),
    )
    zero = ((F(0), F(0)), (F(0), F(0)))
    eye = ((F(1), F(0)), (F(0), F(1)))
    correlated = ((F(1), F(1, 2)), (F(1, 2), F(1)))
    singular = ((F(1), F(0)), (F(1), F(0)))
    noise_pairs = ((zero, eye), (eye, correlated), (singular, zero))
    rate_pairs = (
        ((F(0), F(0)), (F(0), F(0))),
        ((F(1), F(1, 2)), (F(0), F(1, 4))),
        ((F(0), F(1)), (F(1, 2), F(0))),
        ((F(2), F(0)), (F(1), F(1))),
    )
    checked, cancellations = 0, 0
    for value, gradient, hessian, (drift, fitted_drift), (sigma, fitted_sigma), (
        (flow, discount),
        (fitted_flow, fitted_discount),
    ) in itertools.product(
        values, gradients, hessians, drift_pairs, noise_pairs, rate_pairs
    ):
        truth = operator(value, gradient, hessian, drift, sigma, flow, discount)
        fitted = operator(
            value,
            gradient,
            hessian,
            fitted_drift,
            fitted_sigma,
            fitted_flow,
            fitted_discount,
        )
        cov, fitted_cov = covariance(sigma), covariance(fitted_sigma)
        terms = [
            sum(gradient[i] * (drift[i] - fitted_drift[i]) for i in range(2)),
            sum(
                (cov[i][j] - fitted_cov[i][j]) * hessian[i][j]
                for i in range(2)
                for j in range(2)
            )
            / 2,
            (discount - fitted_discount) * value,
            -(flow - fitted_flow) * value**2,
        ]
        assert truth - fitted == sum(terms)
        bound = (
            sum(abs(gradient[i]) * abs(drift[i] - fitted_drift[i]) for i in range(2))
            + sum(
                abs(cov[i][j] - fitted_cov[i][j]) * abs(hessian[i][j])
                for i in range(2)
                for j in range(2)
            )
            / 2
            + abs(discount - fitted_discount) * abs(value)
            + abs(flow - fitted_flow) * value**2
        )
        assert abs(truth - fitted) <= bound
        cancellations += abs(truth - fitted) < bound
        checked += 1
    assert checked == 972
    return {
        "exact_coefficient_decompositions_and_bounds": checked,
        "strict_cancellation_cells": cancellations,
    }


def tight_policy_witnesses():
    rows = []
    one_zeta_failures = 0
    for zeta, t in itertools.product(
        (F(1, 4), F(1, 2), F(1)), (F(0), F(1, 4), F(1, 2), F(3, 4), F(1))
    ):
        horizon = 1 - t
        true_best_terminal_state = -zeta * horizon
        candidate_terminal_state = zeta * horizon
        optimal = 2 + true_best_terminal_state
        actual = 2 + candidate_terminal_state
        assert 1 <= optimal <= actual <= 3
        # G=1/(2+S_T), so W=1/G=2+S_T exactly for each deterministic policy.
        best_G, actual_G = 1 / optimal, 1 / actual
        assert F(1, 3) <= actual_G <= best_G <= 1
        actual_gap = actual - optimal
        error_bound = 2 * zeta * horizon
        assert actual_gap == error_bound
        one_zeta_failures += actual_gap > zeta * horizon
        rows.append(
            {
                "zeta": str(zeta),
                "t": str(t),
                "optimal_W": str(optimal),
                "candidate_W": str(actual),
                "actual_gap": str(actual_gap),
                "two_zeta_bound": str(error_bound),
            }
        )
    assert one_zeta_failures == 12
    return {
        "exact_tight_policy_cells": len(rows),
        "incorrect_one_zeta_bounds_rejected": one_zeta_failures,
        "rows": rows,
        "continuous_domain_reason": "Every admissible drift is between -zeta and +zeta; integration yields the entire attainable terminal interval. Its affine inverse payoff is minimized by constant drift -zeta, without a grid restriction on policies.",
    }


def terminal_inverse_checks():
    checked = 0
    for true_G, perturbation, fitted_error in itertools.product(
        (F(1, 2), F(1), F(2)), (F(-1, 4), F(0), F(1, 4)), (F(-1, 8), F(0), F(1, 8))
    ):
        fitted_G = true_G + perturbation
        assert fitted_G > 0
        inverse_discrepancy = abs(1 / true_G - 1 / fitted_G)
        assert inverse_discrepancy == abs(perturbation) / (true_G * fitted_G)
        candidate = 1 / fitted_G + fitted_error
        assert candidate > 0
        assert abs(candidate - 1 / true_G) <= abs(fitted_error) + inverse_discrepancy
        checked += 1
    assert checked == 27
    return {"terminal_inverse_and_fit_bounds": checked}


def legal_set_counterexample():
    terminal_G, horizon = F(1), F(1)
    retained_action_rate, omitted_action_rate = F(0), F(1)
    candidate_W = 1 / (terminal_G + retained_action_rate * horizon)
    optimal_W = 1 / (terminal_G + omitted_action_rate * horizon)
    assert candidate_W - optimal_W == F(1, 2)
    return {
        "fitted_residual": "0",
        "selector_error": "0",
        "terminal_error": "0",
        "operator_error_on_only_common_actions": "0",
        "actual_policy_gap": str(candidate_W - optimal_W),
        "same_legal_set_hypothesis_violated": True,
        "zero_error_certificate_inapplicable": True,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--document", type=Path, required=True)
    parser.add_argument("--base-document", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert sha(args.document) == DOCUMENT_SHA256
    assert sha(args.base_document) == BASE_DOCUMENT_SHA256
    result = {
        "schema": "hepta.harmonic-hjb.operator-error-exact-witness.v1",
        "status": "all_declared_exact_checks_passed",
        "document_sha256": DOCUMENT_SHA256,
        "unchanged_base_document_sha256": BASE_DOCUMENT_SHA256,
        "checker_sha256": sha(__file__),
        "coefficient_errors": coefficient_checks(),
        "two_zeta_sharpness": tight_policy_witnesses(),
        "terminal_inverse": terminal_inverse_checks(),
        "missing_action": legal_set_counterexample(),
        "scope": {
            "actual_model_error_estimated": False,
            "uniform_Hepta_residual_or_derivatives_certified": False,
            "continuous_stopping_times_or_policy_optimum_enumerated_by_finite_grid": False,
            "Torch_imports": 0,
            "neural_requests": 0,
            "autograd_calls": 0,
            "optimizer_steps": 0,
            "random_draws": 0,
            "sealed_scientific_source_changes": 0,
        },
    }
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "sha256": sha(args.output),
                "coefficient_cells": 972,
                "tight_policy_cells": 15,
                "terminal_inverse_cells": 27,
            }
        )
    )


if __name__ == "__main__":
    main()
