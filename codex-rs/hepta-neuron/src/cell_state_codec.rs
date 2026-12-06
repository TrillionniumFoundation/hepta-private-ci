//! Canonical bytes for historical Q24 child state payloads.
//!
//! Encoding serializes the supplied record without validating its parent or committing it.

use codex_hepta_types::StableId;

use crate::CellStateSplitChildV1;

#[must_use]
pub fn encode_cell_state_v1(child: &CellStateSplitChildV1) -> Vec<u8> {
    encode_child_state(child)
}

fn encode_child_state(child: &CellStateSplitChildV1) -> Vec<u8> {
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

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "cell_state_codec_tests.rs"]
mod tests;
