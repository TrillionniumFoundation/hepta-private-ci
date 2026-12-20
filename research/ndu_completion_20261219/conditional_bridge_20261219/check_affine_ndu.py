"""Finite affine-NDU joint-kernel, full-gradient and preference-change checks.

Only artificial finite states are used. No model weights, natural media, task
labels or network calls. Results are written to an explicit fresh output path.
"""
import argparse
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import itertools
import json
import math
from pathlib import Path
from time import perf_counter
import numpy as np


@dataclass(frozen=True, order=True)
class State:
    k: int
    clock: int
    budget: int
    preference: int
    text: int
    image: int


ROOT = State(0, 0, 5, 0, -1, -1)
HORIZON, DEADLINE, DIM = 2, 4, 7
NAMES = ["actor_modality", "actor_formation", "generator_text", "generator_image",
         "shared_encoder_feature", "direct_terminal_probe", "discount_rate_probe"]


def actions(state, frozen=False):
    assert state.k < HORIZON
    menu = [("stop", 0)]
    if state.clock + 2 <= DEADLINE:
        for mode, quality in (("text", state.text), ("image", state.image)):
            if quality == -1:
                for formation in ((0,) if frozen else (0, 1)):
                    if 2 + formation <= state.budget:
                        menu.append((mode, formation))
    return tuple(menu)


def terminal(state, external=False):
    weight = F(1, 2) if external else F(1 + 2 * state.preference, 4)
    missing = int(state.text < 0) + int(state.image < 0)
    return (weight * max(state.text, 0) + (1 - weight) * max(state.image, 0)
            - F(missing, 5))


def pair_quality(state):
    return max(state.text, 0) * max(state.image, 0)


def outcomes(state, action):
    """Tuple: probability, next public state, local reward, beta, done, success."""
    mode, formation = action
    assert action in actions(state)
    if mode == "stop":
        return ((F(1), replace(state, k=state.k + 1), F(0), F(1), True, None),)
    p = F(3, 4) if mode == "text" else F(1, 2)
    reward = -(F(1, 20) if mode == "text" else F(1, 25)) - F(formation, 10)
    rows = []
    for success in (0, 1):
        duration = 1 if success else 2
        fields = {"k": state.k + 1, "clock": state.clock + duration,
                  "budget": state.budget - 2 - formation,
                  "preference": state.preference ^ formation, mode: success}
        successor = replace(state, **fields)
        assert successor.budget >= 0 and successor.clock <= DEADLINE
        rows.append((p if success else 1 - p, successor, reward, F(1, 2)**duration,
                     successor.k == HORIZON, success))
    assert sum(row[0] for row in rows) == 1
    return tuple(rows)


def exact_bellman(external=False, frozen=False):
    choices = {}
    @lru_cache(None)
    def value(state):
        rows = []
        for action in actions(state, frozen):
            q = sum(p * (r + beta * (terminal(ns, external) if done else value(ns)))
                    for p, ns, r, beta, done, _ in outcomes(state, action))
            rows.append((q, action))
        best = max(q for q, _ in rows)
        choices[state] = next(action for q, action in rows if q == best)
        return best
    return value(ROOT), choices


@lru_cache(None)
def exact_plans(state):
    """Enumerate every full contingent plan, using independent path arithmetic."""
    plans = []
    for action in actions(state):
        branches = outcomes(state, action)
        continuations = []
        for _, ns, _, _, done, _ in branches:
            continuations.append(((terminal(ns), terminal(ns, True), ("terminal",)),)
                                 if done else exact_plans(ns))
        for choices in itertools.product(*continuations):
            inside = sum(p * (r + beta * child[0])
                         for (p, _, r, beta, _, _), child in zip(branches, choices))
            outside = sum(p * (r + beta * child[1])
                          for (p, _, r, beta, _, _), child in zip(branches, choices))
            plans.append((inside, outside, (action, tuple(child[2] for child in choices))))
    return tuple(plans)


