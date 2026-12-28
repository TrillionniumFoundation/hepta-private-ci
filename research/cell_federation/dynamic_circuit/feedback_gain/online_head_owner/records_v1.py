"""Immutable records for the separately versioned editable feedback owner.

No record grants authority. Numerical reports must be privately issued by the
bound native port and checked by that owner before a version can be published.
"""
from dataclasses import dataclass, field
from fractions import Fraction as F

from research.cell_federation.memory_router_adapter.records import (
    Endpoint, MemoryOrigin, digest, identity, is_digest, require)
from research.cell_federation.memory_router_adapter.feedback.gain import (
    LOCAL_COEFFICIENTS, SUPPORTS)

Q, S = 1 << 24, 4096
ALPHA, EPSILON = F(111, 128), F(197, 4*Q)
DRIFT_DENOMINATOR, MAX_EDIT_NUMERATOR = 256*Q, 51200
MAX_PREFIX, MAX_CLOCK = (1 << 128)-1, (1 << 64)-1
MAX_TRANSITIONS, MAX_MODELS, MAX_ORIGINS = 16, 16, 64
H, D, P = 2, 2, 1
CENTER = (Q//2,)*8
WITNESS = (0, Q, Q, Q, 0, 0, 0, 0)
WITNESS_QUERY = b"".join((S if word == Q else -S).to_bytes(
    2, "little", signed=True) for word in WITNESS)
OPERATION_DEADLINE_NS = 45_000_000_000
PROFILE = (b"hepta.editable-memory-feedback.v1:fixed-4-cell;"
    b"lambda=1/4;outer=2*x-1;anchor=fixed-actual-origin;clip-raw=[-Q,Q];"
    b"heads=0,1,2,3;supports=12,23,30,01;feature=+-own-ready/4;"
    b"temperature=1;Q=16777216;S=4096;H=2;D=2;P=1;"
    b"active-comparison;N=3*max(min(2Q,raw-head-bound));N<=51200;"
    b"C-increment-at-map-publication;corner-witness-and-nonzero-local-contrast")


def words(value):
    require(type(value) is tuple and len(value) == 8
            and all(type(x) is int and 0 <= x <= Q for x in value),
            "editable_eight_q24_state_words")
    return value


def integer(value, lower, upper, reason):
    require(type(value) is int and lower <= value <= upper, reason)
    return value


@dataclass(frozen=True)
class Model:
    artifact: bytes
    manifest: bytes
    selected_json: bytes

    def __post_init__(self):
        Endpoint(self.artifact, self.manifest, self.selected_json, b"\0"*16)

    @property
    def identity(self):
        return identity(dict(schema="hepta.editable-feedback.model.v1",
            artifact=digest(self.artifact), manifest=digest(self.manifest),
            selected=digest(self.selected_json)))

    def endpoint(self, query):
        return Endpoint(self.artifact, self.manifest, self.selected_json, query)

    def contains(self, endpoint):
        return (type(endpoint) is Endpoint and endpoint.artifact == self.artifact
                and endpoint.manifest == self.manifest
                and endpoint.selected_json == self.selected_json)


@dataclass(frozen=True)
class GainEvidence:
    model: Model
    anchor_words: tuple
    function_digest: str
    products: tuple
    noise: tuple
    physical_error_numerators: tuple
    native_vertices_digest: str
    build_identity: str
    execution_id: str
    result_digest: str
    journal_digest: str
    issuer: object = field(repr=False, compare=False)

    def __post_init__(self):
        require(type(self.model) is Model, "editable_gain_model")
        require(type(self.anchor_words) is tuple and len(self.anchor_words) == 4
                and all(type(x) is int and -Q <= x <= Q for x in self.anchor_words),
                "editable_actual_anchor_words")
        require(all(is_digest(x) for x in (self.function_digest,
            self.native_vertices_digest, self.build_identity,
            self.result_digest, self.journal_digest)), "editable_gain_binding_digests")
        require(type(self.products) is tuple and len(self.products) == 4
                and all(type(row) is tuple and len(row) == 8
                        and all(type(x) is int and x >= 0 for x in row)
                        and sum(row) <= Q for row in self.products),
                "editable_native_products_scope")
        require(type(self.noise) is tuple and len(self.noise) == 4
                and all(type(x) is int and 0 <= x <= 2*Q for x in self.noise),
                "editable_native_noise_scope")
        denominator = 128*Q*Q*S
        require(type(self.physical_error_numerators) is tuple
                and len(self.physical_error_numerators) == 8
                and all(type(x) is int and x >= 0
                        and F(x, denominator) <= EPSILON
                        for x in self.physical_error_numerators),
                "editable_native_error_scope")

    @property
    def identity(self):
        return identity(dict(schema="hepta.editable-feedback.gain-evidence.v1",
            model=self.model.identity, anchor=self.anchor_words,
            function=self.function_digest, products=self.products, noise=self.noise,
            physical_errors=self.physical_error_numerators,
            vertices=self.native_vertices_digest, build=self.build_identity,
            execution=self.execution_id, result=self.result_digest,
            journal=self.journal_digest))


@dataclass(frozen=True)
class NativeDecision:
    status: str
    reason: str
    active_model: Model
    candidate_model: Model
    active_gain: GainEvidence
    candidate_gain: GainEvidence
    raw_selected_bounds: tuple
    numerator: int
    witness_origins: tuple
    witness_cell: object
    expected_frontier: str
    execution_id: str
    result_digest: str
    journal_digest: str
    issuer: object = field(repr=False, compare=False)

    def __post_init__(self):
        require(self.status in ("ready", "alias", "refused"), "editable_native_decision_status")
        require(type(self.active_model) is Model and type(self.candidate_model) is Model
                and type(self.active_gain) is GainEvidence
                and type(self.candidate_gain) is GainEvidence,
                "editable_native_decision_endpoints")
        require(type(self.raw_selected_bounds) is tuple and len(self.raw_selected_bounds) == 4
                and all(type(x) is int and 0 <= x <= 275142144000
                        for x in self.raw_selected_bounds), "editable_actual_raw_head_bounds")
        require(type(self.numerator) is int
                and self.numerator == 3*max(min(2*Q, x) for x in self.raw_selected_bounds),
                "editable_exact_drift_numerator")
        require(type(self.witness_origins) is tuple and len(self.witness_origins) in (0, 2)
                and all(type(x) is MemoryOrigin for x in self.witness_origins),
                "editable_actual_witness_origin_pair")
        require(all(is_digest(x) for x in (self.expected_frontier,
                self.result_digest, self.journal_digest)), "editable_decision_bindings")

    @property
    def identity(self):
        return identity(dict(schema="hepta.editable-feedback.native-decision.v1",
            status=self.status, reason=self.reason, active=self.active_model.identity,
            candidate=self.candidate_model.identity, active_gain=self.active_gain.identity,
            candidate_gain=self.candidate_gain.identity, raw_bounds=self.raw_selected_bounds,
            numerator=self.numerator,
            witnesses=tuple(origin.identity for origin in self.witness_origins),
            witness_cell=self.witness_cell, frontier=self.expected_frontier,
            execution=self.execution_id, result=self.result_digest, journal=self.journal_digest))


@dataclass(frozen=True)
class Version:
    generation: int
    adopted_at: int
    parent: object
    gain: GainEvidence

    def __post_init__(self):
        integer(self.generation, 0, MAX_MODELS-1, "editable_generation")
        integer(self.adopted_at, 0, MAX_CLOCK, "editable_adoption_clock")
        require(type(self.gain) is GainEvidence, "editable_version_actual_gain")
        require((self.generation == 0 and self.parent is None)
                or (self.generation > 0 and is_digest(self.parent)), "editable_version_parent")

    @property
    def identity(self):
        return identity(dict(schema="hepta.editable-feedback.map-version.v1",
            generation=self.generation, adopted_at=self.adopted_at,
            parent=self.parent, gain=self.gain.identity, profile=digest(PROFILE)))


@dataclass(frozen=True)
class MapAtClock:
    clock: int
    version: Version
    prefix: int

    def __post_init__(self):
        integer(self.clock, 0, MAX_CLOCK, "editable_map_clock")
        integer(self.prefix, 0, MAX_PREFIX, "editable_drift_prefix")
        require(type(self.version) is Version and self.version.adopted_at <= self.clock,
                "editable_map_actual_version_clock")


@dataclass(frozen=True)
class Pending:
    active_version: str
    native: NativeDecision

    @property
    def identity(self):
        return identity(dict(schema="hepta.editable-feedback.pending.v1",
            active=self.active_version, native=self.native.identity))


@dataclass(frozen=True)
class Latest:
    cell: int
    published_at: int
    executed_map: MapAtClock
    values: tuple
    features: tuple
    memory: tuple
    indices: tuple
    feedback: MemoryOrigin
    pair_request: object
    pair_response: object
    publication_sequence: int
    issuer: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class Snapshot:
    owner_label: str
    revision: int
    context_identity: str
    transition: int
    active: object
    pending: object
    prefix: int
    state: tuple
    anchor: object
    poisoned: bool
    risk_observation_json: bytes

    @property
    def frontier(self):
        return identity(dict(schema="hepta.editable-feedback.frontier.v1",
            owner=self.owner_label, revision=self.revision, context=self.context_identity,
            transition=self.transition,
            active=None if self.active is None else self.active.identity,
            pending=None if self.pending is None else self.pending.identity,
            prefix=self.prefix, state=self.state,
            anchor=None if self.anchor is None else self.anchor.identity,
            poisoned=self.poisoned, risk=digest(self.risk_observation_json)))


@dataclass(frozen=True)
class Live:
    snapshot: Snapshot
    states: tuple
    maps: tuple
    latest: tuple
    state_models: tuple = ()


@dataclass(frozen=True)
class NativeRefusal:
    """Known completed numerical refusal before any witness prediction."""
    active_model: Model
    candidate_model: Model
    expected_frontier: str
    reason: str
    execution_id: str
    result_digest: str
    journal_digest: str
    issuer: object = field(repr=False, compare=False)

    def __post_init__(self):
        require(type(self.active_model) is Model and type(self.candidate_model) is Model,
                "editable_refusal_model_binding")
        require(type(self.reason) is str and 0 < len(self.reason) <= 2048,
                "editable_refusal_reason")
        require(all(is_digest(x) for x in (self.expected_frontier,
                self.result_digest, self.journal_digest)), "editable_refusal_bindings")

    @property
    def identity(self):
        return identity(dict(schema="hepta.editable-feedback.native-refusal.v1",
            active=self.active_model.identity, candidate=self.candidate_model.identity,
            frontier=self.expected_frontier, reason=self.reason,
            execution=self.execution_id, result=self.result_digest,
            journal=self.journal_digest))
