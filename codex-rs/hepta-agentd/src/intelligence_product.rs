//! Product-owned intelligence composition for Agentd.
//!
//! The runner is the named product caller for `intelligence.control`. Owner
//! algorithms remain in their authoritative crates. Cognition runs in an
//! isolated blocking worker and cannot publish a dispatch proposal or learning
//! fact. Only the Agentd caller, after a final currentness fence, may publish the
//! proposal digest or append the exact Decision/Outcome event.
//!
//! A timed-out worker may finish pure computation later, but its result is
//! dropped and it has no effect/ledger capability. Explicit durable owner work
//! uses that same bounded pool, retains the original registered writer, and
//! returns an observation of the original operation when waiting expires.
//! Durable ledger uncertainty remains explicit; observing a late receipt never
//! authorizes another append or physical dispatch.
//! A Cell worker may finish a journal write after waiting expires; only readback
//! of that original operation may recover it. Timeout never proves unchanged state.

#[path = "intelligence_evaluation.rs"]
mod evaluation;
pub use evaluation::AgentdEvaluationBindingV1;
use evaluation::AgentdEvaluationSourceV1;
pub use evaluation::AgentdIntelligenceEvaluationError;
pub use evaluation::AgentdSelectedEvaluationPortV1;
pub use evaluation::AgentdSignedEvaluationV1;
pub use evaluation::intelligence_evaluation_binding_payload_v1;

#[path = "intelligence_product_evaluation.rs"]
mod product_evaluation;
use product_evaluation::AgentdEvaluationSessionV2;
pub use product_evaluation::AgentdSignedEvaluationInputV2;
pub use product_evaluation::AgentdSignedProductEvaluationV2;
pub use product_evaluation::intelligence_product_evaluation_binding_payload_v2;

#[path = "intelligence_published_evaluation.rs"]
mod published_evaluation;
use published_evaluation::AgentdEvaluationModeV1;
use published_evaluation::AgentdOwnerEvaluationSessionV1;
pub use published_evaluation::AgentdProductEvaluationError;
use published_evaluation::AgentdProductEvaluationSessionV1;
pub use published_evaluation::AgentdProductEvaluationV1;
pub use published_evaluation::intelligence_product_evaluation_binding_payload_v1;

use std::error::Error as StdError;
use std::fmt;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_context_compiler::CompilationRequest;
use codex_hepta_context_compiler::compile;
use codex_hepta_intelligence::CanonicalFreshnessOracleV1;
use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalOwnerPortsV1;
use codex_hepta_intelligence::CanonicalPortDecisionV1;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalPortReceiptV1;
use codex_hepta_intelligence::CanonicalRunOutcomeV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::IntelligenceHostEnvelopeV1;
use codex_hepta_intelligence::suspend_after_ndu;
use codex_hepta_intelligence::validate_current_snapshot;
use codex_hepta_intelligence_eval::EvaluationRequest;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::decide_calibrated_v2;
use codex_hepta_learning_ledger::DurableLedgerError;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::ScalarizationProfile;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_ndu::evaluate_candidates_with_policy;
use codex_hepta_neuron::SparseCheckpoint;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_objective::CompileDisposition;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::admit_and_compile_objective_v1;
use codex_hepta_prompt_optimizer::OptimizationRequest;
use codex_hepta_prompt_optimizer::optimize;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::VerifyingKey;
#[cfg(test)]
use tokio::time::timeout;

use crate::intelligence_authority::FileBackedFreshnessOracleV1;
pub use crate::intelligence_authority::IntelligenceAuthorityFileV1;
pub use crate::intelligence_authority::IntelligenceAuthorityOwnerFileV1;
pub use crate::intelligence_authority::IntelligenceAuthorityVerifierV1;
#[cfg(test)]
use crate::intelligence_authority::intelligence_authority_signing_payload_v2 as authority_signing_payload;
use crate::intelligence_authority_rollback::IntelligenceAuthorityRollbackGuardV1;

pub(crate) struct PhysicalPreparationV1 {
    pub(crate) prompt: crate::AgentdIntelligencePromptDeliveryV1,
    pub(crate) writer_custody: std::sync::Arc<std::fs::File>,
    pub(crate) deadline: Instant,
}

