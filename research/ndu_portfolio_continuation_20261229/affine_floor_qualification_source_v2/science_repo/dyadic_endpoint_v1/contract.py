"""Representation bridge only; original physical-law evidence remains external."""

from dataclasses import dataclass
from fractions import Fraction

from joint_mass_trainable_critic_v1.contract import JointDirection

MAX_STATES = 4
MAX_OUTCOMES = 4
MAX_SOURCE_BITS = 524288
MAX_INTERMEDIATE_BITS = 16 * (MAX_SOURCE_BITS + 64) + 64
MAX_OPERATIONS = 65536
MAX_CALL_NS = 5_000_000_000
MAX_UPSTREAM_BYTES = 1024 * 1024
SOURCE_WIRE_CAP = 36 * 1024 * 1024
EVIDENCE_WIRE_CAP = 64 * 1024 * 1024

Vector = tuple[Fraction, ...]
Cube = tuple[tuple[Vector, ...], ...]


@dataclass(frozen=True, slots=True)
class SourceBinding:
    innovation_id: str
    output_semantics_digest: bytes
    encoder_generations: tuple[bytes, bytes]
    generator_generations: tuple[bytes, bytes]
    emission_generations: tuple[bytes, bytes]
    critic_generations: tuple[bytes, bytes]
    upstream_error_wire: bytes | None = None


@dataclass(frozen=True, slots=True)
class Endpoint:
    belief: Vector
    kernel: Cube
    critics: Cube


@dataclass(frozen=True, slots=True)
class EndpointRequest:
    outcome_ids: tuple[str, ...]
    base: Endpoint
    end: Endpoint
    q: int
    r: int
    parameter_step: Fraction
    binding: SourceBinding


@dataclass(frozen=True, slots=True)
class Ratio:
    """Normalized wide evidence, deliberately not a backend input Fraction."""
    numerator: int
    denominator: int


@dataclass(frozen=True, slots=True)
class PreparedEndpoint:
    belief: tuple[Ratio, ...]
    kernel: tuple
    critics: tuple


@dataclass(frozen=True, slots=True)
class EndpointGrid:
    """Numerators on the common 2**q grid; critic numerators are signed."""
    belief: tuple[int, ...]
    kernel: tuple
    critics: tuple


@dataclass(frozen=True, slots=True)
class EndpointErrors:
    belief: tuple[Ratio, ...]
    kernel: tuple
    critics: tuple
    belief_l1: Ratio
    kernel_row_l1: tuple[Ratio, ...]
    critic_max_abs: Ratio
    dropped_belief: tuple[int, ...]
    dropped_kernel: tuple[tuple[int, int, int], ...]


@dataclass(frozen=True, slots=True)
class QuantizationBounds:
    belief_endpoint_l1: Ratio
    kernel_endpoint_row_l1: Ratio
    belief_secant_l1: Ratio
    kernel_secant_row_l1: Ratio
    critic_endpoint_max: Ratio
    critic_secant_max: Ratio
    scope: str = "RELATIVE_TO_SUPPLIED_ENDPOINTS_AND_THEIR_SECANT_ONLY"


@dataclass(frozen=True, slots=True)
class WireIdentity:
    bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class CanonicalWire:
    identity: WireIdentity
    chunks: tuple[bytes, ...]


@dataclass(frozen=True, slots=True)
class WorkSnapshot:
    attempts: int
    completed: int
    by_kind: tuple[tuple[str, int, int], ...]
    operation_limit: int
    elapsed_ns: int
    deadline_ns: int
    expired: bool
    maximum_integer_bits_observed: int


@dataclass(frozen=True, slots=True)
class QuantizedBridge:
    backend: JointDirection
    base_grid: EndpointGrid
    end_grid: EndpointGrid
    base_errors: EndpointErrors
    end_errors: EndpointErrors
    bounds: QuantizationBounds
    q: int
    r: int
    binding: SourceBinding
    source_identity: WireIdentity
    evidence_identity: WireIdentity
    source_wire: tuple[bytes, ...]
    evidence_wire: tuple[bytes, ...]
    work: WorkSnapshot
    execution_authority: str = "DENY_ALL"
    full_host_cost: None = None
    physical_calibration: None = None
    upstream_error_evidence_verified: None = None
    scope: str = "PYTHON_JOINTDIRECTION_DYADIC_ENDPOINTS_ONLY"
