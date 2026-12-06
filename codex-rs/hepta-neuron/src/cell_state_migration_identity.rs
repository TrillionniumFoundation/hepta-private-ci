//! Historical content digests for the fenced migration transaction.

use codex_hepta_types::CellCachePolicyV1;
use codex_hepta_types::CellInFlightPolicyV1;
use codex_hepta_types::CellStateTransformKindV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellStateMigrationPhaseV1;
use super::push_id;
use crate::JournalAnchor;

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
