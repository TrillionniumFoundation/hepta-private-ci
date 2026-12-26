use super::*;

fn sample() -> NduSnapshotRefV1 {
    NduSnapshotRefV1 {
        scope_id: StableId::new("subject").unwrap(),
        owner_id: StableId::new("ndu-owner").unwrap(),
        generation: Generation::new(7).unwrap(),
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
        |value| value.scope_id = StableId::new("other-scope").unwrap(),
        |value| value.owner_id = StableId::new("other-owner").unwrap(),
        |value| value.generation = Generation::new(8).unwrap(),
        |value| value.route_fence += 1,
        |value| value.revocation_epoch += 1,
        |value| value.policy_digest = Digest32::of_bytes(b"other-policy"),
        |value| value.snapshot_digest = Digest32::of_bytes(b"other-snapshot"),
        |value| value.projection_head_digest = Digest32::of_bytes(b"other-head"),
    ];
    for mutate in mutations {
        let mut changed = initial.clone();
        mutate(&mut changed);
        assert_ne!(changed.semantic_digest().unwrap(), original);
    }
}

#[test]
fn refuses_each_missing_digest_and_fence() {
    let invalid_fences: [fn(&mut NduSnapshotRefV1); 2] = [
        |value| value.route_fence = 0,
        |value| value.revocation_epoch = 0,
    ];
    for invalidate in invalid_fences {
        let mut value = sample();
        invalidate(&mut value);
        assert_eq!(
            value.semantic_digest(),
            Err(NduSnapshotRefErrorV1::InvalidFence)
        );
    }
    let empty_digests: [fn(&mut NduSnapshotRefV1); 3] = [
        |value| value.policy_digest = Digest32::ZERO,
        |value| value.snapshot_digest = Digest32::ZERO,
        |value| value.projection_head_digest = Digest32::ZERO,
    ];
    for invalidate in empty_digests {
        let mut value = sample();
        invalidate(&mut value);
        assert_eq!(
            value.semantic_digest(),
            Err(NduSnapshotRefErrorV1::EmptyDigest)
        );
    }
}

#[test]
fn identity_boundaries_are_unambiguous() {
    let mut first = sample();
    first.scope_id = StableId::new("ab").unwrap();
    first.owner_id = StableId::new("c").unwrap();
    let mut second = first.clone();
    second.scope_id = StableId::new("a").unwrap();
    second.owner_id = StableId::new("bc").unwrap();
    assert_ne!(
        first.semantic_digest().unwrap(),
        second.semantic_digest().unwrap()
    );
}
