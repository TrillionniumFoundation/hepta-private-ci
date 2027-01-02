//! Product-owned intelligence composition for Agentd.
//!
//! The runner is the named product caller for `intelligence.control`. Owner
//! algorithms remain in their authoritative crates. Cognition runs in an
//! isolated blocking worker and cannot publish a dispatch proposal or learning
//! fact. Only the Agentd caller, after a final currentness fence, may publish the
//! proposal digest or append the exact Decision/Outcome event.
//!
//! A timed-out worker may finish pure computation later, but its result is
//! dropped and it has no effect/ledger capability. Durable ledger uncertainty is
//! represented explicitly and reconciled only by replaying the exact event with
//! its original predecessor through a freshly recovered journal.

#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_intelligence::AdvisoryDecisionV1;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::AppendReceipt;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::CandidateSetCompleteness;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::EpisodeDecision;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::OutcomeFinality;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::OutcomeObservation;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_types::FixedQ32;

#[path = "intelligence_evaluation.rs"]
mod evaluation;
pub use evaluation::AgentdEvaluationBindingV1;
use evaluation::AgentdEvaluationSessionV1;
pub use evaluation::AgentdIntelligenceEvaluationError;
pub use evaluation::AgentdSignedEvaluationV1;
pub use evaluation::intelligence_evaluation_binding_payload_v1;
pub use evaluation::intelligence_evaluation_binding_payload_v2;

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
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::DurableLearningJournal;
#[cfg(feature = "qualification-legacy-learning-write")]
use codex_hepta_learning_ledger::DurableLedger;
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

#[path = "intelligence_ndu_owner.rs"]
mod ndu_owner;
pub use ndu_owner::AgentdCurrentNduEvaluationV1;
pub use ndu_owner::AgentdNduCandidateValueBindingV1;
pub use ndu_owner::AgentdNduCandidateValueObservationV1;
pub use ndu_owner::AgentdNduCandidateValueV1;
pub use ndu_owner::AgentdNduOwnerErrorV1;

#[path = "intelligence_memory_neuron.rs"]
mod memory_neuron;
pub use memory_neuron::AgentdCurrentMemoryNeuronV1;
pub use memory_neuron::AgentdMemoryNeuronErrorV1;
pub use memory_neuron::AgentdMemoryNeuronOwnerV1;
use memory_neuron::MemoryNeuronObservation;

#[path = "intelligence_memory_inputs.rs"]
mod memory_inputs;
pub use memory_inputs::AgentdIntelligenceMemoryInputsV1;
pub use memory_inputs::AgentdIntelligenceMemoryInputsV2;
pub(crate) use memory_inputs::AgentdIntelligenceOwnerInputsV2;
pub use memory_inputs::AgentdMemoryUtilityInputsV1;
use memory_inputs::CurrentMemoryStage;

use crate::intelligence_authority::FileBackedFreshnessOracleV1;
pub use crate::intelligence_authority::IntelligenceAuthorityFileV1;
pub use crate::intelligence_authority::IntelligenceAuthorityOwnerFileV1;
pub use crate::intelligence_authority::IntelligenceAuthorityVerifierV1;
#[cfg(test)]
use crate::intelligence_authority::intelligence_authority_signing_payload_v2 as authority_signing_payload;
use crate::intelligence_authority_rollback::IntelligenceAuthorityRollbackGuardV1;

#[cfg(test)]
#[path = "intelligence_authority_read.rs"]
mod authority_read;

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
    pub signed_evaluation: Option<AgentdSignedEvaluationV1>,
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
    prompt_observation: Option<crate::prompt_runtime::PromptContextObservation>,
    preparation_deadline_ms: u64,
    run_start: Option<crate::intelligence_run_start::RunStartProvenance>,
    // The original preparation cutoff survives authentication and lock waits.
    // It is process-local budget state, not a replacement for signed RunStart time.
    run_start_deadline: Option<Instant>,
}

