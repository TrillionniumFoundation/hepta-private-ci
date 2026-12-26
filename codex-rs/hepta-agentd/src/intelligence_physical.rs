//! Explicit physical continuation of an already authenticated canonical admission.
//!
//! The original Agentd coordinator and registered writer remain the owners.
//! A host is installed by trusted configuration, never by an ObjectiveStart DTO.
//! Completion observations preserve receipts; they cannot authorize redispatch.

use std::error::Error as StdError;
use std::fmt;
use std::fs::File;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIntelligenceAdmittedOutcomeV1;
use crate::AgentdIntelligenceAppendKnowledgeV1;
use crate::AgentdIntelligenceIoErrorV1;
use crate::AgentdIntelligenceIoObservationV1;
use crate::AgentdIntelligenceLearningErrorV1;
use crate::AgentdIntelligenceLearningHostV1;
use crate::AgentdIntelligenceLearningReceiptV1;
use crate::AgentdIntelligenceOutcomeAppendV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::CanonicalIntuitionAdmissionV2;
use crate::PreparedAgentdIntelligenceRunV1;
use crate::RunPhase;
use crate::RunReceipt;
use crate::state::AgentdState;

pub type AgentdIntelligencePhysicalFutureV1<'a> = Pin<
    Box<
        dyn Future<
                Output = Result<
                    AgentdIntelligencePhysicalReceiptV1,
                    AgentdIntelligencePhysicalErrorV1,
                >,
            > + Send
            + 'a,
    >,
>;

/// Trusted process composition. Both owner identities are checked by Config and
/// again at use. Implementations must use their real physical driver and its
/// original FinalUse authority; a prepared envelope supplies neither.
pub trait AgentdIntelligencePhysicalHostV1: Send + Sync {
    fn runner(&self) -> &Arc<AgentdIntelligenceProductRunnerV1>;
    fn learning(&self) -> &Arc<AgentdIntelligenceLearningHostV1>;
    fn execute(
        &self,
        run: AgentdIntelligencePhysicalRunV1,
    ) -> AgentdIntelligencePhysicalFutureV1<'_>;
}

/// An independent observation producer. It receives the actual terminal owner
/// receipt and must return original, independently signed Observer evidence.
/// No success value, signature or observation is synthesized by this adapter.
pub trait AgentdIntelligenceOutcomeEvidenceV1: Send + Sync {
    fn observe(
        &self,
        terminal: &AgentdIntelligencePhysicalTerminalV1,
    ) -> Result<AgentdIntelligenceOutcomeAppendV1, AgentdError>;
}

/// Opaque continuation created only after the current canonical owner admitted
/// the exact context. This is not a FinalUse grant and is not serializable.
pub struct AgentdIntelligencePhysicalRunV1 {
    pub(crate) admission: CanonicalIntuitionAdmissionV2,
    pub(crate) original: RunStartRecordV1,
    pub(crate) runner: Arc<AgentdIntelligenceProductRunnerV1>,
    pub(crate) learning: Arc<AgentdIntelligenceLearningHostV1>,
    pub(crate) state: Arc<AgentdState>,
    // All runtime and writer operations retire before this original lock clone.
    pub(crate) _writer_custody: Arc<File>,
}

impl fmt::Debug for AgentdIntelligencePhysicalRunV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AgentdIntelligencePhysicalRunV1")
            .field("admission", &self.admission)
            .finish_non_exhaustive()
    }
}

impl AgentdIntelligencePhysicalRunV1 {
    pub fn admission(&self) -> &CanonicalIntuitionAdmissionV2 {
        &self.admission
    }
    pub fn identity(&self) -> &crate::AgentdIdentity {
        self.state.identity()
    }

    pub fn prepared(&self) -> Result<&PreparedAgentdIntelligenceRunV1, AgentdError> {
        match self.admission.outcome() {
            AgentdIntelligenceAdmittedOutcomeV1::Ready { prepared, .. } => Ok(prepared),
            _ => Err(invalid("physical execution requires an admitted context")),
        }
    }

