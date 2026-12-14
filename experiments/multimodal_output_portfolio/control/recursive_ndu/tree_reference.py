"""Finite known-kernel recursive NDU with an explicit hard budget state.

Each node represents deployment information (including belief), not a hidden
realized target. The caller supplies genuine conditional probabilities.
This enumerates a declared model, not an unknown learned world. The solver
is an offline reference; its planning work is not free deployed computation.
"""
from dataclasses import dataclass
import math

from risk_reference import ce, support


@dataclass(frozen=True)
class Action:
    name: str
    cost: int
    children: tuple[str, ...]
    probabilities: tuple[float, ...]
    reward: float = 0.0


@dataclass(frozen=True)
class Node:
    depth_left: int
    eta: float
    terminal_values: tuple[float, ...]
    terminal_probabilities: tuple[float, ...]
    emit_cost: int
    actions: tuple[Action, ...] = ()


class FiniteModel:
    def __init__(self, nodes: dict[str, Node], price: float):
        if not nodes or not math.isfinite(price) or price < 0:
            raise ValueError("a finite model and nonnegative price are required")
        self.nodes, self.price = dict(nodes), price
        for key, node in self.nodes.items():
            if type(node.depth_left) is not int or node.depth_left < 0:
                raise ValueError(f"invalid horizon: {key}")
            if type(node.emit_cost) is not int or node.emit_cost < 0:
                raise ValueError(f"invalid emit cost: {key}")
            ce(node.terminal_values, node.eta, node.terminal_probabilities)
            names = {"STOP"}
            for action in node.actions:
                if not action.name or action.name in names:
                    raise ValueError(f"duplicate/reserved action: {key}")
                names.add(action.name)
                if type(action.cost) is not int or action.cost < 0 or not math.isfinite(action.reward):
                    raise ValueError(f"invalid action cost/reward: {key}")
                support([0.0] * len(action.children), action.probabilities)
                for child in action.children:
                    if child not in self.nodes or self.nodes[child].depth_left >= node.depth_left:
                        raise ValueError(f"every edge must strictly lower the horizon: {key}")

    def solve(self, root: str, budget: int, policy: dict[tuple[str, int], str] | None = None):
        """Known-model optimal DP, or a frozen total policy's value and Q.

        STOP wins exact ties. A non-STOP action is legal only if every positive
        probability successor retains its emit reserve. Zero-mass edges impose
        no pathwise constraint. Query actions declare costs and resulting cache
        states like any other action. A supplied policy must specify all states
        reached while evaluating Q, including off-policy candidate successors.
        """
        if type(budget) is not int or budget < 0 or root not in self.nodes:
            raise ValueError("invalid root or integer budget")
        cache, decisions, qvalues = {}, {}, {}

        def visit(key, left):
            pair = (key, left)
            if pair in cache:
                return cache[pair]
            node = self.nodes[key]
            if left < node.emit_cost:
                raise ValueError("entry does not retain the required emit reserve")
            q = {"STOP": ce(node.terminal_values, node.eta, node.terminal_probabilities)
                 - self.price * node.emit_cost}
            for action in node.actions:
                live = [(child, p) for child, p in zip(action.children, action.probabilities) if p > 0]
                if any(action.cost + self.nodes[child].emit_cost > left for child, _ in live):
                    continue
                continuation = [visit(child, left - action.cost) for child, _ in live]
                q[action.name] = (action.reward - self.price * action.cost
                                  + ce(continuation, node.eta, [p for _, p in live]))
            if policy is None:
                selected = max(q, key=q.get)
            else:
                if pair not in policy or policy[pair] not in q:
                    raise ValueError(f"frozen policy missing or infeasible at {pair}")
                selected = policy[pair]
            cache[pair], decisions[pair], qvalues[pair] = q[selected], selected, q
            return cache[pair]

        value = visit(root, budget)
        return {"value": value, "values": cache, "policy": decisions, "qvalues": qvalues,
                "known_model_only": True, "planning_cost_in_deployed_value": False}

    def maximum_path_cost(self, root: str, budget: int, policy: dict[tuple[str, int], str]):
        """Independent walk of actual selected actions, including final emit."""
        node, action = self.nodes[root], policy[(root, budget)]
        if budget < node.emit_cost:
            raise ValueError("policy has insufficient emit reserve")
        if action == "STOP":
            return node.emit_cost
        matches = [a for a in node.actions if a.name == action]
        if not matches:
            raise ValueError("policy selects an unknown action")
        chosen = matches[0]
        used = chosen.cost + max(self.maximum_path_cost(child, budget - chosen.cost, policy)
                                 for child, p in zip(chosen.children, chosen.probabilities) if p > 0)
        if used > budget:
            raise ValueError("policy violates the hard pathwise budget")
        return used

