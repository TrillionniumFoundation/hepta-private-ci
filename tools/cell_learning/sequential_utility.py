"""Exact sequential comparison of frozen Cell candidates on paired useful-work units.

This module computes a statistical diagnostic. Source authentication, prospective
registration, disjointness of real sources, sampling assumptions, complete cost
accounting, and production adoption remain responsibilities of the owner.
"""

from dataclasses import dataclass
from fractions import Fraction
import re

MAX_UNITS = 4096
MAX_COMPONENTS = 256
MAX_EVENTS = 8192
MAX_INPUT_BITS = 128
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


class Refusal(ValueError):
    """The complete submitted prefix is unusable; no partial success is returned."""


@dataclass(frozen=True)
class CostAxis:
    name: str
    unit: str
    maximum: Fraction
    utility_per_unit: Fraction


@dataclass(frozen=True)
class Contract:
    trial_id: str
    parent_sha256: str
    candidate_sha256: str
    population_id: str
    cost_protocol_id: str
    unit_kind: str
    alpha: Fraction
    minimum_gain: Fraction
    maximum_units: int
    costs: tuple[CostAxis, ...]
    stakes: tuple[Fraction, ...] = (Fraction(1, 16), Fraction(1, 4), Fraction(1, 2))


@dataclass(frozen=True)
class PairedUnit:
    ordinal: int
    unit_id: str
    source_components: tuple[str, ...]
    parent_sha256: str
    candidate_sha256: str
    parent_quality: Fraction
    candidate_quality: Fraction
    parent_costs: tuple[Fraction, ...]
    candidate_costs: tuple[Fraction, ...]


@dataclass(frozen=True)
class Readback:
    trial_id: str
    unique_units: int
    duplicate_replays: int
    first_crossing: int | None
    capitals: tuple[Fraction, ...]
    mixture: Fraction
    observed_utility_sum: Fraction
    score_bound: Fraction
    production_reward_authorized: bool = False

    @property
    def null_rejected(self) -> bool:
        return self.first_crossing is not None


def _label(value: object, field: str) -> None:
    if type(value) is not str or _LABEL.fullmatch(value) is None:
        raise Refusal(f"{field}: expected a bounded ASCII identity")


def _digest(value: object, field: str) -> None:
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise Refusal(f"{field}: expected a lowercase SHA-256 identity")


def _rational(value: object, field: str) -> Fraction:
    if type(value) not in (int, Fraction):
        raise Refusal(f"{field}: expected an exact integer or Fraction")
    result = Fraction(value)
    if max(abs(result.numerator).bit_length(), result.denominator.bit_length()) > MAX_INPUT_BITS:
        raise Refusal(f"{field}: rational input exceeds {MAX_INPUT_BITS} bits")
    return result


def _integer(value: object, minimum: int, maximum: int, field: str) -> None:
    if type(value) is not int or not minimum <= value <= maximum:
        raise Refusal(f"{field}: expected an integer in [{minimum}, {maximum}]")


def _contract(contract: Contract) -> tuple[Fraction, tuple[Fraction, ...]]:
    if type(contract) is not Contract:
        raise Refusal("contract: exact Contract type required")
    for field in ("trial_id", "population_id", "cost_protocol_id"):
        _label(getattr(contract, field), field)
    for field in ("parent_sha256", "candidate_sha256"):
        _digest(getattr(contract, field), field)
    if type(contract.unit_kind) is not str or contract.unit_kind not in ("source-component", "disjoint-batch"):
        raise Refusal("unit_kind: unsupported sampling unit")
    alpha = _rational(contract.alpha, "alpha")
    gain = _rational(contract.minimum_gain, "minimum_gain")
    if not 0 < alpha < 1 or gain < 0:
        raise Refusal("alpha must be in (0,1); minimum_gain must be nonnegative")
    _integer(contract.maximum_units, 1, MAX_UNITS, "maximum_units")
    if type(contract.costs) is not tuple or not 1 <= len(contract.costs) <= 8:
        raise Refusal("costs: require 1..8 explicitly calibrated axes")
    names = set()
    bound = 1 + gain
    for axis in contract.costs:
        if type(axis) is not CostAxis:
            raise Refusal("cost axis: exact CostAxis type required")
        _label(axis.name, "cost.name")
        _label(axis.unit, "cost.unit")
        if axis.name in names:
            raise Refusal("duplicate cost axis")
        names.add(axis.name)
        maximum = _rational(axis.maximum, "cost.maximum")
        price = _rational(axis.utility_per_unit, "cost.utility_per_unit")
        if maximum <= 0 or price < 0:
            raise Refusal("cost maximum must be positive; price must be nonnegative")
        bound += maximum * price
    if type(contract.stakes) is not tuple or not 1 <= len(contract.stakes) <= 16:
        raise Refusal("stakes: require a frozen tuple of 1..16 stakes")
    stakes = tuple(_rational(value, "stake") for value in contract.stakes)
    if len(set(stakes)) != len(stakes) or any(not 0 < value <= 1 for value in stakes):
        raise Refusal("stakes must be distinct and in (0,1]")
    return bound, stakes


