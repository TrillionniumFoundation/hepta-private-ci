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
use crate::shared_terminal_cell::ReplayLayout;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;

/// Native typed values, not a public wire protocol. Signatures and open files
/// must be supplied by the already authorized owner composition.
pub enum SharedTerminalRuntimeRequestV1 {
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

pub enum SharedTerminalRuntimeReplyV1 {
    NativeTerminalPrepared(Box<super::PreparedNativeTerminalCaptureV1>),
    Snapshot(Box<LedgerSnapshot>),
    Append(Box<AppendReceipt>),
    HistoricalAppend(Option<Box<HistoricalAppendReceiptV1>>),
    Dataset(Box<DatasetSnapshotReceiptV3>),
    Candidate(Box<SharedTerminalCandidateV1>),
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

pub(super) enum Command {
    Runtime(Box<RuntimeCommand>),
    PrepareReplay(Box<super::replay::PrepareReplay>),
}

pub(super) struct RuntimeCommand {
    pub(super) operation: Operation,
    pub(super) response:
        oneshot::Sender<Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1>>,
}

pub(super) enum Operation {
    Request(SharedTerminalRuntimeRequestV1, ReplayLayout),
    Credit {
        predecessor: Digest32,
        batch: CreditAllocationBatchV1,
        evidence: SignedLearningEvidenceV1,
    },
}

/// Cloneable producer endpoint containing no writer, signer or authority issuer.
#[derive(Clone)]
pub struct SharedTerminalRuntimeHandleV1 {
    pub(super) sender: mpsc::Sender<Command>,
}

impl SharedTerminalRuntimeHandleV1 {
    pub(crate) fn is_closed(&self) -> bool {
        self.sender.is_closed()
    }

    pub async fn call(
        &self,
        request: SharedTerminalRuntimeRequestV1,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        self.enqueue(request, ReplayLayout::Pooled).await
    }

    /// Append one independently allocated, conserved batch to the same writer
    /// as Decision and Outcome. This does not create a second reward sample.
    /// Retain the exact signed batch and original predecessor for retries.
    pub async fn append_terminal_credit_v4(
        &self,
        predecessor: Digest32,
        batch: CreditAllocationBatchV1,
        evidence: SignedLearningEvidenceV1,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        if !(1..=256).contains(&batch.allocations.len()) {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "terminal credit allocation count",
            ));
        }
        self.submit(Operation::Credit {
            predecessor,
            batch,
            evidence,
        })
        .await
    }

    /// Keep the public V1 enum exhaustive. The partition is attached only to
    /// the generator-attested training request and is checked before enqueue.
    pub async fn train_partitioned_bound_v3(
        &self,
        policy_id: Sha256Digest,
        dataset: Box<DatasetSnapshotReceiptV3>,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
        receipts: Vec<CandidateSetCompletenessReceiptV1>,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        if !(2..=4096).contains(&receipts.len()) {
            return Err(SharedTerminalRuntimeErrorV1::Binding("partition count"));
        }
        self.enqueue(
            SharedTerminalRuntimeRequestV1::TrainBound {
                policy_id,
                dataset,
                profile,
                source_bindings,
            },
            ReplayLayout::Partitioned(receipts),
        )
        .await
    }

    /// Generator-attested Selected events only. Keep the signed abstain
    /// disposition in the ledger while estimating every executable action.
    /// Each occurrence needs a Decision and Outcome in the 4096-record cut.
    /// Retain and supply the Evaluator evidence used by the Freeze command.
    pub async fn train_executable_bound_v4(
        &self,
        policy_id: Sha256Digest,
        dataset: Box<DatasetSnapshotReceiptV3>,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
        receipts: Vec<CandidateSetCompletenessReceiptV1>,
        freeze_evidence: SignedLearningEvidenceV1,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        if !(2..=2048).contains(&receipts.len())
            || source_bindings.len() != receipts.len()
            || !(1..128).contains(&profile.action_ids.len())
            || !(2 * receipts.len()..=4096).contains(&dataset.snapshot.source_record_digests.len())
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "executable cohort bounds",
            ));
        }
        self.enqueue(
            SharedTerminalRuntimeRequestV1::TrainBound {
                policy_id,
                dataset,
                profile,
                source_bindings,
            },
            ReplayLayout::Executable(receipts, Box::new(freeze_evidence)),
        )
        .await
    }

    async fn enqueue(
        &self,
        request: SharedTerminalRuntimeRequestV1,
        layout: ReplayLayout,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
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
        } = &request
            && !(1..=4096).contains(&source_bindings.len())
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "source relation count",
            ));
        }
        self.submit(Operation::Request(request, layout)).await
    }

    async fn submit(
        &self,
        operation: Operation,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        let (response, receive) = oneshot::channel();
        self.send(Command::Runtime(Box::new(RuntimeCommand {
            operation,
            response,
        })))?;
        receive
            .await
            .map_err(|_| SharedTerminalRuntimeErrorV1::Closed)?
    }

    pub(super) fn send(&self, command: Command) -> Result<(), SharedTerminalRuntimeErrorV1> {
        self.sender.try_send(command).map_err(|error| match error {
            mpsc::error::TrySendError::Full(_) => SharedTerminalRuntimeErrorV1::Busy,
            mpsc::error::TrySendError::Closed(_) => SharedTerminalRuntimeErrorV1::Closed,
        })
    }
}
