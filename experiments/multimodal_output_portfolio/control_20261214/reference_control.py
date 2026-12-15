"""Independent full-policy-tree oracle for small finite generation models.

This deliberately does not implement Bellman induction. It enumerates every
contingent policy, expands its complete terminal law, and evaluates that law.
Exact rational probabilities and Decimal entropic utility provide a reference
independent of the Rust table and floating-point CE implementation. Policies
must preserve enough budget for immediate emission at every visited state.
"""

import argparse
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import random
import subprocess
import sys
import time


@dataclass(frozen=True)
class Outcome:
    probability: Fraction
    next_state: int


@dataclass(frozen=True)
class Refinement:
    cost: int
    charge: float
    outcomes: tuple[Outcome, ...]


@dataclass(frozen=True)
class State:
    utility: float
    emit_cost: int
    actions: tuple[Refinement, ...] = ()


@dataclass(frozen=True)
class Model:
    states: tuple[State, ...]
    budget: int
    horizon: int
    risk_aversion: float | None = None


@dataclass(frozen=True)
class Policy:
    action: int | None
    children: tuple["Policy", ...] = ()


@dataclass(frozen=True)
class Leaf:
    probability: Fraction
    utility: float
    cost: int


def validate(model):
    if not model.states or model.budget < 0 or model.horizon < 0:
        raise ValueError("invalid bounds")
    if model.risk_aversion is not None and (
        not math.isfinite(model.risk_aversion) or model.risk_aversion <= 0
    ):
        raise ValueError("invalid risk aversion")
    for state in model.states:
        if state.emit_cost <= 0 or not math.isfinite(state.utility):
            raise ValueError("invalid emission")
        for action in state.actions:
            if action.cost <= 0 or not math.isfinite(action.charge) or action.charge < 0:
                raise ValueError("invalid refinement")
            if not action.outcomes or sum(o.probability for o in action.outcomes) != 1:
                raise ValueError("probability mass must be exactly one")
            for outcome in action.outcomes:
                if outcome.probability <= 0 or not 0 <= outcome.next_state < len(model.states):
                    raise ValueError("invalid transition")


def enumerate_policies(model, state, steps, budget):
    """Return all feasible complete policies, in Emit-then-action order."""
    current = model.states[state]
    if current.emit_cost > budget:
        return []
    policies = [Policy(None)]
    if steps == 0:
        return policies
    for index, action in enumerate(current.actions):
        if action.cost > budget:
            continue
        continuations = [
            enumerate_policies(model, o.next_state, steps - 1, budget - action.cost)
            for o in action.outcomes
        ]
        # A single positive-probability infeasible branch forbids this action.
        if any(not branch for branch in continuations):
            continue
        policies.extend(Policy(index, children) for children in itertools.product(*continuations))
    return policies


def policy_leaves(model, policy, state, budget):
    """Evaluate one complete policy under a possibly perturbed transition law."""
    current = model.states[state]
    if current.emit_cost > budget:
        raise ValueError("immediate emission reserve violated")
    if policy.action is None:
        if policy.children or current.emit_cost > budget:
            raise ValueError("infeasible emission policy")
        return (Leaf(Fraction(1), current.utility, current.emit_cost),)
    action = current.actions[policy.action]
    if action.cost > budget or len(action.outcomes) != len(policy.children):
        raise ValueError("infeasible refinement policy")
    leaves = []
    for outcome, child in zip(action.outcomes, policy.children, strict=True):
        for leaf in policy_leaves(model, child, outcome.next_state, budget - action.cost):
            leaves.append(Leaf(
                outcome.probability * leaf.probability,
                leaf.utility - action.charge,
                leaf.cost + action.cost,
            ))
    return tuple(leaves)


def certainty_equivalent(leaves, risk_aversion=None):
    if sum(leaf.probability for leaf in leaves) != 1:
        raise ValueError("terminal law must have mass one")
    if risk_aversion is None:
        return math.fsum(float(leaf.probability) * leaf.utility for leaf in leaves)
    with localcontext() as context:
        context.prec = 80
        eta = Decimal(str(risk_aversion))
        moment = sum(
            Decimal(leaf.probability.numerator) / Decimal(leaf.probability.denominator)
            * (-eta * Decimal(str(leaf.utility))).exp()
            for leaf in leaves
        )
        return float(-moment.ln() / eta)


