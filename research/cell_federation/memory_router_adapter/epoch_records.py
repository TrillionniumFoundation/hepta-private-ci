"""Records for a separate fixed-artifact, cold-query owner.

Public records are observations, not construction, recovery or permission
capabilities. The owner must validate private origins and materialized updates.
"""
from dataclasses import dataclass, field
from fractions import Fraction as F

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import Q
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import HybridContract
from .records import Endpoint, MemoryOrigin, digest, identity, is_digest, project, require

CENTER = (Q//2,)*8
TARGET = F(1, 16)
MAX_CONTEXTS = 4
MAX_ENTRY_ATTEMPTS = 8
MAX_EVENTS = 4096
MAX_EVENT_BYTES = 65536
MAX_AUDIT_BYTES = 16*1024*1024
STOPPING_PROOF = "1127a9075ae3b89fb1eaa6990ece3ff7e7a7176ddee193baceba573cd88812b0"
EPOCH_PROOF = "35ec616091393933613751f989cdc9bce961cfe3b875916bfb92cc0e3466955a"


def words(value):
    require(type(value) is tuple and len(value) == 8
            and all(type(x) is int and 0 <= x <= Q for x in value), "epoch_state_domain")
    return value


def label(value):
    require(type(value) is str and 0 < len(value) <= 64
            and all(c.isascii() and (c.isalnum() or c in "._-") for c in value)
            and value not in (".", ".."), "bounded_epoch_label")
    return value


@dataclass(frozen=True)
class EpochContract:
    scheduler: str
    build_identity: str
    math: HybridContract = field(init=False)
    transition_limit: int = field(init=False)

    def __post_init__(self):
        require(is_digest(self.build_identity), "epoch_build_identity")
        math = HybridContract(self.scheduler)
        object.__setattr__(self, "math", math)
        object.__setattr__(self, "transition_limit", 13*(math.H+math.D))

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.cold-epoch-contract.v1",
            scheduler=self.scheduler, build=self.build_identity, Q=Q, center=CENTER,
            local_profiles=self.math.base.coefficients, supports=router.SUPPORTS,
            features=tuple(row.features for row in self.math.base.rows),
            temperature=F(1), alpha=router.ALPHA, epsilon=router.EPSILON,
            target=TARGET, B=self.math.B, H=self.math.H, D=self.math.D,
            fixed_parameters=True, transition_limit=self.transition_limit,
            maximum_contexts=MAX_CONTEXTS, maximum_entry_attempts=MAX_ENTRY_ATTEMPTS,
            maximum_audit_events=MAX_EVENTS, maximum_audit_bytes=MAX_AUDIT_BYTES,
            initialization="actual-public-center", computation="sequential-atomic-batch",
            stopping_proof=STOPPING_PROOF, epoch_proof=EPOCH_PROOF,
            risk="existing-ledger-read-only-prefix-observation",
            authority="controlled-local-revocation-guards-no-production-lease"))


@dataclass(frozen=True)
class ArtifactBinding:
    """A locally adopted immutable model; the origin alone is not adoption."""
    owner_label: str
    source_origin: MemoryOrigin
    generation: int = field(init=False, default=0)

    @property
    def identity(self):
        endpoint = self.source_origin.endpoint
        return identity(dict(schema="hepta.memory-router.epoch-artifact.v1",
            owner=self.owner_label, generation=self.generation,
            adoption_origin=self.source_origin.identity,
            artifact=digest(endpoint.artifact), manifest=digest(endpoint.manifest),
            selected=digest(endpoint.selected_json), build=self.source_origin.build_identity))

    def same_model(self, endpoint):
        base = self.source_origin.endpoint
        return (type(endpoint) is Endpoint
                and endpoint.artifact == base.artifact
                and endpoint.manifest == base.manifest
                and endpoint.selected_json == base.selected_json)


@dataclass(frozen=True)
class EpochVersion:
    owner_label: str
    contract_identity: str
    artifact_identity: str
    context_identity: str
    origin: MemoryOrigin
    parameters: router.Version

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.epoch-fixed-map.v1",
            owner=self.owner_label, contract=self.contract_identity,
            artifact=self.artifact_identity, context=self.context_identity,
            origin=self.origin.identity, parameters=self.parameters))

    def check(self, contract, artifact):
        require(self.contract_identity == contract.identity
                and self.artifact_identity == artifact.identity
                and artifact.same_model(self.origin.endpoint)
                and self.origin.build_identity == contract.build_identity,
                "epoch_whole_model_binding")
        require(self.parameters == project(contract.math.base, self.origin.drive_q24),
                "epoch_actual_drive_projection")
        return self


@dataclass(frozen=True)
class PairRequest:
    owner_label: str
    context_identity: str
    invocation_identity: str
    map_identity: str
    origin_identity: str
    build_identity: str
    input_scope_identity: str
    local_transition: int
    global_open_sequence: int
    cell: int
    slot: int
    updated_cells: tuple
    value_indices: tuple
    feature_indices: tuple
    prestate: tuple
    value_state: tuple
    feature_state: tuple
    mixed_state: tuple
    coefficients: tuple

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.epoch-pair-request.v1", request=self))


@dataclass(frozen=True)
class PairResponse:
    request: PairRequest
    result: tuple
    execution_identity: str
    receipt_json: bytes
    issuer: object = field(repr=False, compare=False)

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.epoch-pair-response.v1",
            request=self.request.identity, result=self.result,
            execution=self.execution_identity, receipt=digest(self.receipt_json)))


@dataclass(frozen=True)
class MaterializedUpdate:
    request: PairRequest
    response: PairResponse
    context_identity: str
    map_identity: str
    completed_transition: int
    publication_sequence: int
    result: tuple
    physical_error_upper: F
    issuer: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class EpochContext:
    identity: str
    label: str
    ordinal: int
    input_scope_identity: str
    fixed: EpochVersion
    transition: int
    publication_sequence: int
    state: tuple
    lifecycle: str
    used_origins: tuple


@dataclass(frozen=True)
class EpochSnapshot:
    owner_label: str
    artifact_identity: object
    context: object
    claimed_labels: tuple
    claimed_origins: tuple
    risk_observation_json: bytes
    poisoned: bool


@dataclass(frozen=True)
class EpochLive:
    snapshot: EpochSnapshot
    states: tuple
    latest: tuple
    input_permit: object
    completed_contexts: tuple


@dataclass(frozen=True)
class StopDiagnostic:
    context_identity: str
    map_identity: str
    local_transition: int
    publication_sequence: int
    residual_available: bool
    residual_numerators: tuple
    residual_bound: object
    residual_pass: bool
    coverage_blocks: int
    envelope_bound: F
    envelope_pass: bool
    numeric_target_pass: bool
    scope: str = field(init=False, default="fixed-map-numerical-only-not-authority-or-utility")