pub struct AgentdIntelligenceOwnerInputsV1 {
    pub objective_envelope: ObjectiveSourceEnvelopeV1,
    pub objective_profile: ObjectiveAdmissionProfileV1,
    pub objective_context: ObjectiveAdmissionContextV1,
    pub utility_contributions: ContributionSet,
    pub utility_profile: UtilityProfile,
    pub utility_scalarization: Option<ScalarizationProfile>,
    pub utility_policy: EvaluationPolicyV1,
    pub neural_config: SparseConfig,
    pub neural_tick: SparseTick,
    pub neural_previous: Option<SparseCheckpoint>,
    pub prompt_request: OptimizationRequest,
    pub intuition_request: CalibratedDecisionRequestV1,
    pub context_request: CompilationRequest,
    pub evaluation_request: EvaluationRequest,
    pub signed_evaluation: Option<AgentdSignedEvaluationInputV2>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PreparedAgentdIntelligenceRunV1 {
    pub envelope: IntelligenceHostEnvelopeV1,
    pub dispatch_proposal_digest: Digest32,
    // Only the canonical producer installs this immutable original. Public DTO
    // fields may be inspected or cloned, but cannot replace the accepted value.
    original_envelope: std::sync::Arc<IntelligenceHostEnvelopeV1>,
    canonical_request_digest: Digest32,
    snapshot: CanonicalIntelligenceSnapshotV1,
    candidate_ids: Vec<StableId>,
    run_snapshot: crate::AgentRunSnapshot,
    context_attachment: crate::AgentContextAttachment,
    product_qualification: Option<codex_hepta_intelligence_eval::ProductQualificationReceiptV1>,
    run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
    // The original preparation cutoff survives authentication and lock waits.
    // It is process-local budget state, not a replacement for signed RunStart time.
    run_start_deadline: Option<Instant>,
    prompt_delivery: Option<std::sync::Arc<crate::AgentdIntelligencePromptDeliveryV1>>,
}

impl PreparedAgentdIntelligenceRunV1 {
    /// Product receipt consumed for this preparation. V1 action evidence returns
    /// None. This observation is not an adoption or FinalUse grant.
    #[must_use]
    pub fn consumed_product_qualification(
        &self,
    ) -> Option<&codex_hepta_intelligence_eval::ProductQualificationReceiptV1> {
        self.product_qualification.as_ref()
    }

    #[must_use]
    pub const fn canonical_request_digest(&self) -> Digest32 {
        self.canonical_request_digest
    }

    #[must_use]
    pub fn run_snapshot(&self) -> crate::AgentRunSnapshot {
        self.run_snapshot.clone()
    }

    #[must_use]
    pub fn context_attachment(&self) -> crate::AgentContextAttachment {
        self.context_attachment.clone()
    }

    /// Original physical payload retained by the canonical producer, when the
    /// explicit physical route was selected. This grants no execution authority.
    #[must_use]
    pub fn prompt_delivery(&self) -> Option<&crate::AgentdIntelligencePromptDeliveryV1> {
        self.prompt_delivery.as_deref()
    }

    pub(crate) fn canonical_snapshot_digest(&self) -> Digest32 {
        self.snapshot.digest()
    }

    pub(crate) fn original_deadline(&self) -> Option<Instant> {
        self.run_start_deadline
    }