def actor(theta, state):
    menu = actions(state)
    features = []
    for mode, formation in menu:
        direction = int(mode == "text") - int(mode == "image")
        row = np.zeros(DIM)
        row[0], row[1] = direction, formation
        row[4] = direction * (2 * float(F(1 + 2 * state.preference, 4)) - 1)
        features.append(row)
    features = np.array(features)
    logits = features @ theta
    probabilities = np.exp(logits - logits.max())
    probabilities /= probabilities.sum()
    scores = features - probabilities @ features
    assert np.linalg.norm(probabilities @ scores) < 1e-14
    return [(action, float(p), score) for action, p, score in zip(menu, probabilities, scores)]


def kernel(theta, state, action):
    mode = action[0]
    if mode == "stop":
        p, ns, r, beta, done, success = outcomes(state, action)[0]
        return [(float(p), ns, float(r), float(beta), done, np.zeros(DIM))]
    index, base, enc = (2, .75, 1 / 3) if mode == "text" else (3, .5, -1 / 4)
    z = math.log(base / (1 - base)) + theta[index] + enc * theta[4]
    probability = 1 / (1 + math.exp(-z))
    rows = []
    for _, ns, r, beta, done, success in outcomes(state, action):
        score = np.zeros(DIM)
        score[index], score[4] = success - probability, enc * (success - probability)
        beta_real = float(beta) * math.exp(-theta[6] * (ns.clock - state.clock))
        rows.append((probability if success else 1 - probability, ns, float(r), beta_real, done, score))
    assert np.linalg.norm(sum(p * score for p, _, _, _, _, score in rows)) < 1e-14
    return rows


def float_terminal(theta, state):
    return float(terminal(state)) + theta[5] * pair_quality(state)


def value_function(theta):
    @lru_cache(None)
    def value(state):
        return sum(pa * sum(p * (r + beta * (float_terminal(theta, ns) if done else value(ns)))
                           for p, ns, r, beta, done, _ in kernel(theta, state, action))
                   for action, pa, _ in actor(theta, state))
    return value


def complete_paths(theta):
    paths = []
    def walk(state, mass, discount, paid_return, score_actor, score_kernel, direct, history):
        for action, pa, sa in actor(theta, state):
            for p, ns, r, beta, done, sk in kernel(theta, state, action):
                new_mass, new_discount = mass * pa * p, discount * beta
                new_return = paid_return + discount * r
                new_direct = direct.copy()
                new_direct[6] -= state.clock * discount * r
                new_sa, new_sk = score_actor + sa, score_kernel + sk
                new_history = history + [(state, action, ns)]
                if done:
                    end = float_terminal(theta, ns)
                    new_return += new_discount * end
                    new_direct[5] += new_discount * pair_quality(ns)
                    new_direct[6] -= ns.clock * new_discount * end
                    paths.append((new_mass, new_return, new_sa, new_sk, new_direct, new_history))
                else:
                    walk(ns, new_mass, new_discount, new_return, new_sa, new_sk, new_direct, new_history)
    walk(ROOT, 1., 1., 0., np.zeros(DIM), np.zeros(DIM), np.zeros(DIM), [])
    assert abs(sum(row[0] for row in paths) - 1) < 1e-13
    return paths


def occupancy_gradient(theta):
    value = value_function(theta)
    occupation = {ROOT: 1.}
    components = [np.zeros(DIM) for _ in range(3)]
    for layer in range(HORIZON):
        for state, weight in list(occupation.items()):
            if state.k != layer:
                continue
            for action, pa, sa in actor(theta, state):
                rows = kernel(theta, state, action)
                q = sum(p * (r + beta * (float_terminal(theta, ns) if done else value(ns)))
                        for p, ns, r, beta, done, _ in rows)
                components[0] += weight * pa * q * sa
                for p, ns, r, beta, done, sk in rows:
                    continuation = float_terminal(theta, ns) if done else value(ns)
                    edge_value = r + beta * continuation
                    components[1] += weight * pa * p * edge_value * sk
                    direct = np.zeros(DIM)
                    if done:
                        direct[5] = beta * pair_quality(ns)
                    direct[6] = -(ns.clock - state.clock) * beta * continuation
                    components[2] += weight * pa * p * direct
                    if not done:
                        occupation[ns] = occupation.get(ns, 0.) + weight * pa * p * beta
    return value(ROOT), sum(components), components, occupation


