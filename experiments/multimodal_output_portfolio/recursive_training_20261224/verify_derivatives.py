"""Independent numerical checks; no natural-task training is claimed here."""

import argparse
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np

from risk_kernel import entropic_backup, recursive_node, sharp_tv_radius


def decimal_ce(payoffs, logits, eta):
    """Direct 65-digit mathematical definition, independent of kernel branches."""
    with localcontext() as context:
        context.prec = 65
        risk = Decimal(str(eta))
        weights = [Decimal(str(v)).exp() for v in logits]
        normalizer = sum(weights)
        moment = sum(w * (-risk * Decimal(str(f))).exp()
                     for w, f in zip(weights, payoffs)) / normalizer
        return -moment.ln() / risk


def decimal_direction(values, logits, eta, payoff_direction, logit_direction):
    with localcontext() as context:
        context.prec = 65
        step = Decimal("1e-9")
        v, l, dv, dl = [[Decimal(str(x)) for x in a] for a in
                         (values, logits, payoff_direction, logit_direction)]
        high = decimal_ce([x + step * d for x, d in zip(v, dv)],
                          [x + step * d for x, d in zip(l, dl)], eta)
        low = decimal_ce([x - step * d for x, d in zip(v, dv)],
                         [x - step * d for x, d in zip(l, dl)], eta)
        return float((high - low) / (2 * step))


def check_scalar_kernel(rng):
    value_error, derivative_error = 0.0, 0.0
    cases = 0
    for eta in (1e-12, 1e-9, 1e-6, 0.1, 1.0, 4.0):
        for size in (1, 2, 5, 11):
            for _ in range(6):
                values = rng.normal(size=size)
                logits = rng.normal(size=size)
                dvalues = rng.normal(size=size)
                dlogits = rng.normal(size=size)
                result = entropic_backup(values, logits, eta)
                value_error = max(value_error,
                                  abs(result.value - float(decimal_ce(values, logits, eta))))
                estimate = result.directional(dvalues, dlogits)
                exact = decimal_direction(values, logits, eta, dvalues, dlogits)
                derivative_error = max(derivative_error, abs(estimate - exact))
                assert abs(estimate - exact) < 2e-12
                assert abs(result.value - float(decimal_ce(values, logits, eta))) < 2e-12
                assert abs(float(np.sum(result.payoff_cotangent)) - 1) < 2e-14
                assert abs(float(np.sum(result.logit_cotangent))) < 2e-14
                cases += 1
    return {"cases": cases, "maximum_value_error": value_error,
            "maximum_directional_error": derivative_error,
            "reference": "65-digit Decimal central differences, step 1e-9"}


def differentiable_tree(theta, eta=0.8, temperature=0.4, *, omit_law=False):
    """Two-stage algebra fixture, with shared encoder/body/probability weights.

    Each returned Jacobian includes the full derivative of its input. This uses
    a finite synthetic tree only to exercise the chain rule; it is not a trained
    Hepta body or a generated multimodal artifact.
    """
    dim = len(theta)
    identity = np.eye(dim)

    def node(state, state_gradient, depth):
        rewards = np.zeros((2, 3))
        reward_jac = np.zeros((2, 3, dim))
        continuations = np.zeros((2, 3))
        continuation_jac = np.zeros((2, 3, dim))
        discounts = np.zeros((2, 3))
        discount_jac = np.zeros((2, 3, dim))
        logits = np.zeros((2, 3))
        logit_jac = np.zeros((2, 3, dim))
        for a in range(2):
            for j in range(3):
                raw = 0.7 * state + (a - 0.5) * theta[2] + (j - 1) * theta[3]
                successor = math.tanh(raw)
                successor_gradient = (1 - successor ** 2) * (
                    0.7 * state_gradient + (a - 0.5) * identity[2]
                    + (j - 1) * identity[3])
                rewards[a, j] = -0.03 * (a + 1) * (1 + theta[4] ** 2)
                reward_jac[a, j] = -0.06 * (a + 1) * theta[4] * identity[4]
                time_cost = math.exp(0.1 * theta[4]) * (1 + 0.1 * j)
                discounts[a, j] = math.exp(-0.1 * time_cost)
                discount_jac[a, j] = (-0.01 * time_cost * discounts[a, j]
                                      * identity[4])
                logits[a, j] = (j - 1) * state * theta[1] + 0.2 * a * j * theta[3]
                logit_jac[a, j] = (j - 1) * (
                    theta[1] * state_gradient + state * identity[1]) + 0.2 * a * j * identity[3]
                if depth == 1:
                    target = 0.2 * (j - 1)
                    continuations[a, j] = -(successor - target) ** 2
                    continuation_jac[a, j] = -2 * (successor - target) * successor_gradient
                else:
                    continuations[a, j], continuation_jac[a, j] = node(
                        successor, successor_gradient, depth - 1)
        prior = np.array([0.0, 0.3 * state * theta[0]])
        prior_jac = np.array([np.zeros(dim), 0.3 * (
            theta[0] * state_gradient + state * identity[0])])
        result = recursive_node(rewards, continuations, discounts, logits, prior,
                                eta=eta, temperature=temperature)
        gradient = np.einsum("aj,ajk->k", result.reward_cotangent, reward_jac)
        gradient += np.einsum("aj,ajk->k", result.continuation_cotangent, continuation_jac)
        gradient += np.einsum("aj,ajk->k", result.discount_cotangent, discount_jac)
        if not omit_law:
            gradient += np.einsum("aj,ajk->k", result.event_logit_cotangent, logit_jac)
        gradient += result.prior_logit_cotangent @ prior_jac
        return result.value, gradient

    initial = math.tanh(theta[0] + 0.6 * theta[1])
    initial_gradient = (1 - initial ** 2) * (identity[0] + 0.6 * identity[1])
    return node(initial, initial_gradient, 2)


