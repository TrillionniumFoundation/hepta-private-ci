"""Budgeted K=3/K=4 control with exhaustive contingent-plan and gradient checks."""

import argparse
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

from check_recursive import reference
from recursive import categorical_step


def solve_case(tilt, risk, *, independent=False, enumerate_plans=True):
    settings = dict(duration=.3, alpha=.18, beta=risk, constant=-.06,
                    value_bounds=(-1., 2.))
    memo = {}

    def solve(budget, left, right):
        key = (budget, left, right)
        if key in memo:
            return memo[key]
        spent = 2 - budget
        terminal = (.5 * (left + right) + .2 * left * right
                    - .1 * (left - right) ** 2 - .03 * spent)
        plans, actions = [terminal], [("stop", terminal, 0.)]
        if budget:
            for action, points in (("a", (.08, .45, .92)),
                                   ("b", (.04, .28, .68, .98))):
                slope = np.linspace(-1., 1., len(points))
                logits = slope * (tilt + left - right)
                children = [solve(budget - 1, x, right) if action == "a"
                            else solve(budget - 1, left, x) for x in points]
                child_values = [child["value"] for child in children]
                if independent:
                    value, gradient = reference(child_values, logits, settings), None
                else:
                    step = categorical_step(child_values, logits, **settings)
                    value = step.value
                    gradient = float(step.logit_gradient @ slope + step.continuation_gradient
                                     @ np.array([child["gradient"] for child in children]))
                actions.append((action, value, gradient))
                if enumerate_plans:
                    for outcomes in itertools.product(*(child["plans"] for child in children)):
                        plans.append(reference(outcomes, logits, settings))
        selected = max(actions, key=lambda item: item[1])
        if enumerate_plans:
            assert abs(selected[1] - max(plans)) < 5e-13
        ordered = sorted((item[1] for item in actions), reverse=True)
        memo[key] = dict(value=selected[1], plans=plans, action=selected[0],
                         gradient=selected[2], gap=ordered[0] - ordered[1] if len(ordered) > 1 else None)
        return memo[key]

    root = solve(2, .1, .08)
    return root, memo


def main(output):
    if output.exists():
        raise FileExistsError(output)
    cases = []
    for tilt in (-1.2, -.4, .4, 1.2):
        for risk in (0., .06, .12):
            root, states = solve_case(tilt, risk)
            epsilon = 2e-5
            plus, _ = solve_case(tilt + epsilon, risk, independent=True, enumerate_plans=False)
            minus, _ = solve_case(tilt - epsilon, risk, independent=True, enumerate_plans=False)
            numerical = (plus["value"] - minus["value"]) / (2 * epsilon)
            error = abs(numerical - root["gradient"])
            assert error < 3e-8
            cases.append(dict(tilt=tilt, risk=risk, states=len(states),
                              root_contingent_plans=len(root["plans"]), value=root["value"],
                              exhaustive_maximum=max(root["plans"]), selected=root["action"],
                              gradient=root["gradient"], independent_central_difference=numerical,
                              gradient_error=error,
                              states_and_actions=[dict(budget=k[0], left=k[1], right=k[2],
                                                       value=v["value"], action=v["action"], gap=v["gap"])
                                                  for k, v in sorted(states.items())]))
    result = dict(schema="hepta.ndu.categorical-budget-control.v1", cases=cases,
                  case_count=len(cases), contingent_plans=sum(c["root_contingent_plans"] for c in cases),
                  maximum_value_error=max(abs(c["value"] - c["exhaustive_maximum"]) for c in cases),
                  maximum_gradient_error=max(c["gradient_error"] for c in cases),
                  source={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (
                      Path(__file__), Path(__file__).with_name("recursive.py"),
                      Path(__file__).with_name("check_recursive.py"))},
                  scope="Known abstract channels, two action-budget units, deterministic observed-history policies. No natural media or model training.")
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k: result[k] for k in ("case_count", "contingent_plans", "maximum_value_error", "maximum_gradient_error")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