def relabeling_counterexample():
    policies = []
    for preference in (0, 1):
        for good in (0, 1):
            physical_fee, formation_fee = F(good, 4), F(preference, 10)
            inside = F(good) + (1 - good) * preference - physical_fee - formation_fee
            outside = F(good) - physical_fee - formation_fee
            policies.append({"preference": preference, "good_output": good,
                             "inside": inside, "outside": outside})
    frozen = max((p for p in policies if p["preference"] == 0), key=lambda p: p["inside"])
    full = max(policies, key=lambda p: p["inside"])
    assert frozen["inside"] == frozen["outside"] == F(3, 4)
    assert full["inside"] == F(9, 10) and full["outside"] == F(-1, 10)
    floor, feasible = F(1, 2), []
    for i, p in enumerate(policies):
        if p["outside"] >= floor:
            feasible.append((p["inside"], p["outside"], ((i, F(1)),)))
    for i, j in itertools.combinations(range(len(policies)), 2):
        a, b = policies[i], policies[j]
        if a["outside"] == b["outside"]:
            continue
        mix = (floor - b["outside"]) / (a["outside"] - b["outside"])
        if 0 <= mix <= 1:
            feasible.append((mix*a["inside"] + (1-mix)*b["inside"], floor, ((i,mix),(j,1-mix))))
    best = max(feasible, key=lambda p:p[0])
    assert best[0] == F(27, 34) and best[1] == floor
    eta = F(3, 17)
    dual = max(p["inside"] + eta * (p["outside"] - floor) for p in policies)
    assert dual == best[0]
    return {"policies": [{**p, "inside": str(p["inside"]), "outside": str(p["outside"])} for p in policies],
            "frozen_internal_and_external": str(frozen["inside"]),
            "full_internal": str(full["inside"]), "full_external": str(full["outside"]),
            "external_floor": str(floor), "constrained_internal_optimum": str(best[0]),
            "constrained_external_value": str(best[1]),
            "optimal_mixture": [{"policy_index": i, "probability": str(p)} for i,p in best[2]],
            "dual_multiplier": str(eta), "matching_dual_value": str(dual)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh output path to retain each execution observation")
    started = perf_counter()
    optimum, choices = exact_bellman()
    plans = exact_plans(ROOT)
    assert optimum == max(p[0] for p in plans)
    external, _ = exact_bellman(external=True)
    external_frozen, _ = exact_bellman(external=True, frozen=True)
    assert external == external_frozen == max(p[1] for p in plans)
    uniform_gap = F(1, 4)
    assert all(abs(p[0]-p[1]) <= uniform_gap for p in plans)
    for left, right in itertools.product(plans, repeat=2):
        assert left[1]-right[1] >= left[0]-right[0]-2*uniform_gap
    actual_evaluation_gap = max(abs(p[0]-p[1]) for p in plans)
    true_joint = (F(1, 2)*F(1, 2)*1 + F(1, 2)*F(1, 4)*0)
    wrong_product = (F(1, 2)*F(1, 2) + F(1, 2)*F(1, 4))*F(1, 2)
    assert true_joint == F(1, 4) and wrong_product == F(3, 16)
    theta = np.array([.23, -.31, .17, -.09, .12, .04, .03])
    paths = complete_paths(theta)
    path_value = sum(p * ret for p,ret,*_ in paths)
    path_actor = sum(p * ret * sa for p,ret,sa,sk,direct,history in paths)
    path_kernel = sum(p * ret * sk for p,ret,sa,sk,direct,history in paths)
    path_direct = sum(p * direct for p,ret,sa,sk,direct,history in paths)
    path_gradient = path_actor + path_kernel + path_direct
    local_value, local_gradient, components, occupation = occupancy_gradient(theta)
    assert abs(path_value-local_value) < 1e-13
    assert np.max(np.abs(path_gradient-local_gradient)) < 1e-13
    differences = []
    for i in range(DIM):
        direction = np.eye(DIM)[i] * 1e-5
        differences.append((value_function(theta+direction)(ROOT)-value_function(theta-direction)(ROOT))/2e-5)
    fd_error = float(np.max(np.abs(path_gradient-differences)))
    assert fd_error < 1e-9
    assert np.max(np.abs(path_kernel)) > 1e-5
    assert abs(path_kernel[4]) > 1e-5
    assert np.max(np.abs(path_direct)) > 1e-5
    all_histories = [history for *_,history in paths]
    assert max(len(h) for h in all_histories) == HORIZON
    assert all(ns.budget >= 0 and ns.clock <= DEADLINE for h in all_histories for _,_,ns in h)
    result = {
        "scope": "Artificial finite two-channel outputs with public binary outcomes; no natural media, targets, model weights or cloud execution.",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "finite_joint_model": {"horizon": HORIZON, "clock_deadline": DEADLINE, "initial_resource_budget": ROOT.budget,
            "preference_text_weights": ["1/4", "3/4"], "formation_action": "hold or flip before generation outcome",
            "generator_success_probabilities": {"text":"3/4","image":"1/2"},
            "duration": "success=1, failure=2, jointly drawn with outcome",
            "resource_debit": "2 per generation plus 1 for preference flip",
            "immediate_utility_fees": {"text":"1/20","image":"1/25","flip":"1/10"},
            "discount_rate": "log(2)", "all_actions_include_stop": True,
            "stop_locks_payload_preference_and_costs": True,
            "contingent_plans_enumerated": len(plans), "internal_optimum": str(optimum),
            "root_optimal_action": list(choices[ROOT]), "external_optimum": str(external),
            "external_optimum_formation_frozen": str(external_frozen),
            "every_plan_budget_clock_and_finite_stop_checked": True,
            "external_policy_comparison_pairs": len(plans)**2,
            "uniform_value_calibration_bound": str(uniform_gap),
            "actual_maximum_inside_outside_value_gap": str(actual_evaluation_gap)},
        "joint_duration_counterexample": {"correct_E_beta_terminal": str(true_joint),
            "incorrect_E_beta_times_E_terminal": str(wrong_product)},
        "complete_gradient": {"parameter_order": NAMES, "parameters": theta.tolist(), "path_count": len(paths),
            "discounted_active_state_count": len(occupation), "path_value": path_value, "Bellman_value": local_value,
            "full_path_gradient": path_gradient.tolist(), "discounted_occupancy_gradient": local_gradient.tolist(),
            "central_difference": differences, "maximum_central_difference_error": fd_error,
            "actor_score_component": path_actor.tolist(), "joint_kernel_score_component": path_kernel.tolist(),
            "direct_reward_and_discount_component": path_direct.tolist(),
            "omitting_generator_maximum_error": float(np.max(np.abs(path_kernel))),
            "omitting_generator_encoder_chain_error": float(abs(path_kernel[4])),
            "omitting_direct_terms_maximum_error": float(np.max(np.abs(path_direct))),
            "direct_utility_and_discount_parameters_are_calculus_probes_not_proposed_training_knobs": True},
        "endogenous_valuation_counterexample": relabeling_counterexample(),
        "elapsed_seconds": perf_counter()-started}
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(args.output),"contingent_plans":len(plans),
        "internal_optimum":str(optimum),"root_action":choices[ROOT],"gradient_error":fd_error,
        "paths":len(paths),"elapsed_seconds":result["elapsed_seconds"]},indent=2))


if __name__ == "__main__":
    main()
