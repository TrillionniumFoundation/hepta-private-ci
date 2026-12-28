"""Exact finite path-law transfer checks; no learned uncertainty guarantee.

Three stages, two hidden states, partial observations and a common pathwise
budget. Every policy is complete even on histories absent from the model.
The oracle enumerates physical paths, never normalized or risk beliefs.
"""

import argparse
from fractions import Fraction
from itertools import product
import hashlib
import json
from math import log2
from pathlib import Path


F = Fraction
HORIZON = 3
TERMINAL_RESERVE = 1
BUDGET = 2
PAYOFF_RANGE = 3


def blend(base, other, rate):
    result = {}
    for law, weight in ((base, 1 - rate), (other, rate)):
        for atom, probability in law.items():
            result[atom] = result.get(atom, F(0)) + weight * probability
    return {atom: probability for atom, probability in result.items() if probability}


def models():
    """Atoms are (net reward, hidden successor, visible observation)."""
    nominal, actual = {}, {}
    rates = (F(1, 32), F(1, 64), F(1, 64))
    for stage, state, action in product(range(HORIZON), range(2), range(2)):
        if stage == 0:
            atom = (state, state, 0)
            alternative = (state, state, state)
        elif stage == 1:
            atom = (int(action == state), state, state)
            alternative = (int(action == state), 1 - state, 1 - state)
        else:
            atom = (int(action == state), state, 0)
            alternative = (int(action != state), state, 0)
        key = stage, state, action
        nominal[key] = {atom: F(1)}
        actual[key] = blend(nominal[key], {alternative: F(1)}, rates[stage])
    for kernel in (nominal, actual):
        for law in kernel.values():
            assert sum(law.values(), F(0)) == 1
            assert all(probability > 0 for probability in law.values())
            assert all(all(value in (0, 1) for value in atom) for atom in law)
    return nominal, actual


def complete_policies(stage=0, remaining=BUDGET):
    if stage == HORIZON:
        return [None] if remaining >= TERMINAL_RESERVE else []
    result = []
    for action in ((0,) if stage == 0 else (0, 1)):
        if action + TERMINAL_RESERVE > remaining:
            continue
        suffixes = complete_policies(stage + 1, remaining - action)
        for children in product(suffixes, repeat=2):
            result.append((action, children))
    return result


def worst_cost(policy):
    if policy is None:
        return TERMINAL_RESERVE
    action, children = policy
    return action + max(worst_cost(child) for child in children)


def path_law(kernel, prior, policy):
    law = {}

    def visit(stage, state, node, probability, path):
        if stage == HORIZON:
            assert node is None
            law[path] = law.get(path, F(0)) + probability
            return
        assert node is not None, "Policy is undefined on a reachable history"
        action, children = node
        for (reward, successor, observation), mass in kernel[stage, state, action].items():
            step = (action, reward, successor, observation)
            visit(stage + 1, successor, children[observation], probability * mass, path + (step,))

    for state, probability in prior.items():
        visit(0, state, policy, probability, (state,))
    assert sum(law.values(), F(0)) == 1
    return law


def total_reward(path):
    return sum(step[1] for step in path[1:])


def moment(law, evaluator_bonus_ratio=F(1)):
    # A separate evaluator may add b=log2(ratio) for choosing B at stage 1.
    # The joint kernel's reward coordinate is unchanged by this evaluator.
    return sum((mass * F(1, 2) ** total_reward(path)
                / (evaluator_bonus_ratio if path[2][0] == 1 else 1)
                for path, mass in law.items()), F(0))


def tv(left, right):
    return sum((abs(left.get(key, F(0)) - right.get(key, F(0)))
                for key in left.keys() | right.keys()), F(0)) / 2


def symmetric_ratio(left, right):
    return max(left / right, right / left)


