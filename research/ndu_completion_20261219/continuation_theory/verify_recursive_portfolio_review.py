"""Small algebra checks for the recursive portfolio review; no model calls.

The fixed examples test a sharp all-driver monotonicity condition, an exact
three-outcome counterexample, and derivatives of a separately declared target.
They do not qualify natural-media quality, a BSDE limit, or an HIA implementation.
"""

import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def decimal_fraction(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def tanh(value):
    exponent = (2 * value).exp()
    return (exponent - 1) / (exponent + 1)


def dot(left, right):
    return sum((x * y for x, y in zip(left, right)), Decimal(0))


def certainty_equivalent(probabilities, values, risk):
    require(risk > 0, "risk must be positive")
    require(all(p >= 0 for p in probabilities), "negative probability")
    require(abs(sum(probabilities) - 1) < Decimal("1e-80"), "probability sum")
    # A zero-probability event is removed before evaluating its payload.
    moment = sum((p * (-risk * value).exp()
                  for p, value in zip(probabilities, values) if p > 0), Decimal(0))
    return -moment.ln() / risk


def full_event_counterexample():
    p = [Decimal(1) / 3] * 3
    h = Decimal("0.5")
    root_three = Decimal(3).sqrt()
    basis = [(Decimal(1), Decimal(0)),
             (-Decimal(1) / 2, root_three / 2),
             (-Decimal(1) / 2, -root_three / 2)]
    means = [sum(p[i] * basis[i][j] for i in range(3)) for j in range(2)]
    gram = [[sum(p[i] * basis[i][j] * basis[i][k] for i in range(3))
             for k in range(2)] for j in range(2)]
    errors = [abs(value) for value in means]
    errors += [abs(gram[j][k] - (h if j == k else 0))
               for j in range(2) for k in range(2)]
    errors += [abs(dot(basis[i], basis[j])
                   - h * ((1 / p[i] if i == j else 0) - 1))
               for i in range(3) for j in range(3)]
    require(max(errors) < Decimal("1e-80"), "full-basis identities")

    h_exact = Fraction(1, 2)
    norm_bound = Fraction(6, 5)
    h_norm_squared = h_exact * norm_bound * norm_bound
    require(h_norm_squared < 1, "binary sufficient condition must hold")
    require(h_norm_squared > Fraction(1, 2), "ternary condition must fail")
    first_coordinate = [Fraction(1), Fraction(-1, 2), Fraction(-1, 2)]
    exact_weights = [(1 - norm_bound * coordinate) / 3
                     for coordinate in first_coordinate]
    require(exact_weights == [Fraction(-1, 15), Fraction(8, 15), Fraction(8, 15)],
            "independent rational edge weights")
    require(sum(exact_weights) == 1, "signed weights still sum to one")

    def direct_linear_operator(values):
        mean = dot(p, values)
        z = [sum(p[i] * basis[i][j] * values[i] for i in range(3)) / h
             for j in range(2)]
        return mean + h * (-Decimal("1.2") * z[0])

    direct_weights = []
    for index in range(3):
        unit = [Decimal(int(i == index)) for i in range(3)]
        value = direct_linear_operator(unit)
        require(abs(value - decimal_fraction(exact_weights[index])) < Decimal("1e-80"),
                "operator and rational derivative disagree")
        direct_weights.append(str(value))
    raised = [Decimal(1), Decimal(0), Decimal(0)]
    require(direct_linear_operator(raised) < 0, "continuation increase must reduce value")
    epsilon = Decimal("0.1")
    nonlinear_z = Decimal(2) * epsilon / 3
    nonlinear_value = epsilon / 3 - Decimal("0.6") * tanh(nonlinear_z)
    require(nonlinear_value < 0, "bounded nonlinear counterexample")
    boundary_weights = {}
    for bound in [Fraction(999, 1000), Fraction(1), Fraction(1001, 1000)]:
        weights = [(1 - bound * coordinate) / 3 for coordinate in first_coordinate]
        boundary_weights[str(bound)] = [str(weight) for weight in weights]
    require(Fraction(boundary_weights["1"][0]) == 0, "equality is weak monotonicity")
    require(Fraction(boundary_weights["999/1000"][0]) > 0, "below sharp boundary")
    require(Fraction(boundary_weights["1001/1000"][0]) < 0, "above sharp boundary")
    return {
        "p": ["1/3"] * 3, "h": "1/2", "gradient_norm_bound": "6/5",
        "h_times_norm_squared": str(h_norm_squared),
        "binary_uniform_threshold": "1", "ternary_uniform_threshold": "1/2",
        "exact_weights": [str(value) for value in exact_weights],
        "independent_decimal_weights": direct_weights,
        "basis_identity_max_error": str(max(errors)),
        "linear_increase_value": "-1/15",
        "nonlinear_driver": "-(6/5)*tanh(z_1)",
        "nonlinear_raised_continuation": ["1/10", "0", "0"],
        "nonlinear_increase_value": str(nonlinear_value),
        "sharp_boundary_weights": boundary_weights,
    }


def orientation_and_amplification():
    z = Decimal(2).sqrt()
    oriented_value = Decimal("0.05") * tanh(z)
    swapped_value = Decimal("0.05") * tanh(-z)
    require(oriented_value > 0 and swapped_value < 0, "label orientation difference")
    require(abs(oriented_value + swapped_value) < Decimal("1e-80"), "odd driver sign")
    factor = Fraction(8, 7)
    propagated = Fraction(1, 1000)
    rows = []
    for depth in range(1, 4):
        # Solve y = child + (1/2)*(1/4)*y independently at each layer.
        propagated = propagated / (1 - Fraction(1, 2) * Fraction(1, 4))
        require(propagated == factor ** depth / 1000, "recursive amplification")
        rows.append({"depth": depth, "actual_shift": str(propagated),
                     "factor": str(factor ** depth)})
    return {
        "binary_p": "1/2", "h": "1/2", "alpha": "0", "beta": "1/10",
        "same_payoff_law": "probability 1/2 on -1 and 1",
        "orientation_value": str(oriented_value), "swapped_value": str(swapped_value),
        "initial_shift": "1/1000", "affine_alpha": "1/4",
        "affine_per_step_factor": str(factor), "propagation": rows,
    }


def implicit_entropy(parameters, risk):
    values, logits = parameters[:3], parameters[3:6]
    alpha, h, constant = parameters[6:9]
    require(h > 0 and h * abs(alpha) < 1, "implicit entropy root contract")
    center = max(logits)
    masses = [(value - center).exp() for value in logits]
    probabilities = [value / sum(masses) for value in masses]
    terms = [p * (-risk * value).exp() for p, value in zip(probabilities, values)]
    moment = sum(terms)
    tilted = [value / moment for value in terms]
    ce = -moment.ln() / risk
    width = h * (abs(alpha) + abs(constant))
    lo, hi = ce - width, ce + width
    for iteration in range(340):
        y = (lo + hi) / 2
        residual = y - ce - h * (alpha * tanh(y) + constant)
        if abs(residual) < Decimal("1e-85") or y == lo or y == hi:
            break
        if residual > 0:
            hi = y
        else:
            lo = y
    else:
        raise ArithmeticError("implicit entropy bisection did not finish")
    denominator = 1 - h * alpha * (1 - tanh(y) ** 2)
    gradient = [value / denominator for value in tilted]
    gradient += [(p - q) / (risk * denominator)
                 for p, q in zip(probabilities, tilted)]
    gradient += [h * tanh(y) / denominator,
                 (alpha * tanh(y) + constant) / denominator, h / denominator]
    return {"value": y, "probabilities": probabilities, "tilted": tilted,
            "gradient": gradient, "residual": residual, "iterations": iteration + 1}


def alternative_target_check():
    parameters = [Decimal(value) for value in
                  ["-0.2", "0.4", "1.3", "-25", "0.2", "0.7", "0.3", "0.4", "0.02"]]
    risk = Decimal("0.8")
    result = implicit_entropy(parameters, risk)
    step = Decimal("1e-20")
    differences = []
    errors = []
    for index in range(9):
        plus, minus = parameters.copy(), parameters.copy()
        plus[index] += step
        minus[index] -= step
        difference = (implicit_entropy(plus, risk)["value"]
                      - implicit_entropy(minus, risk)["value"]) / (2 * step)
        differences.append(difference)
        errors.append(abs(difference - result["gradient"][index]))
    require(max(errors) < Decimal("1e-35"), "alternative target gradient check")
    require(min(result["probabilities"]) < Decimal("1e-10"), "rare event qualification")
    require(all(value > 0 for value in result["gradient"][:3]), "monotone value weights")
    p = [Decimal(1) / 3, Decimal(2) / 3]
    v = [Decimal("-0.2"), Decimal("1.3")]
    active = certainty_equivalent(p, v, risk)
    with_zero = certainty_equivalent([Decimal(0)] + p, [Decimal("-1e99")] + v, risk)
    split = certainty_equivalent([p[0] / 2, p[0] / 2, p[1]], [v[0], v[0], v[1]], risk)
    permuted = certainty_equivalent(p[::-1], v[::-1], risk)
    require(max(abs(active - value) for value in [with_zero, split, permuted])
            < Decimal("1e-80"), "fixed-support CE invariance")
    return {
        "target": "y=CE_risk,p(v)+h*(alpha*tanh(y)+c)",
        "warning": "A distinct target, not an equivalent implementation of the previous NDU operator.",
        "parameters": [str(value) for value in parameters], "risk": str(risk),
        "coordinate_order": ["v0", "v1", "v2", "logit0", "logit1", "logit2", "alpha", "h", "c"],
        "value": str(result["value"]),
        "probabilities": [str(value) for value in result["probabilities"]],
        "tilted_probabilities": [str(value) for value in result["tilted"]],
        "analytic_gradient": [str(value) for value in result["gradient"]],
        "independent_central_differences": [str(value) for value in differences],
        "difference_step": str(step), "gradient_tolerance": "1e-35",
        "max_gradient_error": str(max(errors)), "root_residual": str(result["residual"]),
        "root_iterations": result["iterations"],
        "zero_support_and_permutation_and_split_checked": True,
        "support_opening_derivatives_checked": False,
        "preference_parameter_gradients_are_sensitivity_only": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Refusing to overwrite an existing result.")
    source = Path(__file__)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    started = datetime.now(timezone.utc).isoformat()
    clock = time.perf_counter()
    with localcontext() as context:
        context.prec = 90
        result = {
            "schema": "hepta.recursive_portfolio_review_algebra.v1",
            "source_sha256": source_hash,
            "started_utc": started,
            "decimal_precision": context.prec,
            "scope": "Fixed algebraic counterexamples and one alternative-target local derivative check.",
            "native_or_cloud_or_model_calls": 0,
            "full_event_counterexample": full_event_counterexample(),
            "orientation_and_amplification": orientation_and_amplification(),
            "alternative_target": alternative_target_check(),
            "passed": True,
        }
    require(source_hash == hashlib.sha256(source.read_bytes()).hexdigest(),
            "source changed during qualification")
    result["elapsed_seconds"] = time.perf_counter() - clock
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": True, "output": str(args.output),
                      "source_sha256": source_hash,
                      "max_alternative_gradient_error": result["alternative_target"]["max_gradient_error"],
                      "elapsed_seconds": result["elapsed_seconds"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
