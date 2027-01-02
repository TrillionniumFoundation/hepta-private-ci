"""Execution interfaces only; numerical engines are deliberately not supplied.

Both posterior names are recognized at the structural boundary. A separately
frozen registry and independent numerical admission must precede any execution.
In particular downward_dyadic is not enabled by merely decoding its name.
"""
from dataclasses import dataclass
from fractions import Fraction
from typing import Protocol

from .heat_contract_types import (
    ParsedUpdateTask, PosteriorBackend, ErrorBudget, CountBlock,
    CandidateBytes, AcceptanceReport, GapInterval, Model,
)


@dataclass(frozen=True)
class GateTableBinding:
    basis_sha256: str
    encoder_sha256: str
    query_manifest_sha256: str
    gate_source_sha256: str
    gate_reader_sha256: str
    gate_table_sha256: str
    precision_plan_sha256: str
    gate_bits: int
    training_time: Fraction


@dataclass(frozen=True)
class GateTable:
    binding: GateTableBinding
    example_ids: tuple
    mixture_numerators: tuple
    local_numerators: tuple
    ideal_gate_tv_upper: tuple


@dataclass(frozen=True)
class NumericalAdmission:
    task_sha256: str
    backend: PosteriorBackend
    source_freeze_sha256: str
    gate_binding: GateTableBinding
    independent_error_budget: ErrorBudget
    gap_error_upper: Fraction
    saved_proxy_error_per_weight_upper: Fraction
    true_gain_floor_per_adopted_update: Fraction
    maximum_adopted_updates: int
    admission_evidence_sha256: str


@dataclass(frozen=True)
class BackendRegistryEntry:
    name: PosteriorBackend
    version: str
    producer_source_sha256: str
    reader_source_sha256: str
    specification_sha256: str
    frozen: bool
    numerical_validation_state: str


# No numerical implementation has been frozen by this interface preparation.
FROZEN_BACKEND_REGISTRY = ()


@dataclass(frozen=True)
class OperationAccounting:
    api_name: str
    attempted: int | None
    original_invocations: int | None
    returned: int | None
    raised: int | None
    blocked_before_original: int | None
    evidence_failures: int | None
    recorded_events: int
    unpersisted_suffix_state: str


@dataclass(frozen=True)
class RunReceipt:
    task_sha256: str
    source_pre_sha256: tuple
    source_post_sha256: tuple
    outcome: str
    full_wall_ns: int | None
    process_cpu_ns: int | None
    child_cpu_ns: int | None
    peak_rss_bytes: int | None
    import_wall_ns: int | None
    deserialize_wall_ns: int | None
    serialize_wall_ns: int | None
    gate_work_categories: tuple
    posterior_work_categories: tuple
    row_and_gap_work_categories: tuple
    operations: tuple
    evidence_sha256: tuple
    executed_under_native_hia: bool
    service_consumption_observed: bool


class GateProducer(Protocol):
    def prepare(self, task: ParsedUpdateTask, budget) -> GateTable:
        """One bound physical-basis/input pass; no parent posterior cache."""
        ...


class GateReader(Protocol):
    def verify(self, task_bytes: bytes, model_bytes: bytes,
               dataset_bytes: bytes, gate_table_bytes: bytes,
               precision_plan_bytes: bytes, budget) -> GateTable:
        """Independently verify ideal-exp enclosure and actual gate grid rows."""
        ...


class NumericalPlanner(Protocol):
    def admit(self, task: ParsedUpdateTask, verified_gates: GateTable,
              registry: tuple, budget) -> NumericalAdmission:
        """Check all precision, integer, source, and resource inequalities."""
        ...


class PosteriorProducer(Protocol):
    def count(self, task: ParsedUpdateTask, admitted: NumericalAdmission,
              verified_gates: GateTable, budget) -> CountBlock:
        """Fresh parent posterior; raw numerators with per-factor mass."""
        ...


class FieldProducer(Protocol):
    def propose(self, task: ParsedUpdateTask, admitted: NumericalAdmission,
                counts: CountBlock, budget) -> CandidateBytes:
        """Return actual canonical serialized model bytes, not just a row array."""
        ...


class IndependentReader(Protocol):
    def recompute_counts(self, task_bytes: bytes, model_bytes: bytes,
                         dataset_bytes: bytes, verified_gate_bytes: bytes,
                         claimed_count_bytes: bytes, budget) -> CountBlock:
        """Recompute all declared examples; do not call the producer counter."""
        ...

    def gap(self, task: ParsedUpdateTask, admitted: NumericalAdmission,
            verified_counts: CountBlock, budget) -> GapInterval:
        """Independent integer slope/oracle and directed Qgap enclosure."""
        ...

    def verify(self, task_bytes: bytes, parent_bytes: bytes, dataset_bytes: bytes,
               gate_table_bytes: bytes, count_bytes: bytes,
               candidate_bytes: bytes | None, admission_bytes: bytes,
               budget) -> AcceptanceReport:
        """Actual bytes, numeric lineage and true-objective bound; no credit."""
        ...


class TokenEvaluator(Protocol):
    def evaluate(self, model: Model, time: Fraction, inputs: tuple,
                 token: int, precision_plan_bytes: bytes, budget):
        """New-point ideal token probability enclosure with full alias mapping."""
        ...