    pub fn handoff(&self) -> Result<&RunReceipt, AgentdError> {
        match self.admission.outcome() {
            AgentdIntelligenceAdmittedOutcomeV1::Ready { run_receipt, .. } => Ok(run_receipt),
            _ => Err(invalid("physical execution requires an admitted context")),
        }
    }

    pub fn original_deadline(&self) -> Result<Instant, AgentdError> {
        self.prepared()?
            .original_deadline()
            .ok_or_else(|| invalid("physical execution has no original cutoff"))
    }

    /// Round down at the millisecond-only native API; never gain validity from
    /// the runtime DTO's existing upward projection.
    pub fn original_deadline_ms(&self) -> u64 {
        self.original.admission.deadline_unix_micros / 1_000
    }

    pub fn require_current(&self) -> Result<(), AgentdError> {
        self.admission.require_physical_admission()?;
        self.state
            .require_physical_run_current(&self.original, self.prepared()?)
    }

    pub fn fail(
        &self,
        source: impl Into<Box<dyn StdError + Send + Sync>>,
    ) -> AgentdIntelligencePhysicalErrorV1 {
        AgentdIntelligencePhysicalErrorV1::Native {
            admission: Box::new(self.admission.clone()),
            source: source.into(),
        }
    }

    /// Read the same live coordinator after the real driver reports a terminal
    /// event. A supplied digest alone cannot create a terminal receipt.
    fn terminal(
        &self,
        phase: RunPhase,
        provider_digest: Digest32,
    ) -> Result<AgentdIntelligencePhysicalTerminalV1, AgentdError> {
        let receipt = self
            .state
            .observe_physical_terminal(self.handoff()?, phase)?;
        if provider_digest.is_zero() {
            return Err(invalid("physical provider receipt digest is empty"));
        }
        let policy = self
            .admission
            .policy_receipt()
            .ok_or_else(|| invalid("physical run has no authenticated policy receipt"))?;
        let decision_record = policy
            .production_record_id
            .clone()
            .ok_or_else(|| invalid("physical run has no original Decision record"))?;
        if policy.learning.is_none() || self.admission.binding_digest().is_none() {
            return Err(invalid("physical run has no acknowledged Decision"));
        }
        let snapshot = crate::agentd_intelligence_decision_snapshot_digest_v1(
            &self.original,
            self.prepared()?.canonical_snapshot_digest(),
        )
        .map_err(|e| invalid(&format!("physical decision snapshot: {e}")))?;
        let selected = match &self.prepared()?.envelope.decision.decision {
            codex_hepta_intelligence::AdvisoryDecisionV1::Selected { candidate_id, .. } => {
                candidate_id.clone()
            }
            _ => return Err(invalid("physical run has no selected candidate")),
        };
        let phase_name = match receipt.phase {
            RunPhase::Succeeded => "succeeded",
            RunPhase::Failed => "failed",
            RunPhase::Cancelled => "cancelled",
            _ => return Err(invalid("physical terminal is not observed")),
        };
        // Bind every field of the actual coordinator receipt, not Debug text.
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.intelligence-physical-terminal.v1",
            self.admission.binding_digest().map(|d| d.to_string()),
            decision_record.as_str(),
            snapshot.to_string(),
            selected.as_str(),
            provider_digest.to_string(),
            (
                &receipt.run_id,
                receipt.revision,
                phase_name,
                &receipt.context_digest,
                receipt.authority_epoch,
                receipt.generation,
                &receipt.fence_digest,
                receipt.deadline_ms,
                &receipt.cancel_reason,
                receipt.cancel_ack_deadline_ms,
                &receipt.compilation_receipt_digest,
                receipt.terminal_observed,
                receipt.idempotent,
            ),
        ))?;
        Ok(AgentdIntelligencePhysicalTerminalV1 {
            admission: self.admission.clone(),
            receipt,
            provider_digest,
            decision_record,
            decision_snapshot_digest: snapshot,
            selected_candidate: selected,
            support_digest: Digest32::of_bytes(&bytes),
        })
    }

    /// Produce and append one Outcome on the original bounded worker pool.
    /// The entire original State/File custody is captured by that worker.
    /// A late append receipt is retained and never replaced with a timeout.
    pub async fn record_outcome(
        self,
        phase: RunPhase,
        provider_digest: Digest32,
        evidence: Arc<dyn AgentdIntelligenceOutcomeEvidenceV1>,
    ) -> Result<AgentdIntelligencePhysicalReceiptV1, AgentdIntelligencePhysicalErrorV1> {
        let terminal = self
            .terminal(phase, provider_digest)
            .map_err(|e| self.fail(e))?;
        let deadline = self.original_deadline().map_err(|e| self.fail(e))?;
        let runner = Arc::clone(&self.runner);
        let retained_terminal = terminal.clone();
        let result = runner
            .run_retained_owner_work_until(deadline, move || {
                self.require_current()
                    .map_err(AgentdIntelligenceLearningErrorV1::Clock)?;
                let request = evidence
                    .observe(&terminal)
                    .map_err(AgentdIntelligenceLearningErrorV1::Clock)?;
                terminal.require_outcome(&request)?;
                self.learning.append_outcome_with_current(request, || {
                    self.require_current()
                        .map_err(AgentdIntelligenceLearningErrorV1::Clock)?;
                    crate::authbus_ingress::now_ms()
                        .map_err(AgentdIntelligenceLearningErrorV1::Clock)
                })
            })
            .await;
        let learning = match result {
            Ok(Ok(receipt)) => receipt,
            Ok(Err(source)) => {
                return Err(AgentdIntelligencePhysicalErrorV1::Learning {
                    terminal: Box::new(retained_terminal),
                    source,
                });
            }
            Err(source) => {
                return Err(AgentdIntelligencePhysicalErrorV1::LearningPending {
                    terminal: Box::new(retained_terminal),
                    source,
                });
            }
        };
        Ok(AgentdIntelligencePhysicalReceiptV1 {
            terminal: retained_terminal,
            learning,
            completed_before_deadline: Instant::now() < deadline,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligencePhysicalTerminalV1 {
    admission: CanonicalIntuitionAdmissionV2,
    receipt: RunReceipt,
    provider_digest: Digest32,
    decision_record: StableId,
    decision_snapshot_digest: Digest32,
    selected_candidate: StableId,
    support_digest: Digest32,
}

impl AgentdIntelligencePhysicalTerminalV1 {
    pub fn admission(&self) -> &CanonicalIntuitionAdmissionV2 {
        &self.admission
    }
    pub fn receipt(&self) -> &RunReceipt {
        &self.receipt
    }
    pub fn provider_digest(&self) -> Digest32 {
        self.provider_digest
    }
    pub fn decision_record(&self) -> &StableId {
        &self.decision_record
    }
    pub fn decision_snapshot_digest(&self) -> Digest32 {
        self.decision_snapshot_digest
    }
    pub fn selected_candidate(&self) -> &StableId {
        &self.selected_candidate
    }
    pub fn support_digest(&self) -> Digest32 {
        self.support_digest
    }

    fn require_outcome(
        &self,
        request: &AgentdIntelligenceOutcomeAppendV1,
    ) -> Result<(), AgentdIntelligenceLearningErrorV1> {
        if request.run_id != self.decision_record
            || request.run_snapshot_digest != self.decision_snapshot_digest
            || request.selected_candidate_id != self.selected_candidate
            || request.outcome.episode_id.as_str() != self.receipt.run_id
            || request.outcome.support_digest != self.support_digest
            || request.outcome.watermark.terminality != OutcomeTerminalityV1::Terminal
        {
            return Err(AgentdIntelligenceLearningErrorV1::Binding);
        }
        // The original learning owner also checks the complete retained Decision
        // support digest and authenticates the independent Observer signature.
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligencePhysicalReceiptV1 {
    terminal: AgentdIntelligencePhysicalTerminalV1,
    learning: AgentdIntelligenceLearningReceiptV1,
    completed_before_deadline: bool,
}
impl AgentdIntelligencePhysicalReceiptV1 {
    pub fn terminal(&self) -> &AgentdIntelligencePhysicalTerminalV1 {
        &self.terminal
    }
    pub fn learning(&self) -> &AgentdIntelligenceLearningReceiptV1 {
        &self.learning
    }
    pub fn completed_before_deadline(&self) -> bool {
        self.completed_before_deadline
    }
    pub fn disposition(&self) -> &'static str {
        if !self.completed_before_deadline {
            return "canonical_physical_recorded_late";
        }
        match &self.learning.knowledge {
            AgentdIntelligenceAppendKnowledgeV1::Acknowledged(_) => {
                "canonical_physical_acknowledged"
            }
            AgentdIntelligenceAppendKnowledgeV1::NotAppended => {
                "canonical_physical_learning_refused"
            }
            AgentdIntelligenceAppendKnowledgeV1::PhysicalCommitUnknown
            | AgentdIntelligenceAppendKnowledgeV1::LedgerCommittedUnacknowledged(_) => {
                "canonical_physical_learning_indeterminate"
            }
            AgentdIntelligenceAppendKnowledgeV1::Historical(_) => {
                "canonical_physical_learning_historical"
            }
        }
    }
}

#[derive(Debug)]
pub enum AgentdIntelligencePhysicalErrorV1 {
    Native {
        admission: Box<CanonicalIntuitionAdmissionV2>,
        source: Box<dyn StdError + Send + Sync>,
    },
    Pending {
        admission: Box<CanonicalIntuitionAdmissionV2>,
        observation: AgentdIntelligenceIoObservationV1<
            Result<AgentdIntelligencePhysicalReceiptV1, AgentdIntelligencePhysicalErrorV1>,
        >,
    },
    WorkerFailed {
        admission: Box<CanonicalIntuitionAdmissionV2>,
        source: crate::AgentdIntelligenceProductError,
    },
    Learning {
        terminal: Box<AgentdIntelligencePhysicalTerminalV1>,
        source: AgentdIntelligenceLearningErrorV1,
    },
    LearningPending {
        terminal: Box<AgentdIntelligencePhysicalTerminalV1>,
        source: AgentdIntelligenceIoErrorV1<
            Result<AgentdIntelligenceLearningReceiptV1, AgentdIntelligenceLearningErrorV1>,
        >,
    },
}
impl AgentdIntelligencePhysicalErrorV1 {
    pub fn admission(&self) -> &CanonicalIntuitionAdmissionV2 {
        match self {
            Self::Native { admission, .. }
            | Self::Pending { admission, .. }
            | Self::WorkerFailed { admission, .. } => admission,
            Self::Learning { terminal, .. } | Self::LearningPending { terminal, .. } => {
                &terminal.admission
            }
        }
    }
}
impl fmt::Display for AgentdIntelligencePhysicalErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::Native { .. } => "agentd.intelligence.physical.native_failed",
            Self::Pending { .. } => "agentd.intelligence.physical.pending",
            Self::WorkerFailed { .. } => "agentd.intelligence.physical.worker_failed",
            Self::Learning { .. } => "agentd.intelligence.physical.learning_failed",
            Self::LearningPending { .. } => "agentd.intelligence.physical.learning_pending",
        })
    }
}
impl StdError for AgentdIntelligencePhysicalErrorV1 {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Native { source, .. } => Some(source.as_ref()),
            Self::Pending { .. } => None,
            Self::WorkerFailed { source, .. } => Some(source),
            Self::Learning { source, .. } => Some(source),
            Self::LearningPending { source, .. } => Some(source),
        }
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Protocol(format!("agentd.intelligence.physical: {message}"))
}
