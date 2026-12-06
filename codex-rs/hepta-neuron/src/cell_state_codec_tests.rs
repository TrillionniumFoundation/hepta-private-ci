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

// Fixed lengths and hashes were independently reconstructed with Python
// hashlib and big-endian struct framing from the historical byte formats.
#[test]
fn historical_child_payload_bytes_are_stable() {
    let encoded = encode_cell_state_v1(&child());
    assert_eq!(encoded.len(), 427);
    assert_eq!(
        Digest32::of_bytes(&encoded).to_string(),
        "d8e1c23c1715bf02dd2775b32281cc7e2a9f9d658de5e686473f2019aff7c752"
    );
}

#[test]
fn signed_extremes_and_empty_vectors_keep_the_historical_encoding() {
    let mut value = child();
    value.temporal_q24 = vec![-1, i64::MIN, i64::MAX];
    value.activation_q24.clear();
    value.activity_q24 = vec![0];
    value.threshold_q24 = vec![1 << 24, -(1 << 24)];
    value.eligibility_q24 = vec![10];
    let encoded = encode_cell_state_v1(&value);
    assert_eq!(encoded.len(), 403);
    assert_eq!(
        Digest32::of_bytes(&encoded).to_string(),
        "7463dd96e1372543922ceb7fe76fb49d1c9ae7e2ef361fb8851d4a7ed54ab1e7"
    );
}

#[test]
fn child_content_checksum_detects_changed_scope_and_state() {
    let mut value = child();
    value.state_digest =
        "a64a095258ddcd80e7c035aa3508e324bb1baf9942e5cffb3dd677e934cac217"
            .parse()
            .expect("fixed child content checksum");
    assert!(value.verify_digest());

    let mut changed_scope = value.clone();
    changed_scope.child_scope = Digest32::of_bytes(b"other-scope");
    assert!(!changed_scope.verify_digest());

    value.temporal_q24[0] += 1;
    assert!(!value.verify_digest());
}
