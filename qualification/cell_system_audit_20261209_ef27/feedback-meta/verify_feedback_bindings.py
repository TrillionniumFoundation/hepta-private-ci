"""Read-only formula/ledger binding supplement; never imports experiment code.

This is an audit of saved finite arithmetic and saved callbacks.  It does not
acquire outcomes, train a policy, rerun an owner, or change a preregistered gate.
Run in addition to verify_feedback_evidence.py, not in its place.
"""

import argparse
import ast
from fractions import Fraction
from functools import lru_cache
import hashlib
import itertools
import json
from pathlib import Path

PERMS = tuple(itertools.permutations(range(5)))
EXPECTED_JOB = "8bfa8f25d53cbf7762240905ac8d0394afcfc51f74e8538b9a33531eb7d1a0b0"
EXPECTED_GRID = ((1, 1, 1), (0, 0, 0), (3, 3, 3), (0, 3, 1),
                 (3, 0, 1), (1, 2, 3), (2, 1, 0))


def exact(item):
    value = Fraction(item["numerator"], item["denominator"])
    if float(value) != item["decimal"]:
        raise ValueError("exact rational and reporting decimal differ")
    return value


class Formula:
    """Conditional-probability derivation, independent of worker integer code."""

    def __init__(self, family):
        self.family = family

    @lru_cache(None)
    def posterior(self, state):
        entries = [(p, w) for p, w in zip(PERMS, self.family["prior_masses"], strict=True)
                   if all(s < 0 or p[a] == s for a, s in enumerate(state))]
        total = sum(w for _, w in entries)
        probabilities = tuple(Fraction(sum(w for p, w in entries
                                            if p[a] == self.family["goal"]), total)
                              for a in range(5))
        return entries, total, probabilities

    @lru_cache(None)
    def transitions(self, state, alias):
        entries, total, _ = self.posterior(state)
        branches = []
        for outcome in range(5):
            weight = sum(w for p, w in entries if p[alias] == outcome)
            if weight:
                child = list(state)
                child[alias] = outcome
                branches.append((Fraction(weight, total), tuple(child)))
        return tuple(branches)

    def answer(self, state):
        probabilities = self.posterior(state)[2]
        return "answer", probabilities.index(max(probabilities))

    @lru_cache(None)
    def bayes(self, state):
        value = max(self.posterior(state)[2])
        action = self.answer(state)
        if sum(s >= 0 for s in state) < 4:
            for alias in range(5):
                if state[alias] >= 0:
                    continue
                trial = -Fraction(self.family["query_cost_units"][alias], 256)
                trial += sum((prob * self.bayes(child)[0]
                              for prob, child in self.transitions(state, alias)), Fraction(0))
                if trial > value:
                    value, action = trial, ("probe", alias)
        return value, action

    @lru_cache(None)
    def gains(self, state, alias):
        probabilities = self.posterior(state)[2]
        success = -max(probabilities)
        purity = -sum((p * p for p in probabilities), Fraction(0))
        for weight, child in self.transitions(state, alias):
            after = self.posterior(child)[2]
            success += weight * max(after)
            purity += weight * sum((p * p for p in after), Fraction(0))
        return success, purity

    @lru_cache(None)
    def decision(self, state, arm, theta=None):
        if arm == "bayes":
            return self.bayes(state)[1]
        count = sum(s >= 0 for s in state)
        if arm == "zero" or count >= 4:
            return self.answer(state)
        if arm == "full":
            return "probe", next(a for a in range(5) if state[a] < 0)
        if arm == "voi":
            beta, mixture, cap = Fraction(1), Fraction(0), 4
        elif arm == "learned":
            beta = (Fraction(1, 2), Fraction(1), Fraction(2), Fraction(4))[theta[0]]
            mixture = (Fraction(0), Fraction(1, 4), Fraction(1, 2), Fraction(1))[theta[1]]
            cap = (0, 1, 2, 4)[theta[2]]
        else:
            raise ValueError("unknown registered arm")
        if count >= cap:
            return self.answer(state)
        best, action = Fraction(0), self.answer(state)
        for alias in range(5):
            if state[alias] >= 0:
                continue
            success, purity = self.gains(state, alias)
            value = (1 - mixture) * success + mixture * purity
            value -= beta * Fraction(self.family["query_cost_units"][alias], 256)
            if value > best:
                best, action = value, ("probe", alias)
        return action


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    checks, errors = 0, []

    def check(label, condition):
        nonlocal checks
        checks += 1
        if not condition:
            errors.append(label)

    def read(name):
        return json.loads((root / name).read_bytes())

    registration = read("REGISTRATION.json")
    objectives = read("OBJECTIVES.json")
    searches = read("SOURCE-SEARCHES.json")
    development = read("DEVELOPMENT-ORIGINALS.json")
    transfer = read("TRANSFER-PREFLIGHT.json")
    generations = read("FROZEN-GENERATIONS.json")
    result = read("RESULT.json")
    check("frozen_job_sha256", registration["job_sha256"] == EXPECTED_JOB)
    tree = ast.parse((root / "vendor" / "meta_fit.py").read_bytes())
    grid = next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "GRID" for t in node.targets))
    check("static_source_grid", grid == EXPECTED_GRID)
    families, worlds = {}, {}
    for entries in development + [transfer]:
        for entry in entries:
            family = entry["family"]
            check("family_unique:" + family["id"], family["id"] not in families)
            families[family["id"]] = Formula(family)
            for world in entry["support"] + entry.get("validation", []):
                check("world_family:" + world["id"], world["family"] == family)
                check("world_unique:" + world["id"], world["id"] not in worlds)
                worlds[world["id"]] = world

    objective_actions = profile_actions = 0
    replay_sum = 0
    for row in objectives:
        theta = tuple(row["theta"])
        for episode in row["traces"]:
            world = worlds[episode["world"]]
            formula = families[world["family"]["id"]]
            state = [-1] * 5
            for index, action in enumerate(episode["trace"]):
                actual = (action["operation"], action["alias"])
                expected = formula.decision(tuple(state), "learned", theta)
                check(f"objective_action:{row['id']}:{episode['world']}:{index}", actual == expected)
                objective_actions += 1
                if actual[0] == "probe":
                    state[actual[1]] = action["observed_operation"]
        replay_sum += row["replay_lookups"]
        check("replay_only:" + str(row["id"]), row["physical_owner_operations"] == 0)
    check("replay_ledger", result["ledger"]["original_receipt_replay_lookups"] == replay_sum == objective_actions)
    check("decision_ledger", result["ledger"]["replay_policy_decisions"] == objective_actions)

    objective_cursor = search_cursor = 0

    def bind_objective(theta, dataset, tag):
        nonlocal objective_cursor
        row = objectives[objective_cursor]
        check("objective_binding:" + str(objective_cursor), row["id"] == objective_cursor
              and row["theta"] == list(theta) and row["tag"] == tag
              and [t["world"] for t in row["traces"]] == [w["id"] for w in dataset])
        objective_cursor += 1
        return exact(row["objective"])

    def bind_inner(operator, dataset, search_tag, objective_tag):
        nonlocal search_cursor
        row = searches[search_cursor]
        check("inner_binding:" + str(search_cursor), row["tag"] == search_tag
              and row["operator"] == list(operator) and row["initial"] == [1, 1, 1])
        for index, call in enumerate(row["calls"]):
            value = bind_objective(call["candidate"], dataset, objective_tag)
            check(f"inner_callback:{search_cursor}:{index}", value == exact(call["objective"]))
        search_cursor += 1
        return row["selected"], exact(row["quality"])

    check("common_M0", generations["generations"][0] == [0, 0, 0]
          and generations["common_task_initial_policy"] == [1, 1, 1])
    for stage, entries in enumerate(development):
        outer = generations["actual_self_use"][stage]
        check("generation_chain:" + str(stage), outer["parent"] == generations["generations"][stage]
              and outer["child"] == generations["generations"][stage + 1])
        for candidate_index, candidate in enumerate(outer["evaluations"]):
            chosen, losses = [], []
            for entry in entries:
                key = entry["family"]["id"]
                theta, _ = bind_inner(candidate["candidate"], entry["support"],
                                      f"{stage}:{key}:operator-{tuple(candidate['candidate'])}",
                                      f"{stage}:{key}:inner")
                chosen.append(theta)
                losses.append(bind_objective(theta, entry["validation"], f"{stage}:{key}:meta-validation"))
            check(f"outer_binding:{stage}:{candidate_index}", candidate["chosen_policies"] == chosen
                  and exact(candidate["objective"]) == sum(losses, Fraction(0)) / 3)
        row = searches[search_cursor]
        check("self_application_binding:" + str(stage), row["tag"] == f"self-application-{stage}"
              and row["operator"] == row["initial"] == outer["parent"]
              and row["selected"] == outer["child"] and exact(row["quality"]) == exact(outer["quality"])
              and [(c["candidate"], exact(c["objective"])) for c in row["calls"]]
              == [(c["candidate"], exact(c["objective"])) for c in outer["evaluations"]])
        search_cursor += 1

    profile_table = []
    for entry in transfer:
        family = entry["family"]
        for name, operator in zip(("M0", "M1", "M2"), generations["generations"], strict=True):
            tag = f"transfer:{family['id']}:{name}"
            theta, loss = bind_inner(operator, entry["support"], tag, tag)
            check("transfer_choice:" + family["id"] + ":" + name,
                  entry["chosen"][name]["theta"] == theta and exact(entry["chosen"][name]["support_objective"]) == loss)
        grid_values = [bind_objective(theta, entry["support"], f"transfer:{family['id']}:ordinary-grid") for theta in grid]
        winner = grid_values.index(min(grid_values))
        check("ordinary_choice:" + family["id"], entry["chosen"]["ordinary_grid"]["theta"] == list(grid[winner])
              and exact(entry["chosen"]["ordinary_grid"]["support_objective"]) == grid_values[winner])
        formula = families[family["id"]]
        for name, profile in entry["profiles"].items():
            learned = name in entry["chosen"]
            arm = "learned" if learned else name
            theta = tuple(entry["chosen"][name]["theta"]) if learned else None
            check("profile_registration:" + family["id"] + ":" + name, profile["arm"] == arm
                  and profile["theta"] == (list(theta) if learned else None))
            for permutation_index, trace in enumerate(profile["traces"]):
                state = [-1] * 5
                for step, (operation, alias, outcome) in enumerate(trace):
                    check(f"profile_action:{family['id']}:{name}:{permutation_index}:{step}",
                          (operation, alias) == formula.decision(tuple(state), arm, theta))
                    profile_actions += 1
                    if operation == "probe":
                        state[alias] = outcome
            profile_table.append(dict(family=family["id"], arm=name, theta=profile["theta"],
                                      utility=str(exact(profile["expected_utility"])),
                                      queries=str(exact(profile["expected_paid_queries"])),
                                      bayes_regret=str(formula.bayes((-1,) * 5)[0] - exact(profile["expected_utility"]))))
    check("all_objectives_bound", objective_cursor == len(objectives) == 420)
    check("all_searches_bound", search_cursor == len(searches) == 53)
    factories = read("FACTORIES.json")
    native = read("NATIVE-OWNER-OPERATIONS.json")
    check("factory_worlds", {r["world"] for r in factories} == set(worlds) and len(factories) == 45)
    check("factory_native_calls", sum(r["native_operations"] for r in factories) == 450)
    output = dict(schema="hepta.feedback-readonly-formula-binding-audit.v1", passed=not errors,
                  checks=checks, failures=errors, job_sha256=registration["job_sha256"],
                  verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_imports=0, model_fits=0, native_owner_calls=0, artifact_mutations=0,
                  recomputed_recorded_objective_actions=objective_actions,
                  recomputed_recorded_profile_actions=profile_actions,
                  objective_records_bound=objective_cursor, search_records_bound=search_cursor,
                  profile_table=profile_table, worker_costs=result["costs"],
                  native_child_cpu_nested=sum(r["complete_reaped_child_cpu_seconds"] for r in native),
                  factories_child_cpu_nested=sum(r["complete_reaped_child_cpu_seconds"] for r in factories),
                  nested_costs_are_not_additive=True,
                  scope="Supplement to original verifier; validates registered formula and saved ledger bindings only. No new experiment or confirmation data.")
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
