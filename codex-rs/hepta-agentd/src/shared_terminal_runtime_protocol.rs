//! Bounded process-local messages and historical recovery facts for the native owner.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

use crate::AgentdError;
use crate::AgentdIntuitionPolicyError;
use crate::HcsnPenModelErrorV1;
use crate::HcsnPenModelPredictionV1;
use crate::PublishedSharedTerminalCandidateV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;

/// Native typed values, not a public wire protocol. Signatures and open files
/// must be supplied by the already authorized owner composition.
pub enum SharedTerminalRuntimeRequestV1 {
    /// Read existing Replay policies through this running owner. The returned
    /// local capability performs fresh selected-host and trust checks on use.
    OpenDirectPair {
        tasks: Vec<super::AgentdDirectPairTaskRequestV1>,
    },
    PrepareNativeTerminal {
        policy_id: Sha256Digest,
        observation: Box<super::NativeTerminalObservationV1>,
        decision: Box<super::NativeTerminalDecisionV1>,
    },
    CommitNativeTerminal {
        prepared: Box<super::PreparedNativeTerminalCaptureV1>,
        signed: Box<super::SignedNativeTerminalOutcomeV1>,
    },
    /// Exact original material retained by the same product owner, if resident.
    RetainedPolicyDecision {
        episode_id: StableId,
    },
    Snapshot,
    Decision {
        predecessor: Digest32,
        decision: Box<ProductionDecisionV2>,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    Outcome {
        predecessor: Digest32,
        outcome: Box<AuthenticatedOutcomeV1>,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    HistoricalDecision {
        predecessor: Digest32,
        decision: Box<ProductionDecisionV2>,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    HistoricalOutcome {
        predecessor: Digest32,
        outcome: Box<AuthenticatedOutcomeV1>,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    /// Append independently allocated credit to this exact existing owner.
    Credit {
        ledger_binding_digest: Digest32,
        predecessor: Digest32,
        batch: Box<CreditAllocationBatchV1>,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    /// Reconcile original credit without refreshing its expired authority.
    HistoricalCredit {
        ledger_binding_digest: Digest32,
        predecessor: Digest32,
        batch: Box<CreditAllocationBatchV1>,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    Freeze {
        plan: DatasetFreezePlanV2,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    Train {
        policy_id: Sha256Digest,
        dataset: Box<DatasetSnapshotReceiptV3>,
        profile: TerminalCellProfileV1,
    },
    TrainBound {
        policy_id: Sha256Digest,
        dataset: Box<DatasetSnapshotReceiptV3>,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
    },
    TrainBoundSubset {
        policy_id: Sha256Digest,
        dataset: Box<DatasetSnapshotReceiptV3>,
        profile: codex_hepta_bellman_operator::TerminalCellSubsetProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
    },
    Publish {
        candidate: Box<SharedTerminalCandidateV1>,
        request: Box<LearningArtifactPublishRequestV1>,
    },
    Load {
        publication: Box<PublishedSharedTerminalCandidateV1>,
        snapshot: File,
        payload: File,
    },
    Predict {
        model: SharedTerminalRuntimeModelV1,
        sensor: StableId,
        action: StableId,
    },
    /// Explicit host-owned adoption of a current resident model. The prepared
    /// qualification retains the exact original independent signatures.
    AdoptPolicy {
        expected: crate::AgentdIntuitionPolicyRevisionV1,
        host: Arc<crate::AgentdIntuitionPolicyHostV1>,
        prepared: Box<crate::PreparedAgentdIntuitionDecisionV3>,
        model: SharedTerminalRuntimeModelV1,
        sensor: StableId,
        action: StableId,
    },
    /// An already registered HCSNPD01 model, never a tabular training candidate.
    LoadPenPhase {
        manifest: Box<LearningArtifactManifestV2>,
        policy_id: Sha256Digest,
        snapshot: File,
        payload: File,
    },
    PredictPenPhase {
        model: SharedTerminalRuntimeModelV1,
        points: [u8; 16],
    },
}

pub enum SharedTerminalRuntimeReplyV1 {
    DirectPairHost(Box<crate::AgentdDirectPairMemoryHostV1>),
    NativeTerminalPrepared(Box<super::PreparedNativeTerminalCaptureV1>),
    RetainedPolicyDecision(Option<Box<super::NativeTerminalDecisionV1>>),
    Snapshot(Box<LedgerSnapshot>),
    Append(Box<AppendReceipt>),
    HistoricalAppend(Option<Box<HistoricalAppendReceiptV1>>),
    Dataset(Box<DatasetSnapshotReceiptV3>),
    Candidate(Box<SharedTerminalCandidateV1>),
    Publication(Box<PublishedSharedTerminalCandidateV1>),
    Loaded(SharedTerminalRuntimeModelV1),
    Prediction(TabularOperatorPredictionV1),
    PolicyAdopted(Box<crate::AgentdIntuitionPolicyHandoffReceiptV1>),
    PenPhasePrediction(HcsnPenModelPredictionV1),
}

/// A ledger commit whose independent witness failed is distinct from a complete
/// acknowledgement. These facts grant no selection, dispatch or current use.
#[derive(Clone, Debug)]
pub enum SharedTerminalRuntimeRecoveryV1 {
    LedgerAcknowledged(AppendReceipt),
    LedgerCommittedUnacknowledged(AppendReceipt),
    PublicationAcknowledged(ArtifactPublicationReceiptV1),
    HistoricalAppend(HistoricalAppendReceiptV1),
    PolicyAdopted(crate::AgentdIntuitionPolicyHandoffReceiptV1),
}

#[derive(Debug, thiserror::Error)]
pub enum SharedTerminalRuntimeErrorV1 {
    #[error("terminal runtime queue is full; request was not admitted")]
    Busy,
    #[error("terminal model has no learned cell for sensor {sensor} and action {action}")]
    UncoveredCell { sensor: StableId, action: StableId },
    #[error("terminal model cache is full; drop unused handles before loading")]
    ModelCapacity,
    #[error("terminal response unavailable; durable work may need reconciliation")]
    Closed,
    #[error("terminal runtime is not ready")]
    NotReady,
    #[error("direct pair current owner: {0}")]
    DirectPair(#[from] codex_hepta_intelligence_eval::DirectPairErrorV1),
    #[error("terminal runtime binding: {0}")]
    Binding(&'static str),
    #[error("agentd admission: {0}")]
    Agentd(#[from] AgentdError),
    #[error("native capture refused before append: {0}")]
    CaptureRefused(Box<SharedTerminalRuntimeErrorV1>),
    #[error("terminal ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("terminal learning owner: {0}")]
    LearningOwner(#[from] AgentdIntuitionPolicyError),
    #[error("terminal cell: {0}")]
    Cell(#[from] SharedTerminalCellError),
    #[error("terminal HCSN Pen model: {0}")]
    PenPhase(#[from] HcsnPenModelErrorV1),
    #[error("agentd admission changed after terminal operation")]
    AdmissionChanged {
        recovery: Option<Box<SharedTerminalRuntimeRecoveryV1>>,
    },
}

impl SharedTerminalRuntimeErrorV1 {
    pub fn recovery(&self) -> Option<SharedTerminalRuntimeRecoveryV1> {
        match self {
            Self::AdmissionChanged { recovery } => recovery.as_deref().cloned(),
            Self::Cell(error) => error
                .acknowledged_publication_receipt()
                .cloned()
                .map(SharedTerminalRuntimeRecoveryV1::PublicationAcknowledged),
            Self::Ledger(ProductionLedgerError::IndeterminateAfterLedgerCommit {
                receipt, ..
            })
            | Self::LearningOwner(AgentdIntuitionPolicyError::IndeterminateAfterLedgerCommit {
                receipt,
            }) => Some(
                SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(receipt.clone()),
            ),
            Self::CaptureRefused(_)
            | Self::UncoveredCell { .. }
            | Self::Busy
            | Self::ModelCapacity
            | Self::Closed
            | Self::NotReady
            | Self::Binding(_)
            | Self::Agentd(_)
            | Self::LearningOwner(_)
            | Self::Ledger(_) => None,
            Self::PenPhase(_) | Self::DirectPair(_) => None,
        }
    }
}

/// Opaque process-local model reference. Model bytes reside only in the runtime
/// owner and are dropped when that owner stops. Another runtime generation
/// cannot use this slot. Drop unused handles to release the bounded cache slot.
#[derive(Clone)]
pub struct SharedTerminalRuntimeModelV1 {
    pub(super) owner: Arc<()>,
    pub(super) slot: Arc<()>,
}

pub(super) struct Command {
    pub(super) request: SharedTerminalRuntimeRequestV1,
    pub(super) response:
        oneshot::Sender<Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1>>,
}

/// Cloneable producer endpoint containing no writer, signer or authority issuer.
#[derive(Clone)]
pub struct SharedTerminalRuntimeHandleV1 {
    pub(super) sender: mpsc::Sender<Command>,
}

impl SharedTerminalRuntimeHandleV1 {
    pub async fn call(
        &self,
        mut request: SharedTerminalRuntimeRequestV1,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        if let SharedTerminalRuntimeRequestV1::OpenDirectPair { tasks } = &request {
            super::direct_pair::validate_tasks(tasks)?;
        }
        if let SharedTerminalRuntimeRequestV1::Credit {
            ledger_binding_digest,
            batch,
            ..
        }
        | SharedTerminalRuntimeRequestV1::HistoricalCredit {
            ledger_binding_digest,
            batch,
            ..
        } = &request
            && (*ledger_binding_digest == Digest32::ZERO
                || !(1..=256).contains(&batch.allocations.len()))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "credit owner or allocation bounds",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::Credit {
            batch, evidence, ..
        }
        | SharedTerminalRuntimeRequestV1::HistoricalCredit {
            batch, evidence, ..
        } = &mut request
        {
            // Length bounds do not bound retained Vec/String capacity. Copy
            // only validated live entries, including every nested StableId,
            // before the queue takes ownership. Signed bytes remain identical.
            let mut compact = batch.as_ref().clone();
            compact.allocations = compact.allocations.into_boxed_slice().into_vec();
            **batch = compact;
            **evidence = evidence.as_ref().clone();
        }
        if let SharedTerminalRuntimeRequestV1::PrepareNativeTerminal {
            observation,
            decision,
            ..
        } = &request
        {
            observation.validate()?;
            if decision.decision.candidate_ids.len() > 128 {
                return Err(SharedTerminalRuntimeErrorV1::Binding(
                    "native Decision candidate bounds",
                ));
            }
        }
        // Bound caller-owned vectors before admitting them to the 64-slot queue.
        // Raw coordinates are a fixed array; model references remain opaque and
        // process-local, with no JSON model or token deserialization surface.
        if let SharedTerminalRuntimeRequestV1::LoadPenPhase { manifest, .. } = &request
            && (!(1..=64).contains(&manifest.source_dataset_digests.len())
                || !(1..=1024).contains(&manifest.lineage_digests.len())
                || manifest.predecessor_ids.len() > 64)
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding("Pen manifest bounds"));
        }
        if let SharedTerminalRuntimeRequestV1::TrainBound {
            source_bindings, ..
        }
        | SharedTerminalRuntimeRequestV1::TrainBoundSubset {
            source_bindings, ..
        } = &request
            && !(1..=4096).contains(&source_bindings.len())
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "source relation count",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::TrainBoundSubset { profile, .. } = &request
            && (!(1..=128).contains(&profile.trained_action_ids.len())
                || !(1..=128).contains(&profile.complete.action_ids.len()))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "trained action bounds",
            ));
        }
        let (response, receive) = oneshot::channel();
        self.sender
            .try_send(Command { request, response })
            .map_err(|error| match error {
                mpsc::error::TrySendError::Full(_) => SharedTerminalRuntimeErrorV1::Busy,
                mpsc::error::TrySendError::Closed(_) => SharedTerminalRuntimeErrorV1::Closed,
            })?;
        receive
            .await
            .map_err(|_| SharedTerminalRuntimeErrorV1::Closed)?
    }
}

#[cfg(test)]
#[path = "shared_terminal_credit_queue_tests.rs"]
mod credit_queue_tests;
