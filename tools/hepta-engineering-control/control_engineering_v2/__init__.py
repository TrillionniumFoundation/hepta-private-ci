"""Lane G engineering-control implementation exports."""

from .audit_checkpoint import (
    AuditCheckpoint,
    AuditReadCut,
    AuditSuffixPage,
    AuditVerificationBudget,
    create_audit_checkpoint,
    verify_audit_suffix,
    verify_audit_suffix_page,
)
from .capacity_policy import StoreCapacityPolicy, evaluate_store_capacity
from .time_policy import (
    Clock,
    ClockSkewPolicy,
    FixedClock,
    SystemClock,
    STRICT_CLOCK_SKEW_POLICY,
    validate_signed_window,
)
from .worker_registration import (
    WorkerRegistrationRenewalReceipt,
    renew_worker_registration,
)
from .assimilation import (
    AssimilationProposal,
    DebianSandboxAdapter,
    ExternalManifestCandidate,
    OwnerConsentReceipt,
    SandboxParityReceipt,
    SandboxObservation,
    TypedOperation,
    build_manifest_candidate,
    propose_dormant_assimilation,
    synthesize_read_only_contracts,
    validate_consent,
)
from .candidate import (
    Candidate,
    CandidateEnvelope,
    Mutation,
    MutationSet,
    SandboxReceipt,
    generate_candidates,
)
from .control_plane import (
    EngineeringError,
    EngineeringStore,
    LeaseReceipt,
    ScheduleReceipt,
    WorkEnvelope,
    WorkPackage,
    bounded_tuple,
    canonical_json,
    canonical_repo_path,
    canonical_paths,
    checked_id,
    checked_sha256,
    path_is_within,
    path_sets_overlap,
    paths_overlap,
    semantic_digest,
)
from .external_controls import (
    AuditAnchorAttestation,
    DistributedFenceReceipt,
    DistributedRevocationFrontierReceipt,
    KeyCustodyReceipt,
    ProductionControlDecision,
    admit_distributed_fence,
    distributed_fence_frontier,
    verify_distributed_fence,
    verify_persisted_distributed_fence,
    verify_distributed_revocation_frontier,
    verify_external_audit_anchor,
    verify_external_key_custody,
    verify_production_controls,
    store_snapshot_digest,
)
from .evidence import (
    CanonicalSourceReceipt,
    EvidenceDecision,
    EvaluatorIndependenceReceipt,
    ExecutionReceipt,
    HmacTrustStore,
    SignatureTrustStore,
    verify_integration_evidence,
)
from .integration_controller import (
    IntegrationContextBinding,
    IntegrationQueueGeneration,
    IntegrationQueueItem,
    IntegrationStageReceipt,
    IntegrationTerminalReceipt,
    integration_context_binding,
    integration_receipt_context,
    integration_queue_generation,
    integration_queue_item,
    observe_integration_stage,
    publish_integration_queue,
)
from .facade import (
    ReviewRequest,
    execute_candidate_sandbox,
    generate_candidate,
    publish_audit_projection,
)
from .mutation_testing import (
    MutationTestingReceipt,
    run_mutation_testing,
)
from .orchestration import (
    CompletionReceipt,
    EngineeringAssignment,
    EngineeringCapacity,
    EngineeringPlan,
    EngineeringWorkPackage,
    MergeQueueProposal,
    ReviewCapacity,
    WorkerProfile,
    issue_repository_work_envelope,
    issue_signed_work_envelope,
    plan_engineering_work,
)
from .worker_lifecycle import (
    WorkerCapacityUsage,
    WorkerClaim,
    WorkerRecoveryReport,
    WorkerHeartbeatReceipt,
    WorkerRegistrationReceipt,
    WorkerResultReceipt,
    claim_assignment,
    expire_stale_claims,
    heartbeat_claim,
    observe_claim_completion,
    recover_worker_lifecycle,
    register_worker,
    revoke_worker,
    submit_worker_result,
    worker_capacity_usage,
    worker_claim,
    worker_completion_observation_digest,
)
from .sandbox_control import (
    SandboxCoordinator,
    SandboxExecutionPolicy,
    SandboxExecutionResult,
)
from .product_gate import verify_product_receipt_pair
from .product_runtime import EngineeringControlProduct
from .production import (
    ProductionReadinessDecision,
    ProductionReadinessFacts,
    evaluate_production_readiness,
)
from .hardening import (
    AttestedSandboxParity,
    BoundEvidenceDecision,
    CandidateEvidenceBindingReceipt,
    OwnerConsentAttestation,
    SandboxParityAttestation,
    assignment_frontier,
    consent_payload_digest,
    hardened_execute_candidate_sandbox,
    hardened_sandbox_candidate,
)

