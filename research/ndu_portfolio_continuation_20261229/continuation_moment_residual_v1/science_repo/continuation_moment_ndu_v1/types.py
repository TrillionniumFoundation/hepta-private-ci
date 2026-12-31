"""Bounded exact inputs for the fixed M4 profile and one complete frozen critic."""
from dataclasses import dataclass
from fractions import Fraction

MAX_RATIONAL_BITS = 256
MAX_NODES = 127
MAX_ACTIONS = 64
MAX_ACTIONS_PER_NODE = 4
MAX_CHILDREN = 8
MAX_DEPTH = 4


@dataclass(frozen=True)
class MomentBox:
    mean_lower: Fraction | None
    mean_upper: Fraction | None
    second_lower: Fraction | None
    second_upper: Fraction | None


@dataclass(frozen=True)
class DeterministicFee:
    lower: Fraction | None
    upper: Fraction | None


@dataclass(frozen=True)
class TerminalBox:
    lower: Fraction | None
    upper: Fraction | None


@dataclass(frozen=True)
class TargetMoments:
    box: MomentBox | None
    critic_sha256: str
    context_sha256: str


@dataclass(frozen=True)
class ResidualAction:
    name: str
    moments: TargetMoments | None
    fee: DeterministicFee | None
    children: tuple


@dataclass(frozen=True)
class ResidualNode:
    critic: Fraction | None
    terminal: TerminalBox | None
    actions: tuple


@dataclass(frozen=True)
class ResidualProblem:
    task_sha256: str
    critic_sha256: str
    maximum_depth: int
    nodes: tuple


class UnknownInput(ValueError):
    pass


class EmptyMomentSet(ValueError):
    pass


def bounded_fraction(value, attempt, label):
    attempt.tick("endpoint_validations")
    if value is None:
        raise UnknownInput("unknown " + label)
    if (type(value) is not Fraction or value.numerator.bit_length() > MAX_RATIONAL_BITS
            or value.denominator.bit_length() > MAX_RATIONAL_BITS):
        raise ValueError("exact bounded Fraction required: " + label)
    return value


def ratio_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def hex_digest(value, label):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("lowercase SHA256 identity required: " + label)
    return value
