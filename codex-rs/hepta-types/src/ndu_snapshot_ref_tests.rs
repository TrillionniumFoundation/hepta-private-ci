use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn sample() -> NduSnapshotRefV1 {
    NduSnapshotRefV1 {
        scope_id: StableId::new("subject").unwrap(),
        owner_id: StableId::new("ndu-owner").unwrap(),
        generation: Generation::new(/*value*/ 7).unwrap(),
        route_fence: 9,
        revocation_epoch: 11,
        policy_digest: Digest32::of_bytes(b"policy"),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        projection_head_digest: Digest32::of_bytes(b"head"),
    }
}

#[test]
fn every_binding_dimension_changes_digest() {
    let initial = sample();
    let original = initial.semantic_digest().unwrap();
    let mutations: [fn(&mut NduSnapshotRefV1); 8] = [
        |value| value.scope_id = StableId::new("other").unwrap(),
        |value| value.owner_id = StableId::new("other-owner").unwrap(),
        |value| value.generation = Generation::new(/*value*/ 8).unwrap(),
        |value| value.route_fence += 1,
        |value| value.revocation_epoch += 1,
        |value| value.policy_digest = Digest32::of_bytes(b"other-policy"),
        |value| value.snapshot_digest = Digest32::of_bytes(b"other-snapshot"),
        |value| value.projection_head_digest = Digest32::of_bytes(b"new-head"),
    ];
    for (index, mutate) in mutations.into_iter().enumerate() {
        let mut tampered = initial.clone();
        mutate(&mut tampered);
        assert_ne!(
            tampered.semantic_digest().unwrap(),
            original,
            "binding field {index}"
        );
    }
}

#[test]
fn refuses_missing_projection_or_fence() {
    let mut value = sample();
    value.route_fence = 0;
    assert_eq!(
        value.semantic_digest(),
        Err(NduSnapshotRefErrorV1::InvalidFence)
    );
    value = sample();
    value.projection_head_digest = Digest32::ZERO;
    assert_eq!(
        value.semantic_digest(),
        Err(NduSnapshotRefErrorV1::EmptyDigest)
    );
}

#[test]
fn variable_length_id_boundaries_are_framed() {
    let mut left = sample();
    left.scope_id = StableId::new("a").unwrap();
    left.owner_id = StableId::new("bc").unwrap();
    let mut right = left.clone();
    right.scope_id = StableId::new("ab").unwrap();
    right.owner_id = StableId::new("c").unwrap();
    assert_ne!(
        left.semantic_digest().unwrap(),
        right.semantic_digest().unwrap()
    );
}
