"""Qualification of the declared finite model; every output path must be new."""
import argparse
import hashlib
import json
import math
import platform
import time
import traceback
from pathlib import Path

import numpy as np

import finite_ndu as model


def operator_checks(protocol):
    rows = []
    names = protocol["operator_coordinate_order"]
    step = protocol["finite_difference_step"]
    for values in protocol["operator_cases"]:
        result = model.event_operator(*values)
        finite = {}
        for i, name in enumerate(names):
            plus, minus = list(values), list(values)
            plus[i] += step
            minus[i] -= step
            finite[name] = (model.event_operator(*plus)["y"] - model.event_operator(*minus)["y"]) / (2 * step)
        error = max(abs(finite[name] - result["partials"][name]) for name in names)
        assert error < protocol["gradient_absolute_tolerance"], (error, values)
        vp, vm, p, h, alpha, beta, c = values
        noise_plus = math.sqrt(h * (1-p) / p)
        noise_minus = -math.sqrt(h * p / (1-p))
        mean_noise = p * noise_plus + (1-p) * noise_minus
        noise_variance = p * noise_plus**2 + (1-p) * noise_minus**2
        mean = result["y"] - h * model.driver(result["y"], result["z"], alpha, beta, c)
        reconstruction = max(abs(mean+result["z"]*noise_plus-vp), abs(mean+result["z"]*noise_minus-vm))
        assert max(abs(mean_noise), abs(noise_variance-h), reconstruction) < 1e-12
        for i in (0, 1):
            improved = list(values)
            improved[i] += step
            assert model.event_operator(*improved)["y"] >= result["y"] - 1e-13
        rows.append({"inputs": dict(zip(names, values)), "operator": result,
                     "central_difference": finite, "max_gradient_error": error,
                     "bernoulli_mean": mean_noise, "bernoulli_variance": noise_variance,
                     "branch_reconstruction_max_abs": reconstruction,
                     "omit_probability_normalization_error":
                         abs(result["partials"]["p"]-result["p_without_z_normalization"])})
    assert max(r["omit_probability_normalization_error"] for r in rows) > 1e-4
    return rows


def portfolio_checks(protocol):
    rows = []
    step = protocol["finite_difference_step"]
    for theta in protocol["portfolio"]["parameter_cases"]:
        solution = model.solve(theta)
        gradient, leaves, visits = model.reverse_adjoint(solution)
        finite = []
        for i in range(7):
            plus, minus = np.array(theta), np.array(theta)
            plus[i] += step
            minus[i] -= step
            sp, sm = model.solve(plus), model.solve(minus)
            assert model.signature(sp) == model.signature(solution) == model.signature(sm), "active-set boundary"
            finite.append((sp["root"]["value"]-sm["root"]["value"]) / (2*step))
        error = float(np.max(np.abs(gradient-finite)))
        assert error < protocol["gradient_absolute_tolerance"], (theta, error)
        full = model.enumerate_policy_values(solution["root"], all_deliveries=True)
        macro = model.enumerate_policy_values(solution["root"], all_deliveries=False)
        full_error = abs(float(full.max()) - solution["root"]["value"])
        assert full_error < protocol["enumeration_absolute_tolerance"]
        assert abs(float(macro.max()) - solution["root"]["value"]) < protocol["enumeration_absolute_tolerance"]
        assert full.size == 151329 and macro.size == 41
        bad_p, _, _ = model.reverse_adjoint(solution, diagnostic="omit_z_probability_normalization")
        bad_state, _, _ = model.reverse_adjoint(solution, diagnostic="omit_feedback_state_chain")
        gaps = [n["decision_gap"] for n in solution["nodes"] if n["decision_gap"] is not None]
        delivery_gaps = [n["delivery_gap"] for n in solution["nodes"] if n["delivery_gap"] is not None]
        assert min(gaps) > 1e-7 and min(delivery_gaps) > 1e-7
        rows.append({"theta": dict(zip(model.PARAMETER_NAMES, theta)), "value": solution["root"]["value"],
                     "selected_root_action": solution["root"]["selected"],
                     "reverse_gradient": gradient.tolist(), "central_difference_gradient": finite,
                     "max_gradient_error": error, "full_enumerated_policies": int(full.size),
                     "macro_enumerated_policies": int(macro.size), "enumeration_maximum": float(full.max()),
                     "dp_vs_full_enumeration_error": full_error,
                     "min_decision_gap": min(gaps), "min_delivery_gap": min(delivery_gaps),
                     "expected_actual_resource_units": sum(v["probability"]*v["spent"] for v in leaves),
                     "maximum_actual_resource_units": max(v["spent"] for v in leaves),
                     "expected_declared_event_time": sum(v["probability"]*v["elapsed"] for v in leaves),
                     "omit_probability_z_normalization_max_gradient_error": float(np.max(np.abs(bad_p-gradient))),
                     "omit_feedback_state_chain_encoder_error": float(abs(bad_state[0]-gradient[0])),
                     "selected_leaves": leaves, "selected_adjoint_visits": visits,
                     "all_counterfactual_nodes": model.trace(solution)})
    assert max(r["omit_probability_z_normalization_max_gradient_error"] for r in rows) > 1e-6
    assert max(r["omit_feedback_state_chain_encoder_error"] for r in rows) > 1e-8
    return rows


