"""Relative-adjoint and support checks on the unchanged v1 finite model.

No new neural law, data, random draw, training, or provider call is introduced.
The v1 source and original result stay byte-exact dependencies.
"""

from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path

import finite_horizon_recursive_actor_adjoint_reference as base


SOURCE_V1 = "c1562f43b4cc944f349eca1d9e4850afa78485e3793ed30015dafd247ff2b922"
RESULT_V1 = "379824249fbe91a1434716612fe97e5284f10e0cfa916e7342b35962b8e30b21"
F, ZERO = base.F, base.ZERO


def relative_adjoint(records):
    initial = base.INITIAL
    root_value = records[initial]["value"].value
    absolute, relative = defaultdict(F), defaultdict(F)
    absolute[initial] = relative[initial] = F(1)
    log_gradient, actor_log_gradient, absorption = ZERO, F(0), F(0)
    rows, masses, maximum_kappa = [], defaultdict(F), F(0)
    for state in sorted(records):
        row = records[state]
        value, eta = row["value"].value, relative[state]
        assert eta == absolute[state] * value / root_value and eta >= 0
        masses[state[0]] += eta
        if row["kind"] != "continue":
            absorption += eta
            log_gradient = base.add(log_gradient, base.scale(eta / value, row["value"].grad))
            rows.append({"state": state, "kind": row["kind"], "eta": eta,
                         "absolute_adjoint": absolute[state], "absorbed_mass": eta})
            continue
        q, beta, instant = row["q"].value, row["beta"].value, row["instant"].value
        kappa = beta / (q * value)
        assert kappa == 1 - instant / value and 0 <= kappa <= 1
        maximum_kappa = max(maximum_kappa, kappa)
        tilted_sum, score_gradient, edges = F(0), ZERO, []
        for following, joint, action in row["edges"]:
            following_value = records[following]["value"].value
            tilted = joint.value / (q * following_value)
            assert joint.value > 0 and tilted > 0
            tilted_sum += tilted
            relative[following] += eta * kappa * tilted
            absolute[following] += absolute[state] * beta * joint.value / (q**2 * following_value**2)
            score_gradient = base.add(score_gradient, base.scale(1 / (q * following_value), joint.grad))
            actor_log_gradient -= eta * kappa * tilted * joint.grad[1] / joint.value
            edges.append({"action": action, "following": following, "tilted_probability": tilted,
                          "physical_probability": joint.value, "relative_mass_transmitted": eta * kappa * tilted})
        assert tilted_sum == 1
        instant_absorption = eta * instant / value
        absorption += instant_absorption
        local = base.add(base.scale(eta / value, row["instant"].grad),
                         base.scale(eta / (q * value), row["beta"].grad))
        local = base.add(local, base.scale(-eta * kappa, score_gradient))
        log_gradient = base.add(log_gradient, local)
        rows.append({"state": state, "kind": "continue", "eta": eta,
                     "absolute_adjoint": absolute[state], "kappa": kappa,
                     "instant_absorbed_mass": instant_absorption, "tilted_kernel_sum": tilted_sum,
                     "edges": edges})
    assert absorption == 1
    expected = base.scale(1 / root_value, records[initial]["value"].grad)
    assert log_gradient == expected and actor_log_gradient == expected[1]
    for t in range(base.HORIZON + 1):
        assert 0 <= masses[t] <= maximum_kappa**t
        if t < base.HORIZON:
            assert masses[t + 1] <= maximum_kappa * masses[t]
    return {"rows": rows, "stage_subprobability_mass": dict(masses),
            "maximum_kappa": maximum_kappa, "total_instant_and_boundary_absorption": absorption,
            "log_gradient_from_relative_adjoint": log_gradient,
            "log_gradient_from_forward_Dual": expected,
            "actor_log_gradient_from_tilted_score": actor_log_gradient,
            "positive_joint_support_checked": True}