def optimize(model, state=0, steps=None, budget=None):
    validate(model)
    steps = model.horizon if steps is None else steps
    budget = model.budget if budget is None else budget
    best = None
    for policy in enumerate_policies(model, state, steps, budget):
        leaves = policy_leaves(model, policy, state, budget)
        value = certainty_equivalent(leaves, model.risk_aversion)
        if best is None or value > best[0]:
            best = (value, policy, leaves)
    return best


def kl_divergence(probabilities, reference):
    if len(probabilities) != len(reference):
        raise ValueError("unequal support lengths")
    for law in (probabilities, reference):
        if any(not math.isfinite(p) or p < 0 for p in law) or not math.isclose(
            math.fsum(law), 1.0, rel_tol=0, abs_tol=1e-12
        ):
            raise ValueError("invalid probability law")
    if any(p > 0 and q == 0 for p, q in zip(probabilities, reference, strict=True)):
        return math.inf
    return math.fsum(
        p * math.log(p / q)
        for p, q in zip(probabilities, reference, strict=True) if p > 0
    )


def kl_optimum(rewards, reference, temperature):
    """Policy-KL regularization, distinct from risk-averse entropic utility."""
    kl_divergence(reference, reference)
    if len(rewards) != len(reference) or not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("invalid policy objective")
    if any(not math.isfinite(reward) for reward in rewards):
        raise ValueError("nonfinite reward")
    shift = max(reward / temperature for reward, q in zip(rewards, reference, strict=True) if q)
    weights = tuple(q * math.exp(reward / temperature - shift) if q else 0.0
                    for reward, q in zip(rewards, reference, strict=True))
    mass = math.fsum(weights)
    return tuple(weight / mass for weight in weights), temperature * (shift + math.log(mass))


def model_error_bound(truth, approximation):
    """Uniform value bound E_H; the approximate optimizer's true gap <= 2 E_H.

    Expected utility only. The finite policy class, pathwise costs and positive
    outcome supports must agree. Terminal error e_g, charge error e_c, and TV
    transition error delta give E_H = e_g + H e_c
      + 2 delta [H G + C H(H-1)/2], where |g|<=G and 0<=charge<=C.
    This does not assert a policy-safety bound under missing transition support.
    """
    validate(truth)
    validate(approximation)
    if (truth.risk_aversion is not None or approximation.risk_aversion is not None
        or truth.horizon != approximation.horizon or truth.budget != approximation.budget
        or len(truth.states) != len(approximation.states)):
        raise ValueError("requires common expected-value policy class")
    terminal_error = charge_error = transition_tv = utility_bound = charge_bound = 0.0
    for left, right in zip(truth.states, approximation.states, strict=True):
        if left.emit_cost != right.emit_cost or len(left.actions) != len(right.actions):
            raise ValueError("unequal feasible action class")
        terminal_error = max(terminal_error, abs(left.utility - right.utility))
        utility_bound = max(utility_bound, abs(left.utility), abs(right.utility))
        for action, other in zip(left.actions, right.actions, strict=True):
            if (action.cost != other.cost or tuple(o.next_state for o in action.outcomes)
                != tuple(o.next_state for o in other.outcomes)):
                raise ValueError("unequal costs or outcome supports")
            charge_error = max(charge_error, abs(action.charge - other.charge))
            charge_bound = max(charge_bound, action.charge, other.charge)
            transition_tv = max(transition_tv, 0.5 * sum(
                float(abs(o.probability - p.probability))
                for o, p in zip(action.outcomes, other.outcomes, strict=True)
            ))
    horizon = truth.horizon
    value_error = terminal_error + horizon * charge_error + 2 * transition_tv * (
        horizon * utility_bound + charge_bound * horizon * (horizon - 1) / 2
    )
    return {"terminal_error": terminal_error, "charge_error": charge_error,
            "transition_tv": transition_tv, "utility_bound": utility_bound,
            "charge_bound": charge_bound, "value_error_bound": value_error,
            "policy_gap_bound": 2 * value_error}


