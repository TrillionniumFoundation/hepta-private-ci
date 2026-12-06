//! Historical Cell Split receipt content bindings.
//!
//! These data values bind host-supplied fields. Construction does not verify
//! an external witness, acknowledge a commit, or grant execution authority.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::JournalAnchor;

#[path = "cell_state_migration.rs"]
mod transaction;

pub use transaction::CellStateMigrationErrorV1;
pub use transaction::CellStateMigrationPhaseV1;
pub use transaction::CellStateMigrationReceiptV1;
pub use transaction::CellStateMigrationV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellStateCasReceiptV1 {
    pub operation_id: StableId,
    pub child_cell_id: StableId,
    pub parent_anchor: JournalAnchor,
    pub payload_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub fence_digest: Digest32,
    pub receipt_digest: Digest32,
}

impl CellStateCasReceiptV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.neuron.cell-state-cas-receipt.v1".to_vec();
        push_id(&mut bytes, &self.operation_id);
        push_id(&mut bytes, &self.child_cell_id);
        bytes.extend_from_slice(&self.parent_anchor.sequence.to_be_bytes());
        bytes.extend_from_slice(self.parent_anchor.checkpoint_digest.as_array());
        bytes.extend_from_slice(self.payload_digest.as_array());
        bytes.extend_from_slice(&self.encoded_size_bytes.to_be_bytes());
        bytes.extend_from_slice(self.fence_digest.as_array());
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellStateBatchReceiptV1 {
    pub operation_id: StableId,
    pub parent_anchor: JournalAnchor,
    pub fence_digest: Digest32,
    pub child_receipt_digests: Vec<Digest32>,
    pub commit_witness_digest: Digest32,
    pub receipt_digest: Digest32,
}

impl CellStateBatchReceiptV1 {
    /// Construct the batch witness after the host has atomically committed all
    /// child CAS objects. The commit witness itself is intentionally supplied
    /// by that host and must be independently durable.
    #[must_use]
    pub fn new(
        operation_id: StableId,
        parent_anchor: JournalAnchor,
        fence_digest: Digest32,
        mut child_receipt_digests: Vec<Digest32>,
        commit_witness_digest: Digest32,
    ) -> Self {
        child_receipt_digests.sort_unstable();
        let mut value = Self {
            operation_id,
            parent_anchor,
            fence_digest,
            child_receipt_digests,
            commit_witness_digest,
            receipt_digest: Digest32::ZERO,
        };
        value.receipt_digest = digest_batch(&value);
        value
    }
}

fn digest_batch(batch: &CellStateBatchReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.neuron.cell-state-batch-receipt.v1".to_vec();
    push_id(&mut bytes, &batch.operation_id);
    bytes.extend_from_slice(&batch.parent_anchor.sequence.to_be_bytes());
    bytes.extend_from_slice(batch.parent_anchor.checkpoint_digest.as_array());
    bytes.extend_from_slice(batch.fence_digest.as_array());
    bytes.extend_from_slice(batch.commit_witness_digest.as_array());
    for digest in &batch.child_receipt_digests {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "cell_state_migration_receipts_tests.rs"]
mod tests;
