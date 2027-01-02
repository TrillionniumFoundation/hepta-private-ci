//! Bounded process-local messages and historical recovery facts for the native owner.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::OutcomeCreditClosureRequestV2;
use codex_hepta_intelligence::OutcomeCreditHistoryReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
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
use crate::AgentdPlasticityHostErrorV1;
use crate::HcsnLatticeModelErrorV1;
use crate::HcsnLatticeModelPredictionV1;
use crate::HcsnNative24LoadV1;
use crate::HcsnNative24ModelErrorV1;
use crate::HcsnNative24ModelPredictionV1;
use crate::HcsnPenModelErrorV1;
use crate::HcsnPenModelPredictionV1;
use crate::HcsnStoppingComparisonV1;
use crate::HcsnThreeStepModelErrorV1;
use crate::HcsnThreeStepModelPredictionV1;
use crate::PublishedSharedTerminalCandidateV1;
use crate::SharedRetrievalDatasetEvidenceV1;
use crate::SharedRetrievalDatasetHistoryV1;
use crate::SharedRetrievalDatasetV1;
use crate::SharedRetrievalPublicationHistoryV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;

/// Native typed values, not a public wire protocol. Signatures and open files
/// must be supplied by the already authorized owner composition.
pub enum SharedTerminalRuntimeRequestV1 {
    /// Observe already delivered output; this performs no provider request.
    PrepareCanonicalProviderOutput {
        policy_id: Sha256Digest,
        run_id: StableId,
        host_attempt_id: String,
        decision: Box<super::CanonicalProviderOutputDecisionV1>,
    },
    /// The original single writer appends only the independent Observer's label.
    CommitCanonicalProviderOutput {
        prepared: Box<super::PreparedCanonicalProviderOutputCaptureV1>,
        signed: Box<super::SignedCanonicalProviderOutputOutcomeV1>,
    },
    /// Fsync the original two-signature intent, without a Ledger append.
    PersistCanonicalProviderOutput {
        prepared: Box<super::PreparedCanonicalProviderOutputCaptureV1>,
        signed: Box<super::SignedCanonicalProviderOutputOutcomeV1>,
    },
    /// Historical joins only; MissingIntent remains explicitly incomplete.
    ReconcileCanonicalProviderOutput {
        run_id: StableId,
        host_attempt_id: String,
    },
    /// Use the exact durable intent, with new current admission before any CAS.
    ResumeCanonicalProviderOutput {
        run_id: StableId,
        host_attempt_id: String,
    },
    PrepareNativeRetrievalTerminal {
        policy_id: Sha256Digest,
        observation: Box<super::NativeTerminalObservationV1>,
        decision: Box<super::NativeTerminalDecisionV1>,
        retrieval: Box<super::NativeRetrievalTerminalInputV1>,
    },
    CommitNativeRetrievalTerminal {
        prepared: Box<super::PreparedNativeRetrievalTerminalCaptureV2>,
        signed: Box<super::SignedNativeTerminalOutcomeV1>,
    },
    /// Exact Generator ACK plus an external artifact-owner CURRENT signature.
    PublishAuthoredStopping {
        request: Box<super::HcsnAuthoredStoppingRequestV1>,
    },
    /// Original intent only: no writes, renewal or current-use permission.
    HistoricalAuthoredStopping {
        intent: Box<super::HcsnAuthoredStoppingIntentV1>,
    },
    LoadThreeStep {
        manifest: Box<LearningArtifactManifestV2>,
        snapshot: File,
        payload: File,
    },
    PredictThreeStep {
        model: SharedTerminalRuntimeModelV1,
        clocked_state: u8,
    },
    /// Exact supplied-law comparison; not evaluation, selection or adoption.
    CompareStopping {
        candidate: SharedTerminalRuntimeModelV1,
        baseline: SharedTerminalRuntimeModelV1,
    },
    /// Exact DatasetIndependent parameters; publication must already exist.
    LoadLattice {
        manifest: Box<LearningArtifactManifestV2>,
        snapshot: File,
        payload: File,
    },
    PredictLattice {
        model: SharedTerminalRuntimeModelV1,
        belief_state: u8,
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
    Snapshot,
    /// Original signed proposal; the owner supplies its current native clock.
    /// This operation grants no selection, installation or model-use authority.
    ProposeParameter {
        request: Box<ParameterPlasticityProductRequestV1>,
    },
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
    /// Original allocator-signed intent. The native batch ID, predecessor and
    /// complete evidence retain the existing ledger's idempotency contract.
    Credit {
        predecessor: Digest32,
        batch: Box<CreditAllocationBatchV1>,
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
    /// Reconcile the original intent after a lost reply without renewing its
    /// evidence, appending another record or granting current use authority.
    HistoricalCredit {
        predecessor: Digest32,
        batch: Box<CreditAllocationBatchV1>,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    /// Inspect the complete retained original request on the existing owner.
    /// This process-local message is not durable request storage or new authority.
    HistoricalOutcomeCredit {
        decision_predecessor: Digest32,
        decision: Box<ProductionDecisionV2>,
        decision_evidence: Box<SignedLearningEvidenceV1>,
        closure: Box<OutcomeCreditClosureRequestV2>,
    },
    Freeze {
        plan: DatasetFreezePlanV2,
        evidence: Box<SignedLearningEvidenceV1>,
    },
    FreezeRetrieval {
        plan: DatasetFreezePlanV2,
        evidence: Box<SharedRetrievalDatasetEvidenceV1>,
    },
    RestoreRetrieval {
        policy_id: Sha256Digest,
        history: Box<SharedRetrievalDatasetHistoryV1>,
    },
    RestoreRetrievalPublication {
        policy_id: Sha256Digest,
        history: Box<SharedRetrievalPublicationHistoryV1>,
    },
    /// Explicit host handoff after startup. Lookup yields historical input;
    /// the original Restore checks both Ledgers, current Memory and real ACK.
    RestoreStoredRetrievalPublication {
        policy_id: Sha256Digest,
        operation_id: StableId,
    },
    TrainRetrievalBound {
        policy_id: Sha256Digest,
        dataset: Box<SharedRetrievalDatasetV1>,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
    },
    TrainRetrievalSupportedBound {
        policy_id: Sha256Digest,
        dataset: Box<SharedRetrievalDatasetV1>,
        profile: codex_hepta_bellman_operator::TerminalSupportedCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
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
    /// Fit only explicitly supported cells while retaining the complete Decision
    /// grammar and every actual Outcome. Unobserved actions receive no cell.
    TrainSupportedBound {
        policy_id: Sha256Digest,
        dataset: Box<DatasetSnapshotReceiptV3>,
        profile: codex_hepta_bellman_operator::TerminalSupportedCellProfileV1,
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
    /// Exact pre-published bytes and an external selection; no caller trust root.
    LoadNative24(Box<HcsnNative24LoadV1>),
    PredictNative24 {
        model: SharedTerminalRuntimeModelV1,
        selection: Box<SignedArtifactSelectionV1>,
    },
}

pub enum SharedTerminalRuntimeReplyV1 {
    CanonicalProviderOutputPrepared(Box<super::PreparedCanonicalProviderOutputCaptureV1>),
    CanonicalProviderOutputRecovery(Box<super::CanonicalProviderOutputRecoveryV1>),
    NativeRetrievalTerminalPrepared(Box<super::PreparedNativeRetrievalTerminalCaptureV2>),
    AuthoredStoppingPublication(Box<super::HcsnAuthoredStoppingReceiptV1>),
    HistoricalAuthoredStoppingPublication(Option<Box<super::HcsnAuthoredStoppingReceiptV1>>),
    NativeTerminalPrepared(Box<super::PreparedNativeTerminalCaptureV1>),
    Snapshot(Box<LedgerSnapshot>),
    Append(Box<AppendReceipt>),
    ParameterProposal(Box<ParameterPlasticityProductReceiptV1>),
    HistoricalAppend(Option<Box<HistoricalAppendReceiptV1>>),
    HistoricalOutcomeCredit(Box<OutcomeCreditHistoryReceiptV1>),
    Dataset(Box<DatasetSnapshotReceiptV3>),
    RetrievalDataset(Box<SharedRetrievalDatasetV1>),
    Candidate(Box<SharedTerminalCandidateV1>),
    Publication(Box<PublishedSharedTerminalCandidateV1>),
    Loaded(SharedTerminalRuntimeModelV1),
    Prediction(TabularOperatorPredictionV1),
    PenPhasePrediction(HcsnPenModelPredictionV1),
    LatticePrediction(HcsnLatticeModelPredictionV1),
    ThreeStepPrediction(HcsnThreeStepModelPredictionV1),
    StoppingComparison(Box<HcsnStoppingComparisonV1>),
    Native24Prediction(Box<HcsnNative24ModelPredictionV1>),
}

/// A ledger commit whose independent witness failed is distinct from a complete
/// acknowledgement. These facts grant no selection, dispatch or current use.
#[derive(Clone, Debug)]
pub enum SharedTerminalRuntimeRecoveryV1 {
    LedgerAcknowledged(AppendReceipt),
    ParameterAcknowledged(Box<ParameterPlasticityProductReceiptV1>),
    LedgerCommittedUnacknowledged(AppendReceipt),
    PublicationAcknowledged(ArtifactPublicationReceiptV1),
    HistoricalAppend(HistoricalAppendReceiptV1),
    HistoricalOutcomeCredit(OutcomeCreditHistoryReceiptV1),
}

#[derive(Debug, thiserror::Error)]
pub enum SharedTerminalRuntimeErrorV1 {
    #[error("terminal runtime queue is full; request was not admitted")]
    Busy,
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
    #[error("terminal parameter proposal: {0}")]
    Parameter(#[from] AgentdPlasticityHostErrorV1),
    #[error("terminal artifact owner: {0}")]
    ArtifactOwner(#[from] LearningArtifactOwnerServiceError),
    #[error("terminal ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("terminal learning owner: {0}")]
    LearningOwner(#[from] AgentdIntuitionPolicyError),
    #[error("terminal cell: {0}")]
    Cell(#[from] SharedTerminalCellError),
    #[error("terminal HCSN Pen model: {0}")]
    PenPhase(#[from] HcsnPenModelErrorV1),
    #[error("terminal HCSN lattice model: {0}")]
    Lattice(#[from] HcsnLatticeModelErrorV1),
    #[error("terminal HCSN three-step model: {0}")]
    ThreeStep(#[from] HcsnThreeStepModelErrorV1),
    #[error("terminal native24 model: {0}")]
    Native24(#[from] HcsnNative24ModelErrorV1),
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
            | Self::Busy
            | Self::ModelCapacity
            | Self::Closed
            | Self::NotReady
            | Self::Binding(_)
            | Self::Agentd(_)
            | Self::LearningOwner(_)
            | Self::Ledger(_)
            | Self::Parameter(_)
            | Self::ArtifactOwner(_) => None,
            Self::PenPhase(_) | Self::Lattice(_) | Self::ThreeStep(_) | Self::Native24(_) => None,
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
        if let SharedTerminalRuntimeRequestV1::PrepareCanonicalProviderOutput {
            host_attempt_id,
            decision,
            ..
        } = &request
            && (host_attempt_id.trim().is_empty()
                || host_attempt_id.len() > 256
                || host_attempt_id.as_bytes().contains(&0)
                || !(1..=128).contains(&decision.decision.candidate_ids.len()))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "canonical output request bounds",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::ReconcileCanonicalProviderOutput {
            host_attempt_id,
            ..
        }
        | SharedTerminalRuntimeRequestV1::ResumeCanonicalProviderOutput {
            host_attempt_id, ..
        } = &request
            && (host_attempt_id.trim().is_empty()
                || host_attempt_id.len() > 256
                || host_attempt_id.as_bytes().contains(&0))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "canonical recovery attempt bounds",
            ));
        }
        match &request {
            SharedTerminalRuntimeRequestV1::PublishAuthoredStopping { request } => {
                super::authored::validate_bounds(&request.intent)?
            }
            SharedTerminalRuntimeRequestV1::HistoricalAuthoredStopping { intent } => {
                super::authored::validate_bounds(intent)?
            }
            _ => {}
        }
        if let SharedTerminalRuntimeRequestV1::PrepareNativeTerminal {
            observation,
            decision,
            ..
        }
        | SharedTerminalRuntimeRequestV1::PrepareNativeRetrievalTerminal {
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
        if let SharedTerminalRuntimeRequestV1::PrepareNativeRetrievalTerminal {
            observation,
            retrieval,
            ..
        } = &request
        {
            retrieval.validate(observation)?;
        }
        if let SharedTerminalRuntimeRequestV1::HistoricalOutcomeCredit {
            decision, closure, ..
        } = &request
            && (!(1..=128).contains(&decision.candidate_ids.len())
                || !(1..=256).contains(&closure.credit.allocations.len()))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "historical Outcome/Credit request bounds",
            ));
        }
        // Bound caller-owned vectors before admitting them to the 64-slot queue.
        // Raw coordinates are a fixed array; model references remain opaque and
        // process-local and cannot be reconstructed from a JSON handle.
        if let SharedTerminalRuntimeRequestV1::Credit { batch, .. }
        | SharedTerminalRuntimeRequestV1::HistoricalCredit { batch, .. } = &request
            && !(1..=256).contains(&batch.allocations.len())
        {
            // Match the native causal ledger's credit allocation limit before
            // this caller-owned vector enters the bounded runtime queue.
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "credit allocation bounds",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::LoadPenPhase { manifest, .. } = &request
            && (!(1..=64).contains(&manifest.source_dataset_digests.len())
                || !(1..=1024).contains(&manifest.lineage_digests.len())
                || manifest.predecessor_ids.len() > 64)
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding("Pen manifest bounds"));
        }
        if let SharedTerminalRuntimeRequestV1::FreezeRetrieval { evidence, .. } = &request {
            evidence.validate_bounds()?;
        }
        if let SharedTerminalRuntimeRequestV1::RestoreRetrieval { history, .. } = &request {
            history.validate_bounds()?;
        }
        if let SharedTerminalRuntimeRequestV1::RestoreRetrievalPublication { history, .. } =
            &request
        {
            history.validate_bounds()?;
        }
        if let SharedTerminalRuntimeRequestV1::LoadLattice { manifest, .. }
        | SharedTerminalRuntimeRequestV1::LoadThreeStep { manifest, .. } = &request
            && (!manifest.source_dataset_digests.is_empty()
                || !(1..=1024).contains(&manifest.lineage_digests.len())
                || manifest.predecessor_ids.len() > 1
                || !(1..=16_384).contains(&manifest.encoded_size_bytes))
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "lattice manifest bounds",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::LoadNative24(proposal) = &request
            && (proposal.manifest.source_dataset_digests.len() > 64
                || !(1..=1024).contains(&proposal.manifest.lineage_digests.len())
                || proposal.manifest.predecessor_ids.len() > 1)
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "native24 manifest bounds",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::TrainBound {
            source_bindings, ..
        }
        | SharedTerminalRuntimeRequestV1::TrainSupportedBound {
            source_bindings, ..
        }
        | SharedTerminalRuntimeRequestV1::TrainRetrievalBound {
            source_bindings, ..
        }
        | SharedTerminalRuntimeRequestV1::TrainRetrievalSupportedBound {
            source_bindings, ..
        } = &request
            && !(1..=4096).contains(&source_bindings.len())
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "source relation count",
            ));
        }
        if let SharedTerminalRuntimeRequestV1::TrainRetrievalSupportedBound { profile, .. }
        | SharedTerminalRuntimeRequestV1::TrainSupportedBound { profile, .. } = &request
        {
            profile
                .validate_bounds()
                .map_err(SharedTerminalCellError::from)?;
        }
        if let SharedTerminalRuntimeRequestV1::ProposeParameter { request } = &request {
            super::parameter_plasticity::validate_request_bounds(request)?;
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
