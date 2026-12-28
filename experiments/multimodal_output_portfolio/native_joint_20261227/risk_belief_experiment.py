"""Reconstructed exact finite reference, with a new post-reset source identity.

The original f5437ff4 source bytes were lost in an execution-environment reset.
This implementation is independently rerun; historical counts are not reused.
All ranks, moments, costs and inequalities use Fraction. CE displays use log2.
"""

import argparse
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from itertools import product
import json
from math import log2
from pathlib import Path
import random


F = Fraction


@dataclass(frozen=True)
class Atom:
    probability: Fraction
    reward: int
    successor: int
    observation: int


@dataclass
class Model:
    states: int
    observations: int
    actions: tuple
    costs: tuple
    terminal_reserve: int
    terminal_rewards: tuple
    kernel: dict

    def validate(self):
        assert self.states > 0 and self.observations > 0 and self.actions
        assert len(self.terminal_rewards) == self.states
        assert all(type(value) is int for value in self.terminal_rewards)
        assert type(self.terminal_reserve) is int and self.terminal_reserve >= 0
        assert all(type(cost) is int and cost >= 0 for cost in self.costs)
        for stage, actions in enumerate(self.actions):
            assert actions and len(actions) == len(set(actions))
            for action in actions:
                assert 0 <= action < len(self.costs)
                for state in range(self.states):
                    rows = self.kernel[stage, state, action]
                    assert rows and sum((row.probability for row in rows), F(0)) == 1
                    assert all(isinstance(row.probability, Fraction) and row.probability > 0
                               and type(row.reward) is int
                               and 0 <= row.successor < self.states
                               and 0 <= row.observation < self.observations for row in rows)


def physical_branches(model, stage, masses, action):
    branches = [[F(0) for _ in range(model.states)] for _ in range(model.observations)]
    for state, mass in enumerate(masses):
        for atom in model.kernel[stage, state, action]:
            branches[atom.observation][atom.successor] += mass * atom.probability
    return tuple(tuple(branch) for branch in branches)


def risk_branches(model, stage, masses, action):
    branches = [[F(0) for _ in range(model.states)] for _ in range(model.observations)]
    for state, mass in enumerate(masses):
        for atom in model.kernel[stage, state, action]:
            branches[atom.observation][atom.successor] += mass * atom.probability * F(1, 2) ** atom.reward
    return tuple(tuple(branch) for branch in branches)


def canonical_policy(model, stage, budget):
    if stage == len(model.actions):
        if budget < model.terminal_reserve:
            raise ValueError("No complete budget-feasible policy")
        return None
    action = min(model.actions[stage], key=lambda candidate: (model.costs[candidate], candidate))
    child = canonical_policy(model, stage + 1, budget - model.costs[action])
    return action, tuple(child for _ in range(model.observations))


def risk_optimum(model, masses, budget, stage=0):
    assert len(masses) == model.states and all(mass >= 0 for mass in masses)
    minimum = model.terminal_reserve + sum(min(model.costs[action] for action in actions)
                                          for actions in model.actions[stage:])
    if budget < minimum:
        raise ValueError("No complete budget-feasible policy")
    if stage == len(model.actions):
        return sum((mass * F(1, 2) ** reward
                    for mass, reward in zip(masses, model.terminal_rewards)), F(0)), None
    best = None
    future_minimum = model.terminal_reserve + sum(min(model.costs[action] for action in actions)
                                                 for actions in model.actions[stage + 1:])
    for action in model.actions[stage]:
        remaining = budget - model.costs[action]
        if remaining < future_minimum:
            continue
        total, children = F(0), []
        for branch in risk_branches(model, stage, masses, action):
            if sum(branch, F(0)) == 0:
                value, child = F(0), canonical_policy(model, stage + 1, remaining)
            else:
                value, child = risk_optimum(model, branch, remaining, stage + 1)
            total += value
            children.append(child)
        candidate = total, (action, tuple(children))
        if best is None or candidate[0] < best[0]:
            best = candidate
    assert best is not None
    return best


def all_policies(model, budget, stage=0):
    # Independent feasibility algorithm: enumerate/prune complete trees, without
    # calling the DP's future minimum or canonical policy helper.
    if stage == len(model.actions):
        return [None] if budget >= model.terminal_reserve else []
    result = []
    for action in model.actions[stage]:
        remaining = budget - model.costs[action]
        if remaining < 0:
            continue
        children = all_policies(model, remaining, stage + 1)
        result.extend((action, choice) for choice in product(children, repeat=model.observations))
    return result


