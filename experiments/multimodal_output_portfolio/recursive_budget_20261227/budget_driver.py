"""Sparse recursive utility control with exact pathwise integer budgets."""

from dataclasses import dataclass
import math

from recursive_driver import Action, Driver, Outcome, entropic_count_value, validate_model

U64_MAX = 2**64 - 1


def budget_integer(value, name):
    if type(value) is not int or not 0 <= value <= U64_MAX:
        raise ValueError(name + " must be an unsigned 64-bit integer")
    return value


@dataclass(frozen=True)
class BudgetOutcome:
    count: int
    successor: int
    reward: float
    cost: int


@dataclass(frozen=True)
class BudgetAction:
    name: str
    driver: Driver
    outcomes: tuple


def validate_budget_model(stages, terminal, eta):
    if not isinstance(stages, (list, tuple)) or not isinstance(terminal, (list, tuple)):
        raise ValueError("Stages and terminal values must be explicit sequences")
    if not 1 <= len(stages) <= 64 or not 1 <= len(terminal) <= 64:
        raise ValueError("Expected 1..64 stages and terminal states")
    converted, total_outcomes = [], 0
    for layer in stages:
        if not isinstance(layer, (list, tuple)):
            raise ValueError("Every stage must explicitly list its states")
        if not 1 <= len(layer) <= 64:
            raise ValueError("Expected 1..64 states per stage")
        states = []
        for actions in layer:
            if not isinstance(actions, (list, tuple)):
                raise ValueError("Every state must explicitly list its actions")
            if not 1 <= len(actions) <= 32:
                raise ValueError("Expected 1..32 actions per state")
            state = []
            for action in actions:
                if not isinstance(action, BudgetAction) or not isinstance(action.outcomes, (list, tuple)):
                    raise ValueError("Expected BudgetAction with explicit outcomes")
                if not 1 <= len(action.outcomes) <= 64:
                    raise ValueError("Expected 1..64 joint outcomes per action")
                total_outcomes += len(action.outcomes)
                if total_outcomes > 65536:
                    raise ValueError("Too many declared joint outcomes")
                outcomes = []
                for item in action.outcomes:
                    if not isinstance(item, BudgetOutcome):
                        raise ValueError("Expected BudgetOutcome")
                    budget_integer(item.cost, "Joint outcome cost")
                    outcomes.append(Outcome(item.count, item.successor, item.reward))
                state.append(Action(action.name, action.driver, tuple(outcomes)))
            states.append(tuple(state))
        converted.append(tuple(states))
    return validate_model(tuple(converted), terminal, eta)