impl PreparedAgentdIntelligenceRunV1 {
    /// Check the immutable preparation before pairing its identity with its
    /// private deadline. Public compatibility fields cannot substitute another
    /// run's envelope or borrow a later preparation's budget.
    pub(crate) fn original_context_binding(&self) -> Option<(&IntelligenceHostEnvelopeV1, u64)> {
        let envelope = self.original_envelope.as_ref();
        let run = &self.run_snapshot;
        let deadline_ms = self.preparation_deadline_ms;
        if &self.envelope != envelope
            || self.validate_integrity().is_err()
            || envelope.snapshot_digest != self.snapshot.digest()
            || envelope.objective_digest != self.snapshot.objective_digest()
            || envelope.run_id.as_str() != run.run_id
            || envelope.objective_digest.to_string() != run.objective_digest
            || deadline_ms == 0
            || deadline_ms > run.deadline_ms
            || self
                .prompt_observation
                .as_ref()
                .is_some_and(|observed| !observed.matches_prepared(envelope, deadline_ms))
        {
            return None;
        }
        let expected = if let Some(original) = &self.run_start {
            if *run != original.runtime_snapshot() {
                return None;
            }
            original.context_attachment(envelope)
        } else {
            if envelope.trace_digest.to_string() != run.request_digest
                || self.snapshot.digest().to_string() != run.artifact_set_digest
                || self.snapshot.authority_epoch() != run.authority_epoch
            {
                return None;
            }
            crate::AgentContextAttachment {
                run_id: run.run_id.clone(),
                request_digest: run.request_digest.clone(),
                objective_digest: run.objective_digest.clone(),
                body_digest: run.body_digest.clone(),
                artifact_set_digest: run.artifact_set_digest.clone(),
                authority_epoch: run.authority_epoch,
                generation: run.generation,
                fence_digest: run.fence_digest.clone(),
                deadline_ms: run.deadline_ms,
                context_digest: envelope.context_receipt_digest.to_string(),
                compilation_receipt_digest: envelope.envelope_digest.to_string(),
            }
        };
        (self.context_attachment == expected).then_some((envelope, deadline_ms))
    }

    /// Retained bytes from the same Prompt/Context owner that the canonical
    /// runner actually consumed. Historical legacy receipts cannot supply this
    /// capability after preparation has finished.
    pub(crate) fn original_prompt_observation(
        &self,
    ) -> Result<crate::prompt_runtime::PromptContextObservation, crate::AgentdError> {
        self.original_context_binding().ok_or_else(|| {
            crate::AgentdError::Protocol(
                "original prepared Prompt/Context identity changed".to_owned(),
            )
        })?;
        self.prompt_observation.clone().ok_or_else(|| {
            crate::AgentdError::Protocol(
                "canonical physical turn requires its original Prompt/Context observation"
                    .to_owned(),
            )
        })
    }

    /// Digest material from the same private canonical preparation. This
    /// read-only view cannot recreate its original freshness or send authority.
    pub(crate) fn original_recovery_material(
        &self,
    ) -> Option<(
        &CanonicalIntelligenceSnapshotV1,
        &IntelligenceHostEnvelopeV1,
    )> {
        self.original_context_binding()?;
        Some((&self.snapshot, self.original_envelope.as_ref()))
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

    pub(crate) fn original_run_start_deadline(
        &self,
    ) -> Result<Instant, AgentdIntelligenceProductError> {
        self.run_start_deadline
            .ok_or(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ))
    }

    pub(crate) fn require_run_start_budget(&self) -> Result<(), AgentdIntelligenceProductError> {
        let deadline = self.original_run_start_deadline()?;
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
    CurrentNeuron(AgentdMemoryNeuronErrorV1),
    CurrentUtility(AgentdNduOwnerErrorV1),
    CurrentContext(crate::AgentdPromptPipelineError),
    InvalidWorkerPolicy,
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

#[path = "intelligence_invocation_budget.rs"]
mod invocation_budget;
pub(crate) use invocation_budget::AgentdInvocationBudgetV1;

#[path = "intelligence_product_worker.rs"]
mod worker;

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
pub(crate) mod tests;
#[cfg(test)]
pub(crate) use tests::current_memory_prompt_invocation_fixture;
#[cfg(test)]
pub(crate) use tests::memory_request_fixture::memory_request_invocation_fixture;
#[cfg(all(test, feature = "hia-native"))]
pub(crate) use tests::parity_admission_fixture::prepare_parity_admission_fixture;

#[cfg(test)]
#[path = "intelligence_evaluation_tests.rs"]
mod evaluation_tests;
