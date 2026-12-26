use codex_hepta_types::CellCachePolicyV1;
use codex_hepta_types::CellInFlightPolicyV1;
use codex_hepta_types::CellStateTransformKindV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellStateSplitChildV1;
use crate::JournalAnchor;

use super::CellStateBatchReceiptV1;
use super::CellStateMigrationPhaseV1;

#[must_use]
pub fn encode_cell_state_v1(child: &CellStateSplitChildV1) -> Vec<u8> {
    encode_child_state(child)
}

pub(super) fn encode_child_state(child: &CellStateSplitChildV1) -> Vec<u8> {
    let mut bytes = b"hepta.neuron.cell-state.q24.v1".to_vec();
    push_id(&mut bytes, &child.parent_cell_id);
    push_id(&mut bytes, &child.child_cell_id);
    bytes.extend_from_slice(child.child_scope.as_array());
    bytes.extend_from_slice(&child.parent_generation.get().to_be_bytes());
    bytes.extend_from_slice(&child.candidate_generation.get().to_be_bytes());
    for digest in [
        child.parent_checkpoint_digest,
        child.parent_config_digest,
        child.parent_scope,
        child.objective_digest,
        child.body_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&child.sequence.to_be_bytes());
    for vector in [
        &child.temporal_q24,
        &child.activation_q24,
        &child.activity_q24,
        &child.threshold_q24,
        &child.eligibility_q24,
    ] {
        bytes.extend_from_slice(&(vector.len() as u64).to_be_bytes());
        for value in vector {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    bytes.extend_from_slice(child.state_digest.as_array());
    bytes
}

pub(super) fn digest_fence(
    operation_id: &StableId,
    split_digest: Digest32,
    anchor: JournalAnchor,
) -> Digest32 {
    let mut bytes = b"hepta.neuron.cell-state-migration-fence.v1".to_vec();
    push_id(&mut bytes, operation_id);
    bytes.extend_from_slice(split_digest.as_array());
    bytes.extend_from_slice(&anchor.sequence.to_be_bytes());
    bytes.extend_from_slice(anchor.checkpoint_digest.as_array());
    Digest32::of_bytes(&bytes)
}

pub(super) fn digest_batch(batch: &CellStateBatchReceiptV1) -> Digest32 {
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

#[allow(clippy::too_many_arguments)]
pub(super) fn digest_migration_receipt(
    operation_id: &StableId,
    split_digest: Digest32,
    parent_anchor: JournalAnchor,
    child_states: &[Digest32],
    batch_receipt: Digest32,
    optimizer: CellStateTransformKindV1,
    cache: CellCachePolicyV1,
    in_flight: CellInFlightPolicyV1,
    phase: CellStateMigrationPhaseV1,
) -> Digest32 {
    let mut bytes = b"hepta.neuron.cell-state-migration-receipt.v1".to_vec();
    push_id(&mut bytes, operation_id);
    bytes.extend_from_slice(split_digest.as_array());
    bytes.extend_from_slice(&parent_anchor.sequence.to_be_bytes());
    bytes.extend_from_slice(parent_anchor.checkpoint_digest.as_array());
    bytes.extend_from_slice(batch_receipt.as_array());
    bytes.push(match optimizer {
        CellStateTransformKindV1::Copy => 0,
        CellStateTransformKindV1::Partition => 1,
        CellStateTransformKindV1::Reset => 2,
        CellStateTransformKindV1::Custom => 3,
    });
    bytes.push(match cache {
        CellCachePolicyV1::Drop => 0,
        CellCachePolicyV1::Partition => 1,
        CellCachePolicyV1::Revalidate => 2,
    });
    bytes.push(match in_flight {
        CellInFlightPolicyV1::Drain => 0,
        CellInFlightPolicyV1::Reassign => 1,
        CellInFlightPolicyV1::Cancel => 2,
    });
    bytes.push(phase.tag());
    for digest in child_states {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

pub(super) fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}