def fixtures():
    def certain(state):
        return (Outcome(Fraction(1), state),)

    return {
        "two_step_complementarity": Model((
            State(0.2, 1, (Refinement(1, 0.05, certain(1)),)),
            State(0.15, 1, (Refinement(1, 0.05, certain(2)),)), State(0.9, 1),
        ), 3, 2),
        "rare_unaffordable_branch": Model((
            State(0.1, 1, (Refinement(1, 0, (
                Outcome(Fraction(999, 1000), 1), Outcome(Fraction(1, 1000), 2),
            )),)), State(0.9, 1), State(0.95, 3),
        ), 3, 1),
        "joint_dependence": Model((
            State(-0.1, 1, (
                Refinement(1, 0, (Outcome(Fraction(1, 2), 1), Outcome(Fraction(1, 2), 2))),
                Refinement(1, 0, (Outcome(Fraction(1, 2), 3), Outcome(Fraction(1, 2), 4))),
            )), State(1, 1), State(0, 1), State(0, 1), State(0, 1),
        ), 2, 1),
        "contingent_entropic_policy": Model((
            State(0, 1, (Refinement(1, 0.05, (
                Outcome(Fraction(1, 2), 1), Outcome(Fraction(1, 2), 2),
            )),)),
            State(0.1, 1, (Refinement(1, 0.1, certain(3)),)),
            State(0.8, 1, (Refinement(1, 0.1, certain(4)),)),
            State(0.9, 1), State(0, 1),
        ), 3, 2, 3.0),
        "negative_emit": Model((
            State(-0.7, 1, (Refinement(1, 0.1, certain(1)),)), State(-0.9, 1),
        ), 2, 1),
        "anytime_reserve_excludes_expensive_intermediate": Model((
            State(0.1, 1, (Refinement(1, 0, certain(1)),)),
            State(0.2, 4, (Refinement(1, 0, certain(2)),)), State(0.9, 1),
        ), 3, 2),
        "entropic_tiny_probability": Model((
            State(-0.9, 1, (Refinement(1, 0, (
                Outcome(Fraction(1, 10 ** 300), 1),
                Outcome(1 - Fraction(1, 10 ** 300), 2),
            )),)), State(-0.6, 1), State(0.7, 1),
        ), 2, 1, 1000.0),
    }


def perturbed_pair(seed):
    rng = random.Random(seed)
    original, estimated = [], []
    for _ in range(3):
        utility = rng.uniform(-0.85, 0.85)
        other_utility = utility + rng.uniform(-0.025, 0.025)
        actions, other_actions = [], []
        for _ in range(2):
            charge = rng.uniform(0.03, 0.2)
            other_charge = charge + rng.uniform(-0.015, 0.015)
            probability = Fraction(rng.randint(20, 80), 100)
            other_probability = probability + Fraction(rng.randint(-3, 3), 100)
            successors = rng.sample(range(3), 2)
            actions.append(Refinement(1, charge, (
                Outcome(probability, successors[0]), Outcome(1 - probability, successors[1]),
            )))
            other_actions.append(Refinement(1, other_charge, (
                Outcome(other_probability, successors[0]),
                Outcome(1 - other_probability, successors[1]),
            )))
        original.append(State(utility, 1, tuple(actions)))
        estimated.append(State(other_utility, 1, tuple(other_actions)))
    return Model(tuple(original), 3, 2), Model(tuple(estimated), 3, 2)


def diagnostics():
    fixture_results = {}
    for name, model in fixtures().items():
        value, policy, leaves = optimize(model)
        fixture_results[name] = {
            "value": value, "root_action": "emit" if policy.action is None else policy.action,
            "feasible_policy_count": len(enumerate_policies(model, 0, model.horizon, model.budget)),
            "realized_costs": sorted({leaf.cost for leaf in leaves}),
            "terminal_law": [{"probability": str(leaf.probability), "utility": leaf.utility,
                              "cost": leaf.cost} for leaf in leaves],
        }
    gaps, ratios, errors = [], [], []
    for seed in range(128):
        truth, approximation = perturbed_pair(seed)
        actual = optimize(truth)
        predicted = optimize(approximation)
        realized = certainty_equivalent(policy_leaves(truth, predicted[1], 0, truth.budget))
        bound = model_error_bound(truth, approximation)
        gap = actual[0] - realized
        gaps.append(gap)
        ratios.append(gap / bound["policy_gap_bound"])
        errors.append(abs(actual[0] - predicted[0]))
    probabilities, value = kl_optimum((0.1, 0.7, -0.4), (0.6, 0.3, 0.1), 0.3)
    return {
        "fixtures": fixture_results,
        "finite_model_error": {"seeds": 128, "max_true_policy_gap": max(gaps),
                               "max_gap_over_bound": max(ratios), "max_value_error": max(errors)},
        "policy_kl": {"probabilities": probabilities, "optimal_value": value, "temperature": 0.3},
        "variance_comparison": {"time_sharing": 3.25, "simultaneous_independent": 2.3125,
                                "simultaneous_common_driver": 3.0625},
        "state_dependent_generator": {"old_stationary_times_new_generator": [0.5, -0.5],
                                      "new_stationary": [2 / 3, 1 / 3]},
    }


