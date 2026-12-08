//! Shared operation identity and snapshot checks for typed state owners.
//! These checks neither dispatch a backend nor establish source authority.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellInferenceAdmissionV1;

/// Immutable receipts expose both semantic and fully encoded request identity.
pub(crate) trait CellOperationRecordV1: Eq {
    fn operation_id(&self) -> &StableId;
    fn semantic_digest(&self) -> Digest32;
    fn request_digest(&self) -> Digest32;
}

impl CellOperationRecordV1 for CellDecisionReceiptV1 {
    fn operation_id(&self) -> &StableId {
        &self.operation_id
    }

    fn semantic_digest(&self) -> Digest32 {
        self.semantic_request_digest
    }

    fn request_digest(&self) -> Digest32 {
        self.operation_digest
    }
}

pub(crate) struct CellPendingOperationV1<'a> {
    pub operation_id: &'a StableId,
    pub semantic_digest: Digest32,
    pub request_digest: Digest32,
}

impl<'a> From<&'a CellInferenceAdmissionV1> for CellPendingOperationV1<'a> {
    fn from(admission: &'a CellInferenceAdmissionV1) -> Self {
        Self {
            operation_id: &admission.operation_id,
            semantic_digest: admission.semantic_request_digest,
            request_digest: admission.model_request.input_digest,
        }
    }
}

#[derive(Clone, Copy)]
pub(crate) enum CellReadbackBindingV1 {
    Semantic(Digest32),
    Request(Digest32),
}

pub(crate) fn read_cell_operation_v1<'a, R: CellOperationRecordV1>(
    receipts: &'a [R],
    pending: Option<CellPendingOperationV1<'_>>,
    operation_id: &StableId,
    binding: CellReadbackBindingV1,
) -> Result<Option<&'a R>, CellExecutionError> {
    if let Some(receipt) = receipts
        .iter()
        .find(|receipt| receipt.operation_id() == operation_id)
    {
        let matches = match binding {
            CellReadbackBindingV1::Semantic(digest) => receipt.semantic_digest() == digest,
            CellReadbackBindingV1::Request(digest) => receipt.request_digest() == digest,
        };
        return if matches {
            Ok(Some(receipt))
        } else {
            Err(CellExecutionError::OperationConflict)
        };
    }
    if let Some(pending) = pending {
        if pending.operation_id == operation_id {
            let matches = match binding {
                CellReadbackBindingV1::Semantic(digest) => pending.semantic_digest == digest,
                CellReadbackBindingV1::Request(digest) => pending.request_digest == digest,
            };
            return if matches {
                Err(CellExecutionError::InferencePending)
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if matches!(binding, CellReadbackBindingV1::Semantic(_)) {
            return Err(CellExecutionError::InferencePending);
        }
    }
    Ok(None)
}

pub(crate) fn replay_exact_cell_receipt_v1<'a, R: CellOperationRecordV1>(
    receipts: &'a [R],
    expected: &R,
) -> Result<Option<&'a R>, CellExecutionError> {
    match receipts
        .iter()
        .find(|receipt| receipt.operation_id() == expected.operation_id())
    {
        Some(receipt) if receipt == expected => Ok(Some(receipt)),
        Some(_) => Err(CellExecutionError::OperationConflict),
        None => Ok(None),
    }
}

pub(crate) fn check_cell_snapshot_v1<S: PartialEq>(
    current: &S,
    expected: &S,
) -> Result<(), CellExecutionError> {
    if current != expected {
        return Err(CellExecutionError::CommitConflict);
    }
    Ok(())
}
