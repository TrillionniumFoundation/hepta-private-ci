use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

fn child() -> CellStateSplitChildV1 {
    let mut value = CellStateSplitChildV1 {
        parent_cell_id: id("cell.parent"),
        child_cell_id: id("cell.child"),
        child_scope: Digest32::of_bytes(b"scope"),
        parent_generation: Generation::new(1).expect("generation"),
        candidate_generation: Generation::new(2).expect("generation"),
        parent_checkpoint_digest: Digest32::of_bytes(b"parent-checkpoint"),
        parent_config_digest: Digest32::of_bytes(b"config"),
        parent_scope: Digest32::of_bytes(b"parent-scope"),
        objective_digest: Digest32::of_bytes(b"objective"),
        body_digest: Digest32::of_bytes(b"body"),
        sequence: 7,
        temporal_q24: vec![1, 2],
        activation_q24: vec![3, 4],
        activity_q24: vec![5, 6],
        threshold_q24: vec![7, 8],
        eligibility_q24: vec![9, 10],
        state_digest: Digest32::ZERO,
    };
    value.state_digest = Digest32::of_bytes(b"state");
    value
}

#[test]
fn child_state_encoding_is_deterministic_and_payload_bound() {
    let value = child();
    let first = encode_cell_state_v1(&value);
    let second = CellStateMigrationV1::encode_child_state(&value);
    assert_eq!(first, second);
    assert_eq!(
        CellStateMigrationV1::child_payload_digest(&value),
        Digest32::of_bytes(&first)
    );
}