def _unit(contract: Contract, unit: PairedUnit) -> Fraction:
    if type(unit) is not PairedUnit:
        raise Refusal("unit: exact PairedUnit type required")
    _integer(unit.ordinal, 1, contract.maximum_units, "ordinal")
    _label(unit.unit_id, "unit_id")
    if type(unit.source_components) is not tuple or not 1 <= len(unit.source_components) <= MAX_COMPONENTS:
        raise Refusal("source_components: require a bounded nonempty tuple")
    for component in unit.source_components:
        _label(component, "source_component")
    if tuple(sorted(set(unit.source_components))) != unit.source_components:
        raise Refusal("source_components must be unique and in canonical order")
    if contract.unit_kind == "source-component" and len(unit.source_components) != 1:
        raise Refusal("source-component unit must contain exactly one component")
    for field in ("parent_sha256", "candidate_sha256"):
        _digest(getattr(unit, field), field)
        if getattr(unit, field) != getattr(contract, field):
            raise Refusal(f"{field}: frozen candidate pair changed")
    parent = _rational(unit.parent_quality, "parent_quality")
    candidate = _rational(unit.candidate_quality, "candidate_quality")
    if not (0 <= parent <= 1 and 0 <= candidate <= 1):
        raise Refusal("paired quality must be in [0,1]")
    if type(unit.parent_costs) is not tuple or type(unit.candidate_costs) is not tuple:
        raise Refusal("paired costs must be immutable tuples")
    if len(unit.parent_costs) != len(contract.costs) or len(unit.candidate_costs) != len(contract.costs):
        raise Refusal("missing or extra declared cost axis")
    utility = candidate - parent - contract.minimum_gain
    for axis, old, new in zip(contract.costs, unit.parent_costs, unit.candidate_costs, strict=True):
        old = _rational(old, "parent_cost")
        new = _rational(new, "candidate_cost")
        if not (0 <= old <= axis.maximum and 0 <= new <= axis.maximum):
            raise Refusal("cost lies outside the prospectively declared bound")
        utility -= axis.utility_per_unit * (new - old)
    return utility


def risk_share(global_alpha: Fraction, trial_number: int) -> Fraction:
    """A summable allocation; the owner must uniquely reserve each trial number."""
    alpha = _rational(global_alpha, "global_alpha")
    if not 0 < alpha < 1:
        raise Refusal("global_alpha must be in (0,1)")
    _integer(trial_number, 1, 2**31 - 1, "trial_number")
    return _rational(alpha / (trial_number * (trial_number + 1)), "allocated alpha")


def replay(contract: Contract, units: tuple[PairedUnit, ...]) -> Readback:
    """Validate the whole ordered prefix, deduplicate exact retries, then read back.

    Every new source unit contributes once. A malformed tail refuses the complete
    prefix even if an earlier diagnostic had crossed its threshold. This is a
    deterministic replay API, not a durable ledger or an independent assessor.
    """
    bound, stakes = _contract(contract)
    if type(units) is not tuple or len(units) > MAX_EVENTS:
        raise Refusal("units: expected an immutable bounded tuple")
    by_id = {}
    sources = set()
    capitals = [Fraction(1) for _ in stakes]
    first_crossing = None
    total = Fraction(0)
    duplicate_replays = 0
    for unit in units:
        utility = _unit(contract, unit)
        if unit.unit_id in by_id:
            if by_id[unit.unit_id] != unit:
                raise Refusal("unit_id replay conflicts with retained unit")
            duplicate_replays += 1
            continue
        if unit.ordinal != len(by_id) + 1:
            raise Refusal("new-unit ordinals must form the complete ordered prefix")
        if sources.intersection(unit.source_components):
            raise Refusal("source component is reused by another unit")
        sources.update(unit.source_components)
        by_id[unit.unit_id] = unit
        score = utility / bound
        if not -1 <= score <= 1:
            raise Refusal("internal score-bound inconsistency")
        total += utility
        capitals = [
            capital * (1 + stake * score)
            for capital, stake in zip(capitals, stakes, strict=True)
        ]
        mixture = sum(capitals, Fraction(0)) / len(capitals)
        if first_crossing is None and mixture >= 1 / contract.alpha:
            first_crossing = len(by_id)
    return Readback(
        trial_id=contract.trial_id,
        unique_units=len(by_id),
        duplicate_replays=duplicate_replays,
        first_crossing=first_crossing,
        capitals=tuple(capitals),
        mixture=sum(capitals, Fraction(0)) / len(capitals),
        observed_utility_sum=total,
        score_bound=bound,
    )
