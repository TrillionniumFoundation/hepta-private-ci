"""Exact interval comparison in one host-selected fixed-point measurement domain."""

from dataclasses import asdict, dataclass

from .component_types import (
    CellError,
    ComponentIdentity,
    StepResult,
    _hex,
    _token,
    digest,
)
from .deterministic import _counter

MAX_MAGNITUDE = (1 << 62) - 1
REQUEST_SCHEMA = "hepta.cell.numeric-choice.request.v1"
DECISION_SCHEMA = "hepta.cell.numeric-choice.decision.v1"


@dataclass(frozen=True)
class MeasurementDomain:
    source_digest: str
    metric: str
    unit: str
    scale: int

    def __post_init__(self):
        _hex(self.source_digest)
        _token(self.metric)
        _token(self.unit)
        if type(self.scale) is not int or not 1 <= self.scale <= 1_000_000_000:
            raise CellError("fixed-point scale must be a positive bounded integer")

    def record(self):
        return asdict(self)


@dataclass(frozen=True)
class MeasurementInterval:
    object_id: str
    lower: int
    upper: int

    def __post_init__(self):
        _token(self.object_id)
        if type(self.lower) is not int or type(self.upper) is not int:
            raise CellError("fixed-point endpoints must be integers")
        if not -MAX_MAGNITUDE <= self.lower <= self.upper <= MAX_MAGNITUDE:
            raise CellError("interval is reversed or exceeds its magnitude bound")

    @classmethod
    def read(cls, record, domain):
        if type(record) is not dict or set(record) != {
            "domain",
            "object_id",
            "lower",
            "upper",
        }:
            raise CellError("numeric observation has unexpected fields")
        scope = record["domain"]
        if type(scope) is not dict or set(scope) != {
            "source_digest",
            "metric",
            "unit",
            "scale",
        }:
            raise CellError(
                "numeric observation requires its complete measurement domain"
            )
        if MeasurementDomain(**scope) != domain:
            raise CellError("numeric observation belongs to another measurement domain")
        return cls(record["object_id"], record["lower"], record["upper"])

    def record(self, domain):
        return {"domain": domain.record(), **asdict(self)}


def decide_interval_choice(domain, request):
    """Return a read suggestion or a statement true throughout both intervals."""
    if type(domain) is not MeasurementDomain:
        raise CellError("numeric comparison requires a frozen measurement domain")
    if type(request) is not dict or set(request) != {
        "schema",
        "direction",
        "observations",
    }:
        raise CellError("numeric comparison has unexpected request fields")
    direction = request["direction"]
    if type(request["schema"]) is not str or request["schema"] != REQUEST_SCHEMA:
        raise CellError("unsupported numeric comparison request schema")
    if type(direction) is not str or direction not in ("higher", "lower"):
        raise CellError("numeric comparison direction must be higher or lower")
    values = request["observations"]
    if type(values) is not list or len(values) != 2:
        raise CellError("numeric comparison needs exactly two observations")
    a, b = sorted(
        (MeasurementInterval.read(v, domain) for v in values),
        key=lambda obs: obs.object_id,
    )
    if a.object_id == b.object_id:
        raise CellError("numeric comparison requires distinct objects")

    # a is first in canonical ASCII order and therefore wins exact ties.
    if direction == "higher":
        a_guaranteed = a.lower >= b.upper
        b_guaranteed = b.lower > a.upper
        a_midpoint = a.lower + a.upper >= b.lower + b.upper
    else:
        a_guaranteed = a.upper <= b.lower
        b_guaranteed = b.upper < a.lower
        a_midpoint = a.lower + a.upper <= b.lower + b.upper

    base = {
        "schema": DECISION_SCHEMA,
        "direction": direction,
        "domain_digest": digest(domain.record()),
        "observations_digest": digest([a.record(domain), b.record(domain)]),
    }
    if a_guaranteed or b_guaranteed:
        return {
            **base,
            "action": "select",
            "object_id": (a if a_guaranteed else b).object_id,
        }
    # A wider interval is selected first. The canonical first object wins a width tie.
    widest = a if a.upper - a.lower >= b.upper - b.lower else b
    return {
        **base,
        "action": "read_exact",
        "object_id": widest.object_id,
        "midpoint_fallback": (a if a_midpoint else b).object_id,
    }


@dataclass(frozen=True)
class IntervalChoiceCell:
    """Pure producer. Only the host can execute a suggested read or selection."""

    domain: MeasurementDomain
    bundle_digest: str

    def __post_init__(self):
        if type(self.domain) is not MeasurementDomain:
            raise CellError("numeric Cell requires its exact measurement domain")
        _hex(self.bundle_digest)

    @property
    def identity(self):
        return ComponentIdentity(
            "numeric_interval_choice",
            self.bundle_digest,
            configuration_digest=digest([DECISION_SCHEMA, self.domain.record()]),
        )

    def initial_state(self):
        return {"calls": 0}

    def step(self, payload, state, context):
        return StepResult(
            decide_interval_choice(self.domain, payload), _counter(state, "calls"), 2
        )