def hidden_path_moment(model, prior, policy, budget):
    """Physical paths only: exponentiate the accumulated reward at each leaf."""
    assert len(prior) == model.states and sum(prior, F(0)) == 1 and min(prior) >= 0
    total, paths, maximum_cost = F(0), 0, 0

    def visit(stage, state, node, probability, reward, spent):
        nonlocal total, paths, maximum_cost
        if stage == len(model.actions):
            assert node is None and spent + model.terminal_reserve <= budget
            total += probability * F(1, 2) ** (reward + model.terminal_rewards[state])
            paths += 1
            maximum_cost = max(maximum_cost, spent + model.terminal_reserve)
            return
        if node is None:
            raise ValueError("Missing action on a reachable history")
        action, children = node
        assert action in model.actions[stage] and len(children) == model.observations
        for atom in model.kernel[stage, state, action]:
            visit(stage + 1, atom.successor, children[atom.observation],
                  probability * atom.probability, reward + atom.reward,
                  spent + model.costs[action])

    for state, probability in enumerate(prior):
        if probability:
            visit(0, state, policy, probability, 0, 0)
    return total, paths, maximum_cost


def alias_model(reveal=False):
    kernel = {}
    for state in range(2):
        kernel[0, state, 0] = ((Atom(F(1), 0, state, state),) if reveal else
                               tuple(Atom(F(1, 2), 0 if state == tag else 2, state, tag)
                                     for tag in range(2)))
        for action in (1, 2):
            kernel[1, state, action] = (Atom(F(1), int(state == action - 1), state, 0),)
    model = Model(2, 2, ((0,), (1, 2)), (0, 1, 1), 1, (0, 0), kernel)
    model.validate()
    return model


def regressions():
    model, prior = alias_model(), (F(1, 2), F(1, 2))
    optimum, policy = risk_optimum(model, prior, 2)
    policies = all_policies(model, 2)
    values = [(hidden_path_moment(model, prior, tree, 2)[0], tree) for tree in policies]
    restricted = min(value for value, tree in values if tree[1][0][0] == tree[1][1][0])
    assert optimum == min(value for value, _ in values) == F(3, 8)
    assert restricted == F(15, 32) and len(policies) == 4
    ordinary_branches = physical_branches(model, 0, prior, 0)
    ordinary_beliefs = tuple(tuple(mass / sum(branch) for mass in branch)
                            for branch in ordinary_branches)
    assert ordinary_beliefs == ((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)))
    branches = risk_branches(model, 0, prior, 0)
    beliefs = [[str(mass / sum(branch)) for mass in branch] for branch in branches]
    assert beliefs == [["4/5", "1/5"], ["1/5", "4/5"]]
    assert [child[0] for child in policy[1]] == [1, 2]

    kernel = {(0, 0, 0): (Atom(F(1), 5, 0, 0),),
              (0, 0, 1): (Atom(F(1), 0, 0, 0),),
              (1, 0, 2): (Atom(F(1), 1, 0, 0),)}
    budget_model = Model(1, 1, ((0, 1), (2,)), (2, 0, 2), 1, (0,), kernel)
    budget_model.validate()
    budget_value, budget_policy = risk_optimum(budget_model, (F(1),), 3)
    budget_policies = all_policies(budget_model, 3)
    checked_budget = hidden_path_moment(budget_model, (F(1),), budget_policy, 3)
    assert len(budget_policies) == 1 and budget_policy[0] == 1 and budget_value == F(1, 2)
    assert checked_budget[0] == budget_value and checked_budget[2] == 3

    support_model = alias_model(reveal=True)
    _, approximate = risk_optimum(support_model, (F(1), F(0)), 2)
    true_value, _ = risk_optimum(support_model, prior, 2)
    transferred = hidden_path_moment(support_model, prior, approximate, 2)[0]
    assert approximate[1][1] is not None and true_value == F(1, 2) and transferred == F(3, 4)
    assert transferred / true_value <= (1 + F(1, 2) * (2 ** 1 - 1)) ** 2

    mass_model = Model(1, 2, ((0,),), (0,), 0, (0,),
                       {(0, 0, 0): (Atom(F(1, 2), 0, 0, 0), Atom(F(1, 2), 2, 0, 1))})
    mass_model.validate()
    mass_value, mass_policy = risk_optimum(mass_model, (F(1),), 0)
    assert mass_value == hidden_path_moment(mass_model, (F(1),), mass_policy, 0)[0] == F(5, 8)
    assert risk_branches(mass_model, 0, (F(1),), 0) == ((F(1, 2),), (F(1, 8),))
    return {
        "counterexample": {"ordinary_posterior_after_either_tag": [str(mass) for mass in ordinary_beliefs[0]],
            "risk_beliefs": beliefs, "optimal_actions_after_tags": [1, 2],
            "history_policy_count": len(policies), "optimum_root_moment_exact": str(optimum),
            "posterior_only_best_root_moment_exact": str(restricted),
            "optimum_root_ce": -log2(optimum), "posterior_only_root_ce": -log2(restricted),
            "root_ce_gap": log2(restricted / optimum), "moment_ratio_exact": str(restricted / optimum),
            "full_history_policy_matches_risk_belief": True, "pathwise_cost_including_reserved_decoder": 2},
        "future_budget_regression": {"complete_policy_count": len(budget_policies),
            "selected_first_action": budget_policy[0], "root_moment_exact": str(budget_value),
            "total_pathwise_cost": checked_budget[2]},
        "support_loss_regression": {"true_optimum_moment_exact": str(true_value),
            "completed_policy_true_moment_exact": str(transferred), "zero_observation_branch_completed": True},
        "mass_preservation_regression": {"raw_branch_masses_exact": ["1/2", "1/8"],
            "root_moment_exact": str(mass_value), "double_counted_observation_probability": "5/16",
            "discarded_mass": "1"},
    }