# The store owns its schema and transactions directly. Public composition uses
# authenticated evidence; candidate.py remains the sole sandbox executor.
from .closure import prepare_assimilation_candidate
from .seal import (
    SealedCandidateEvidence,
    bind_candidate_evidence,
    record_integration_decision,
    request_independent_review,
    verify_sealed_candidate_evidence,
)

# Historical root sandbox name is preserved as a controlled alias. The raw
# candidate executor remains internal to candidate.py so public callers cannot
# bypass host admission or retry policy.
sandbox_candidate = execute_candidate_sandbox

# Legacy public names use the current authenticated boundary too. Lower-layer
# composition helpers are implementation details, not an alternate public gate.
hardened_prepare_assimilation_candidate = prepare_assimilation_candidate
hardened_record_integration_decision = record_integration_decision
hardened_request_independent_review = request_independent_review

__all__ = [
    "AuditCheckpoint",
    "AuditReadCut",
    "AuditSuffixPage",
    "AuditVerificationBudget",
    "Clock",
    "ClockSkewPolicy",
    "FixedClock",
    "SystemClock",
    "STRICT_CLOCK_SKEW_POLICY",
    "StoreCapacityPolicy",
    "WorkerRegistrationRenewalReceipt",
    "create_audit_checkpoint",
    "evaluate_store_capacity",
    "renew_worker_registration",
    "validate_signed_window",
    "verify_audit_suffix",
    "verify_audit_suffix_page",
    "AssimilationProposal",
    "DebianSandboxAdapter",
    "AttestedSandboxParity",
    "BoundEvidenceDecision",
    "Candidate",
    "CandidateEnvelope",
    "CandidateEvidenceBindingReceipt",
    "AuditAnchorAttestation",
    "CanonicalSourceReceipt",
    "CompletionReceipt",
    "EngineeringAssignment",
    "EngineeringCapacity",
    "EngineeringControlProduct",
    "EngineeringPlan",
    "EngineeringWorkPackage",
    "DistributedFenceReceipt",
    "DistributedRevocationFrontierReceipt",
    "EngineeringError",
    "EngineeringStore",
    "EvaluatorIndependenceReceipt",
    "EvidenceDecision",
    "ExecutionReceipt",
    "ExternalManifestCandidate",
    "HmacTrustStore",
    "SignatureTrustStore",
    "KeyCustodyReceipt",
    "IntegrationContextBinding",
    "IntegrationQueueGeneration",
    "IntegrationQueueItem",
    "IntegrationStageReceipt",
    "IntegrationTerminalReceipt",
    "LeaseReceipt",
    "MergeQueueProposal",
    "Mutation",
    "MutationTestingReceipt",
    "MutationSet",
    "OwnerConsentAttestation",
    "OwnerConsentReceipt",
    "ProductionControlDecision",
    "ProductionReadinessDecision",
    "ProductionReadinessFacts",
    "ReviewCapacity",
    "ReviewRequest",
    "SandboxCoordinator",
    "SandboxExecutionPolicy",
    "SandboxExecutionResult",
    "SandboxParityAttestation",
    "SandboxParityReceipt",
    "SandboxObservation",
    "SandboxReceipt",
    "ScheduleReceipt",
    "SealedCandidateEvidence",
    "TypedOperation",
    "WorkerProfile",
    "WorkerCapacityUsage",
    "WorkerClaim",
    "WorkerRecoveryReport",
    "WorkerHeartbeatReceipt",
    "WorkerRegistrationReceipt",
    "WorkerResultReceipt",
    "WorkEnvelope",
    "WorkPackage",
    "admit_distributed_fence",
    "assignment_frontier",
    "distributed_fence_frontier",
    "bind_candidate_evidence",
    "bounded_tuple",
    "build_manifest_candidate",
    "canonical_json",
    "canonical_paths",
    "canonical_repo_path",
    "checked_id",
    "checked_sha256",
    "consent_payload_digest",
    "evaluate_production_readiness",
    "execute_candidate_sandbox",
    "generate_candidate",
    "generate_candidates",
    "hardened_execute_candidate_sandbox",
    "hardened_prepare_assimilation_candidate",
    "hardened_record_integration_decision",
    "hardened_request_independent_review",
    "hardened_sandbox_candidate",
    "issue_repository_work_envelope",
    "issue_signed_work_envelope",
    "integration_context_binding",
    "integration_receipt_context",
    "integration_queue_generation",
    "integration_queue_item",
    "observe_integration_stage",
    "publish_integration_queue",
    "plan_engineering_work",
    "claim_assignment",
    "expire_stale_claims",
    "heartbeat_claim",
    "observe_claim_completion",
    "recover_worker_lifecycle",
    "register_worker",
    "revoke_worker",
    "submit_worker_result",
    "worker_capacity_usage",
    "worker_claim",
    "worker_completion_observation_digest",
    "path_is_within",
    "path_sets_overlap",
    "paths_overlap",
    "prepare_assimilation_candidate",
    "propose_dormant_assimilation",
    "publish_audit_projection",
    "record_integration_decision",
    "run_mutation_testing",
    "request_independent_review",
    "sandbox_candidate",
    "semantic_digest",
    "synthesize_read_only_contracts",
    "validate_consent",
    "verify_distributed_fence",
    "verify_distributed_revocation_frontier",
    "verify_persisted_distributed_fence",
    "verify_external_audit_anchor",
    "verify_external_key_custody",
    "verify_integration_evidence",
    "verify_production_controls",
    "verify_product_receipt_pair",
    "verify_sealed_candidate_evidence",
    "store_snapshot_digest",
]


