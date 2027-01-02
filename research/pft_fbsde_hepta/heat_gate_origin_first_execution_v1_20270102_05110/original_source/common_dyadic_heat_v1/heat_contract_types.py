"""Typed boundaries for a proposed binary heat-circuit research namespace.

Source/static preparation only. This module is not a numerical solver, a Chain
registration, or a grant of scientific/economic acceptance. No target module is
imported by the authoring workflow.
"""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction


MODEL_SCHEMA = "hepta.binary-heat-circuit.model.v1"
DATA_SCHEMA = "hepta.binary-heat-circuit.dataset.v1"
TASK_SCHEMA = "hepta.binary-heat-circuit.update-task.v1"
FAMILY = "decomposable-gaussian-binary-alias-v1"
TOKEN_MAP = "binary-lsb-integer-mod-v1"

MAX_DOCUMENT_BYTES = 2 * 1024 * 1024
MAX_INPUT_BITS = 256
MAX_COMPONENTS = 8
MAX_GROUPS = 16
MAX_LOCAL_BASIS = 32
MAX_TOTAL_ROWS = 512
MAX_STATE_DIM = 32
MAX_EXAMPLES = 256
MAX_GRID_BITS = 256
MAX_READOUT_BITS = 128
MAX_CORE_BITS = 8192
MAX_GATE_BITS = 65536
MAX_WORK_UNITS = 20_000_000
MAX_AUDIT_EVENTS = 2_000_000


class ContractRefusal(ValueError):
    def __init__(self, code, field, detail):
        self.code = code
        self.field = field
        self.detail = detail
        super().__init__(code + ":" + field + ":" + detail)


class PosteriorBackend(str, Enum):
    EXACT_COMMON_DENOMINATOR = "exact_common_denominator"
    DOWNWARD_DYADIC = "downward_dyadic"


class ScientificState(str, Enum):
    PARSED_ONLY = "parsed_only"
    STOPPED_FIRST_ORDER = "stopped_first_order"
    ACCEPTED_UPDATE = "accepted_update"
    INCONCLUSIVE = "inconclusive"
    BUDGET_REFUSED = "budget_refused"
    BUDGET_EXHAUSTED = "budget_exhausted"
    ARTIFACT_REJECTED = "artifact_rejected"
    EXECUTION_FAILED = "execution_failed"


@dataclass(frozen=True)
class LocalBasis:
    centers: tuple
    masses: tuple


@dataclass(frozen=True)
class Component:
    mass: Fraction
    factors: tuple


@dataclass(frozen=True)
class Model:
    artifact_sha256: str
    basis_sha256: str
    encoder_sha256: str
    state_dim: int
    vocabulary_size: int
    scopes: tuple
    ell: Fraction
    sigma: Fraction
    terminal_time: Fraction
    components: tuple
    readout_bits: int
    floor_numerators: tuple
    readout: tuple
    row_order: tuple

    @property
    def groups(self):
        return len(self.scopes)

    @property
    def rows(self):
        return len(self.row_order)


@dataclass(frozen=True)
class Example:
    example_id: str
    inputs: tuple
    token: int
    weight_numerator: int


@dataclass(frozen=True)
class Dataset:
    artifact_sha256: str
    partition_id: str
    encoder_sha256: str
    weight_bits: int
    rows: tuple
    total_weight_numerator: int
    positive_weight_rows: int


@dataclass(frozen=True)
class Grids:
    gate_bits: int
    posterior_bits: int
    readout_bits: int
    gap_bits: int
    weight_bits: int


@dataclass(frozen=True)
class Limits:
    input_bits: int
    core_temporary_bits: int
    gate_temporary_bits: int
    core_work_units: int
    gate_work_units: int
    audit_events: int
    document_bytes: int


@dataclass(frozen=True)
class BackendDeclaration:
    name: PosteriorBackend
    parameters: tuple
    producer_source_sha256: str
    reader_source_sha256: str


@dataclass(frozen=True)
class ParsedUpdateTask:
    artifact_sha256: str
    operation_id: str
    model: Model
    dataset: Dataset
    training_time: Fraction
    grids: Grids
    limits: Limits
    backend: BackendDeclaration
    retention: Fraction
    prox_weight: Fraction
    epsilon: Fraction
    exponential_width: Fraction
    scientific_state: ScientificState = ScientificState.PARSED_ONLY
    gate_reference_verified: bool = False
    precision_plan_verified: bool = False
    numerical_execution_permitted_by_this_parser: bool = False


@dataclass(frozen=True)
class EconomicState:
    quality_state: str = "not_evaluated"
    consumption_state: str = "not_observed"
    payment_state: str = "not_observed"
    consensus_weight: int = 0
    useful_work_credit: int = 0


@dataclass(frozen=True)
class ErrorBudget:
    gate_total_variation_upper: Fraction
    posterior_backend_l1_per_weight_upper: Fraction
    count_quantization_l1_per_weight_upper: Fraction
    count_l1_per_weight_upper: Fraction
    count_error_origin: str


@dataclass(frozen=True)
class CountBlock:
    task_sha256: str
    parent_sha256: str
    basis_sha256: str
    dataset_sha256: str
    gate_table_sha256: str
    partition_id: str
    covered_example_ids: tuple
    grids: Grids
    backend: PosteriorBackend
    count_numerators: tuple
    total_weight_numerator: int
    errors: ErrorBudget


@dataclass(frozen=True)
class GapInterval:
    lower: Fraction
    upper: Fraction
    domain: str
    parent_sha256: str
    count_block_sha256: str


@dataclass(frozen=True)
class CandidateBytes:
    task_sha256: str
    parent_sha256: str
    candidate_sha256: str
    payload: bytes


@dataclass(frozen=True)
class AcceptanceReport:
    state: ScientificState
    task_sha256: str
    parent_sha256: str
    candidate_sha256: str | None
    gap: GapInterval | None
    true_nll_gain_lower: Fraction | None
    all_domain_retention_lower: Fraction | None
    evidence_sha256: tuple
    refusal_code: str | None
    economics: EconomicState = EconomicState()


@dataclass(frozen=True)
class CandidateLayout:
    model: Model
    task_sha256: str
    parent_sha256: str
    basis_unchanged: bool
    grid_and_floor_unchanged: bool
    coordinate_retention_verified: bool
    scientific_state: ScientificState = ScientificState.PARSED_ONLY


@dataclass(frozen=True)
class CountLayout:
    task_sha256: str
    parent_sha256: str
    complete_coverage_verified: bool
    per_factor_mass_verified: bool
    count_origin_verified: bool = False
    numerical_error_verified: bool = False
    scientific_state: ScientificState = ScientificState.PARSED_ONLY
