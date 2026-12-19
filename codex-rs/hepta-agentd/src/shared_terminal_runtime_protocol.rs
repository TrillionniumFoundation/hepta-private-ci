//! Bounded process-local messages and historical recovery facts for the native owner.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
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
use crate::SharedTerminalProcessTrainingAttemptV2;
use crate::SharedTerminalProcessTrainingRequestV2;
use crate::SharedTerminalTrainingAttemptV1;
use crate::SignedDecisionReplayBindingV1;
use crate::TerminalTableUpdateAttemptV2;
use crate::TerminalTableUpdateCandidateV2;
use crate::TerminalTableUpdateRequestV2;

/// Native typed values, not a public wire protocol. Signatures and open files
/// must be supplied by the already authorized owner composition.
pub enum SharedTerminalRuntimeRequestV1 {
    ObserveCurrentNativeTerminal(Box<super::NativeCurrentTerminalRequestV1>),
    PrepareNativeTerminal {
        policy_id: Sha256Digest,
        observation: Box<super::NativeTerminalObservationV1>,
        decision: Box<super::NativeTerminalDecisionV1>,
    },
    CommitNativeTerminal {
        prepared: Box<super::PreparedNativeTerminalCaptureV1>,
        signed: Box<super::SignedNativeTerminalOutcomeV1>,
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
    /// Real owner fit with a retained work observation. The reply's inner Result
    /// must be inspected; an attempted fit is not an approved CellUpdate.
    TrainBoundObserved {
        policy_id: Sha256Digest,
        dataset: Box<DatasetSnapshotReceiptV3>,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
        control: WorkControlV1,
    },
    /// Linux reported-process memory basis; V1 working bytes remain unobserved.
    TrainBoundProcessObservedV2(Box<SharedTerminalProcessTrainingRequestV2>),
    TrainTerminalTableV2(Box<TerminalTableUpdateRequestV2>),
    /// Caller-selected identity; only the five legacy training operations are accepted inside.
    TrainWithAttemptV2 {
        attempt_id: StableId,
        request: Box<SharedTerminalRuntimeRequestV1>,
    },
    TrainTerminalTableSettledV1 {
        attempt_id: StableId,
        request: Box<TerminalTableUpdateRequestV2>,
    },
    ReadTerminalAttemptV1 {
        attempt_id: StableId,
    },
    ReadTerminalAttemptStoreV3,
    ResumeTerminalAttemptsV3 {
        expected: Box<super::TerminalAttemptCheckpointV3>,
    },
    RollTerminalAttemptSegmentV3 {
        expected: Box<super::TerminalAttemptCheckpointV3>,
    },
    PublishTerminalTableV2 {
        candidate: Box<TerminalTableUpdateCandidateV2>,
        request: Box<LearningArtifactPublishRequestV1>,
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

impl SharedTerminalRuntimeRequestV1 {
    pub(crate) fn legacy_training_kind_v2(&self) -> Option<&'static str> {
        match self {
            Self::Train { .. } => Some("train"),
            Self::TrainBound { .. } => Some("train-bound"),
            Self::TrainBoundObserved { .. } => Some("train-bound-observed"),
            Self::TrainBoundProcessObservedV2(_) => Some("train-bound-process-observed-v2"),
            Self::TrainTerminalTableV2(_) => Some("train-terminal-table-v2"),
            _ => None,
        }
    }
}

pub enum SharedTerminalRuntimeReplyV1 {
    CurrentNativeTerminal(Box<super::NativeCurrentTerminalObservationV1>),
    NativeTerminalPrepared(Box<super::PreparedNativeTerminalCaptureV1>),
    Snapshot(Box<LedgerSnapshot>),
    Append(Box<AppendReceipt>),
    HistoricalAppend(Option<Box<HistoricalAppendReceiptV1>>),
    Dataset(Box<DatasetSnapshotReceiptV3>),
    Candidate(Box<SharedTerminalCandidateV1>),
    TrainingAttempt(Box<SharedTerminalTrainingAttemptV1>),
    ProcessTrainingAttemptV2(Box<SharedTerminalProcessTrainingAttemptV2>),
    TerminalTableUpdateV2(Box<TerminalTableUpdateAttemptV2>),
    TerminalTableSettledV1 {
        attempt: Box<TerminalTableUpdateAttemptV2>,
        receipt: Box<super::TerminalAttemptReadbackV1>,
    },
    TerminalAttemptReadbackV1(Box<super::TerminalAttemptReadbackV1>),
    TerminalAttemptHistoryV3(Box<super::TerminalAttemptHistoryV3>),
    LegacyTrainingSettledV2 {
        outcome: Box<super::TerminalLegacyTrainingOutcomeV2>,
        receipt: Box<super::TerminalAttemptReadbackV1>,
    },
    Publication(Box<PublishedSharedTerminalCandidateV1>),
    Loaded(SharedTerminalRuntimeModelV1),
    Prediction(TabularOperatorPredictionV1),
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
}

#[derive(Debug, thiserror::Error)]
pub enum SharedTerminalRuntimeErrorV1 {
    #[error("terminal runtime queue is full; request was not admitted")]
    Busy,
    #[error("terminal attempt storage: {0}")]
    TerminalAttemptStoreV1(#[from] super::TerminalAttemptStoreErrorV1),
    #[error("terminal training final settlement uncertain: {source}")]
    TerminalAttemptSettlementUncertainV1 {
        attempt: Box<TerminalTableUpdateAttemptV2>,
        receipt: Box<super::TerminalAttemptReadbackV1>,
        source: Box<super::TerminalAttemptStoreErrorV1>,
    },
    #[error("admission changed; terminal attempt was durably settled")]
    TerminalTableSettledAdmissionChangedV1 {
        attempt: Box<TerminalTableUpdateAttemptV2>,
        receipt: Box<super::TerminalAttemptReadbackV1>,
    },
    #[error("admission changed; only historical attempt facts remain")]
    TerminalAttemptReadbackAdmissionChangedV1(Box<super::TerminalAttemptReadbackV1>),
    #[error("unexpected terminal attempt result; durable start remains unsettled: {0}")]
    TerminalAttemptUnexpectedV1(Box<SharedTerminalRuntimeErrorV1>),
    #[error("legacy training final settlement uncertain: {source}")]
    LegacyTrainingSettlementUncertainV2 {
        outcome: Box<super::TerminalLegacyTrainingOutcomeV2>,
        receipt: Box<super::TerminalAttemptReadbackV1>,
        source: Box<super::TerminalAttemptStoreErrorV1>,
    },
    #[error("admission changed after legacy training settlement")]
    LegacyTrainingSettledAdmissionChangedV2 {
        original: Box<SharedTerminalRuntimeErrorV1>,
        receipt: Box<super::TerminalAttemptReadbackV1>,
    },
    #[error("admission changed; only historical attempt-store facts remain")]
    TerminalAttemptHistoryAdmissionChangedV3(Box<super::TerminalAttemptHistoryV3>),
    #[error("terminal attempt management failed; retained facts: {original}")]
    TerminalAttemptManagementV3 {
        original: Box<SharedTerminalRuntimeErrorV1>,
        history: Box<super::TerminalAttemptHistoryV3>,
    },
    #[error("terminal model cache is full; drop unused handles before loading")]
    ModelCapacity,
    #[error("terminal response unavailable; durable work may need reconciliation")]
    Closed,
    #[error("terminal runtime is not ready")]
    NotReady,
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
    #[error("agentd admission changed after observed training; no candidate is returned")]
    ObservedTrainingAdmissionChanged(Box<SharedTerminalTrainingAttemptV1>),
    #[error("agentd admission changed after process-observed training; no candidate is returned")]
    ProcessTrainingAdmissionChangedV2(Box<SharedTerminalProcessTrainingAttemptV2>),
    #[error("agentd admission changed after terminal table update")]
    TerminalTableAdmissionChangedV2(Box<TerminalTableUpdateAttemptV2>),
    #[error("terminal table publication already acknowledged; current operation failed: {source}")]
    TerminalTablePublicationAcknowledgedV2 {
        receipt: Box<ArtifactPublicationReceiptV1>,
        source: Box<SharedTerminalRuntimeErrorV1>,
    },
    #[error("agentd admission changed after terminal operation")]
    AdmissionChanged {
        recovery: Option<Box<SharedTerminalRuntimeRecoveryV1>>,
    },
}

impl SharedTerminalRuntimeErrorV1 {
    pub fn recovery(&self) -> Option<SharedTerminalRuntimeRecoveryV1> {
        match self {
            Self::AdmissionChanged { recovery } => recovery.as_deref().cloned(),
            Self::TerminalTablePublicationAcknowledgedV2 { receipt, .. } => Some(
                SharedTerminalRuntimeRecoveryV1::PublicationAcknowledged((**receipt).clone()),
            ),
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
            Self::TerminalAttemptManagementV3 { original, .. }
            | Self::TerminalAttemptUnexpectedV1(original)
            | Self::LegacyTrainingSettledAdmissionChangedV2 { original, .. } => original.recovery(),
            Self::LegacyTrainingSettlementUncertainV2 { outcome, .. } => match outcome.as_ref() {
                super::TerminalLegacyTrainingOutcomeV2::Error(original) => original.recovery(),
                _ => None,
            },
            Self::TerminalAttemptStoreV1(_)
            | Self::TerminalAttemptSettlementUncertainV1 { .. }
            | Self::TerminalTableSettledAdmissionChangedV1 { .. }
            | Self::TerminalAttemptReadbackAdmissionChangedV1(_)
            | Self::TerminalAttemptHistoryAdmissionChangedV3(_)
            | Self::ObservedTrainingAdmissionChanged(_)
            | Self::ProcessTrainingAdmissionChangedV2(_)
            | Self::TerminalTableAdmissionChangedV2(_)
            | Self::CaptureRefused(_)
            | Self::Busy
            | Self::ModelCapacity
            | Self::Closed
            | Self::NotReady
            | Self::Binding(_)
            | Self::Agentd(_)
            | Self::LearningOwner(_)
            | Self::Ledger(_) => None,
            Self::PenPhase(_) => None,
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
        request: SharedTerminalRuntimeRequestV1,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        let bounded = match &request {
            SharedTerminalRuntimeRequestV1::TrainWithAttemptV2 { request, .. } => {
                if request.legacy_training_kind_v2().is_none() {
                    return Err(SharedTerminalRuntimeErrorV1::Binding(
                        "only five existing training operations",
                    ));
                }
                request.as_ref()
            }
            _ => &request,
        };
        if let SharedTerminalRuntimeRequestV1::PrepareNativeTerminal {
            observation,
            decision,
            ..
        } = bounded
        {
            observation.validate()?;
            if decision.decision.candidate_ids.len() > 128 {
                return Err(SharedTerminalRuntimeErrorV1::Binding(
                    "native Decision candidate bounds",
                ));
            }
        }
        if let SharedTerminalRuntimeRequestV1::ObserveCurrentNativeTerminal(request) = bounded {
            request.validate_bounds()?;
        }
        // Bound caller-owned vectors before admitting them to the 64-slot queue.
        // Raw coordinates are a fixed array; model references remain opaque and
        // process-local, with no JSON model or token deserialization surface.
        if let SharedTerminalRuntimeRequestV1::LoadPenPhase { manifest, .. } = bounded
            && (!(1..=64).contains(&manifest.source_dataset_digests.len())
                || !(1..=1024).contains(&manifest.lineage_digests.len())
                || manifest.predecessor_ids.len() > 64)
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding("Pen manifest bounds"));
        }
        if let SharedTerminalRuntimeRequestV1::TrainBound {
            source_bindings, ..
        }
        | SharedTerminalRuntimeRequestV1::TrainBoundObserved {
            source_bindings, ..
        } = bounded
            && !(1..=4096).contains(&source_bindings.len())
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "source relation count",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::TrainBoundObserved {
            dataset, profile, ..
        } = bounded
            && (!(1..=128).contains(&profile.action_ids.len())
                || dataset.snapshot.source_record_digests.len() > 4096)
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "observed training bounds",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::TrainBoundProcessObservedV2(request) = bounded
            && (!(1..=4096).contains(&request.source_bindings.len())
                || !(1..=128).contains(&request.profile.action_ids.len())
                || request.dataset.snapshot.source_record_digests.len() > 4096)
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "process-observed training bounds",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::TrainTerminalTableV2(request)
        | SharedTerminalRuntimeRequestV1::TrainTerminalTableSettledV1 { request, .. } = bounded
            && (!(1..=4096).contains(&request.source_bindings.len())
                || !(1..=128).contains(&request.profile.action_ids.len()))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "terminal update request bounds",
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