# Additive policy and renewal formats preserve the authenticated public aliases.
from .capacity_admission import (
    ControlCapacityDecision,
    ControlCapacityMeasurement,
    ControlCapacityPolicy,
    REFERENCE_CONTROL_CAPACITY_POLICY,
    evaluate_control_capacity,
    measure_control_capacity,
    require_new_work_capacity,
)
from .database_capacity import (
    DatabaseCapacityDecision,
    DatabaseCapacityPolicy,
    enforce_database_capacity,
    evaluate_database_capacity,
)
from .clock_policy import ClockSkewPolicy as SignedClockSkewPolicy, STRICT_CLOCK_POLICY
from .clock_window_policy import (
    ClockPolicy,
    ClockWindowDecision,
    EngineeringClock,
    FixedEngineeringClock,
    SystemEngineeringClock,
    validate_signed_window as validate_clock_window,
)
from .worker_registration_binding import (
    WorkerRegistrationRenewalReceipt as PredecessorBoundWorkerRegistrationRenewalReceipt,
    renew_worker_registration as renew_predecessor_bound_worker_registration,
)
from .worker_identity import (
    WorkerRegistrationRenewalDecision,
    WorkerRegistrationRenewalReceipt as WorkerIdentityRenewalReceipt,
    renew_worker_registration as renew_worker_identity,
)

__all__.extend(
    [
        "ControlCapacityDecision",
        "ControlCapacityMeasurement",
        "ControlCapacityPolicy",
        "REFERENCE_CONTROL_CAPACITY_POLICY",
        "evaluate_control_capacity",
        "measure_control_capacity",
        "require_new_work_capacity",
        "DatabaseCapacityDecision",
        "DatabaseCapacityPolicy",
        "enforce_database_capacity",
        "evaluate_database_capacity",
        "SignedClockSkewPolicy",
        "STRICT_CLOCK_POLICY",
        "ClockPolicy",
        "ClockWindowDecision",
        "EngineeringClock",
        "FixedEngineeringClock",
        "SystemEngineeringClock",
        "validate_clock_window",
        "PredecessorBoundWorkerRegistrationRenewalReceipt",
        "renew_predecessor_bound_worker_registration",
        "WorkerRegistrationRenewalDecision",
        "WorkerIdentityRenewalReceipt",
        "renew_worker_identity",
    ]
)

# Signed transport and full owner-state checkpoints retain distinct contracts.
from .signed_audit_checkpoint import (
    AuditCheckpointReceipt,
    IncrementalAuditDecision,
    OwnerStateAnchorReceipt,
    verify_audit_checkpoint as verify_signed_audit_checkpoint,
    verify_audit_suffix as verify_signed_audit_suffix,
    verify_owner_state_anchor,
)
from .owner_state_checkpoint import (
    AuditCheckpoint as OwnerStateCheckpoint,
    advance_audit_checkpoint as advance_owner_state_checkpoint,
    create_audit_checkpoint as create_owner_state_checkpoint,
    verify_audit_checkpoint as verify_owner_state_checkpoint,
)

__all__.extend(
    [
        "AuditCheckpointReceipt",
        "IncrementalAuditDecision",
        "OwnerStateAnchorReceipt",
        "verify_signed_audit_checkpoint",
        "verify_signed_audit_suffix",
        "verify_owner_state_anchor",
        "OwnerStateCheckpoint",
        "advance_owner_state_checkpoint",
        "create_owner_state_checkpoint",
        "verify_owner_state_checkpoint",
    ]
)
