use super::*;
use pretty_assertions::assert_eq;

fn identity(principal: &str, purpose: &str, epoch: u64) -> SharedFeatureIdentityV2 {
    SharedFeatureIdentityV2 {
        principal_id: StableId::new(principal.to_string()).expect("principal"),
        purpose_id: StableId::new(purpose.to_string()).expect("purpose"),
        scope_id: StableId::new("scope.decision").expect("scope"),
        generation: Generation::new(/*value*/ 5).expect("generation"),
        authority_epoch: epoch,
        encoder_digest: Digest32::of_bytes(b"encoder"),
        tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
        normalizer_digest: Digest32::of_bytes(b"normalizer"),
        quantization_digest: Digest32::of_bytes(b"quantization"),
        source_frontier_digest: Digest32::of_bytes(b"source frontier revision"),
        input_digest: Digest32::of_bytes(b"complete question, options and state"),
    }
}

#[test]
fn exhausted_fence_capacity_seals_future_cache_access() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 64).expect("cache");
    let principal_a = StableId::new("a".to_string()).expect("a");
    let principal_b = StableId::new("b".to_string()).expect("b");
    let purpose = StableId::new("purpose".to_string()).expect("purpose");
    let identity_a = identity("a", "purpose", /*epoch*/ 3);
    cache
        .insert(
            /*now_ms*/ 1,
            identity_a.clone(),
            /*expires_at_ms*/ 100,
            Arc::from([2_i64]),
        )
        .expect("initial frame");
    assert_eq!(
        cache.revoke_before_epoch(&principal_a, &purpose, /*minimum_epoch*/ 3),
        0
    );
    assert_eq!(
        cache.revoke_before_epoch(&principal_b, &purpose, /*minimum_epoch*/ 4),
        0
    );
    assert_eq!(
        cache.insert(
            /*now_ms*/ 2,
            identity("b", "purpose", /*epoch*/ 4),
            /*expires_at_ms*/ 100,
            Arc::from([3_i64])
        ),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    assert!(
        cache
            .get(/*now_ms*/ 2, &identity_a)
            .expect("fallback lookup")
            .is_none()
    );
    assert_eq!(
        cache.insert_batch_atomically(
            /*now_ms*/ 2,
            /*expires_at_ms*/ 100,
            vec![(identity_a, Arc::from([2_i64]))]
        ),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
}

#[test]
fn zero_epoch_cutoff_does_not_consume_fence_capacity() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 64).expect("cache");
    let old = identity("p", "purpose", /*epoch*/ 3);
    cache
        .insert(
            /*now_ms*/ 1,
            old.clone(),
            /*expires_at_ms*/ 100,
            Arc::from([1_i64]),
        )
        .expect("initial frame");
    let unused = StableId::new("unused".to_string()).expect("unused scope");
    assert_eq!(
        cache.revoke_before_epoch(&unused, &old.purpose_id, /*minimum_epoch*/ 0),
        0
    );
    assert!(cache.get(/*now_ms*/ 2, &old).expect("lookup").is_some());
    assert_eq!(
        cache.revoke_before_epoch(&old.principal_id, &old.purpose_id, /*minimum_epoch*/ 4),
        1
    );
    let current = identity("p", "purpose", /*epoch*/ 4);
    cache
        .insert(
            /*now_ms*/ 2,
            current.clone(),
            /*expires_at_ms*/ 100,
            Arc::from([2_i64]),
        )
        .expect("zero cutoff leaves capacity for the real fence");
    assert!(cache.get(/*now_ms*/ 3, &current).expect("lookup").is_some());
}

#[test]
fn fence_capacity_exhaustion_retires_maximum_epoch_entries() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 64).expect("cache");
    let target = identity("target", "purpose", u64::MAX);
    cache
        .insert(
            /*now_ms*/ 1,
            target.clone(),
            /*expires_at_ms*/ 100,
            Arc::from([1_i64]),
        )
        .expect("maximum valid epoch");
    for principal in ["first", "second"] {
        assert_eq!(
            cache.revoke_before_epoch(
                &StableId::new(principal.to_string()).expect("fenced principal"),
                &target.purpose_id,
                /*minimum_epoch*/ 1
            ),
            0
        );
    }
    assert_eq!(
        cache.revoke_before_epoch(
            &target.principal_id,
            &target.purpose_id,
            /*minimum_epoch*/ 2
        ),
        1
    );
    assert_eq!((cache.len(), cache.resident_bytes()), (0, 0));
    assert!(cache.get(/*now_ms*/ 2, &target).expect("lookup").is_none());
}