def feasibility_checks(protocol):
    solution = model.solve(protocol["portfolio"]["parameter_cases"][0])
    state = solution["root"]["state"]
    assert model.valid_delivery(state, ("seed_text",))
    assert not model.valid_delivery(state, ("ungenerated_oracle_image",))
    depleted = model.State(1, state.candidates, ())
    assert model.feasible_actions(depleted) == ("text",)
    rejected = False
    try:
        model.transition(depleted, "image", 1, 0., np.zeros(7), 3)
    except ValueError:
        rejected = True
    assert rejected
    assert model.feasible_actions(model.State(0, state.candidates, ())) == ()
    noninteger_rejected = False
    try:
        model.solve(protocol["portfolio"]["parameter_cases"][0], initial_budget=2.5)
    except ValueError:
        noninteger_rejected = True
    assert noninteger_rejected
    return {"overspending_action_rejected_before_transition": rejected,
            "unavailable_candidate_delivery_rejected": True, "zero_budget_only_stop": True,
            "noninteger_budget_rejected": noninteger_rejected}


def failure_examples():
    try:
        model.admit(.5, 1., .25, 2.)
    except ValueError as error:
        monotonic_rejection = str(error)
    else:
        raise AssertionError("nonmonotone operator admitted")
    base = model.unique_root(0., 0., .5, 1., .25, 2., 0.)[0]
    improved = model.unique_root(0., .01, .5, 1., .25, 2., 0.)[0]
    assert improved < base
    def root(lo, hi):
        for _ in range(80):
            mid = (lo+hi)/2
            if mid-2*math.tanh(mid) > 0:
                hi = mid
            else:
                lo = mid
        return (lo+hi)/2
    multiple = [root(-2., -1.), 0., root(1., 2.)]
    assert max(abs(y-2*math.tanh(y)) for y in multiple) < 1e-12
    try:
        model.admit(.5, 1., 2., .1)
    except ValueError as error:
        uniqueness_rejection = str(error)
    else:
        raise AssertionError("multiple-root driver admitted")
    return {"unique_but_nonmonotone": {
        "h": 1., "p": .5, "alpha": .25, "beta": 2., "c": 0.,
        "root_before": base, "root_after_improving_minus_child_from_zero_to_point01": improved,
        "minus_edge_derivative_at_zero": -.5/.75, "admission_rejection": monotonic_rejection,
        "bellman_failure": "A child choosing utility .01 rather than 0 lowers the parent's recursive utility; replacing continuation by its local maximum is invalid."},
        "nonunique": {"equation": "y=2*tanh(y)", "roots": multiple,
                      "admission_rejection": uniqueness_rejection}}


def mixture_example():
    p, h, alpha, beta, c, weight = .6, .4, .25, .1, .03, .4
    a, b = (1.4, -.2), (.1, .9)
    ya = model.event_operator(*a, p, h, alpha, beta, c)["y"]
    yb = model.event_operator(*b, p, h, alpha, beta, c)["y"]
    pooled = tuple(weight*x+(1-weight)*y for x, y in zip(a, b))
    before = model.event_operator(*pooled, p, h, alpha, beta, c)["y"]
    after = weight*ya+(1-weight)*yb
    assert abs(before-after) > 1e-4
    return {"common_binary_event_probability": p, "h": h, "alpha": alpha, "beta": beta, "c": c,
            "weight": weight, "action_A_outcomes": a, "action_B_outcomes": b,
            "portfolio_outcomes_before_recursion": pooled, "mix_before_recursion": before,
            "mix_after_recursion": after, "difference": before-after,
            "scope": "Deterministic mixing of payouts under the SAME common binary event; not an unobserved four-outcome randomized action lottery."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a fresh result path; original results are retained.")
    directory = Path(__file__).parent
    protocol = json.loads((directory/"PROTOCOL.json").read_text())
    began = time.perf_counter()
    result = {"schema": "hepta.discrete_recursive.qualification.v1", "passed": False,
              "python": platform.python_version(), "numpy": np.__version__,
              "source_files": {name: hashlib.sha256((directory/name).read_bytes()).hexdigest()
                               for name in ("finite_ndu.py", "check_finite_ndu.py", "PROTOCOL.json")},
              "scope": "Declared finite-event recursive objective and exhaustive finite policies; no cloud/model training and no continuous convergence claim."}
    try:
        result["operator_checks"] = operator_checks(protocol)
        result["portfolio_checks"] = portfolio_checks(protocol)
        result["feasibility"] = feasibility_checks(protocol)
        result["failure_examples"] = failure_examples()
        result["mixture"] = mixture_example()
        result["passed"] = True
    except Exception as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
    result["elapsed_seconds"] = time.perf_counter()-began
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    summary = {"passed": result["passed"], "elapsed_seconds": result["elapsed_seconds"]}
    if result["passed"]:
        summary.update(operator_gradient_coordinates=35, portfolio_gradient_coordinates=21,
                       enumerated_policies_per_case=151329,
                       max_operator_gradient_error=max(r["max_gradient_error"] for r in result["operator_checks"]),
                       max_portfolio_gradient_error=max(r["max_gradient_error"] for r in result["portfolio_checks"]),
                       max_dp_enumeration_error=max(r["dp_vs_full_enumeration_error"] for r in result["portfolio_checks"]))
    else:
        summary["failure"] = result["failure"]
    print(json.dumps(summary, indent=2))
    if not result["passed"]:
        raise RuntimeError("Qualification failed; complete failure receipt retained.")


if __name__ == "__main__":
    main()