def random_model(index):
    rng = random.Random(2026122700 + index)
    horizon = 3 if index % 4 == 0 else 2
    kernel = {}
    for stage, state, action in product(range(horizon), range(2), range(2)):
        weights = [rng.randint(1, 7) for _ in range(4)]
        rows = []
        for (successor, observation), weight in zip(product(range(2), repeat=2), weights):
            rows.append(Atom(F(weight, sum(weights)), rng.choice((-1, 0, 1)), successor, observation))
        kernel[stage, state, action] = tuple(rows)
    model = Model(2, 2, ((0, 1),) * horizon, (0, 1), 1,
                  tuple(rng.choice((-1, 0, 1)) for _ in range(2)), kernel)
    model.validate()
    prior = (F(15 + index % 3, 32), F(17 - index % 3, 32))
    return model, prior, 1 + index % 3


def observed_reward_checks(model, prior):
    observed = Model(model.states, model.observations, model.actions, model.costs,
                     model.terminal_reserve, model.terminal_rewards,
                     {key: tuple(Atom(row.probability, row.observation, row.successor, row.observation)
                                 for row in rows) for key, rows in model.kernel.items()})
    count = 0

    def visit(stage, beta, alpha):
        nonlocal count
        if stage == len(observed.actions):
            return
        physical = physical_branches(observed, stage, beta, 0)
        risk = risk_branches(observed, stage, alpha, 0)
        for b, a in zip(physical, risk):
            assert tuple(value / sum(b) for value in b) == tuple(value / sum(a) for value in a)
            count += 1
            visit(stage + 1, b, a)

    visit(0, prior, prior)
    return count


def run():
    result = regressions()
    counts = {"models": 0, "enumerated_policies": 0, "enumerated_hidden_paths": 0,
              "observed_reward_belief_equalities": 0, "homogeneity_equalities": 0,
              "belief_error_policy_bounds": 0, "failures": 0}
    maximum_ratio = F(1)
    for index in range(48):
        model, prior, budget = random_model(index)
        best, policy = risk_optimum(model, prior, budget)
        policies = all_policies(model, budget)
        physical = [hidden_path_moment(model, prior, tree, budget) for tree in policies]
        assert best == min(row[0] for row in physical)
        assert hidden_path_moment(model, prior, policy, budget)[0] == best
        counts["models"] += 1
        counts["enumerated_policies"] += len(policies)
        counts["enumerated_hidden_paths"] += sum(row[1] for row in physical)
        counts["observed_reward_belief_equalities"] += observed_reward_checks(model, prior)
        scaled, _ = risk_optimum(model, tuple(F(7, 3) * value for value in prior), budget)
        assert scaled == F(7, 3) * best
        counts["homogeneity_equalities"] += 1
        approximate_prior = (F(1, 2), F(1, 2))
        approximate_value, approximate_policy = risk_optimum(model, approximate_prior, budget)
        transferred = hidden_path_moment(model, prior, approximate_policy, budget)[0]
        lower, upper = min(model.terminal_rewards), max(model.terminal_rewards)
        for stage in range(len(model.actions)):
            rewards = [row.reward for (time, _, _), rows in model.kernel.items()
                       if time == stage for row in rows]
            lower += min(rewards)
            upper += max(rewards)
        delta = sum(abs(x - y) for x, y in zip(prior, approximate_prior)) / 2
        modulus = 1 + delta * (2 ** (upper - lower) - 1)
        assert max(best / approximate_value, approximate_value / best) <= modulus
        ratio = transferred / best
        assert 1 <= ratio <= min(F(2 ** (upper - lower)), modulus ** 2)
        maximum_ratio = max(maximum_ratio, ratio)
        counts["belief_error_policy_bounds"] += 1
    return {"schema": "hepta.ndu.risk-belief.exact-finite.recovered-v2",
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "profile": "eta=ln(2), integer rewards, rational joint kernels; post-reset fixed seeds 2026122700..2026122747",
            "recovery": "New implementation and actual rerun; original f5437ff4 source bytes were lost. pre_reset_* records remain historical.",
            "scope": "finite reference experiment; no learned model, natural output, or production qualification",
            **result, "qualification": counts,
            "maximum_approximate_belief_policy_moment_ratio_exact": str(maximum_ratio),
            "maximum_approximate_belief_policy_ce_gap": log2(maximum_ratio),
            "numerics": "all policy rankings, path budgets and inequalities use exact Fraction; CE display uses log2"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    result = run()
    arguments.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result["qualification"], sort_keys=True))