def solve_budget(stages, terminal, initial_budget, eta=2.0, initial_state=0,
                 max_product_states=16384):
    """Maximize finite recursive value with an exact pathwise hard budget.

    Infeasible states have value None. Every positive-count outcome must be
    affordable and lead to a feasible successor. Work exhaustion raises and
    never returns a partially optimized policy.
    """
    work = validate_budget_model(stages, terminal, eta)
    budget_integer(initial_budget, "Initial budget")
    if type(initial_state) is not int or not 0 <= initial_state < len(stages[0]):
        raise ValueError("Initial state is not declared")
    if type(max_product_states) is not int or not 1 <= max_product_states <= 65536:
        raise ValueError("Expected a product-state work bound in 1..65536")
    cache = {}

    def visit(stage, state, remaining):
        key = (stage, state, remaining)
        if key in cache:
            return cache[key]
        if len(cache) >= max_product_states:
            raise ValueError("Reachable product-state work limit exceeded")
        record = {"stage": stage, "state": state, "remaining_budget": remaining,
                  "value": None, "selected_action": None, "actions": []}
        cache[key] = record
        if stage == len(stages):
            record["value"] = float(terminal[state])
            record["terminal"] = True
            return record
        for index, action in enumerate(stages[stage][state]):
            item = {"action_index": index, "action": action.name,
                    "admissible": False, "value": None}
            if any(outcome.cost > remaining for outcome in action.outcomes):
                item["reason"] = "A positive-probability cost exceeds the remaining budget"
                record["actions"].append(item)
                continue
            successors = [visit(stage + 1, outcome.successor, remaining - outcome.cost)
                          for outcome in action.outcomes]
            item["successors"] = [{"stage": x["stage"], "state": x["state"],
                                   "remaining_budget": x["remaining_budget"]} for x in successors]
            if any(x["value"] is None for x in successors):
                item["reason"] = "A positive-probability successor is infeasible"
                record["actions"].append(item)
                continue
            values = [math.fsum((outcome.reward, successor["value"]))
                      for outcome, successor in zip(action.outcomes, successors)]
            ce = entropic_count_value(values, [x.count for x in action.outcomes], eta)
            solved = action.driver.solve(ce["value"])
            item.update({"admissible": True, "value": solved["value"],
                         "continuation": ce, "implicit": solved})
            record["actions"].append(item)
            if record["value"] is None or item["value"] > record["value"]:
                record["value"], record["selected_action"] = item["value"], index
        return record

    root = visit(0, initial_state, initial_budget)
    return {"schema": "hepta.ndu.pathwise-budget-plan.v1",
            "root_value": root["value"], "feasible": root["value"] is not None,
            "initial_state": initial_state, "initial_budget": initial_budget,
            "eta": eta, "declared_joint_outcomes": work,
            "visited_product_states": len(cache),
            "nodes": [cache[key] for key in sorted(cache)],
            "scope": "Finite joint-law recursion with exact integer budgets and ordinary F64 utility"}


def audit_policy_paths(stages, terminal, solution, max_paths=65536):
    """Enumerate the given policy's paths and exact rational probabilities.

    This checks the supplied model/policy pair's budget accounting. It does not
    authenticate a remotely supplied policy or estimate recursive utility from
    single-trajectory reward sums.
    """
    from fractions import Fraction

    validate_budget_model(stages, terminal, solution["eta"])
    budget_integer(solution["initial_budget"], "Initial policy budget")
    if type(max_paths) is not int or not 1 <= max_paths <= 65536:
        raise ValueError("Invalid path enumeration work bound")
    nodes = {(row["stage"], row["state"], row["remaining_budget"]): row
             for row in solution["nodes"]}
    paths = []
    if not solution["feasible"]:
        return {"feasible": False, "paths": [], "total_probability": [0, 1]}

    def walk(stage, state, remaining, probability, path):
        if stage == len(stages):
            if len(paths) >= max_paths:
                raise ValueError("Policy path enumeration work limit exceeded")
            paths.append({"probability": [probability.numerator, probability.denominator],
                          "remaining_budget": remaining, "terminal_state": state,
                          "terminal_value": float(terminal[state]), "path": path})
            return
        row = nodes[(stage, state, remaining)]
        index = row["selected_action"]
        if type(index) is not int or not 0 <= index < len(stages[stage][state]):
            raise ValueError("Missing or invalid policy action")
        action = stages[stage][state][index]
        total = sum(x.count for x in action.outcomes)
        for outcome in action.outcomes:
            if outcome.cost > remaining:
                raise ValueError("Policy audit found a pathwise budget violation")
            next_remaining = remaining - outcome.cost
            step = {"stage": stage, "state": state, "action_index": index,
                    "cost": outcome.cost, "reward": outcome.reward,
                    "successor": outcome.successor, "remaining_budget": next_remaining}
            walk(stage + 1, outcome.successor, next_remaining,
                 probability * Fraction(outcome.count, total), path + [step])

    walk(0, solution["initial_state"], solution["initial_budget"], Fraction(1), [])
    total = sum((Fraction(*row["probability"]) for row in paths), Fraction(0))
    if total != 1:
        raise ArithmeticError("Audited policy probabilities do not sum to one")
    return {"feasible": True, "paths": paths,
            "total_probability": [total.numerator, total.denominator],
            "maximum_path_cost": max(solution["initial_budget"] - row["remaining_budget"]
                                     for row in paths)}
