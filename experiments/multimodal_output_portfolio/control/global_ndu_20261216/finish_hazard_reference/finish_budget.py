"""Prospective integer FINISH/CONTINUE topology; no model calls or sampling."""
from dataclasses import dataclass
from fractions import Fraction

MAX_GRID_STEPS = 64
MAX_EXACT_COUNT = 2**53


def integer(value, name, minimum):
    if (type(value) is not int or value < minimum
            or value > MAX_EXACT_COUNT):
        raise ValueError(f"{name} must be an int in [{minimum}, 2**53]")
    return value


def rational(value, name):
    if type(value) not in (str, int):
        raise TypeError(f"{name} must be an exact string or int")
    try:
        result = Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{name} must be a finite rational") from exc
    if result < 0:
        raise ValueError(f"{name} must be nonnegative")
    return result


@dataclass(frozen=True)
class Budget:
    total: int
    grid_steps: int
    init: int
    policy: int
    field: int
    output: int

    def __post_init__(self):
        integer(self.total, "total", 0)
        integer(self.grid_steps, "grid_steps", 1)
        if self.grid_steps > MAX_GRID_STEPS:
            raise ValueError("reference supports at most 64 grid steps")
        for name in ("init", "output"):
            integer(getattr(self, name), name, 0)
        for name in ("policy", "field"):
            integer(getattr(self, name), name, 1)
        if self.total < self.init + self.field + self.output:
            raise ValueError("cannot reserve one FINISH field and output")


@dataclass(frozen=True)
class Fees:
    init: str = "1/50"
    policy: str = "1/100"
    field: str = "1/100"
    output: str = "1/200"

    def exact(self):
        return {name: rational(getattr(self, name), name)
                for name in ("init", "policy", "field", "output")}


@dataclass(frozen=True)
class Terminal:
    prefix_steps: int
    voluntary: bool
    forced_causes: tuple
    planned_policy_calls: int
    planned_field_queries: int
    planned_backbone_nfe: int
    planned_spent: int
    planned_remaining: int


@dataclass(frozen=True)
class Topology:
    budget: Budget
    terminals: tuple

    @property
    def decisions(self):
        return len(self.terminals) - 1


def build_topology(budget):
    if type(budget) is not Budget:
        raise TypeError("budget must be Budget")
    # R excludes a real field query to u=1 and terminal output transformation.
    reserve = budget.field + budget.output
    remaining = budget.total - budget.init - reserve
    rows = []
    k = 0
    while True:
        causes = []
        if k == budget.grid_steps - 1:
            causes.append("last_segment")
        if remaining < budget.policy + budget.field:
            causes.append("budget")
        voluntary = not causes
        policy_calls = k + int(voluntary)
        fields = k + 1
        spent = (budget.init + budget.output + fields * budget.field
                 + policy_calls * budget.policy)
        rows.append(Terminal(k, voluntary, tuple(causes), policy_calls, fields,
                             2 * fields, spent, budget.total - spent))
        if causes:
            break
        remaining -= budget.policy + budget.field
        k += 1
    return Topology(budget, tuple(rows))


def checked_topology(topology):
    if type(topology) is not Topology:
        raise TypeError("topology must be Topology")
    if topology != build_topology(topology.budget):
        raise ValueError("topology must equal the canonical budget construction")
    return topology


def fee_vector(topology, fees):
    checked_topology(topology)
    if type(fees) is not Fees:
        raise TypeError("fees must be Fees")
    f = fees.exact()
    values = tuple(f["init"] + f["output"]
                   + row.planned_field_queries * f["field"]
                   + row.planned_policy_calls * f["policy"]
                   for row in topology.terminals)
    if max(values) > 1:
        raise ValueError("this reference requires total fee <= 1")
    return values