def run():
    nominal, actual = models()
    nominal_prior, actual_prior = {0: F(1, 2), 1: F(1, 2)}, {0: F(31, 64), 1: F(33, 64)}
    delta_initial = tv(actual_prior, nominal_prior)
    epsilon = [max(tv(actual[stage, state, action], nominal[stage, state, action])
                   for state, action in product(range(2), repeat=2))
               for stage in range(HORIZON)]
    matched_probability = 1 - delta_initial
    for error in epsilon:
        matched_probability *= 1 - error
    delta_path_bound = 1 - matched_probability
    modulus_ratio = 1 + delta_path_bound * (2 ** PAYOFF_RANGE - 1)
    policies = complete_policies()
    assert len(policies) == 25
    assert all(worst_cost(policy) <= BUDGET for policy in policies)
    rows = []
    for policy in policies:
        p = path_law(actual, actual_prior, policy)
        q = path_law(nominal, nominal_prior, policy)
        assert all(0 <= total_reward(path) <= PAYOFF_RANGE for path in p.keys() | q.keys())
        path_tv = tv(p, q)
        true_moment, model_moment = moment(p), moment(q)
        assert path_tv <= delta_path_bound
        assert symmetric_ratio(true_moment, model_moment) <= 1 + path_tv * (2 ** PAYOFF_RANGE - 1)
        assert symmetric_ratio(true_moment, model_moment) <= modulus_ratio
        rows.append((p, q, path_tv, true_moment, model_moment))
    true_index = min(range(len(rows)), key=lambda index: rows[index][3])
    model_index = min(range(len(rows)), key=lambda index: rows[index][4])
    true_optimum = rows[true_index][3]
    model_optimum = rows[model_index][4]
    transferred_moment = rows[model_index][3]
    policy_ratio = transferred_moment / true_optimum
    policy_bound_ratio = min(F(2 ** PAYOFF_RANGE), modulus_ratio ** 2)
    assert symmetric_ratio(true_optimum, model_optimum) <= modulus_ratio
    assert 1 < policy_ratio <= policy_bound_ratio

    nominal_unseen = sum((mass for path, mass in rows[model_index][1].items()
                          if path[1][3] == 1), F(0))
    true_unseen = sum((mass for path, mass in rows[model_index][0].items()
                       if path[1][3] == 1), F(0))
    assert nominal_unseen == 0 < true_unseen
    assert policies[model_index][1][1][0] == 0
    assert policies[true_index][1][1][0] == 1

    # This extra score error is not included in the transition/reward TV error.
    # Its magnitude b=log2(7/4) is exact in exponential coordinates.
    bonus_ratio = F(7, 4)
    biased_moments = [moment(row[1], bonus_ratio) for row in rows]
    for row, biased in zip(rows, biased_moments):
        assert 1 <= row[4] / biased <= bonus_ratio
        assert symmetric_ratio(row[3], biased) <= bonus_ratio * modulus_ratio
    biased_index = min(range(len(rows)), key=lambda index: biased_moments[index])
    biased_policy_ratio = rows[biased_index][3] / true_optimum
    biased_bound_ratio = min(F(2 ** PAYOFF_RANGE), (bonus_ratio * modulus_ratio) ** 2)
    assert 1 < biased_policy_ratio <= biased_bound_ratio
    assert biased_index != model_index

    def certificate(index, bound_ratio):
        ratio = rows[index][3] / true_optimum
        return {
            "policy": policies[index],
            "true_moment_exact": str(rows[index][3]),
            "true_policy_loss_moment_ratio_exact": str(ratio),
            "policy_loss_ce_display": log2(ratio),
            "policy_loss_bound_moment_ratio_exact": str(bound_ratio),
            "policy_loss_bound_ce_display": log2(bound_ratio),
        }

    return {
        "schema": "hepta.ndu.kernel-transfer.exact-finite.v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "profile": "eta=ln(2); exact rational physical path laws; three stages; common complete history policies",
        "assumptions": {
            "declared_payoff_interval": [0, PAYOFF_RANGE],
            "action_costs": [0, 1], "terminal_reserve": TERMINAL_RESERVE, "budget": BUDGET,
            "nominal_prior": [str(nominal_prior[state]) for state in range(2)],
            "actual_prior": [str(actual_prior[state]) for state in range(2)],
            "uniform_joint_kernel_tv_exact": [str(error) for error in epsilon],
            "initial_tv_exact": str(delta_initial),
        },
        "qualification": {
            "complete_budget_legal_policies": len(policies),
            "physical_paths_enumerated": sum(len(row[0]) + len(row[1]) for row in rows),
            "fixed_policy_path_tv_checks": len(rows),
            "fixed_policy_ce_checks": len(rows),
            "separate_evaluator_bias_checks": len(rows),
            "failures": 0,
        },
        "path_tv_product_bound_exact": str(delta_path_bound),
        "max_observed_path_tv_exact": str(max(row[2] for row in rows)),
        "ce_modulus_exp2_exact": str(modulus_ratio),
        "true_optimum_moment_exact": str(true_optimum),
        "nominal_optimum_moment_exact": str(model_optimum),
        "true_optimal_policy": policies[true_index],
        "transferred_nominal_optimum": certificate(model_index, policy_bound_ratio),
        "support_loss": {
            "nominal_first_observation_one_probability": str(nominal_unseen),
            "actual_first_observation_one_probability": str(true_unseen),
            "nominal_complete_fallback_action": policies[model_index][1][1][0],
            "true_optimal_action_on_that_history": policies[true_index][1][1][0],
            "posterior_at_that_history_in_nominal_model": "undefined; must use a legal complete fallback",
        },
        "separate_evaluator_error": {
            "function": "Fhat(path)=F(path)+log2(7/4)*1{stage-1 action is B}",
            "uniform_error_bound": "log2(7/4)",
            "uniform_error_exp2_exact": str(bonus_ratio),
            "kernel_reward_laws_changed": False,
            "transferred_biased_model_optimum": certificate(biased_index, biased_bound_ratio),
        },
        "limits": [
            "The uniform kernel TV errors are exact fixture inputs, not estimates learned from finite samples.",
            "The path law comparison executes the same complete history policy in both models.",
            "No repeated-posterior error, natural-generation quality or production guarantee is asserted.",
            "All checks use Fraction; log2 is used only for displayed CE values.",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    result = run()
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["qualification"], sort_keys=True))
