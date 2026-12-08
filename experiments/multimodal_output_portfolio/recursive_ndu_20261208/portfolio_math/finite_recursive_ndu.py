"""Exact finite, positive-domain, non-entropic recursive output control.

The full model is a mathematical reference. It runs no encoder, neural kernel,
optimizer or media codec. Randomized root-policy selection is a separately
declared information-resolution convention, not a theorem about all behavioral
randomization under recursive preferences.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
import hashlib
import json
from pathlib import Path


SCHEMA = "hepta.finite-positive-recursive-ndu.v1"
MODALITIES = ("text", "image")
ORDER = (
    "STOP",
    "REFINE_TEXT_AND_DELIVER",
    "REFINE_IMAGE_AND_DELIVER",
    "BALANCED_AND_DELIVER",
    "QUERY",
)
Node = tuple[str, int, int]


def pack(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): pack(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [pack(v) for v in value]
    return value


def identity(value):
    return hashlib.sha256(
        json.dumps(pack(value), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def harmonic(probabilities, values):
    """Certainty equivalent for increasing concave u(v)=-1/v on v>0."""
    if len(probabilities) != len(values) or not probabilities:
        raise ValueError("A complete conditional law is required")
    if sum(probabilities) != 1 or any(p < 0 for p in probabilities):
        raise ValueError("Probabilities must be jointly normalized")
    if any(p > 0 and v <= 0 for p, v in zip(probabilities, values, strict=True)):
        raise ValueError(
            "The registered harmonic profile requires positive continuation utility"
        )
    return 1 / sum(
        (p / v for p, v in zip(probabilities, values, strict=True) if p), F(0)
    )


@dataclass(frozen=True)
class Outcome:
    probability: F
    next_state: str | None
    terminal_utility: F | None
    cost: int
    duration: int
    delivered: tuple[str, ...] = ()


@dataclass(frozen=True)
class Action:
    name: str
    instant: F
    discount: F
    outcomes: tuple[Outcome, ...]

    def validate(self):
        if (
            self.name not in ORDER
            or not 0 <= self.instant <= 10
            or not 0 <= self.discount <= 1
        ):
            raise ValueError("Unregistered bounded instant/discount/action")
        if not self.outcomes or sum(row.probability for row in self.outcomes) != 1:
            raise ValueError("Incomplete conditional outcome law")
        for row in self.outcomes:
            if (
                row.probability < 0
                or type(row.cost) is not int
                or type(row.duration) is not int
            ):
                raise ValueError("Invalid probability or exact cost/duration")
            if row.cost < 1 or row.duration < 1:
                raise ValueError("Delivery/query are charged; time must advance")
            terminal = row.next_state is None
            if terminal != (row.terminal_utility is not None):
                raise ValueError(
                    "Each outcome must be a successor or an independent terminal value"
                )
            if terminal and (
                not 0 < row.terminal_utility <= 10 or row.delivered != MODALITIES
            ):
                raise ValueError(
                    "Terminal outcome lacks positive bounded utility or complete delivery"
                )
            if not terminal and row.delivered:
                raise ValueError("A query has not delivered the required portfolio")

    def aggregate(self, values):
        self.validate()
        m = harmonic(tuple(row.probability for row in self.outcomes), values)
        unprojected = self.instant + self.discount * m
        projected = min(F(10), max(F(0), unprojected))
        if projected <= 0:
            raise ValueError("Continuation left the positive harmonic operating domain")
        return projected


def model():
    result = {}
    for state in ("unknown", "type0", "type1"):
        rows = []
        rows.append(
            Action("STOP", F(0), F(1), (Outcome(F(1), None, F(1), 1, 1, MODALITIES),))
        )
        for index, name in enumerate(ORDER[1:3]):
            if state == "unknown":
                hit = F(1, 2)
            else:
                hit = F(3, 4) if state == f"type{index}" else F(1, 4)
            rows.append(
                Action(
                    name,
                    F(1, 2),
                    F(1, 2),
                    (
                        Outcome(hit, None, F(9), 1, 1, MODALITIES),
                        Outcome(1 - hit, None, F(1), 1, 1, MODALITIES),
                    ),
                )
            )
        rows.append(
            Action(
                "BALANCED_AND_DELIVER",
                F(1, 2),
                F(1, 2),
                (Outcome(F(1), None, F(2), 1, 1, MODALITIES),),
            )
        )
        if state == "unknown":
            rows.append(
                Action(
                    "QUERY",
                    F(0),
                    F(7, 8),
                    (
                        Outcome(F(1, 2), "type0", None, 1, 1),
                        Outcome(F(1, 2), "type1", None, 1, 1),
                    ),
                )
            )
        for row in rows:
            row.validate()
        result[state] = tuple(rows)
    return result


class Solver:
    def __init__(self):
        self.kernel = model()

    @lru_cache(None)
    def admitted(self, node):
        state, budget, time_left = node
        if state not in self.kernel or budget < 1 or time_left < 1:
            return ()
        accepted = []
        for action in self.kernel[state]:
            possible = True
            for row in action.outcomes:
                if not row.probability:
                    continue
                if row.cost > budget or row.duration > time_left:
                    possible = False
                    break
                if row.next_state is not None and not self.admitted(
                    (row.next_state, budget - row.cost, time_left - row.duration)
                ):
                    possible = False
                    break
            if possible:
                accepted.append(action)
        return tuple(accepted)

    def domain(self, root):
        order, seen = [], set()

        def visit(node):
            if node in seen:
                return
            seen.add(node)
            order.append(node)
            for action in self.admitted(node):
                for row in action.outcomes:
                    if row.probability and row.next_state is not None:
                        visit(
                            (row.next_state, node[1] - row.cost, node[2] - row.duration)
                        )

        visit(root)
        return tuple(order)

    @lru_cache(None)
    def bellman(self, node):
        scores = []
        for action in self.admitted(node):
            continuation = tuple(
                row.terminal_utility
                if row.next_state is None
                else self.bellman(
                    (row.next_state, node[1] - row.cost, node[2] - row.duration)
                )["value"]
                for row in action.outcomes
            )
            scores.append(
                {"action": action.name, "value": action.aggregate(continuation)}
            )
        if not scores:
            raise ValueError("No legal full-delivery continuation")
        chosen = max(scores, key=lambda row: row["value"])
        return {
            "node": node,
            "value": chosen["value"],
            "chosen_action": chosen["action"],
            "action_values": scores,
        }

    def evaluate(self, root, policy):
        @lru_cache(None)
        def visit(node):
            options = {action.name: action for action in self.admitted(node)}
            action = options[policy[node]]
            continuation, shortfall, cost, paths = [], F(0), F(0), []
            for row in action.outcomes:
                if row.next_state is None:
                    utility = row.terminal_utility
                    a, c = F(utility < 2), F(row.cost)
                    branch_paths = [
                        {
                            "probability": F(1),
                            "terminal_utility": utility,
                            "shortfall": a,
                            "cost": row.cost,
                            "duration": row.duration,
                            "delivered": row.delivered,
                            "actions": [action.name],
                        }
                    ]
                else:
                    child = visit(
                        (row.next_state, node[1] - row.cost, node[2] - row.duration)
                    )
                    utility, a, c = (
                        child["utility"],
                        child["shortfall"],
                        row.cost + child["expected_cost"],
                    )
                    branch_paths = [
                        {
                            **path,
                            "cost": row.cost + path["cost"],
                            "duration": row.duration + path["duration"],
                            "actions": [action.name, *path["actions"]],
                        }
                        for path in child["complete_terminal_law"]
                    ]
                continuation.append(utility)
                shortfall += row.probability * a
                cost += row.probability * c
                paths.extend(
                    {**path, "probability": row.probability * path["probability"]}
                    for path in branch_paths
                )
            assert sum(path["probability"] for path in paths) == 1
            assert max(path["cost"] for path in paths) <= node[1]
            assert max(path["duration"] for path in paths) <= node[2]
            return {
                "utility": action.aggregate(tuple(continuation)),
                "shortfall": shortfall,
                "expected_cost": cost,
                "maximum_path_cost": max(path["cost"] for path in paths),
                "complete_terminal_law": paths,
            }

        return visit(root)

    @lru_cache(None)
    def history_trees(self, node):
        count = 0
        for action in self.admitted(node):
            branch_counts = [
                1
                if row.next_state is None
                else self.history_trees(
                    (row.next_state, node[1] - row.cost, node[2] - row.duration)
                )
                for row in action.outcomes
                if row.probability
            ]
            product_count = 1
            for branch_count in branch_counts:
                product_count *= branch_count
            count += product_count
        return count


def root_coin_optimum(policies, cap):
    """One fresh root coin with H of conditional policy utilities, and ordinary P cap.

    This declared class is not all arbitrarily timed behavioral randomization.
    Its transformed objective is sum w/U, not an exponential moment of payoff.
    """
    if not 0 <= cap <= 1:
        raise ValueError("Shortfall cap outside [0,1]")
    candidates = []
    for row in policies:
        if row["shortfall"] <= cap:
            candidates.append((1 / row["utility"], [(row["id"], F(1))]))
    for left_index, left in enumerate(policies):
        for right in policies[left_index + 1 :]:
            a, b = left["shortfall"], right["shortfall"]
            if a == b or not min(a, b) <= cap <= max(a, b):
                continue
            weight_left = (cap - b) / (a - b)
            objective = (
                weight_left / left["utility"] + (1 - weight_left) / right["utility"]
            )
            support = [(left["id"], weight_left), (right["id"], 1 - weight_left)]
            candidates.append(
                (objective, [(name, weight) for name, weight in support if weight])
            )
    if not candidates:
        return {"status": "infeasible", "cap": cap}
    inverse, support = min(candidates, key=lambda row: row[0])
    lam = F(8, 21) if cap < F(1, 4) else F(0)
    inequalities = [
        1 / row["utility"] + lam * (row["shortfall"] - cap) - inverse
        for row in policies
    ]
    assert min(inequalities) == 0 and all(value >= 0 for value in inequalities)
    lookup = {row["id"]: row for row in policies}
    assert sum(weight for _, weight in support) == 1
    a = sum(weight * lookup[name]["shortfall"] for name, weight in support)
    assert a <= cap
    return {
        "status": "optimal_in_declared_root_coin_class",
        "cap": cap,
        "utility": 1 / inverse,
        "inverse_utility_objective": inverse,
        "shortfall": a,
        "lambda_inverse_utility_units": lam,
        "dual_gap": F(0),
        "support": [{"policy_id": name, "weight": weight} for name, weight in support],
        "all_policy_dual_inequalities": len(inequalities),
    }


def counterexamples():
    half = (F(1, 2), F(1, 2))
    terminal = (F(1), F(9))
    early = harmonic(half, tuple(F(1, 2) + value / 2 for value in terminal))
    late = F(1, 2) + harmonic(half, terminal) / 2
    assert early == F(5, 3) and late == F(7, 5)
    assert harmonic(half, (F(1), F(9))) == F(9, 5)
    mixed = harmonic(half, (F(1), F(4)))
    assert mixed == F(8, 5) and mixed != F(5, 2)
    shifted = harmonic(half, (F(2), F(5)))
    assert shifted == F(20, 7) and shifted != mixed + 1
    plug_in_two = F(1, 4) * 1 + F(1, 2) * F(9, 5) + F(1, 4) * 9
    assert plug_in_two == F(17, 5) > F(9, 5)
    deriv = (F(32, 25), F(2, 25))
    assert sum(deriv) == F(34, 25) > 1
    invalid = Action(
        "STOP", F(0), F(-1), (Outcome(F(1), None, F(1), 1, 1, MODALITIES),)
    )
    try:
        invalid.validate()
    except ValueError:
        negative_discount_rejected = True
    else:
        raise AssertionError("Negative continuation weight must be rejected")
    return {
        "same_terminal_distribution_different_information_timing": {
            "terminal_values": terminal,
            "probabilities": half,
            "same_intermediate_instant": F(1, 2),
            "same_intermediate_discount": F(1, 2),
            "early_resolution_utility": early,
            "late_resolution_utility": late,
            "no_controls_or_different_terminal_marginal_needed": True,
        },
        "mean_only_transition_invalid": {
            "risky_mean": F(5),
            "constant_mean": F(5),
            "risky_harmonic_utility": F(9, 5),
            "constant_harmonic_utility": F(5),
        },
        "root_coin_utility_not_arithmetic": {
            "actual_harmonic": mixed,
            "incorrect_arithmetic": F(5, 2),
        },
        "not_translation_invariant": {
            "shifted_harmonic": shifted,
            "old_harmonic_plus_shift": mixed + 1,
        },
        "conditional_plugin_bias": {
            "population": F(9, 5),
            "expected_K1_plugin": F(5),
            "expected_K2_plugin": plug_in_two,
        },
        "continuation_sensitivity_not_a_probability_tilt": {
            "derivatives": deriv,
            "sum": sum(deriv),
        },
        "negative_continuation_weight_breaks_local_improvement": {
            "child_options": (F(1), F(2)),
            "child_greedy": F(2),
            "parent_after_child_greedy": F(-2),
            "parent_optimal_over_both": F(-1),
            "unregistered_negative_discount_rejected": negative_discount_rejected,
        },
    }


def build():
    solver = Solver()
    root = ("unknown", 2, 2)
    nodes = solver.domain(root)
    assert len(nodes) == 3
    policies = []
    for index, choices in enumerate(
        product(*(tuple(a.name for a in solver.admitted(node)) for node in nodes))
    ):
        policy = dict(zip(nodes, choices, strict=True))
        policies.append(
            {
                "id": f"policy-{index:03d}",
                "actions": choices,
                **solver.evaluate(root, policy),
            }
        )
    assert len(policies) == 80 and solver.history_trees(root) == 20
    dynamic = solver.bellman(root)
    assert max(row["utility"] for row in policies) == dynamic["value"] == F(7, 4)
    no_query = max(row["utility"] for row in policies if row["actions"][0] != "QUERY")
    assert no_query == F(3, 2)
    assert solver.bellman(("unknown", 1, 2))["value"] == F(3, 2)
    caps = (F(0), F(1, 8), F(1, 4), F(1, 2), F(1))
    mixtures = [root_coin_optimum(policies, cap) for cap in caps]
    assert mixtures[1]["utility"] == F(21, 13)
    return {
        "schema": SCHEMA,
        "arithmetic": "Fraction exact; no transcendental comparisons",
        "root": root,
        "nodes_in_policy_order": nodes,
        "registered_harmonic_positive_domain": True,
        "ordinary_terminal_shortfall": "1{independent_terminal_utility < 2}",
        "all_terminal_actions_deliver": MODALITIES,
        "all_actions_charge_physical_cost": True,
        "physical_cost_in_this_profile": "hard pathwise budget; no additional monetary utility penalty",
        "discount_profile": "registered action-dependent continuation coefficient; not assumed gamma**duration",
        "independent_external_terminal_values_fixed": True,
        "complete_markov_policies": len(policies),
        "complete_root_history_trees": solver.history_trees(root),
        "bellman_nodes": [solver.bellman(node) for node in nodes],
        "policies": policies,
        "optimal_deterministic_utility": dynamic["value"],
        "best_no_query_utility": no_query,
        "one_credit_budget_optimal_utility": solver.bellman(("unknown", 1, 2))["value"],
        "constrained_root_coin_solutions": mixtures,
        "root_coin_scope": "one independent root policy coin evaluated by H of conditional policy utilities; not all behavioral randomization timings",
        "counterexamples": counterexamples(),
        "new_neural_requests": 0,
        "optimizer_updates": 0,
        "general_NDU_or_neural_global_optimality_claimed": False,
        "Q32_runtime_byte_parity_claimed": False,
    }


def main():
    result = pack(build())
    path = Path(__file__).with_name("FINITE_RECURSIVE_NDU_RESULT.json")
    path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(
        json.dumps(
            {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "complete_markov_policies": result["complete_markov_policies"],
                "complete_root_history_trees": result["complete_root_history_trees"],
                "optimal_utility": result["optimal_deterministic_utility"],
                "best_no_query": result["best_no_query_utility"],
                "new_neural_requests": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