#[test]
fn batch_conflict_publishes_no_prefix_and_success_reuses_the_existing_snapshot() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 64).expect("cache");
    let existing_id = identity("existing", "purpose", /*epoch*/ 3);
    let existing = cache
        .insert(
            /*now_ms*/ 1,
            existing_id.clone(),
            /*expires_at_ms*/ 100,
            Arc::from([1_i64, 2]),
        )
        .expect("existing");
    let fresh_id = identity("fresh", "purpose", /*epoch*/ 3);
    assert_eq!(
        cache.insert_batch_atomically(
            /*now_ms*/ 2,
            /*expires_at_ms*/ 100,
            vec![
                (fresh_id.clone(), Arc::from([3_i64])),
                (existing_id.clone(), Arc::from([9_i64, 2])),
            ],
        ),
        Err(SharedFeatureErrorV2::ConflictingSnapshot)
    );
    assert_eq!((cache.len(), cache.resident_bytes()), (1, 16));
    assert!(
        cache
            .get(/*now_ms*/ 2, &fresh_id)
            .expect("fresh lookup")
            .is_none()
    );
    let retained = cache
        .get(/*now_ms*/ 2, &existing_id)
        .expect("existing lookup")
        .expect("existing snapshot");
    assert!(Arc::ptr_eq(&existing, &retained));
    assert_eq!(existing.features_q24.as_ref(), &[1, 2]);

    let committed = cache
        .insert_batch_atomically(
            /*now_ms*/ 2,
            /*expires_at_ms*/ 100,
            vec![
                (fresh_id.clone(), Arc::from([3_i64])),
                (existing_id, Arc::from([1_i64, 2])),
            ],
        )
        .expect("complete batch");
    assert_eq!(
        (committed.len(), cache.len(), cache.resident_bytes()),
        (2, 2, 24)
    );
    assert!(Arc::ptr_eq(&committed[1], &existing));
    let fresh = cache
        .get(/*now_ms*/ 2, &fresh_id)
        .expect("fresh lookup")
        .expect("committed snapshot");
    assert!(Arc::ptr_eq(&committed[0], &fresh));
}

#[test]
fn batch_keeps_typed_fences_and_detached_reader_liability() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 16).expect("cache");
    let old = identity("principal", "purpose", /*epoch*/ 2);
    let snapshot = cache
        .insert(
            /*now_ms*/ 1,
            old.clone(),
            /*expires_at_ms*/ 100,
            Arc::from([1_i64, 2]),
        )
        .expect("old snapshot");
    let detached = Arc::clone(&snapshot.features_q24);
    drop(snapshot);
    assert_eq!(
        cache.revoke_before_epoch(&old.principal_id, &old.purpose_id, /*minimum_epoch*/ 3),
        1
    );
    let mut current = identity("principal", "purpose", /*epoch*/ 3);
    current.generation = Generation::new(/*value*/ 8).expect("new generation");
    assert_eq!(
        cache.invalidate_other_generations(&old.principal_id, &old.purpose_id, current.generation),
        0
    );
    assert_eq!(
        cache.insert_batch_atomically(
            /*now_ms*/ 2,
            /*expires_at_ms*/ 100,
            vec![(old, Arc::from([3_i64]))],
        ),
        Err(SharedFeatureErrorV2::Fenced)
    );
    assert_eq!(
        cache.insert_batch_atomically(
            /*now_ms*/ 2,
            /*expires_at_ms*/ 100,
            vec![(
                identity("principal", "purpose", /*epoch*/ 3),
                Arc::from([3_i64])
            )],
        ),
        Err(SharedFeatureErrorV2::Fenced)
    );
    assert_eq!(
        cache.insert_batch_atomically(
            /*now_ms*/ 2,
            /*expires_at_ms*/ 100,
            vec![(current.clone(), Arc::from([3_i64]))],
        ),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    assert_eq!((cache.len(), cache.resident_bytes()), (0, 16));
    assert_eq!(detached.as_ref(), &[1, 2]);
    drop(detached);

    let committed = cache
        .insert_batch_atomically(
            /*now_ms*/ 2,
            /*expires_at_ms*/ 100,
            vec![(current.clone(), Arc::from([3_i64]))],
        )
        .expect("released reader permits the admitted generation");
    assert_eq!((cache.len(), cache.resident_bytes()), (1, 8));
    let retained = cache
        .get(/*now_ms*/ 2, &current)
        .expect("current lookup")
        .expect("committed snapshot");
    assert!(Arc::ptr_eq(&committed[0], &retained));
}

#[test]
fn atomic_batch_preserves_the_original_zero_and_thirty_two_bounds() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 32, /*maximum_bytes*/ 32 * 8).expect("cache");
    assert_eq!(
        cache.insert_batch_atomically(/*now_ms*/ 1, /*expires_at_ms*/ 100, Vec::new()),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    let entries: Vec<_> = (0..33)
        .map(|index| {
            (
                identity(&format!("principal-{index}"), "purpose", /*epoch*/ 3),
                Arc::from([1_i64]),
            )
        })
        .collect();
    assert_eq!(
        cache.insert_batch_atomically(/*now_ms*/ 1, /*expires_at_ms*/ 100, entries),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    assert_eq!((cache.len(), cache.resident_bytes()), (0, 0));
    let entries: Vec<_> = (0..32)
        .map(|index| {
            (
                identity(&format!("principal-{index}"), "purpose", /*epoch*/ 3),
                Arc::from([1_i64]),
            )
        })
        .collect();
    let committed = cache
        .insert_batch_atomically(/*now_ms*/ 1, /*expires_at_ms*/ 100, entries)
        .expect("original maximum batch");
    assert_eq!(
        (committed.len(), cache.len(), cache.resident_bytes()),
        (32, 32, 256)
    );
}
