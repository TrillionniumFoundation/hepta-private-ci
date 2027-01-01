"""SOURCE_ONLY successor types; the old affine Profile/admission stay unchanged."""
from dataclasses import dataclass
from fractions import Fraction

from variance_history_types import (
    Action, Arithmetic, Band, History, ONE, Outcome, ZERO, band, exact,
    ident, require, wire,
)
from r381_general_h_bridge import (
    DECLARED_TARGET, HSpec, PROFILE_TARGET, SOURCE_TARGET, original_spec,
)

MAX_HISTORIES = 32
MAX_ACTIONS = 4
MAX_OUTCOMES = 4
MAX_DEPTH = 4


@dataclass(frozen=True)
class NonlinearProfile:
    beta: Fraction
    delta: Fraction
    payoff: Band
    h: HSpec
    sqrt_bits: int = 48
    inverse_bits: int = 48
    rhs_grid_bits: int = 128
    domain_point_bits: int = 128


@dataclass(frozen=True)
class NonlinearSetup:
    common_cost: Band
    incremental_candidate_cost: Band
    common_rate: Band
    domain: Band
    stage: str = "BEFORE_COMMON_LOGCOSH_SETUP_H"


@dataclass(frozen=True)
class NonlinearProblem:
    objective_id: str
    epoch_id: str
    clock_id: str
    tariff_id: str
    information: str
    horizon: int
    root: str
    histories: dict
    profile: NonlinearProfile
    setup: object = None


def inside(inner, outer):
    return outer.lo <= inner.lo <= inner.hi <= outer.hi


def validate_h(spec):
    require(type(spec) is HSpec, "exact nonlinear HSpec required")
    require(type(spec.target) is str
            and spec.target in (DECLARED_TARGET, SOURCE_TARGET, PROFILE_TARGET), "declared nonlinear H target")
    exact(spec.a, "H.a")
    exact(spec.b, "H.b")
    require(abs(spec.a) <= 1 << 16 and abs(spec.b) <= 1 << 16,
            "H coefficient magnitude")
    require(spec.a > abs(spec.b), "H strict global positive slope")
    exact(spec.domain_low, "H.domain_low", 512)
    exact(spec.domain_high, "H.domain_high", 512)
    require(-(1 << 20) <= spec.domain_low < spec.domain_high <= 1 << 20,
            "H bounded ordered global domain")
    if spec.target != DECLARED_TARGET:
        original = original_spec(spec.target, spec.domain_low, spec.domain_high)
        require((spec.a, spec.b) == (original.a, original.b),
                "original nonlinear H coefficient mismatch")


def local_spec(profile, domain):
    require(inside(domain, Band(profile.h.domain_low, profile.h.domain_high)),
            "local root domain outside global H domain")
    require(domain.lo < domain.hi, "nonlinear inverse needs a strict root domain")
    return HSpec(profile.h.target, profile.h.a, profile.h.b, domain.lo, domain.hi)


def slope_bounds(profile, domain):
    a, b = profile.h.a, profile.h.b
    low, high = a - abs(b), a + abs(b)
    if domain.hi <= ZERO:
        low, high = ((a-b, a) if b >= ZERO else (a, a-b))
    elif domain.lo >= ZERO:
        low, high = ((a, a+b) if b >= ZERO else (a+b, a))
    require(ZERO < low <= high, "positive local slope bounds")
    return low, high


def signed_inverse_difference(delta, lower_slope, upper_slope, lower, arithmetic):
    """Difference of two inverse values, not inverse of a difference."""
    require(ZERO < lower_slope <= upper_slope, "signed difference slopes")
    if lower:
        denominator = upper_slope if delta >= ZERO else lower_slope
    else:
        denominator = lower_slope if delta >= ZERO else upper_slope
    return arithmetic.div(delta, denominator)
