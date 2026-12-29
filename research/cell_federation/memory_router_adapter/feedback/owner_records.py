"""Immutable records for fixed query-conditioned real Memory feedback."""
from dataclasses import dataclass, field
from fractions import Fraction as F

from . import gain
from ..records import (AuthorityKey, Endpoint, MemoryOrigin, QUERY_PROFILE,
                       digest, identity, is_digest, require)
from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router

COUPLING = F(1, 4)
FEEDBACK_ALPHA = F(111, 128)
FEEDBACK_EPSILON = F(197, 4*gain.Q)
TARGET = F(1, 16)
CENTER = (gain.Q//2,)*8
TRANSITIONS = 60
MAX_CONTEXTS = 2
OPERATION_DEADLINE_NS = 45_000_000_000
OUTER = (b"hepta.memory-feedback.query-anchor.v1:state=8*uQ24;"
         b"feedback-query=centered-half-up-Q12;heads=0,1,2,3;"
         b"u=3*anchor_raw_clipped/(4*Q)+feedback_raw_clipped/(4*Q);"
         b"bias=[u/8,-u/8];value-feature-memory-independent-aged;"
         b"parameters=fixed-per-context;H=2;D=2;parameter-age=0")


@dataclass(frozen=True)
class FeedbackContract:
    artifact: bytes
    manifest: bytes
    selected_json: bytes
    build_identity: str
    function: gain.Function = field(init=False)
    gain_bound: gain.GainBound = field(init=False)

    def __post_init__(self):
        require(is_digest(self.build_identity), "feedback_actual_build_identity")
        Endpoint(self.artifact, self.manifest, self.selected_json, b"\0"*16)
        function = gain.Function(self.artifact, COUPLING)
        checked = gain.bound(function)
        require(checked.admitted and checked.coupled_lipschitz <= F(1, 2)
                and checked.coupled_noise <= F(1, 4*gain.S),
                "query_feedback_frozen_gain_and_noise")
        require(checked.alpha <= FEEDBACK_ALPHA and checked.epsilon <= FEEDBACK_EPSILON,
                "query_feedback_profile_implication")
        object.__setattr__(self, "function", function)
        object.__setattr__(self, "gain_bound", checked)

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-feedback.owner-contract.v1",
            artifact=digest(self.artifact), manifest=digest(self.manifest),
            selected=digest(self.selected_json), build=self.build_identity,
            inner_query=digest(QUERY_PROFILE), outer_profile=digest(OUTER),
            function=self.function.identity, coupled_gain=self.gain_bound.coupled_lipschitz,
            coupled_noise=self.gain_bound.coupled_noise, alpha=FEEDBACK_ALPHA,
            epsilon=FEEDBACK_EPSILON, H=2, D=2, B=2, parameter_age=0,
            transition_limit=TRANSITIONS, maximum_contexts=MAX_CONTEXTS,
            owned_operation_deadline_ns=OPERATION_DEADLINE_NS,
            target=TARGET, initial_state=CENTER,
            backend="actual-Rust-Memory-and-sequential-host-HCSN-pairs"))

    def endpoint(self, query):
        return Endpoint(self.artifact, self.manifest, self.selected_json, query)

    def same_model(self, endpoint):
        return (type(endpoint) is Endpoint and endpoint.artifact == self.artifact
                and endpoint.manifest == self.manifest
                and endpoint.selected_json == self.selected_json)


@dataclass(frozen=True)
class InputGrant:
    label: str
    input_source: str
    query: bytes

    def __post_init__(self):
        require(type(self.label) is str and 0 < len(self.label) <= 32
                and all(c.isascii() and (c.isalnum() or c in "._-") for c in self.label)
                and self.label not in (".", ".."), "feedback_context_label")
        require(is_digest(self.input_source) and type(self.query) is bytes
                and len(self.query) == 16, "feedback_declared_external_query")
        words = tuple(int.from_bytes(self.query[k:k+2], "little", signed=True)
                      for k in range(0, 16, 2))
        require(all(-gain.S <= word <= gain.S for word in words), "feedback_query_q12_domain")


@dataclass(frozen=True)
class InputPermit:
    grant: InputGrant
    contract_identity: str
    registry_identity: str
    key: AuthorityKey
    issuer: object = field(repr=False, compare=False)

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-feedback.derived-input-permit.v1",
            external_query=digest(self.grant.query), label=self.grant.label,
            input_source=self.grant.input_source, contract=self.contract_identity,
            outer_derivation=digest(OUTER), registry=self.registry_identity, key=self.key))

    @property
    def permitted_use(self):
        return "named context query and exact fixed encoding of its actually retained states"


@dataclass(frozen=True)
class Context:
    identity: str
    label: str
    ordinal: int
    input_permit: InputPermit
    anchor: MemoryOrigin
    full_map_identity: str
    transition: int
    publication_sequence: int
    state: tuple
    lifecycle: str
    used_readouts: tuple


@dataclass(frozen=True)
class Snapshot:
    owner_label: str
    contract_identity: str
    context: object
    consumed_contexts: tuple
    readout_attempts: tuple
    consumed_readouts: tuple
    risk_observation_json: bytes
    poisoned: bool


@dataclass(frozen=True)
class Latest:
    context_identity: str
    full_map_identity: str
    local_transition_completed: int
    global_publication_sequence: int
    invocation_identity: str
    memory_indices: tuple
    memory_state: tuple
    encoded_query: bytes
    anchor: MemoryOrigin
    feedback: MemoryOrigin
    pair_request: object
    pair_response: object
    fixed_drive_router_error: F
    full_feedback_error_bound: F
    issuer: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class Live:
    snapshot: Snapshot
    states: tuple
    latest: tuple
    closed_contexts: tuple


def projected_rows(contract, anchor, feedback):
    require(type(contract) is FeedbackContract
            and type(anchor) is MemoryOrigin and type(feedback) is MemoryOrigin,
            "feedback_complete_projection_records")
    require(contract.same_model(anchor.endpoint) and contract.same_model(feedback.endpoint)
            and anchor.build_identity == feedback.build_identity == contract.build_identity,
            "feedback_whole_model_projection")
    drives = tuple((3*F(a, gain.Q)+F(b, gain.Q))/4
                   for a, b in zip(anchor.drive_q24, feedback.drive_q24, strict=True))
    require(len(drives) == 4 and all(-1 <= word <= 1 for word in drives),
            "feedback_convex_drive_domain")
    rows = []
    for i, value in enumerate(drives):
        feature = tuple(F(1, 4) if k == 2*i+1 else F(0) for k in range(8))
        rows.append(router.Row(gain.SUPPORTS[i], (feature, tuple(-x for x in feature)),
                               (value/8, -value/8), F(1)))
    parameters = router.Version(gain.LOCAL_COEFFICIENTS, tuple(rows))
    # This is the conditional routing gain at the actual fixed drive.
    # The full Memory-feedback gain is FEEDBACK_ALPHA, not this return value.
    router.gain_bound(parameters)
    return parameters, drives
