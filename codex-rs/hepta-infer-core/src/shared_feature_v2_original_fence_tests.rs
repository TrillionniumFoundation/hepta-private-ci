//! Original cache-fence boundary regressions on the current typed owner.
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
