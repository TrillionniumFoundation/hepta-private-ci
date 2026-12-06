//! Historical child state payload and content checksum.
//!
//! The checksum verifies the payload's own content. Parent checkpoint and
//! partition validation remain responsibilities of the projection and migration owners.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

/// State projected for one child. This is a migration payload, not a
/// checkpoint and cannot be published by this module.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellStateSplitChildV1 {
    pub parent_cell_id: StableId,
    pub child_cell_id: StableId,
    pub child_scope: Digest32,
    pub parent_generation: Generation,
    pub candidate_generation: Generation,
    pub parent_checkpoint_digest: Digest32,
    pub parent_config_digest: Digest32,
    pub parent_scope: Digest32,
    pub objective_digest: Digest32,
    pub body_digest: Digest32,
    pub sequence: u64,
    pub temporal_q24: Vec<i64>,
    pub activation_q24: Vec<i64>,
    pub activity_q24: Vec<i64>,
    pub threshold_q24: Vec<i64>,
    pub eligibility_q24: Vec<i64>,
    pub state_digest: Digest32,
}

fn child_digest_v1(child: &CellStateSplitChildV1) -> Digest32 {
    let mut bytes = b"hepta.neuron.cell-state-split-child.q24.v1".to_vec();
    bytes.extend_from_slice(child.parent_cell_id.as_str().as_bytes());
    bytes.push(0);
    bytes.extend_from_slice(child.child_cell_id.as_str().as_bytes());
    bytes.push(0);
    bytes.extend_from_slice(child.child_scope.as_array());
    for generation in [child.parent_generation, child.candidate_generation] {
        bytes.extend_from_slice(&generation.get().to_be_bytes());
    }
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
    for values in [
        &child.temporal_q24,
        &child.activation_q24,
        &child.activity_q24,
        &child.threshold_q24,
        &child.eligibility_q24,
    ] {
        bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
        for value in values {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    Digest32::of_bytes(&bytes)
}

impl CellStateSplitChildV1 {
    pub fn digest(&self) -> Digest32 {
        self.state_digest
    }

    pub fn verify_digest(&self) -> bool {
        child_digest_v1(self) == self.state_digest
    }
}