    pub(crate) fn require_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<(), AgentdIntelligenceProductError> {
        let original = crate::intelligence_run_start::RunStartProvenance::from_record(record)?;
        if self.run_start.as_ref() != Some(&original)
            || self.run_snapshot != original.runtime_snapshot()
            || self.context_attachment != original.context_attachment(&self.envelope)
            || self.dispatch_proposal_digest
                != canonical_dispatch_proposal_digest_v2(
                    self.envelope.envelope_digest,
                    self.snapshot.revocation_frontier_digest(),
                    self.canonical_request_digest,
                )
        {
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
        self.require_run_start_budget()?;
        self.validate_integrity()
            .map_err(AgentdIntelligenceProductError::Canonical)
    }

    pub(crate) fn require_run_start_budget(&self) -> Result<(), AgentdIntelligenceProductError> {
        let deadline = self
            .run_start_deadline
            .ok_or(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ))?;
        if Instant::now() >= deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }
}

fn canonical_dispatch_proposal_digest_v2(
    envelope_digest: Digest32,
    revocation_frontier_digest: Digest32,
    canonical_request_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.agentd.intelligence-dispatch-proposal.v2\0".to_vec();
    bytes.extend_from_slice(envelope_digest.as_array());
    bytes.extend_from_slice(revocation_frontier_digest.as_array());
    bytes.extend_from_slice(canonical_request_digest.as_array());
    Digest32::of_bytes(&bytes)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdIntelligenceProductOutcomeV1 {
    Ready(Box<PreparedAgentdIntelligenceRunV1>),
    Abstained,
    SlowPath,
}

/// Result of the canonical runner after the exact prepared envelope has also
/// crossed the Agentd-owned run-admission and context-attachment boundary.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdIntelligenceAdmittedOutcomeV1 {
    Ready {
        prepared: Box<PreparedAgentdIntelligenceRunV1>,
        run_receipt: crate::RunReceipt,
    },
    Abstained,
    SlowPath,
}

#[derive(Debug)]
pub enum AgentdIntelligenceProductError {
    Canonical(CanonicalIntelligenceError),
    WorkerCrashed,
    Busy,
    TimedOut,
    CandidateSetMismatch,
    Clock,
    InvalidAuthorityVerifier,
    InvalidWorkerPolicy,
    MissingCellPolicy,
    CellRunBindingMismatch,
    Run(crate::AgentRunError),
}

impl fmt::Display for AgentdIntelligenceProductError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for AgentdIntelligenceProductError {}

#[path = "intelligence_owner_ports.rs"]
mod owner_ports;
use owner_ports::AgentdOwnerPortsV1;
#[path = "intelligence_owner_observability.rs"]
mod owner_observability;
use owner_observability::ObservedAgentdOwnerPortsV1;

const MAX_CANONICAL_OWNER_WORKERS: usize = 4;

pub struct AgentdIntelligenceProductRunnerV1 {
    worker_slots: std::sync::Arc<tokio::sync::Semaphore>,
    telemetry: std::sync::Arc<crate::AgentdIntelligenceTelemetryV1>,
    worker_telemetry:
        std::sync::Arc<crate::intelligence_observability::AgentdIntelligenceWorkerTelemetryV1>,
    hard_timeout_process_exit_grace: Option<Duration>,
    authority_file: PathBuf,
    authority_verifier: IntelligenceAuthorityVerifierV1,
    authority_rollback: std::sync::Arc<IntelligenceAuthorityRollbackGuardV1>,
    evaluation_trust: Option<std::sync::Arc<codex_hepta_learning_ledger::ActivatedLearningTrustV1>>,
}

#[path = "intelligence_invocation_worker.rs"]
mod invocation_worker;
#[path = "intelligence_product_prepare.rs"]
mod prepare;
#[path = "intelligence_prepared_integrity.rs"]
mod prepared_integrity;
#[path = "intelligence_product_runner.rs"]
mod runner;
use runner::AgentdPreparationModeV1;
#[path = "intelligence_learning_io.rs"]
mod learning_io;
#[cfg(feature = "qualification-legacy-learning-write")]
#[path = "intelligence_qualification_legacy.rs"]
mod qualification_legacy;
#[path = "intelligence_product_worker.rs"]
mod worker;
pub use learning_io::AgentdIntelligenceIoErrorV1;
pub use learning_io::AgentdIntelligenceIoObservationV1;
pub use runner::AgentdPreparedCellRunV1;
pub(crate) use runner::CellPreparationV1;
#[path = "intelligence_cell_predecision.rs"]
mod cell_predecision;
use cell_predecision::CapturedCellPolicyV1;
use cell_predecision::CellDecisionObservationV1;
pub(crate) use cell_predecision::CellPredecisionV1;

fn wall_clock_ms() -> Result<u64, AgentdIntelligenceProductError> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| AgentdIntelligenceProductError::Clock)?
        .as_millis();
    u64::try_from(millis).map_err(|_| AgentdIntelligenceProductError::Clock)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PendingIntelligenceLedgerAppendV1 {
    pub expected_predecessor: Digest32,
    snapshot: CanonicalIntelligenceSnapshotV1,
    pub event: LedgerEvent,
}

#[derive(Debug)]
pub enum AgentdIntelligenceLedgerError {
    Currentness(CanonicalIntelligenceError),
    Ledger(DurableLedgerError),
    Indeterminate(Box<PendingIntelligenceLedgerAppendV1>),
    NotSelected,
    InvalidOutcome,
}

impl fmt::Display for AgentdIntelligenceLedgerError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for AgentdIntelligenceLedgerError {}

#[cfg(test)]
#[path = "intelligence_product_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
pub(crate) use tests::product_qualified::objective_start_fixture;

#[cfg(all(test, unix))]
pub(crate) use tests::objective_profile as test_objective_profile;

#[cfg(test)]
#[path = "intelligence_evaluation_tests.rs"]
mod evaluation_tests;

#[cfg(any(unix, test))]
#[path = "intelligence_checkpointed_preparation.rs"]
mod checkpointed_preparation;

#[cfg(all(test, unix))]
pub(crate) use tests::checkpointed_preparation::checkpointed_host_fixture;
