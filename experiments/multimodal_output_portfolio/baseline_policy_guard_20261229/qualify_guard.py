"""Independent exact-linear policy checks; no scientific execution at import."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time
import traceback

from .guard import conservative_improvement, rational


def need(condition, label):
    if not condition:
        raise AssertionError(label)


def backup(model, state, action, values):
    c, rewards, laws = model
    return (1-c)*rewards[state][action] + c*sum(p*v for p, v in zip(laws[state][action], values))


def exact_policy_value(model, policy):
    """Independent two-by-two inverse, with exact equation residual checks."""
    c, rewards, laws = model
    matrix = [[F(int(s == t))-c*laws[s][policy[s]][t] for t in range(2)] for s in range(2)]
    rhs = [(1-c)*rewards[s][policy[s]] for s in range(2)]
    a, b = matrix[0]
    d, e = matrix[1]
    determinant = a*e-b*d
    need(determinant != 0, "singular independent system")
    values = ((rhs[0]*e-b*rhs[1])/determinant, (a*rhs[1]-d*rhs[0])/determinant)
    need(all(backup(model, s, policy[s], values) == values[s] for s in range(2)), "exact policy residual")
    return values


def check_model(model, baseline, anchor, width=F(0)):
    true_values = exact_policy_value(model, baseline)
    table = [[(max(-F(1), backup(model, s, a, anchor)-width),
               min(F(0), backup(model, s, a, anchor)+width)) for a in range(2)] for s in range(2)]
    decision = conservative_improvement(anchor, table, baseline, model[0], 1, [[0, 0], [0, 0]])
    chosen_values = exact_policy_value(model, decision.policy)
    actual_error = max(abs(v-w) for v, w in zip(true_values, anchor))
    actual_residual = max(abs(backup(model, s, baseline[s], anchor)-anchor[s]) for s in range(2))
    need(actual_error <= decision.baseline_value_error_upper, "evaluation error upper")
    need(actual_residual <= decision.baseline_residual_upper, "baseline residual upper")
    for s in range(2):
        for a in range(2):
            need(decision.lower_advantages[s][a] <= backup(model, s, a, true_values)-true_values[s], "advantage lower")
        need(chosen_values[s]-true_values[s] >= decision.selected_gain_lowers[s], "policy improvement lower")
    return dict(decision=decision.to_mapping(), baseline_values=list(map(str, true_values)),
                selected_values=list(map(str, chosen_values)), anchor=list(map(str, anchor)),
                interval_width=str(width), true_evaluation_error=str(actual_error))


def constant_case(anchor, constants, observed, errors, c=0, width=F(0), threshold=0):
    table = [[(max(-F(1), rational(x)-width), min(F(0), rational(x)+width)) for x in observed]]
    decision = conservative_improvement([anchor], table, [0], c, 1, [errors], threshold)
    truth = list(map(rational, constants))
    need(abs(truth[0]-rational(anchor)) <= decision.baseline_value_error_upper, "constant evaluation upper")
    need(all(l <= value-truth[0] for l, value in zip(decision.lower_advantages[0], truth)), "constant advantage lower")
    gain = truth[decision.policy[0]]-truth[0]
    need(gain >= decision.selected_gain_lowers[0], "constant policy lower")
    return dict(decision=decision.to_mapping(), true_gain=str(gain))


def grid_cases():
    reward_sets = [((F(-1,5), F(-1,50)), (F(-1,25), F(-1,10))),
                   ((F(-1,5), F(0)), (F(-4,5), F(-1,2))),
                   ((F(-4,5), F(-1,5)), (F(-1,10), F(-9,10))),
                   ((F(-1,2), F(-1,2)), (F(-1,2), F(-1,2)))]
    law_sets = [(((F(1), F(0)), (F(0), F(1))), ((F(0), F(1)), (F(1), F(0)))),
                (((F(3,4), F(1,4)), (F(1,4), F(3,4))), ((F(1,2), F(1,2)), (F(0), F(1))))]
    for index, (c, rewards, laws) in enumerate(itertools.product((F(1,4), F(1,2), F(3,4)), reward_sets, law_sets)):
        model = c, rewards, laws
        for baseline in ((0, 0), (1, 1)):
            exact = exact_policy_value(model, baseline)
            for label, anchor, width in (("exact", exact, F(0)), ("zero", (F(0), F(0)), F(0)),
                                         ("biased", (F(-3,5), F(-1,10)), F(1,100))):
                yield f"grid_{index}_{baseline[0]}_{label}", model, baseline, anchor, width


def named_case(name):
    laws = (((F(1), F(0)), (F(0), F(1))), ((F(0), F(1)), (F(0), F(1))))
    if name == "positive_known_model":
        model = F(1,2), ((F(-1,5), F(-1,50)), (F(-1,25), F(-1,25))), laws
        result = check_model(model, (0, 0), (F(-1,5), F(-1,25)))
        need(result["decision"]["policy"] == [1, 0], "positive replacement")
        need(F(result["decision"]["selected_gain_lowers"][0]) == F(17,100), "positive margin")
        return result
    if name == "unsafe_anchor_difference":
        model = F(1,2), ((F(-1,5), F(0)), (F(-4,5), F(-4,5))), laws
        result = check_model(model, (0, 0), (F(-3,5), F(-1,10)))
        need(result["decision"]["policy"] == [0, 0], "unsafe replacement rejected")
        result.update(naive_anchor_gain="7/20", naive_true_value_change="-1/5")
        need(backup(model, 0, 1, (F(-3,5), F(-1,10)))-backup(model, 0, 0, (F(-3,5), F(-1,10))) == F(7,20), "naive gain")
        need(exact_policy_value(model, (1, 0))[0]-exact_policy_value(model, (0, 0))[0] == F(-1,5), "naive loss")
        return result
    if name == "unsafe_omitted_model_error":
        result = constant_case(F(-1,2), (F(-1,2), F(-3,4)), (F(-1,2), F(-1,4)), (0, F(1,2)))
        need(result["decision"]["policy"] == [0], "model error rejects false gain")
        false_assumptions = conservative_improvement([F(-1,2)], [[(F(-1,2), F(-1,2)),
            (F(-1,4), F(-1,4))]], [0], 0, 1, [[0, 0]])
        need(false_assumptions.policy == (1,), "omitted model error control")
        loss = (F(-1,2), F(-3,4))[false_assumptions.policy[0]]-F(-1,2)
        need(loss == F(-1,4), "omitted error causes actual decrease")
        result.update(naive_observed_gain="1/4", naive_true_value_change=str(loss),
                      false_assumptions_decision=false_assumptions.to_mapping())
        return result
    if name == "smallest_positive_f64":
        tiny = math.ulp(0.0)
        result = constant_case(-2*tiny, (-2*tiny, -tiny), (-2*tiny, -tiny), (0, 0))
        need(result["decision"]["policy"] == [1] and F(result["true_gain"]) == F(1, 2**1074), "subnormal margin")
        return result
    if name == "conservative_contraction_rejection":
        result = constant_case(F(-1,2), (F(-1,2), F(-1,4)), (F(-1,2), F(-1,4)), (0, 0),
                               math.nextafter(1.0, 0.0), F(1, 2**53))
        need(result["decision"]["policy"] == [0], "uncertainty retains baseline")
        result["available_true_gain"] = "1/4"
        return result
    if name == "strict_threshold_equality":
        result = constant_case(F(-1,2), (F(-1,2), F(-1,4)), (F(-1,2), F(-1,4)), (0, 0), threshold=F(1,4))
        need(result["decision"]["policy"] == [0], "threshold must be strict")
        return result
    raise AssertionError("unknown named case")


def invalid_case(name):
    args = dict(anchor=[F(-1,2)], intervals=[[(F(-1,2), F(-1,2))]], baseline=[0],
                contraction_upper=F(1,2), domain_bound=1, model_errors=[[0]])
    changes = {"nonfinite_anchor": dict(anchor=[float("nan")]), "boolean_anchor": dict(anchor=[True]),
        "contraction_one": dict(contraction_upper=1), "domain_zero": dict(domain_bound=0),
        "unavailable_baseline": dict(baseline=[True]), "reversed_interval": dict(intervals=[[(0, -1)]]),
        "negative_model_error": dict(model_errors=[[-1]]), "action_shape_mismatch": dict(model_errors=[[]]),
        "anchor_outside_domain": dict(anchor=[-2]), "oversized_rational": dict(anchor=[F(-1, 2**4097)])}
    args.update(changes[name])
    try:
        conservative_improvement(**args)
    except ValueError as error:
        return dict(rejected=True, error=str(error))
    raise AssertionError("invalid input accepted")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    source = Path(__file__).parent
    names = ("__init__.py", "guard.py", "qualify_guard.py", "replay.py", "THEORY_ZH.md", "PRE_RUN_PROTOCOL.md")
    identities = {name: hashlib.sha256((source/name).read_bytes()).hexdigest() for name in names}
    rows = []
    def run(name, function):
        try:
            row = dict(name=name, passed=True, details=function())
        except Exception as error:
            row = dict(name=name, passed=False, error=repr(error), traceback=traceback.format_exc())
        rows.append(row)
        with (args.output/"CASES.partial.jsonl").open("a") as handle:
            handle.write(json.dumps(row, allow_nan=False)+"\n")
    for name, model, baseline, anchor, width in grid_cases():
        run(name, lambda: check_model(model, baseline, anchor, width))
    for name in ("positive_known_model", "unsafe_anchor_difference", "unsafe_omitted_model_error",
                 "smallest_positive_f64", "conservative_contraction_rejection", "strict_threshold_equality"):
        run(name, lambda: named_case(name))
    for name in ("nonfinite_anchor", "boolean_anchor", "contraction_one", "domain_zero", "unavailable_baseline",
                 "reversed_interval", "negative_model_error", "action_shape_mismatch", "anchor_outside_domain", "oversized_rational"):
        run(name, lambda: invalid_case(name))
    unchanged = all(hashlib.sha256((source/name).read_bytes()).hexdigest() == value for name, value in identities.items())
    result = dict(schema="hepta.baseline-guard.exact-qualification.v1", all_passed=len(rows) == 160 and all(r["passed"] for r in rows) and unchanged,
                  cases=rows, sources=identities, source_unchanged=unchanged, python=platform.python_version(),
                  elapsed_seconds=time.perf_counter()-started, training_steps=0, natural_model_calls=0)
    (args.output/"QUALIFICATION.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: result[k] for k in ("all_passed", "source_unchanged", "elapsed_seconds")}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
