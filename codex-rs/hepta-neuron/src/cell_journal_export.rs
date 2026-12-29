//! Read-only observations of one committed Cell partition under its shared journal.

use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellCheckpointV1;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Data observed through a live journal owner, not a signature or capability.
/// Public fields can be copied or fabricated; consumers must authenticate the
/// producing owner and independently establish freshness when consuming them.
/// This is typed Cell evidence, never a Neuron V2 journal witness. The partition
/// snapshot retains the kernel's concrete checkpoint type; its shared anchor
/// covers all partitions and any genesis validated by full recovery/history replay.
/// A seed without a subsequent decision cannot be exported as a decision checkpoint.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellWitnessedCheckpointV1<K: crate::CellKernelV1 = crate::SparseConfig> {
    /// Hash of the frozen encoded admission header used to seed the frame chain.
    pub journal_header_digest: Digest32,
    /// Global shared-frame sequence and chain digest, including other partitions.
    /// Neither field is the target partition's numerical checkpoint identity.
    pub shared_frame_anchor: JournalAnchor,
    /// Actual dynamic frontier, epoch, revision and committed numerical state.
    /// Successful owner exports always contain Some(checkpoint).
    pub partition_snapshot: CellOwnerSnapshotV1<K>,
    /// The owner's original receipt for exactly this numerical checkpoint.
    pub receipt: CellDecisionReceiptV1,
}

impl CellWitnessedCheckpointV1 {
    /// Read the actual sparse activation projection, not the complete checkpoint.
    /// This data accessor authenticates neither its producing owner nor freshness.
    pub fn activation_q24(&self) -> Option<&[i64]> {
        self.partition_snapshot
            .checkpoint
            .as_ref()
            .map(crate::SparseCheckpoint::activation_q24)
    }
}

impl<W: AnchorWitnessStore, K: crate::CellKernelV1> CellOwnerJournalV1<W, K> {
    /// Observe an existing current commit without writing, recovering or inferring.
    /// The supplied operation identity is only a lookup key, not trusted evidence.
    /// Initial/reset state, old receipts and a pending target partition are refused;
    /// another partition may be pending under the same shared frame anchor.
    ///
    /// Local state is held stable by this borrow. The final witness read is the
    /// observation point: a successful read must report this owner's current head.
    /// The host must supply an authenticated, independent current witness store;
    /// an externally shared witness may advance immediately after that read.
    /// Returned data therefore grants no continuing freshness or effect authority.
    pub fn witnessed_checkpoint(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<CellWitnessedCheckpointV1<K>, CellExecutionError> {
        self.require_healthy()?;
        let definition = &self.specs[self.partition_index(scope)?].definition;
        if self.owner.pending_inference(scope)?.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let snapshot = self.owner.snapshot(scope)?;
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        let receipt = self
            .owner
            .lookup(scope, operation_id, semantic_request_digest)?
            .ok_or(CellExecutionError::OperationConflict)?;
        if snapshot.definition_digest != definition.semantic_digest()?
            || receipt.scope != snapshot.scope
            || receipt.source_frontier != snapshot.source_frontier
            || receipt.bundle_digest != definition.bundle_digest
            || receipt.checkpoint_after != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let anchor = self.head.ok_or(CellExecutionError::JournalCorrupt)?;
        let evidence = CellWitnessedCheckpointV1 {
            journal_header_digest: Digest32::of_bytes(&self.header),
            shared_frame_anchor: anchor,
            partition_snapshot: snapshot,
            receipt,
        };
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != Some(anchor)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        self.require_current()?;
        Ok(evidence)
    }
}