def export_cases():
    models = list(fixtures().items()) + [(f"random_expected_{seed}", perturbed_pair(seed)[0])
                                       for seed in range(16)]
    # Exercise the Rust CE's small-eta and log-sum-exp branches against Decimal.
    for seed in range(4):
        base = perturbed_pair(seed)[0]
        for eta in (1e-9, 1.0, 1000.0):
            models.append((f"random_entropic_{seed}_eta_{eta}",
                           Model(base.states, base.budget, base.horizon, eta)))
    cases = []
    for name, model in models:
        queries = []
        for steps, budget, state in itertools.product(
            range(model.horizon + 1), range(model.budget + 1), range(len(model.states))
        ):
            result = optimize(model, state, steps, budget)
            queries.append({"steps": steps, "budget": budget, "state": state,
                            "expected": None if result is None else {
                                "action": "emit" if result[1].action is None else "refine",
                                "index": result[1].action, "value": result[0],
                            }})
        cases.append({
            "name": name, "budget_units": model.budget, "horizon": model.horizon,
            "risk_aversion": model.risk_aversion,
            "states": [{"emit_utility": state.utility, "emit_units": state.emit_cost,
                        "refinements": [{"cost_units": action.cost, "utility_charge": action.charge,
                                         "outcomes": [{"probability": float(o.probability),
                                                       "probability_rational": str(o.probability),
                                                       "next_state": o.next_state}
                                                      for o in action.outcomes]}
                                        for action in state.actions]} for state in model.states],
            "queries": queries,
        })
    return {"schema": "hepta.generation-control.independent-reference.v1",
            "oracle": "complete contingent policy enumeration; full terminal-law evaluation",
            "feasibility": "immediate joint emission reserve at every visited state",
            "reference_ce_precision_digits": 80, "cases": cases}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("REFERENCE_RESULTS.json"))
    parser.add_argument("--cases", type=Path, default=Path("CONTROL_CASES.json"))
    arguments = parser.parse_args()
    directory = Path(__file__).resolve().parent
    started = time.monotonic()
    tests = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_reference_control"],
                           cwd=directory, capture_output=True, text=True, check=False)
    result = {
        "schema": "hepta.generation-control.reference-results.v1",
        "report_date": "2026-12-14", "python": platform.python_version(),
        "test_command": [sys.executable, "-m", "unittest", "-v", "test_reference_control"],
        "test_exit_code": tests.returncode, "test_output": tests.stdout + tests.stderr,
        "rust_compilation": "not executed by this reference runner",
        "source_sha256": {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                          for name in ("reference_control.py", "test_reference_control.py")},
    }
    if tests.returncode == 0:
        result["diagnostics"] = diagnostics()
        cases = export_cases()
        arguments.cases.write_text(json.dumps(cases, indent=2, allow_nan=False) + "\n")
        result["differential_fixture"] = {
            "file": str(arguments.cases), "case_count": len(cases["cases"]),
            "query_count": sum(len(case["queries"]) for case in cases["cases"]),
            "sha256": hashlib.sha256(arguments.cases.read_bytes()).hexdigest(),
        }
    result["elapsed_seconds"] = time.monotonic() - started
    arguments.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(tests.stdout + tests.stderr, end="")
    print(json.dumps({"result_file": str(arguments.output), "tests_exit_code": tests.returncode,
                      "elapsed_seconds": result["elapsed_seconds"]}))
    raise SystemExit(tests.returncode)


if __name__ == "__main__":
    main()
