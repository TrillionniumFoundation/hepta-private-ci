//! Errors preserve truthful owner acknowledgements without authorizing use.

use codex_hepta_intelligence::CellRidgeArtifactErrorV1;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::HeadLearningErrorV1;
use codex_hepta_neuron::HeadRidgeErrorV1;
use codex_hepta_neuron::SharedEncoderError;

use crate::DecisionReplayBindingErrorV1;
use crate::SharedTerminalCellError;

#[derive(Debug, thiserror::Error)]
pub enum SharedRidgeCellErrorV1 {
    #[error("restore claims: {0}")]
    Restore(#[from] crate::SharedRidgeRestoreErrorV1),
    #[error("current Replay: {0}")]
    Replay(#[from] SharedTerminalCellError),
    #[error("learning Ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("Decision relation: {0}")]
    Relation(#[from] DecisionReplayBindingErrorV1),
    #[error("ridge artifact: {0}")]
    Artifact(#[from] CellRidgeArtifactErrorV1),
    #[error("artifact closure: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("Cell update: {0}")]
    Update(#[from] CellExecutionError),
    #[error("head statistics: {0}")]
    Statistics(#[from] HeadLearningErrorV1),
    #[error("ridge fit: {0}")]
    Fit(#[from] HeadRidgeErrorV1),
    #[error("head readout: {0}")]
    Head(#[from] CellHeadError),
    #[error("fixed encoder: {0}")]
    Encoder(#[from] SharedEncoderError),
    #[error("numeric source format: {0}")]
    Format(#[from] serde_json::Error),
    #[error("shared ridge binding: {0}")]
    Binding(&'static str),
    #[error("the bounded fit produced no changed candidate")]
    NoUpdate,
    #[error("publication acknowledged, but current source revalidation failed: {source}")]
    PublicationAcknowledgedSourceUnavailable {
        receipt: Box<ArtifactPublicationReceiptV1>,
        source: Box<SharedRidgeCellErrorV1>,
    },
}

impl SharedRidgeCellErrorV1 {
    /// Historical truth is retained without granting a usable current model.
    pub fn acknowledged_publication_receipt(&self) -> Option<&ArtifactPublicationReceiptV1> {
        if let Self::PublicationAcknowledgedSourceUnavailable { receipt, .. } = self {
            Some(receipt)
        } else {
            None
        }
    }
}
