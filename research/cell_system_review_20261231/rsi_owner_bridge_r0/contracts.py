"""Research projections, deliberately not production receipts or a second owner."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json

ZERO = "0" * 64


@dataclass(frozen=True)
class CompareIdentity:
    plan_id: str
    claim_scope: str
    candidate_id: str
    baseline_id: str
    objective_digest: str
    dataset_digest: str
    estimand_digest: str
    metric_contract_digest: str
    final_holdout_window_id: str
    final_holdout_digest: str
    plan_digest: str


@dataclass(frozen=True)
class PlanProjection:
    identity: CompareIdentity
    family_alpha_ppm: int
    simultaneous_comparisons: int
    fold_count: int


@dataclass(frozen=True)
class JournalEntry:
    sequence: int
    predecessor_head_digest: str
    record_digest: str
    plan: PlanProjection
    use_identity: CompareIdentity
    registry_digest: str
    use_digest: str


@dataclass(frozen=True)
class RiskAnchor:
    policy_binding: str
    global_alpha_ppm: int
    spent_alpha_ppm: int
    remaining_alpha_ppm: int
    fence_generation: int
    record_count: int
    state_digest: str


@dataclass(frozen=True)
class OwnerProjection:
    anchor: RiskAnchor
    owner_id: str
    lease_digest: str
    journal_head_digest: str
    records: tuple
    commit_status: str


@dataclass(frozen=True)
class PairPosition:
    unit_id: str
    candidate_episode_id: str
    baseline_episode_id: str
    candidate_latest_observable_at: int
    baseline_latest_observable_at: int


@dataclass(frozen=True)
class Comparison:
    comparison_id: str
    direction: str
    threshold_numerator: int
    threshold_denominator: int
    unit_profile_digest: str
    complete_cost_scope_digest: str
    positions: tuple


@dataclass(frozen=True)
class ArtifactIdentity:
    payload_digest: str
    encoded_size_bytes: int
    generation: int
    runtime_digest: str
    adapter_semantics_digest: str


@dataclass(frozen=True)
class ArtifactPair:
    candidate: ArtifactIdentity
    baseline: ArtifactIdentity


@dataclass(frozen=True)
class ProposedContract:
    """New preregistered R2 evidence kind; no current Rust exporter is asserted."""
    plan: PlanProjection
    evaluation_protocol_digest: str
    evidence_kind: str
    artifacts: ArtifactPair
    comparisons: tuple


@dataclass(frozen=True)
class OriginalPins:
    """Must eventually come independently from the original trusted owners."""
    risk_anchor: RiskAnchor
    plan: PlanProjection
    proposed_contract_digest: str
    artifacts: ArtifactPair


@dataclass(frozen=True)
class OutcomeProjection:
    """Scoped original ledger order; authentication fields remain owner-owned."""
    record_id: str
    outcome_id: str
    episode_id: str
    unit_profile_digest: str
    terminality: str
    value_q32: int | None
    correction_predecessor: str | None
    observed_at: int | None
    latest_observable_at: int
    finalized_at: int | None
    censoring_reason: str | None
    revoked: bool = False


@dataclass(frozen=True)
class OutcomeReadback:
    records: tuple
    expected_episode_heads: tuple


def projection_digest(value):
    """Research serialization checksum only; never a Rust seal or signature."""
    payload = json.dumps(asdict(value), sort_keys=True, separators=(",", ":"))
    return sha256(("hepta.research.owner-projection.v0\n" + payload).encode()).hexdigest()


def require(condition, code):
    if not condition:
        raise ValueError(code)


def integer(value, lower, upper, code):
    require(type(value) is int and lower <= value <= upper, code)


def identity(value):
    require(type(value) is str and 0 < len(value.encode()) <= 256, "IDENTITY")


def digest(value, allow_zero=False):
    require(type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value)
            and (allow_zero or value != ZERO), "DIGEST")