def support_and_killing_boundaries():
    probability = base.Dual(F(0), base.basis(1))
    q = (1 - probability) + probability / 2
    value = F(1, 2) + F(1, 2) / q
    naive_q_gradient = F(-1)  # only the observed action has log derivative -1
    naive_value_gradient = -F(1, 2) * naive_q_gradient
    baseline_naive_q_gradient = -F(1, 4)  # subtract 3/4 although E[score] != 0
    assert q.grad[1] == -F(1, 2) and value.grad[1] == F(1, 4)
    assert naive_value_gradient == F(1, 2) != value.grad[1]
    assert baseline_naive_q_gradient != q.grad[1]
    theta = base.Dual(F(0), base.basis(1))
    squared_probability = theta * theta
    square_q = 1 - squared_probability / 2
    assert square_q.grad == ZERO and squared_probability.grad == ZERO
    boundary_rows = []
    for instant, beta in ((F(0), F(1, 2)), (F(1), F(0)), (F(1, 2), F(1, 2))):
        q0 = F(3, 4)
        utility = instant + beta / q0
        kappa = beta / (q0 * utility)
        assert kappa == 1 - instant / utility
        boundary_rows.append({"instant": instant, "beta": beta, "q": q0, "utility": utility,
                              "kappa": kappa, "instant_absorption": instant / utility})
    assert boundary_rows[0]["kappa"] == 1  # beta<1 alone does not contract log values
    assert boundary_rows[1]["kappa"] == 0
    return {"one_sided_zero_probability_counterexample": {
        "true_q_derivative": q.grad[1], "sampled_positive_atom_only_q_derivative": naive_q_gradient,
        "true_utility_derivative": value.grad[1], "naive_utility_derivative": naive_value_gradient,
        "positive_atom_only_score_mean": F(-1), "illegal_baseline_q_derivative": baseline_naive_q_gradient},
        "zero_mass_zero_tangent_valid_case": {"probability": squared_probability, "q": square_q},
        "killing_boundaries": boundary_rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source_path = Path(base.__file__)
    result_path = source_path.with_name("finite_horizon_recursive_actor_adjoint_results.json")
    source_before, result_before = source_path.read_bytes(), result_path.read_bytes()
    assert hashlib.sha256(source_before).hexdigest() == SOURCE_V1
    assert hashlib.sha256(result_before).hexdigest() == RESULT_V1
    actor_value, actor_graph = base.evaluate()
    optimum, policy, audit = base.bellman()
    frozen, optimal_graph = base.evaluate(policy)
    assert frozen == optimum and all(len(row["active_actions"]) == 1 for row in audit.values())
    result = {"schema": "hepta.finite-horizon-recursive.relative-adjoint-reference.v2", "status": "passed",
              "v1_source_sha256": SOURCE_V1, "v1_original_result_sha256": RESULT_V1,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "fixed_actor_value": actor_value, "unique_optimal_value": optimum,
              "fixed_actor_relative_adjoint": relative_adjoint(actor_graph),
              "fixed_unique_optimal_policy_relative_adjoint": relative_adjoint(optimal_graph),
              "support_and_killing_boundaries": support_and_killing_boundaries(),
              "uses_unchanged_v1_finite_model": True, "common_positive_support_is_an_explicit_hypothesis": True,
              "neural_calls": 0, "random_draws": 0, "optimizer_updates": 0, "formal_TRAIN_DEV_TEST": False,
              "critic_C1_or_native_kernel_score_moment_bound_claimed": False}
    assert source_path.read_bytes() == source_before and result_path.read_bytes() == result_before
    path = Path(args.output)
    with path.open("x") as stream:
        json.dump(base.exact.encode(result), stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": "passed", "source_sha256": result["source_sha256"],
                      "result_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "v1_source_and_result_unchanged": True, "neural_calls": 0, "random_draws": 0,
                      "optimizer_updates": 0}))


if __name__ == "__main__":
    main()
