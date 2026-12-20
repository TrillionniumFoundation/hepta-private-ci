"""Exact rational TV rows on a declared alphabet, including zero counts."""

from dataclasses import dataclass
from fractions import Fraction


def rational(value):
    """Keep the reference profile exact; do not silently rationalize floats."""
    if isinstance(value, (float, bool)):
        raise ValueError("Use integer, rational string or Fraction inputs")
    return Fraction(value)


@dataclass(frozen=True)
class TVRow:
    nominal: tuple
    allowed: tuple
    radius: Fraction

    def __post_init__(self):
        p = tuple(rational(x) for x in self.nominal)
        delta = rational(self.radius)
        n = len(p)
        if not 1 <= n <= 1024 or any(x < 0 for x in p) or sum(p) != 1:
            raise ValueError("The complete nominal row must be a probability vector")
        if not self.allowed or tuple(sorted(set(self.allowed))) != self.allowed:
            raise ValueError("Allowed successor indices must be sorted and unique")
        if any(type(i) is not int or not 0 <= i < n for i in self.allowed):
            raise ValueError("Invalid allowed successor")
        if any(p[i] != 0 for i in range(n) if i not in self.allowed):
            raise ValueError("Nominal mass outside the declared alphabet")
        if not 0 <= delta <= 1:
            raise ValueError("TV radius must be in [0,1]")
        object.__setattr__(self, "nominal", p)
        object.__setattr__(self, "radius", delta)

    @classmethod
    def from_counts(cls, counts, allowed, radius):
        if any(type(x) is not int or x < 0 for x in counts) or sum(counts) == 0:
            raise ValueError("Counts must be nonnegative integers with positive total")
        return cls(tuple(Fraction(x, sum(counts)) for x in counts), tuple(allowed), rational(radius))

    def potential_successors(self):
        return tuple(i for i in self.allowed if self.radius > 0 or self.nominal[i] > 0)


def extreme(row, values, objective):
    """Return an exact extremal value and attaining probability vector."""
    values = tuple(rational(x) for x in values)
    if len(values) != len(row.nominal) or objective not in ("min", "max"):
        raise ValueError("Invalid value vector or objective")
    sign = 1 if objective == "max" else -1
    order = sorted(row.allowed, key=lambda i: (sign * values[i], i))
    target, q, remaining = order[-1], list(row.nominal), row.radius
    for donor in order[:-1]:
        if remaining == 0 or sign * (values[target] - values[donor]) <= 0:
            break
        transfer = min(remaining, q[donor], 1 - q[target])
        q[donor] -= transfer
        q[target] += transfer
        remaining -= transfer
    return sum(x * v for x, v in zip(q, values)), tuple(q)


def reserve_admitted(row, budget, current_emit_cost, action_costs, successor_emit_costs):
    """Check every successor that some member of the TV set can reach."""
    n = len(row.nominal)
    if len(action_costs) != n or len(successor_emit_costs) != n:
        raise ValueError("Missing successor cost")
    quantities = (budget, current_emit_cost, *action_costs, *successor_emit_costs)
    if any(type(x) is not int or x < 0 for x in quantities):
        raise ValueError("Costs and budget must be nonnegative integers")
    if current_emit_cost == 0 or any(x == 0 for x in successor_emit_costs):
        raise ValueError("Emission costs must be positive")
    return current_emit_cost <= budget and all(
        action_costs[i] + successor_emit_costs[i] <= budget
        for i in row.potential_successors()
    )


@dataclass(frozen=True)
class Action:
    row: TVRow
    costs: tuple


def quality_control(terminal_success, emit_costs, actions, horizon, cap):
    """Finite robust reachability with a complete state table and emission reserve.

    Nature observes the chosen action and may choose every conditional row
    separately. The result is exact only for this registered rational profile.
    Choice -1 means emit; None means no admitted policy. Exact ties prefer emit.
    """
    success = tuple(rational(x) for x in terminal_success)
    n = len(success)
    if not 1 <= n <= 64 or len(emit_costs) != n or len(actions) != n:
        raise ValueError("Incomplete finite state model")
    if any(not 0 <= x <= 1 for x in success):
        raise ValueError("Terminal success must be in [0,1]")
    if type(horizon) is not int or not 0 <= horizon <= 16 or type(cap) is not int or not 0 <= cap <= 64:
        raise ValueError("Reference work bounds exceeded")
    if any(type(x) is not int or x <= 0 for x in emit_costs):
        raise ValueError("Invalid emission costs")
    for choices in actions:
        if len(choices) > 8:
            raise ValueError("Reference action bound exceeded")
        for action in choices:
            if len(action.row.nominal) != n or len(action.costs) != n:
                raise ValueError("Action does not use the complete state dictionary")
            if any(type(x) is not int or x <= 0 for x in action.costs):
                raise ValueError("Refinement costs must be positive integers")
    values, decisions = [], []
    for h in range(horizon + 1):
        layer, choices = [], []
        for b in range(cap + 1):
            row_values, row_choices = [], []
            for s in range(n):
                best, selected = (success[s], -1) if emit_costs[s] <= b else (None, None)
                if h and best is not None:
                    for a, action in enumerate(actions[s]):
                        if not reserve_admitted(action.row, b, emit_costs[s], action.costs, emit_costs):
                            continue
                        continuation = [Fraction(0)] * n
                        for successor in action.row.potential_successors():
                            value = values[h - 1][b - action.costs[successor]][successor]
                            if value is None:
                                raise ValueError("An admitted successor lacks a continuation")
                            continuation[successor] = value
                        candidate, _ = extreme(action.row, continuation, "min")
                        if candidate > best:
                            best, selected = candidate, a
                row_values.append(best)
                row_choices.append(selected)
            layer.append(row_values)
            choices.append(row_choices)
        values.append(layer)
        decisions.append(choices)
    return {"values": values, "decisions": decisions}
