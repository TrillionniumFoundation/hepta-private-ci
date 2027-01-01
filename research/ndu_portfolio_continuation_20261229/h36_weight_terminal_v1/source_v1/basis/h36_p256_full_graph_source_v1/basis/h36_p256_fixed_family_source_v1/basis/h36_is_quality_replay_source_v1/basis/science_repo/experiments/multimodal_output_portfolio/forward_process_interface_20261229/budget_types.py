"""Exact resource vectors and immutable identities for the research budget owner."""
import hashlib
import json
import re
from dataclasses import asdict, dataclass


MAX_INTEGER = (1 << 63) - 1


class BudgetError(ValueError):
    """Admission or recovery was rejected before any adapter invocation."""


def integer(value, name):
    if type(value) is not int or not 0 <= value <= MAX_INTEGER:
        raise BudgetError(f"invalid {name}")
    return value


def identifier(value):
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", value) is None:
        raise BudgetError("invalid identifier")
    return value


def digest(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise BudgetError("invalid digest")
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest_json(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def action_set_digest(actions):
    actions = tuple(actions)
    if not actions or len(actions) > 32 or len(set(actions)) != len(actions):
        raise BudgetError("invalid action set")
    for action in actions:
        identifier(action)
    return digest_json(sorted(actions))


@dataclass(frozen=True)
class Cost:
    dense_macs: int = 0
    neural_calls: int = 0
    events: int = 0
    output_bytes: int = 0

    def __post_init__(self):
        for name, value in asdict(self).items():
            integer(value, name)

    def subtract(self, other):
        left, right = asdict(self), asdict(other)
        if any(right[name] > value for name, value in left.items()):
            raise BudgetError("budget exhausted")
        return Cost(**{name: value - right[name] for name, value in left.items()})


@dataclass(frozen=True)
class Binding:
    model_generation: str
    objective_digest: str
    legal_actions_digest: str
    support_digest: str
    resource_profile_digest: str

    def __post_init__(self):
        for value in asdict(self).values():
            digest(value)


@dataclass(frozen=True)
class Frontier:
    run_id: str
    process_id: str
    epoch: int
    revision: int
    state_digest: str

    def __post_init__(self):
        identifier(self.run_id)
        identifier(self.process_id)
        integer(self.epoch, "epoch")
        integer(self.revision, "revision")
        digest(self.state_digest)


@dataclass(frozen=True)
class Ticket:
    frontier: Frontier
    operation_id: str
    action: str
    cost: Cost

    def __post_init__(self):
        if not isinstance(self.frontier, Frontier) or not isinstance(self.cost, Cost):
            raise BudgetError("invalid ticket types")
        identifier(self.operation_id)
        identifier(self.action)


def frontier_from_mapping(value):
    return Frontier(**value)


def ticket_from_mapping(value):
    return Ticket(Frontier(**value["frontier"]), value["operation_id"],
                  value["action"], Cost(**value["cost"]))