def check_shared_tree(rng):
    max_error, omitted_error = 0.0, 0.0
    coordinates = 0
    for _ in range(24):
        theta = rng.normal(scale=0.5, size=5)
        _, gradient = differentiable_tree(theta)
        _, incomplete = differentiable_tree(theta, omit_law=True)
        numerical = []
        for index in range(len(theta)):
            direction = np.eye(len(theta))[index] * 1e-5
            high = differentiable_tree(theta + direction)[0]
            low = differentiable_tree(theta - direction)[0]
            numerical.append((high - low) / 2e-5)
        error = float(np.max(np.abs(gradient - numerical)))
        max_error = max(error, max_error)
        omitted_error = max(omitted_error, float(np.max(np.abs(incomplete - numerical))))
        assert error < 2e-9
        coordinates += len(theta)
    assert omitted_error > 1e-3
    return {"trees": 24, "coordinates": coordinates, "maximum_error": max_error,
            "maximum_error_when_law_term_omitted": omitted_error}


def check_node_channels(rng):
    values = [rng.normal(size=(3, 4)), rng.normal(size=(3, 4)),
              rng.uniform(0.2, 0.9, size=(3, 4)), rng.normal(size=(3, 4)),
              rng.normal(size=3)]
    result = recursive_node(*values, eta=0.7, temperature=0.3)
    cotangents = [result.reward_cotangent, result.continuation_cotangent,
                  result.discount_cotangent, result.event_logit_cotangent,
                  result.prior_logit_cotangent]
    errors = {}
    names = ["reward", "continuation", "discount", "event_logits", "prior_logits"]
    for field, name in enumerate(names):
        largest = 0.0
        for index in np.ndindex(values[field].shape):
            high = [v.copy() for v in values]
            low = [v.copy() for v in values]
            high[field][index] += 1e-5
            low[field][index] -= 1e-5
            derivative = (recursive_node(*high, eta=0.7, temperature=0.3).value
                          - recursive_node(*low, eta=0.7, temperature=0.3).value) / 2e-5
            largest = max(largest, abs(derivative - cotangents[field][index]))
        assert largest < 2e-9
        errors[name] = largest
    # Four events share only two successor parameters: accumulate, do not overwrite.
    mapping = np.array([[0, 1, 0, 1]] * 3)
    shared = np.array([-0.3, 0.7])
    values[1] = shared[mapping]
    result = recursive_node(*values, eta=0.7, temperature=0.3)
    analytic = np.bincount(mapping.ravel(), weights=result.continuation_cotangent.ravel())
    for index in range(2):
        delta = np.eye(2)[index] * 1e-5
        high, low = [v.copy() for v in values], [v.copy() for v in values]
        high[1], low[1] = (shared + delta)[mapping], (shared - delta)[mapping]
        numeric = (recursive_node(*high, eta=0.7, temperature=0.3).value
                   - recursive_node(*low, eta=0.7, temperature=0.3).value) / 2e-5
        assert abs(analytic[index] - numeric) < 2e-9
    return {"channel_maximum_errors": errors, "shared_successor_coordinates": 2}


