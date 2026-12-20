"""Finite differences and closed-form checks; no model or optimizer."""
import hashlib
import json
import sys
from decimal import Decimal, localcontext
from math import isclose
from pathlib import Path
from recursive_ndu_adjoint import Branch, Leaf, Profile, evaluate, local_value, softmax


def close(actual, expected, tolerance=1e-11):
    if not isclose(actual, expected, rel_tol=tolerance, abs_tol=tolerance):
        raise AssertionError((actual, expected, tolerance))


def shared(theta, profile):
    root_profile = Profile(profile.alpha + 0.01 * theta, profile.beta, profile.cubic, profile.dt)
    nodes = {
        "a0": Leaf(0.2 + 0.04 * theta), "a1": Leaf(0.8 - 0.03 * theta),
        "b0": Leaf(0.35 + 0.02 * theta), "b1": Leaf(0.65 + 0.05 * theta),
        "a": Branch(("a0", "a1"), softmax((0.7 * theta, -0.2 * theta)), profile),
        "b": Branch(("b0", "b1"), softmax((-0.4 * theta, 0.6 * theta)), profile),
        "root": Branch(("a", "b"), softmax((1.1 * theta, -0.9 * theta)), root_profile),
    }
    return evaluate(nodes, "root")


def main():
    mean = local_value((0.2, 0.8), (0.3, 0.7))
    close(mean.value, 0.62)
    for a, b in zip(mean.child_gradient, (0.3, 0.7)): close(a, b)
    for a, b in zip(mean.logit_gradient, (-0.126, 0.126)): close(a, b)
    mv = local_value((0.2, 0.8), (0.3, 0.7), Profile(alpha=0.25))
    close(mv.value, 0.6011)
    for a, b in zip(mv.child_gradient, (0.363, 0.637)): close(a, b)
    for a, b in zip(mv.logit_gradient, (-0.13356, 0.13356)): close(a, b)
    implicit = local_value((0.2, 0.8), (0.3, 0.7), Profile(0.25, 1, 0.125, 0.125))
    close(9 * implicit.value / 8 + implicit.value ** 3 / 64, 0.6011)
    scaled = local_value((0.2, 0.8), (3, 7), Profile(alpha=0.25))
    close(scaled.value, mv.value)
    for a, b in zip(scaled.weight_gradient, mv.weight_gradient): close(a * 10, b)
    close(sum(mv.logit_gradient), 0)
    tiny = 2.0 ** -200
    tiny_result = local_value((tiny,), (1,), Profile(0, 0, 1, 1))
    if not isclose(tiny_result.value, tiny, rel_tol=1e-14, abs_tol=0):
        raise AssertionError("tiny positive implicit root lost scale")
    minimum = 2.0 ** -1074
    close_minimum = local_value((minimum,), (1,), Profile(0, 0, 1, 1))
    if close_minimum.value != minimum:
        raise AssertionError("representable subnormal root lost")
    huge = local_value((0, 1), (1e300, 1e300), Profile(0, 1e6, 0, 1e6))
    with localcontext() as context:
        context.prec = 80
        reference = float(Decimal('0.5') / Decimal.from_float(2e300) / Decimal(1000000000001))
    if huge.weight_gradient[1] == 0 or not isclose(huge.weight_gradient[1], reference, rel_tol=1e-10, abs_tol=0):
        raise AssertionError("finite weight derivative lost to intermediate overflow")
    cases = []
    for profile in (Profile(0.1), Profile(0.25), Profile(0.25, 1, 0.125, 0.125)):
        for theta in (-0.4, 0.0, 0.3, 0.7):
            result = shared(theta, profile)
            terminal_d = {"a0": 0.04, "a1": -0.03, "b0": 0.02, "b1": 0.05}
            logit_d = {"a": (0.7, -0.2), "b": (-0.4, 0.6), "root": (1.1, -0.9)}
            adjoint = sum(result.terminal_gradient[k] * v for k, v in terminal_d.items())
            adjoint += sum(sum(a * b for a, b in zip(result.logit_gradient[k], v))
                           for k, v in logit_d.items())
            adjoint += 0.01 * result.profile_gradient["root"]["alpha"]
            errors = []
            for step in (1e-5, 3e-6):
                difference = (shared(theta + step, profile).value - shared(theta - step, profile).value) / (2 * step)
                close(adjoint, difference, 2e-8)
                errors.append(abs(adjoint - difference))
            cases.append({"theta": theta, "profile": profile.__dict__, "adjoint": adjoint,
                          "central_difference_errors": errors, "implicit_residual": result.max_implicit_residual})
    fixed = local_value((0.1, 0.9), softmax((0, 0)))
    law_derivative = fixed.logit_gradient[0] - fixed.logit_gradient[1]
    close(law_derivative, -0.4)
    if law_derivative == 0: raise AssertionError("law sensitivity omitted")
    dag = {"leaf": Leaf(0.4), "root": Branch(("leaf", "leaf"), (0.2, 0.8))}
    close(evaluate(dag, "root").terminal_gradient["leaf"], 1)
    rejected = []
    bad_cases = {
        "zero_mass": lambda: local_value((0.2, 0.8), (0, 0)),
        "negative_weight": lambda: local_value((0.2, 0.8), (-1, 2)),
        "nonfinite": lambda: local_value((float("nan"),), (1,)),
        "shape": lambda: local_value((0.2, 0.8), (1,)),
        "utility_domain": lambda: local_value((-0.1,), (1,)),
        "profile_domain": lambda: local_value((0.5,), (1,), Profile(alpha=0.6)),
        "cycle": lambda: evaluate({"root": Branch(("root",), (1,))}, "root"),
        "missing_child": lambda: evaluate({"root": Branch(("missing",), (1,))}, "root"),
        "unrepresentable_weight_derivative": lambda: local_value((0, 1), (minimum, minimum)),
        "unrepresentable_positive_implicit_root": lambda: local_value((minimum,), (1,), Profile(0, 1, 1, 1)),
        "overflowing_weight_mass": lambda: local_value((0, 1), (1e308, 1e308)),
    }
    for name, operation in bad_cases.items():
        try: operation()
        except (ValueError, ArithmeticError): rejected.append(name)
        else: raise AssertionError("expected rejection: " + name)
    report = {"schema": "hepta.recursive-ndu-adjoint.validation.v1", "complete": True,
              "shared_parameter_cases": cases, "law_only_derivative": law_derivative,
              "incorrect_frozen_law_derivative": 0, "rejected_cases": rejected,
              "scope": "double-precision functional verification on explicit analytic fixtures",
              "model_training_runs": 0, "actual_integer_policy_differentiated": False,
              "information_structure_equivalence_established_by_this_test": False,
              "numeric_repair_cases": {"tiny_positive_root": tiny_result.value,
                  "minimum_subnormal_root": close_minimum.value,
                  "large_weights_large_slope_derivative": huge.weight_gradient[1],
                  "independent_decimal_reference": reference},
              "source_sha256": hashlib.sha256(Path(__file__).with_name("recursive_ndu_adjoint.py").read_bytes()).hexdigest(),
              "validation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    output = Path(__file__).with_name(sys.argv[1] if len(sys.argv) > 1 else "VALIDATION.json")
    with output.open("x") as stream: json.dump(report, stream, indent=2); stream.write("\n")
    print(json.dumps({"complete": True, "shared_parameter_cases": len(cases),
                      "max_finite_difference_error": max(max(c["central_difference_errors"]) for c in cases),
                      "rejected_cases": rejected, "model_training_runs": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
