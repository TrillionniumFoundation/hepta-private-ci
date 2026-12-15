//! Opaque advisory read proposals and physical observation receipts.

use std::sync::Arc;

use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellOwnerSnapshotV1;
use codex_hepta_operations::DurableOperationError;
use codex_hepta_operations::DurableOperationIntentV1;
use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ReadActionKindV1 {
    FirstLine,
    EntireApprovedRange,
    Abstain,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ReadActionPhysicalStatusV1 {
    Completed,
    /// Any retained bytes really were read; failure is not absence of execution.
    Failed(String),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
/// Currency of the Cell source only. File reads are fresh observations and may
/// span concurrent writes; `Current` does not promise a file-content snapshot.
pub enum ReadActionSourceStateV1 {
    Current,
    Changed,
    Unavailable,
}

#[derive(Debug, thiserror::Error)]
pub enum ReadActionErrorV1 {
    #[error("read action binding: {0}")]
    Binding(&'static str),
    #[error("read action Cell owner: {0}")]
    Cell(#[from] CellExecutionError),
    #[error("read action operation owner: {0}")]
    Operation(#[from] DurableOperationError),
    #[error("read action file: {0}")]
    File(#[from] std::io::Error),
}

/// Exact advisory selection read back from the supplied canonical Cell owner.
/// Opaque fields prevent changing the selected read mode or resource after grant.
#[derive(Clone)]
pub struct ReadActionProposalV1 {
    pub(super) profile: Arc<()>,
    pub(super) snapshot: CellOwnerSnapshotV1,
    pub(super) decision: CellDecisionReceiptV1,
    pub(super) action: ReadActionKindV1,
    pub(super) intent: DurableOperationIntentV1,
}

impl ReadActionProposalV1 {
    pub fn operation_intent(&self) -> &DurableOperationIntentV1 {
        &self.intent
    }

    pub fn selected_action(&self) -> ReadActionKindV1 {
        self.action
    }
}

/// A new physical observation. It certifies neither pre-selection file contents
/// nor task usefulness, and grants no further execution or publication rights.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ReadActionReceiptV1 {
    pub(super) intent: DurableOperationIntentV1,
    pub(super) action: ReadActionKindV1,
    pub(super) bytes: Vec<u8>,
    pub(super) status: ReadActionPhysicalStatusV1,
    pub(super) source: ReadActionSourceStateV1,
    pub(super) digest: Digest32,
}

impl ReadActionReceiptV1 {
    pub fn operation_intent(&self) -> &DurableOperationIntentV1 {
        &self.intent
    }

    pub fn selected_action(&self) -> ReadActionKindV1 {
        self.action
    }

    pub fn bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn status(&self) -> &ReadActionPhysicalStatusV1 {
        &self.status
    }

    pub fn source_state(&self) -> ReadActionSourceStateV1 {
        self.source
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

#[derive(Debug)]
pub enum ReadActionExecutionV1 {
    Acknowledged(ReadActionReceiptV1),
    /// File entry already happened. Reconcile this exact intent in the existing
    /// operation owner; never regenerate a result by reading the file again.
    /// This retained value covers a returned writeback error. Cancellation or
    /// process loss can leave only the operation owner's indeterminate record.
    ObservedUnsettled {
        receipt: ReadActionReceiptV1,
        reason: String,
    },
}