def check_counterexamples():
    zero = entropic_backup([-1, 1], [0, 0], 1.0)
    theta_step = 0.1 * zero.logit_cotangent[1]
    after = entropic_backup([-1, 1], [0, theta_step], 1.0)
    assert after.value > zero.value
    emit = entropic_backup([1, -1], [math.log(0.75), math.log(0.25)], 1.0).value
    assert emit < 0.1 < 0.5
    return {"probability_only": {"before": zero.value,
                                 "correct_derivative": float(zero.logit_cotangent[1]),
                                 "frozen_law_derivative": 0.0,
                                 "parameter_step": float(theta_step), "after": after.value},
            "emit_profile_mismatch": {"emit_expected_payoff": 0.5,
                                      "emit_entropic_value": emit,
                                      "refine_certain_value": 0.1,
                                      "wrong_mean_choice": "Emit", "same_profile_choice": "Refine"}}


def check_tv_modulus(rng):
    max_violation, sharp_error = 0.0, 0.0
    for _ in range(1000):
        p, q = rng.dirichlet(np.ones(8)), rng.dirichlet(np.ones(8))
        f = rng.uniform(-1, 1, size=8)
        eta = rng.uniform(0.1, 3.0)
        distance = float(np.abs(p - q).sum() / 2)
        actual = abs(entropic_backup(f, np.log(p), eta).value
                     - entropic_backup(f, np.log(q), eta).value)
        bound = sharp_tv_radius(eta, float(np.ptp(f)), distance)
        max_violation = max(max_violation, actual - bound)
        assert actual <= bound + 1e-12
    for eta in (1e-9, 0.1, 1, 3):
        for delta in (1e-6, 0.01, 0.2, 0.8, 1.0):
            radius = sharp_tv_radius(eta, 2.0, delta)
            with localcontext() as context:
                context.prec = 65
                risk, mass = Decimal(str(eta)), Decimal(str(delta))
                exact = ((1 - mass) + mass * (2 * risk).exp()).ln() / risk
            sharp_error = max(sharp_error, abs(radius - float(exact)))
            assert abs(radius - float(exact)) < 2e-12
    return {"random_pairs": 1000, "sharp_two_point_pairs": 20,
            "maximum_bound_violation": max_violation, "sharp_equality_error": sharp_error}


def check_underflow_rejection():
    cases = {
        "scaled_payoff": lambda: entropic_backup([0, 1e-300], [0, 0], 1e-100),
        "weighted_moment": lambda: entropic_backup([0, 1e-200], [0, -690], 1e-100),
        "scaled_range": lambda: sharp_tv_radius(1e-100, 1e-300, 0.5),
        "moment_before_rescaling": lambda: sharp_tv_radius(1e-100, 1e-100, 1e-200),
        "subnormal_tv_increment": lambda: sharp_tv_radius(1.0, 0.1, 5e-324),
        "radius_after_rescaling": lambda: sharp_tv_radius(1e308, 1e-308, 1e-200),
    }
    rejected = {}
    for name, run in cases.items():
        try:
            run()
        except FloatingPointError as error:
            rejected[name] = str(error)
        else:
            raise AssertionError(f"{name} silently returned an underflowed result")
    # With these positive inputs the exact-real-arithmetic values are nonzero.
    # In the first and fourth cases the final result is representable, although
    # a necessary intermediate in the selected implementation is not.
    return rejected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    rng = np.random.default_rng(20261224)
    report = {"schema": "ndu-recursive-derivative-verification-v1",
              "seed": 20261224, "python": platform.python_version(), "numpy": np.__version__,
              "execution": "local CPU", "natural_model_training_performed": False,
              "population_error_bound_established": False,
              "scalar_kernel": check_scalar_kernel(rng),
              "recursive_channels": check_node_channels(rng),
              "shared_parameter_tree": check_shared_tree(rng),
              "counterexamples": check_counterexamples(), "tv_modulus": check_tv_modulus(rng),
              "underflow_rejections": check_underflow_rejection()}
    report["elapsed_seconds"] = time.perf_counter() - started
    report["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in (Path(__file__), Path(__file__).with_name("risk_kernel.py"))}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
