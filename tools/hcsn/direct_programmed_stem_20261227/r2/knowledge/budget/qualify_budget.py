"""Independent finite-tree and belief-space qualification for authored policies."""

import argparse
import copy
from dataclasses import replace
from fractions import Fraction
from functools import lru_cache
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import sys

import numpy as np

from budget_policies import (ACTIONS, PROTECTED, compile_budget_policies, exact,
                             rational_payload, restore_budget_policies)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def independently_enumerate(tensors, horizon):
    """Nested tree objects, scalar expectations and rational path costs; no table compiler."""
    stop = (2,)
    levels = [(stop,)]
    for _ in range(horizon):
        previous = levels[-1]
        levels.append(tuple([stop]+[(a, left, right) for a in (0, 1)
                                   for left in previous for right in previous]))
    cost = tuple(Fraction.from_float(float(v)) for v in tensors["cost"])

    @lru_cache(None)
    def scalar_value(tree, state):
        action = tree[0]
        if action == 2:
            return 0.0
        outcomes = []
        for next_state in (0, 1):
            for observation in (0, 1):
                probability = float(tensors["transition"][action, state, next_state])
                probability *= float(tensors["emission"][next_state, observation])
                outcomes.append(probability*scalar_value(tree[observation+1], next_state))
        immediate = float(tensors["gross_utility"][action, state])-float(tensors["cost"][action])
        return immediate+float(tensors["discount"][action])*math.fsum(outcomes)

    @lru_cache(None)
    def worst_cost(tree):
        if tree[0] == 2:
            return Fraction(0)
        # Deliberately includes zero-probability branches in the path contract.
        return cost[tree[0]]+max(worst_cost(tree[1]), worst_cost(tree[2]))

    return levels, scalar_value, worst_cost


def independent_bellman(tensors):
    """Budget recursion in belief space, without policy enumeration or alpha vectors."""
    action_cost = tuple(Fraction.from_float(float(v)) for v in tensors["cost"])

    @lru_cache(None)
    def solve(h, p0, p1, remaining):
        require(remaining >= 0, "Bellman reference requires nonnegative remaining budget")
        roots = {"hold":None, "emit":None, "stop":0.0}
        if h == 0:
            return 0.0, tuple(roots[a] for a in ACTIONS)
        belief = (p0, p1)
        for action in (0, 1):
            if action_cost[action] > remaining:
                continue
            immediate = math.fsum(belief[s]*(float(tensors["gross_utility"][action, s])
                                  -float(tensors["cost"][action])) for s in (0, 1))
            prediction = [math.fsum(belief[s]*float(tensors["transition"][action, s, j])
                                    for s in (0, 1)) for j in (0, 1)]
            continuation = []
            for observation in (0, 1):
                joint = [prediction[s]*float(tensors["emission"][s, observation]) for s in (0, 1)]
                mass = math.fsum(joint)
                if mass > 0:
                    value, _ = solve(h-1, joint[0]/mass, joint[1]/mass, remaining-action_cost[action])
                    continuation.append(mass*value)
            roots[ACTIONS[action]] = immediate+float(tensors["discount"][action])*math.fsum(continuation)
        return max(x for x in roots.values() if x is not None), tuple(roots[a] for a in ACTIONS)

    return solve


def threshold_budgets(costs):
    values = {Fraction(0), Fraction(2)}
    epsilon = Fraction(1, 2**60)
    for cost in set(costs):
        values.update((cost, cost+epsilon))
        if cost >= epsilon:
            values.add(cost-epsilon)
        as_float = float(cost)
        for f in (as_float, math.nextafter(as_float, -math.inf), math.nextafter(as_float, math.inf)):
            if f >= 0:
                values.add(Fraction.from_float(f))
    return sorted(values)


