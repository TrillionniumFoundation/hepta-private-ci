"""Finite affine-model floors; physical-law calibration is separate."""

from dataclasses import dataclass
from enum import Enum

from dyadic_endpoint_v1.contract import WireIdentity, WorkSnapshot

MAX_OPERATIONS = 8192
WIRE_CAP = 16384


class SupportKind(str, Enum):
    CLOSED_SEGMENT_POSITIVE = "CLOSED_SEGMENT_POSITIVE"
    IDENTICALLY_ZERO = "IDENTICALLY_ZERO"
    BIRTH_AT_LEFT = "BIRTH_AT_LEFT"
    DEATH_AT_RIGHT = "DEATH_AT_RIGHT"
    INTERIOR_ONLY = "INTERIOR_ONLY"


@dataclass(frozen=True, slots=True)
class CountEndpoint:
    belief: tuple[int, ...]
    kernel: tuple[tuple[tuple[int, ...], ...], ...]


@dataclass(frozen=True, slots=True)
class FloorBinding:
    innovation_id: str
    output_semantics_digest: bytes
    encoder_generations: tuple[bytes, bytes]
    generator_generations: tuple[bytes, bytes]
    emission_generations: tuple[bytes, bytes]
    critic_generations: tuple[bytes, bytes]
    upstream_source_identity: WireIdentity | None = None
    upstream_evidence_identity: WireIdentity | None = None


@dataclass(frozen=True, slots=True)
class FloorRequest:
    outcome_ids: tuple[str, ...]
    base: CountEndpoint
    end: CountEndpoint
    q: int
    r: int
    binding: FloorBinding


@dataclass(frozen=True, slots=True)
class BranchFloor:
    outcome_id: str
    support: SupportKind
    a: int
    c: int
    s: int
    basic_numerator: int
    improved_numerator: int


@dataclass(frozen=True, slots=True)
class FloorResult:
    outcome_ids: tuple[str, ...]
    branches: tuple[BranchFloor, ...]
    denominator_exponent: int
    global_basic_numerator: int
    global_improved_numerator: int
    all_branches_positive: bool
    source_identity: WireIdentity
    evidence_identity: WireIdentity
    source_wire: bytes
    evidence_wire: bytes
    binding: FloorBinding
    work: WorkSnapshot
    true_joint_law_floor: None = None
    physical_calibration: None = None
    full_host_cost: None = None
    execution_authority: str = "DENY_ALL"
    scope: str = "DECLARED_AFFINE_JOINT_MODEL_ONLY"
