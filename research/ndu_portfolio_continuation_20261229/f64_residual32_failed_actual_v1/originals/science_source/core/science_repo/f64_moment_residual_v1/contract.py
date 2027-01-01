"""Nominal word inputs and immutable exact mathematical outputs."""
from dataclasses import dataclass
from fractions import Fraction
from .arithmetic import WorkReceipt

MIN_SCALE_WORD = 0x3e45798ee2308c3a
MAX_ATOMS = 4
MAX_COUNT = 1000000000
MAX_WIRE_BYTES = 3145728


@dataclass(frozen=True)
class ProfileWords:
    delta: int
    rho: int
    lam: int
    beta: int
    bound: int
    reward_bound: int


@dataclass(frozen=True)
class CountAtomWords:
    count: int
    value: int


@dataclass(frozen=True)
class WordProblem:
    profile: ProfileWords
    atoms: tuple
    reward: int
    candidate: int


@dataclass(frozen=True)
class Interval:
    lower: Fraction
    upper: Fraction


@dataclass(frozen=True)
class ResidualEnclosure:
    source_words: bytes
    mean: Fraction
    variance: Fraction
    sqrt_interval: Interval | None
    risk_interval: Interval
    log_cosh_interval: Interval | None
    h_point_interval: Interval
    rhs_interval: Interval
    residual_interval: Interval
    root_interval: Interval
    absolute_error_interval: Interval
    derivative_lower: Fraction
    derivative_upper: Fraction
    error_upper_f64_word: int
    wire: bytes
    work: WorkReceipt
    scope: str = "EXACT_REAL_PROBLEM_OF_SUPPLIED_F64_WORDS"
    execution_authority: str = "DENY_ALL"
    native_origin: None = None
    physical_cost: None = None
    model_error: None = None
    probability_projection_error: None = None
