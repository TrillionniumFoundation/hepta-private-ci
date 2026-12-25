"""Finite dynamic-portfolio checks; no natural data or model calls."""
import hashlib
import itertools
import json
import math
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from time import perf_counter

COST_FACTOR = F(5, 4)
ROOT = (3, -1, -1)  # shared steps remaining, text status, audio status


def actions(state):
    budget, *quality = state
    result = ["stop"] if min(quality) >= 0 else []
    if budget:
        for index, channel in enumerate(("text", "audio")):
            if quality[index] == 1:
                continue
            missing_after = sum(v == -1 for v in quality) - (quality[index] == -1)
            if budget - 1 >= missing_after:
                result.append(("generate_" if quality[index] == -1 else "refine_") + channel)
    if not result:
        raise ValueError("infeasible state")
    return tuple(result)


def power(state):
    good = sum(value == 1 for value in state[1:])
    return good + (good == 2)


def terminal(state):
    if min(state[1:]) < 0:
        raise ValueError("cannot emit a missing required channel")
    return F(1, 2 ** power(state))


def kernel(state, action):
    if action not in actions(state) or action == "stop":
        raise ValueError("invalid generation action")
    budget, text, audio = state
    if action == "generate_text":
        probability = F(1, 4) if audio == 1 else F(3, 4)
    elif action == "generate_audio":
        probability = F(7, 10) if text == -1 else (F(1, 4) if text == 1 else F(3, 4))
    elif action == "refine_text":
        probability = F(1, 2)
    else:
        probability = F(1, 10) if text == 1 else F(4, 5)
    index = 1 if action.endswith("text") else 2
    successors = []
    for quality, mass in ((1, probability), (0, 1 - probability)):
        changed = list(state)
        changed[0], changed[index] = budget - 1, quality
        successors.append((mass, tuple(changed)))
    return tuple(successors)


@lru_cache(None)
def optimal(state):
    choices = {}
    for action in actions(state):
        choices[action] = terminal(state) if action == "stop" else COST_FACTOR * sum(
            p * optimal(next_state)[0] for p, next_state in kernel(state, action))
    selected = min(choices, key=choices.get)
    return choices[selected], selected


@lru_cache(None)
def all_plan_values(state):
    """Full contingent-plan enumeration, independently of Bellman minima."""
    values = []
    for action in actions(state):
        if action == "stop":
            values.append(terminal(state))
        else:
            branches = kernel(state, action)
            for continuation in itertools.product(*(all_plan_values(s) for _, s in branches)):
                values.append(COST_FACTOR * sum(p * w for (p, _), w in zip(branches, continuation)))
    return tuple(values)


def greedy(state):
    def local_factor(action):
        if action == "stop":
            return F(1)
        return COST_FACTOR * sum(p * F(2) ** (power(state) - power(s)) for p, s in kernel(state, action))
    return min(actions(state), key=local_factor)


def evaluate_policy(state, selector):
    action = selector(state)
    if action == "stop":
        return terminal(state), F(0)
    next_values = [(p, evaluate_policy(s, selector)) for p, s in kernel(state, action)]
    return COST_FACTOR * sum(p * w for p, (w, _) in next_values), 1 + sum(p * n for p, (_, n) in next_values)


def ce(values, probabilities=None, rho=1.0):
    probabilities = probabilities or [1 / len(values)] * len(values)
    return -math.log(sum(p * math.exp(-rho * v) for p, v in zip(probabilities, values))) / rho


def recursion_examples():
    text, hedge, cost = [-1., 1.], [1., -1.], .2
    correct_hedge = ce([a + b - cost for a, b in zip(text, hedge)])
    correct_plain, wrong_hedge = ce(text), ce(text) + ce(hedge) - cost
    assert correct_hedge > correct_plain > wrong_hedge
    continuation = [max(0., -z - cost) for z in text]
    dynamic, selected = ce([z + v for z, v in zip(text, continuation)]), ce([-.2, 1.])
    assert abs(dynamic - selected) < 1e-14
    discount, safe, risky = .5, .6, [0., 2.]
    proper_risky, reset_risky = ce(risky, rho=discount), ce(risky)
    initial_risky = ce([discount * r for r in risky])
    assert proper_risky > safe > reset_risky
    assert abs(initial_risky - discount * proper_risky) < 1e-14
    return {
        "correlated_rewards": {"correct_fixed_hedge_ce": correct_hedge, "plain_ce": correct_plain,
                               "incorrect_sum_of_marginal_ce": wrong_hedge,
                               "adapted_policy_nested_ce": dynamic, "same_policy_path_ce": selected},
        "discount_risk_clock": {"discount": discount, "time_one_correct_risk": discount,
                                "time_one_safe_ce": safe, "time_one_correct_risky_ce": proper_risky,
                                "time_one_reset_risky_ce": reset_risky, "time_zero_risky_ce": initial_risky,
                                "correct_choice": "risky", "constant_risk_replanning_choice": "safe"},
    }


def reachable_states(root):
    seen, frontier = {root}, [root]
    while frontier:
        state = frontier.pop()
        for action in actions(state):
            if action != "stop":
                for _, successor in kernel(state, action):
                    if successor not in seen:
                        seen.add(successor)
                        frontier.append(successor)
    return seen