def qualify(output, fc):
    source = Path(__file__).with_name("budget_policies.py")
    protocol = dict(schema="hepta.hcsn.budget-policy-qualification.v1", horizon_maximum=3,
                    belief_grid_denominator=20, utility_normalized_tolerance=2e-12,
                    exact_feasibility=True, construction_examples=0, optimizer_steps=0,
                    gpu_weight_updates=0, profiles=["base", "costly", "zero", "deterministic", "ties"],
                    reference="independent nested policy trees plus scalar belief-space Bellman recursion",
                    budget_generation="every distinct policy cost, exact adjacent rationals, adjacent binary64 values",
                    source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    qualification_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    output.mkdir(parents=True, exist_ok=False)
    write_json(output/"PROTOCOL.json", protocol)
    base = fc.make_seed()
    profiles = {
        "base":base,
        "costly":fc.edit_generation(base, "costly", (.015, .15)),
        "zero":fc.compile_literal_model([[.5,.1],[.5,1.]], [.4,.8], [[.85,.15],[.2,.8]],
                                         [[.02,.35],[0.,1.25]], [0.,0.], .1, 3, "zero"),
        "deterministic":fc.compile_literal_model([[0.,0.],[.75,.25]], [0.,1.], [[1.,0.],[0.,1.]],
                                                  [[.125,.5],[-.25,2.]], [.125,.5], 0., 3, "deterministic"),
        "ties":fc.compile_literal_model([[0.,0.],[0.,0.]], [0.,0.], [[1.,0.],[1.,0.]],
                                         [[0.,0.],[0.,0.]], [0.,0.], 0., 3, "ties")}
    results = []
    totals = dict(policy_vectors=0, exact_policy_costs=0, belief_budget_cases=0,
                  root_utility_comparisons=0, unique_optimal_actions=0, tied_optimal_actions=0,
                  exact_feasibility_counts=0)
    worst = 0.0
    for name, generation in profiles.items():
        compiled = compile_budget_policies(generation)
        trees, scalar, worst_cost = independently_enumerate(generation.tensors, 3)
        reference = independent_bellman(generation.tensors)
        max_alpha_error = max_value_error = 0.0
        for h, level in enumerate(compiled.levels):
            require(len(trees[h]) == len(level.costs), "independent tree count differs")
            for i, tree in enumerate(trees[h]):
                expected = np.array([scalar(tree, s) for s in (0, 1)])
                error = float(np.max(np.abs(level.alpha[i]-expected)/(1+np.abs(expected))))
                max_alpha_error = max(max_alpha_error, error)
                require(error <= 2e-12, "independent scalar tree alpha mismatch")
                require(level.costs[i] == worst_cost(tree), "exact worst-branch cost mismatch")
                require(int(level.actions[i]) == tree[0], "root action ordering mismatch")
                totals["policy_vectors"] += 1
                totals["exact_policy_costs"] += 1
            policy = compile_budget_policies(replace(generation, horizon=h))
            budgets = threshold_budgets(level.costs)
            for i in range(21):
                belief = (1-i/20, i/20)
                previous_value = -math.inf
                for budget in budgets:
                    observed = policy.evaluate(belief, budget)
                    expected_value, expected_roots = reference(h, *belief, budget)
                    error = abs(observed["value"]-expected_value)/(1+abs(expected_value))
                    max_value_error = max(max_value_error, error)
                    require(error <= 2e-12, "independent Bellman value mismatch")
                    independent_count = sum(worst_cost(tree) <= budget for tree in trees[h])
                    require(observed["feasible_policy_count"] == independent_count, "exact feasibility count differs")
                    require(observed["value"]+2e-12 >= previous_value, "budget monotonicity failed")
                    previous_value = observed["value"]
                    for action, expected in zip(ACTIONS, expected_roots):
                        actual = observed["root_scores"][action]
                        require((actual is None) == (expected is None), "root feasibility mismatch")
                        if expected is not None:
                            root_error = abs(actual-expected)/(1+abs(expected))
                            max_value_error = max(max_value_error, root_error)
                            require(root_error <= 2e-12, "independent root score mismatch")
                            totals["root_utility_comparisons"] += 1
                    ordered = sorted([(v, a) for a,v in zip(ACTIONS,expected_roots) if v is not None], reverse=True)
                    if len(ordered) == 1 or ordered[0][0]-ordered[1][0] > 1e-10:
                        require(observed["action"] == ordered[0][1], "unique optimal action mismatch")
                        totals["unique_optimal_actions"] += 1
                    else:
                        totals["tied_optimal_actions"] += 1
                    require(exact(observed["max_cost_exact"]) <= budget, "chosen policy exceeds budget")
                    totals["belief_budget_cases"] += 1
                    totals["exact_feasibility_counts"] += 1
        worst = max(worst, max_alpha_error, max_value_error)
        results.append(dict(profile=name, counts=[len(x.costs) for x in compiled.levels],
                            model_identity=compiled.model_identity, max_alpha_error=max_alpha_error,
                            max_bellman_error=max_value_error, exact_feasibility=True))

    original = compile_budget_policies(base)
    edited = compile_budget_policies(profiles["costly"])
    require(original.protected_identity == edited.protected_identity, "physics retention digest differs")
    for name in PROTECTED:
        require(original.tensors[name].tobytes() == edited.tensors[name].tobytes(), "physics retention failed")
    require(all(np.array_equal(a.actions,b.actions) and np.array_equal(a.children,b.children)
                for a,b in zip(original.levels,edited.levels)), "cost edit changed policy topology")
    monotone_cases = 0
    for budget in sorted(set(threshold_budgets(original.levels[-1].costs)+threshold_budgets(edited.levels[-1].costs))):
        for i in range(21):
            belief = (1-i/20,i/20)
            before, after = original.evaluate(belief,budget), edited.evaluate(belief,budget)
            require(after["value"] <= before["value"]+2e-12, "higher action costs increased constrained value")
            require(after["feasible_policy_count"] <= before["feasible_policy_count"], "higher costs expanded feasible set")
            monotone_cases += 1

    # Demonstrate a real rounding-sensitive feasibility boundary.
    three_holds = 3*Fraction.from_float(.02)
    displayed_budget = Fraction.from_float(.06)
    require(three_holds > displayed_budget and float(three_holds) == .06, "dyadic boundary counterexample changed")
    trees, _, worst_cost = independently_enumerate(base.tensors, 3)
    def all_hold(tree, depth):
        return tree[0] == 2 if depth == 0 else tree[0] == 0 and all(all_hold(x,depth-1) for x in tree[1:])
    all_hold_index = next(i for i,tree in enumerate(trees[-1]) if all_hold(tree,3))
    require(original.levels[-1].costs[all_hold_index] == three_holds, "full hold tree cost differs")
    require(original.levels[-1].costs[all_hold_index] > displayed_budget, "infeasible hold tree admitted")
    exact_threshold = original.evaluate((.1,.9), three_holds)
    float_threshold = original.evaluate((.1,.9), .06)
    require(exact_threshold["feasible_policy_count"] > float_threshold["feasible_policy_count"], "exact threshold test not discriminating")

    # Execute the selected conditional tree and a separately replanned horizon for every branch.
    exhaustion = []
    initial_budget = Fraction.from_float(.06)
    policy_decision = original.evaluate((.1,.9), initial_budget)
    selected = original.plan(policy_decision["policy_index"])
    def walk_plan(node, remaining, spent, steps):
        if node["action"] == "stop":
            require(remaining >= 0 and spent <= initial_budget, "conditional plan exceeded budget")
            exhaustion.append(dict(mode="committed_tree", steps=steps, spent=rational_payload(spent),
                                   remaining=rational_payload(remaining)))
            return
        a = ACTIONS.index(node["action"])
        c = Fraction.from_float(float(base.tensors["cost"][a]))
        require(c <= remaining, "conditional next action is infeasible")
        for child in node["after_observation"].values():
            walk_plan(child, remaining-c, spent+c, steps+1)
    walk_plan(selected, initial_budget, Fraction(0), 0)

    def rolling(belief, remaining, steps):
        decision = original.evaluate(belief, remaining)
        if decision["action"] == "stop":
            require(remaining >= 0, "rolling exact ledger overspent")
            exhaustion.append(dict(mode="rolling_horizon", steps=steps, remaining=rational_payload(remaining)))
            return
        require(steps < 3, "positive cost exhaustion did not terminate")
        a = ACTIONS.index(decision["action"])
        c = Fraction.from_float(float(base.tensors["cost"][a]))
        require(c <= remaining, "rolling root action is infeasible")
        for o in (0,1):
            prediction = np.array(belief) @ base.tensors["transition"][a]
            joint = prediction*base.tensors["emission"][:,o]
            if joint.sum() > 0:
                rolling(tuple(joint/joint.sum()), remaining-c, steps+1)
    rolling((.1,.9), initial_budget, 0)
    zero = compile_budget_policies(profiles["zero"]).evaluate((.1,.9),0)
    require(zero["action"] != "stop" and zero["max_cost"] == 0, "zero-cost action incorrectly blocked")
    overspent = original.evaluate((.1,.9), Fraction(-1,1000))
    require(overspent["action"] == "stop" and not overspent["feasible_policy"]
            and overspent["already_overspent"] and overspent["feasible_policy_count"] == 0,
            "negative budget must report infeasibility and terminal recovery")
    ties = compile_budget_policies(profiles["ties"]).evaluate((.5,.5),0)
    require(ties["action"] == "stop" and ties["policy_index"] == 0, "zero utility tie must stop")

    snapshot = original.snapshot()
    restored = restore_budget_policies(json.loads(json.dumps(snapshot)),base)
    require(restored.snapshot() == snapshot, "snapshot round trip differs")
    require(restored.levels[-1].alpha is not original.levels[-1].alpha, "restore reused live coefficient array")
    require(restored.evaluate((.1,.9),.06) == float_threshold, "persisted-array continuation differs")
    rejected = []
    def rejects(name, call):
        try:
            call()
        except (ValueError,TypeError,KeyError,OverflowError):
            rejected.append(name)
        else:
            raise AssertionError("invalid input accepted: "+name)
        require(original.snapshot() == snapshot, "failed validation mutated existing policy weights")
    for i,value in enumerate([True, float("nan"), float("inf"), {"numerator":"1","denominator":"0"},
                              {"numerator":"01","denominator":"2"}, {"numerator":1,"denominator":"2"},
                              Fraction(2**2049,1)]):
        rejects("budget_"+str(i),lambda value=value:original.evaluate((.5,.5),value))
    for i,value in enumerate([(True,False),(-.1,1.1),(.2,.2),(float("nan"),0),[.5],[[.5],[.5]]]):
        rejects("belief_"+str(i),lambda value=value:original.evaluate(value,1))
    rejects("horizon_four",lambda:compile_budget_policies(replace(base,horizon=4)))
    rejects("horizon_boolean",lambda:compile_budget_policies(replace(base,horizon=True)))
    for key, mutate in [
        ("alpha",lambda s:s["levels"][-1]["alpha"][0].__setitem__(0,.1)),
        ("action_bool",lambda s:s["levels"][-1]["actions"].__setitem__(0,True)),
        ("fraction",lambda s:s["levels"][-1]["costs"][0].__setitem__("denominator","0")),
        ("generation",lambda s:s.__setitem__("generation_id","another")),
        ("identity",lambda s:s.__setitem__("model_identity","0"*64))]:
        corrupt = copy.deepcopy(snapshot)
        mutate(corrupt)
        rejects("snapshot_"+key,lambda corrupt=corrupt:restore_budget_policies(corrupt,base))
    rejects("other_model",lambda:restore_budget_policies(snapshot,profiles["costly"]))
    rejects("array_mutability",lambda:original.levels[-1].alpha.setflags(write=True))
    original.save(output/"base_weights")
    edited.save(output/"edited_weights")
    write_json(output/"base_snapshot.json",snapshot)
    summary = dict(protocol=protocol, passed=True, runtime=dict(python=platform.python_version(),numpy=np.__version__),
                   totals=totals, profiles=results, worst_normalized_error=worst,
                   cost_edit_monotonicity_cases=monotone_cases, rejected_operations=rejected,
                   protected_dynamics_retained=True, snapshot_round_trip=True,
                   boundary_counterexample=dict(action_cost=.02, binary64_budget=.06,
                       exact_three_action_cost=rational_payload(three_holds),
                       exact_binary64_budget=rational_payload(displayed_budget),
                       excess=rational_payload(three_holds-displayed_budget),
                       exact_boundary_feasible_policies=exact_threshold["feasible_policy_count"],
                       float_boundary_feasible_policies=float_threshold["feasible_policy_count"]),
                   exhausted_branches=exhaustion,
                   scope="optimal over declared known-law conditional trees of at most three decisions; no episode optimality or unknown-cost guarantee")
    write_json(output/"QUALIFICATION.json",summary)
    print(json.dumps(dict(passed=True,output=str(output),totals=totals,worst_normalized_error=worst,
                          cost_edit_monotonicity_cases=monotone_cases,rejected_operations=len(rejected)),sort_keys=True))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("qualification does not run under Python -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",required=True)
    parser.add_argument("--upstream",help="directory containing the unchanged finite_control.py and phase_primitives.py")
    args = parser.parse_args()
    if args.upstream:
        sys.path.insert(0,str(Path(args.upstream).resolve()))
        fc = importlib.import_module("finite_control")
    else:
        sys.path.insert(0,str(Path(__file__).resolve().parents[6]))
        fc = importlib.import_module("tools.hcsn.direct_programmed_stem_20261227.finite_control")
    qualify(Path(args.out).resolve(),fc)
