"""Source-only contracts for independent Q147 one-coordinate inverse families.

No admission, input load, candidate construction, model call, or algorithm runs
at import. The declaration of a digest is not a proof of the bytes it names.
"""
from dataclasses import dataclass
from typing import Protocol

PARENT_SHA256 = "563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86"
FAMILIES_SHA256 = "5ee65e47f1c4182ad38052b3bec9ced1601a1e4d0a9cf8aab0ac37b48c0356ce"
H48_SHA256 = "9ddbf252b21a1d1268279c99503bfc33693d146a2885f702a83f73f9a30dd556"
K32 = 0x7f7fffff
MAX_RANK = 2 * K32
STATES = 319
COORDINATES = 147


def need(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class RankInterval:
    lower: int
    upper: int

    def __post_init__(self):
        need(type(self.lower) is int and 0 <= self.lower <= MAX_RANK + 1,
             "finite rank lower or one-past sentinel")
        need(type(self.upper) is int and -1 <= self.upper <= MAX_RANK,
             "finite rank upper or one-before sentinel")

    @property
    def empty(self):
        return self.lower > self.upper


EMPTY = RankInterval(1, 0)


@dataclass(frozen=True)
class HalfLine:
    direction: str
    numerator: int
    denominator: int
    closed: bool

    def __post_init__(self):
        need(self.direction in ("GE", "LE"), "oriented weight half-line")
        need(type(self.closed) is bool, "explicit endpoint closure")
        need(type(self.numerator) is int and
             abs(self.numerator).bit_length() <= 1617,
             "declared bounded inverse-cut numerator")
        need(type(self.denominator) is int and
             0 < self.denominator <= 1 << 1075,
             "positive denominator, inclusive 2^1075 bound")


@dataclass(frozen=True)
class Family:
    coordinate: int
    parent_f32_word: int
    geometric: RankInterval | None
    original_record_index: int


@dataclass(frozen=True)
class FixedState:
    state: int
    h48_words: tuple[int, ...]
    stop_call_put_words: tuple[int, int, int]
    legal_mask: int
    inner_actions: tuple[int, ...]
    outer_actions: tuple[int, ...]


@dataclass(frozen=True)
class BoundPlanningProblem:
    parent_checkpoint_sha256: str
    original_families_sha256: str
    world_sha256: str
    h48_sha256: str
    admission_receipt_sha256: str
    parent_q147_words: tuple[int, ...]
    families: tuple[Family, ...]
    states: tuple[FixedState, ...]
    inner_qualification_sha256: str
    outer_qualification_sha256: str
    complete_parent_non_q_and_h_provenance_bound: bool


class WorkLedger(Protocol):
    def hit(self, operation: str, amount: int = 1) -> None: ...
    def check(self) -> None: ...


class ExactSequentialBackend(Protocol):
    """Exact word semantics, not a promise about an arbitrary BLAS backend."""
    implementation_sha256: str
    numeric_profile_sha256: str

    def mul(self, left: int, right: int) -> int: ...
    def add(self, left: int, right: int) -> int: ...
    def compare(self, left: int, right: int) -> int: ...
    def next_distinct(self, word: int) -> int: ...
    def inverse_add(self, threshold: int, constant: int) -> int: ...
    def lower_midpoint_scaled1075(self, threshold: int) -> tuple[int, bool]: ...
    def signed_units1074(self, word: int) -> int: ...
    def validate_finite_bound(self, word: int, power: int) -> None: ...
    def lift_f32(self, word: int) -> int: ...


def admit_real_saved_inputs(protocol, check_budget, retain_json, progress):
    """Source-only bound-factory revision; no installed production admission.

    This explicit call verifies the entire original-artifact chain and writes
    its full receipt before returning a problem. It accepts no caller Boolean
    or asserted digest in place of the actual fixed source and data files.
    The original NotImplemented version is retained separately and unchanged.
    """
    from all147_admission import admit_real_saved_inputs as bound_factory
    return bound_factory(protocol, check_budget, retain_json, progress)