def dynamic_partition_gradient(theta):
    """Soft policy and locally conditioned kernels on the same shared-budget DAG."""
    @lru_cache(None)
    def local(state):
        menu = actions(state)
        features = [float(action.endswith("text")) for action in menu]
        policy_weights = [math.exp(theta[3] * feature) for feature in features]
        policy_total = sum(policy_weights)
        policy = [weight / policy_total for weight in policy_weights]
        mean_feature = sum(prob * feature for prob, feature in zip(policy, features))
        result = []
        for action, probability, feature in zip(menu, policy, features):
            actor_score = (0., 0., 0., feature - mean_feature)
            branches = []
            if action != "stop":
                original = kernel(state, action)
                success = float(original[0][0])
                channel = 0 if action.endswith("text") else 1
                weights = [success * math.exp(theta[channel]), 1 - success, math.exp(theta[2])]
                base = [weight / sum(weights) for weight in weights]
                valid = base[0] + base[1]
                conditioned = [base[0] / valid, base[1] / valid]
                raw_scores = []
                for outcome in range(2):
                    score = [0.] * 4
                    score[channel] = float(outcome == 0) - base[0]
                    score[2] = -base[2]
                    raw_scores.append(score)
                correction = [sum(prob * score[d] for prob, score in zip(conditioned, raw_scores))
                              for d in range(4)]
                for prob, (_, successor), raw in zip(conditioned, original, raw_scores):
                    adjusted = tuple(raw[d] - correction[d] for d in range(4))
                    branches.append((prob, successor, adjusted, tuple(raw)))
            result.append((action, probability, actor_score, tuple(branches)))
        return tuple(result)

    @lru_cache(None)
    def value(state):
        return sum(probability * (float(terminal(state)) if action == "stop" else
                   float(COST_FACTOR) * sum(prob * value(successor) for prob, successor, _, _ in branches))
                   for action, probability, _, branches in local(state))

    partition = value(ROOT)
    forward = defaultdict(float, {ROOT: 1.})
    scores, uncorrected_scores = [0.] * 4, [0.] * 4
    for budget in range(ROOT[0], -1, -1):
        for state in [s for s in forward if s[0] == budget]:
            prefix = forward[state]
            for action, probability, actor_score, branches in local(state):
                if action == "stop":
                    occupation = prefix * probability * float(terminal(state)) / partition
                    for d in range(4):
                        scores[d] += occupation * actor_score[d]
                        uncorrected_scores[d] += occupation * actor_score[d]
                else:
                    for prob, successor, adjusted, raw in branches:
                        next_prefix = prefix * probability * prob * float(COST_FACTOR)
                        occupation = next_prefix * value(successor) / partition
                        forward[successor] += next_prefix
                        for d in range(4):
                            scores[d] += occupation * (actor_score[d] + adjusted[d])
                            uncorrected_scores[d] += occupation * (actor_score[d] + raw[d])
    return -math.log(partition), [-s for s in scores], [-s for s in uncorrected_scores]


def main():
    started = perf_counter()
    plans = all_plan_values(ROOT)
    optimum, first_action = optimal(ROOT)
    evaluated, optimal_calls = evaluate_policy(ROOT, lambda state: optimal(state)[1])
    greedy_value, greedy_calls = evaluate_policy(ROOT, greedy)
    assert optimum == min(plans) == evaluated
    assert optimum < greedy_value and first_action != greedy(ROOT)
    theta = [.2, -.3, .4, .1]
    objective, gradient, wrong_gradient = dynamic_partition_gradient(theta)
    numerical = []
    step = 1e-5
    for coordinate in range(len(theta)):
        plus, minus = theta.copy(), theta.copy()
        plus[coordinate] += step
        minus[coordinate] -= step
        numerical.append((dynamic_partition_gradient(plus)[0] - dynamic_partition_gradient(minus)[0]) / (2 * step))
    error = max(abs(a - b) for a, b in zip(gradient, numerical))
    assert error < 1e-8
    assert abs(gradient[2]) < 1e-14 and abs(numerical[2]) < 1e-9 and abs(wrong_gradient[2]) > .1
    results = {
        "scope": "Synthetic finite Markov states and known rational transitions; no model call or natural-data access.",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "assumptions": {"rho": 1, "shared_budget": 3, "per_action_cost": math.log(float(COST_FACTOR)),
                        "required_channels": ["text", "audio"], "public_quality": "synthetic observable 0 or 1",
                        "terminal_reward": "log(2) times (good_channels + indicator(both_good))"},
        "exhaustive_dynamic_programming": {
            "complete_contingent_plans": len(plans), "distinct_plan_values": len(set(plans)),
            "reachable_states": len(reachable_states(ROOT)), "optimal_exponential_value": str(optimum),
            "enumeration_minimum": str(min(plans)), "greedy_exponential_value": str(greedy_value),
            "optimal_ce": -math.log(float(optimum)), "greedy_ce": -math.log(float(greedy_value)),
            "optimal_first_action": first_action, "greedy_first_action": greedy(ROOT),
            "optimal_expected_generation_actions": str(optimal_calls), "greedy_expected_generation_actions": str(greedy_calls),
            "optimal_policy": [{"state": state, "action": optimal(state)[1], "exponential_value": str(optimal(state)[0])}
                               for state in sorted(reachable_states(ROOT), reverse=True)]},
        "recursion_counterexamples": recursion_examples(),
        "occupied_conditional_gradient": {"theta": theta, "objective_ce": objective,
            "analytic_gradient": gradient, "central_difference_gradient": numerical,
            "max_absolute_error": error, "omitting_local_partition_correction": wrong_gradient,
            "invalid_mass_parameter_correct_gradient": gradient[2],
            "invalid_mass_parameter_omitted_correction": wrong_gradient[2]},
        "elapsed_seconds": perf_counter() - started,
    }
    destination = Path(__file__).with_name("dynamic_portfolio_checks.json")
    destination.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(destination), "contingent_plans": len(plans),
                     "optimal_ce": results["exhaustive_dynamic_programming"]["optimal_ce"],
                     "greedy_ce": results["exhaustive_dynamic_programming"]["greedy_ce"],
                     "gradient_max_error": error, "elapsed_seconds": results["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
