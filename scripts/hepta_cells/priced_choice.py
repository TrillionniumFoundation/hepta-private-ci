"""A bounded one-perfect-read decision under a host-selected finite prior."""

from bisect import bisect_left
from dataclasses import dataclass, field
from math import gcd
from struct import Struct

from .component_types import CellError, ComponentIdentity, StepResult, _hex, digest
from .deterministic import _counter
from .numeric_choice import MAX_MAGNITUDE, MeasurementDomain, decide_interval_choice

PRICED_SCHEMA = "hepta.cell.priced-numeric-choice.v1"
_PREFIX_COUNT = Struct("<Q")


@dataclass(frozen=True)
class ValuePrior:
    domain: MeasurementDomain
    source_digest: str
    points: tuple[tuple[int, int], ...]
    identity_digest: str = field(init=False, repr=False)

    def __post_init__(self):
        if type(self.domain) is not MeasurementDomain:
            raise CellError("a prior requires an exact measurement domain")
        _hex(self.source_digest)
        if type(self.points) is not tuple or len(self.points) > 2048:
            raise CellError("support must be a bounded tuple")
        previous = None
        cumulative = bytearray(_PREFIX_COUNT.size * (len(self.points) + 1))
        total = 0
        for index, point in enumerate(self.points, 1):
            if type(point) is not tuple or len(point) != 2:
                raise CellError("each support point needs a value and integer count")
            value, count = point
            if type(value) is not int or not -MAX_MAGNITUDE <= value <= MAX_MAGNITUDE:
                raise CellError("prior tick exceeds the observation domain")
            if type(count) is not int or not 1 <= count <= 1_000_000_000:
                raise CellError("prior counts must be positive bounded integers")
            if previous is not None and value <= previous:
                raise CellError("prior support ticks must be unique and ordered")
            previous = value
            total += count
            _PREFIX_COUNT.pack_into(cumulative, index * _PREFIX_COUNT.size, total)

        # Derived index stays outside the public dataclass record and its identity.
        object.__setattr__(self, "_prefix_counts", bytes(cumulative))
        object.__setattr__(
            self,
            "identity_digest",
            digest(
                [
                    self.domain.record(),
                    self.source_digest,
                    [list(v) for v in self.points],
                ]
            ),
        )


@dataclass(frozen=True)
class ReadPrice:
    numerator: int
    denominator: int

    def __post_init__(self):
        if type(self.numerator) is not int or type(self.denominator) is not int:
            raise CellError("read price needs canonical integers")
        if (
            not 0 <= self.numerator <= self.denominator <= 1_000_000_000
            or self.denominator == 0
        ):
            raise CellError("read price must lie between zero and one")
        if gcd(self.numerator, self.denominator) != 1:
            raise CellError("read price must be in lowest terms")


def _winner_mass(known, hidden, direction, prior):
    x, lo, hi = known["lower"], hidden["lower"], hidden["upper"]
    first_on_tie = known["object_id"] < hidden["object_id"]
    higher = direction == "higher"

    # Tuple probes (tick,) sort before every validated (tick, positive count).
    start = bisect_left(prior.points, (lo,))
    end = bisect_left(prior.points, (hi + 1,), start)
    if start < end:
        prefix = prior._prefix_counts
        lower_total = _PREFIX_COUNT.unpack_from(prefix, start * _PREFIX_COUNT.size)[0]
        total = (
            _PREFIX_COUNT.unpack_from(prefix, end * _PREFIX_COUNT.size)[0] - lower_total
        )
        # First losing tick for a higher-value goal, or first winning tick for a lower-value goal.
        if higher:
            cutoff = x + int(first_on_tie)
        else:
            cutoff = x + int(not first_on_tie)
        split = bisect_left(prior.points, (cutoff,), start, end)
        below = (
            _PREFIX_COUNT.unpack_from(prefix, split * _PREFIX_COUNT.size)[0]
            - lower_total
        )
        return below if higher else total - below, total, "empirical"
    total = hi - lo + 1
    if higher:
        last_win = x if first_on_tie else x - 1
        wins = last_win - lo + 1
    else:
        first_win = x if first_on_tie else x + 1
        wins = hi - first_win + 1
    return min(total, max(0, wins)), total, "uniform_ticks"


@dataclass(frozen=True)
class PricedIntervalChoiceCell:
    domain: MeasurementDomain
    bundle_digest: str
    prior: ValuePrior
    price: ReadPrice
    stop_rule: str = "map"

    def __post_init__(self):
        if (
            type(self.domain) is not MeasurementDomain
            or type(self.prior) is not ValuePrior
            or self.prior.domain != self.domain
        ):
            raise CellError("prior and observation domains must coincide")
        _hex(self.bundle_digest)
        if (
            type(self.price) is not ReadPrice
            or type(self.stop_rule) is not str
            or self.stop_rule not in ("map", "midpoint")
        ):
            raise CellError("unsupported read price or stopping rule")

    @property
    def identity(self):
        return ComponentIdentity(
            "priced_interval_choice",
            self.bundle_digest,
            configuration_digest=digest(
                [
                    PRICED_SCHEMA,
                    self.prior.identity_digest,
                    self.price.numerator,
                    self.price.denominator,
                    self.stop_rule,
                ]
            ),
        )

    def decide(self, request):
        interval = decide_interval_choice(self.domain, request)
        a, b = request["observations"]
        if a["lower"] != a["upper"] and b["lower"] != b["upper"]:
            raise CellError("one perfect read requires an initially exact observation")
        base = {
            "schema": PRICED_SCHEMA,
            "direction": interval["direction"],
            "domain_digest": interval["domain_digest"],
            "observations_digest": interval["observations_digest"],
            "prior_digest": self.prior.identity_digest,
        }
        if interval["action"] == "select":
            key = interval["object_id"]
            return {
                **base,
                "action": "select",
                "object_id": key,
                "stop_object_id": key,
                "gain_numerator": 0,
                "gain_denominator": 1,
                "support_mode": "order_proven",
            }
        known, hidden = (a, b) if a["lower"] == a["upper"] else (b, a)
        wins, total, support = _winner_mass(
            known, hidden, interval["direction"], self.prior
        )
        first, second = known["object_id"], hidden["object_id"]
        if self.stop_rule == "midpoint":
            stop = interval["midpoint_fallback"]
        elif wins * 2 == total:
            stop = min(first, second)
        else:
            stop = first if wins * 2 > total else second
        error_mass = total - wins if stop == first else wins
        read = error_mass * self.price.denominator > total * self.price.numerator
        return {
            **base,
            "action": "read_exact" if read else "select",
            "object_id": second if read else stop,
            "stop_object_id": stop,
            "gain_numerator": error_mass,
            "gain_denominator": total,
            "support_mode": support,
        }

    def initial_state(self):
        return {"calls": 0}

    def step(self, payload, state, context):
        return StepResult(
            self.decide(payload), _counter(state, "calls"), 2 + len(self.prior.points)
        )
