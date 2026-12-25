//! Original cache-cutover and framed-batch regression assertions.
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::*;

#[test]
fn feature_cache_reclaims_retired_keys_without_touching_other_scopes() {
    let mut cache = FeatureCacheV1::default();
    let scope = id("scope:changing");
    let other_scope = id("scope:independent");
    let encoder = digest("encoder:shared");
    let snapshot = |epoch, input: &str| {
        ImmutableFeatureSnapshotV1::new_for_input(
            generation(epoch),
            encoder,
            digest(input),
            vec![1, 2, 3],
        )
        .expect("immutable feature")
    };
    let old_key = FeatureCacheKeyV1 {
        scope_id: scope.clone(),
        encoder_digest: encoder,
        input_digest: digest("old:a"),
    };
    let other_key = FeatureCacheKeyV1 {
        scope_id: other_scope.clone(),
        encoder_digest: encoder,
        input_digest: digest("unrelated"),
    };
    let successor_key = FeatureCacheKeyV1 {
        scope_id: scope.clone(),
        encoder_digest: encoder,
        input_digest: digest("successor"),
    };
    cache
        .insert(scope.clone(), snapshot(/*epoch*/ 3, "old:a"))
        .expect("old A");
    cache
        .insert(scope.clone(), snapshot(/*epoch*/ 3, "old:b"))
        .expect("old B");
    cache
        .insert(other_scope, snapshot(/*epoch*/ 1, "unrelated"))
        .expect("independent scope");
    assert_eq!(cache.len(), 3);

    cache
        .insert(scope.clone(), snapshot(/*epoch*/ 4, "successor"))
        .expect("advance one scope");
    assert_eq!(cache.len(), 2, "old scoped entries must release capacity");
    assert!(cache.get(&old_key, generation(/*value*/ 3)).is_none());
    assert!(cache.get(&successor_key, generation(/*value*/ 4)).is_some());
    assert!(
        cache.get(&other_key, generation(/*value*/ 1)).is_some(),
        "independent older generation must remain cached"
    );
    assert_eq!(
        cache.insert(scope, snapshot(/*epoch*/ 3, "old:a")),
        Err(CellWorkerError::StaleFeatureGeneration)
    );
}

#[test]
fn feature_cache_reuses_full_capacity_for_new_scope_generation() {
    let mut cache = FeatureCacheV1::default();
    let scope = id("scope:full");
    let encoder = digest("encoder:full");
    for index in 0..MAX_INDEX_ENTRIES {
        let snapshot = ImmutableFeatureSnapshotV1::new_for_input(
            generation(/*value*/ 1),
            encoder,
            digest(&format!("source:{index:05}")),
            vec![i64::try_from(index).expect("bounded index")],
        )
        .expect("valid snapshot");
        cache.insert(scope.clone(), snapshot).expect("fill cache");
    }
    assert_eq!(cache.len(), MAX_INDEX_ENTRIES);
    let original_key = FeatureCacheKeyV1 {
        scope_id: scope.clone(),
        encoder_digest: encoder,
        input_digest: digest("source:00000"),
    };
    let foreign_scope = id("scope:foreign");
    let foreign = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 1),
        encoder,
        digest("foreign"),
        vec![1],
    )
    .expect("foreign snapshot");
    assert_eq!(
        cache.insert(foreign_scope.clone(), foreign),
        Err(CellWorkerError::IndexCapacity),
        "a full cache must not evict another scope's live entries"
    );
    assert!(
        !cache.scope_high_watermarks.contains_key(&foreign_scope),
        "failed admission must not burn a scope fence"
    );
    assert!(cache.get(&original_key, generation(/*value*/ 1)).is_some());

    let successor = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 2),
        encoder,
        digest("successor"),
        vec![9],
    )
    .expect("successor snapshot");
    cache
        .insert(scope.clone(), successor)
        .expect("retire old keys");
    assert_eq!(
        cache.len(),
        1,
        "expired keys must not starve new generation"
    );
    assert!(cache.get(&original_key, generation(/*value*/ 1)).is_none());
    assert_eq!(
        cache.insert(
            scope,
            ImmutableFeatureSnapshotV1::new_for_input(
                generation(/*value*/ 1),
                encoder,
                digest("old-retry"),
                vec![5],
            )
            .expect("old snapshot"),
        ),
        Err(CellWorkerError::StaleFeatureGeneration)
    );
}

#[test]
fn global_cutover_rejects_a_scope_that_is_already_newer() {
    let scope_a = id("scope:newer");
    let scope_b = id("scope:other");
    let encoder = digest("encoder:shared");
    let input_a = digest("input:newer");
    let input_b = digest("input:other");
    let make_snapshot = |epoch, input| {
        ImmutableFeatureSnapshotV1::new_for_input(generation(epoch), encoder, input, vec![1, 2, 3])
            .expect("snapshot")
    };
    let key_a = FeatureCacheKeyV1 {
        scope_id: scope_a.clone(),
        encoder_digest: encoder,
        input_digest: input_a,
    };
    let key_b = FeatureCacheKeyV1 {
        scope_id: scope_b.clone(),
        encoder_digest: encoder,
        input_digest: input_b,
    };

    let mut cache = FeatureCacheV1::default();
    cache
        .insert(scope_a, make_snapshot(/*epoch*/ 9, input_a))
        .expect("newer scope");
    cache
        .insert(scope_b, make_snapshot(/*epoch*/ 8, input_b))
        .expect("independent older scope");
    let before = cache.clone();
    assert_eq!(
        cache.try_invalidate_generation(generation(/*value*/ 8)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    assert_eq!(cache, before, "rejection must be transactional");
    cache.invalidate_generation(generation(/*value*/ 8));
    assert_eq!(cache, before, "legacy entry point must also fail closed");
    assert!(cache.get(&key_a, generation(/*value*/ 9)).is_some());
    assert!(cache.get(&key_b, generation(/*value*/ 8)).is_some());

    cache
        .try_invalidate_generation(generation(/*value*/ 9))
        .expect("monotone fleet-wide cutover");
    assert!(cache.get(&key_a, generation(/*value*/ 9)).is_some());
    assert!(cache.get(&key_b, generation(/*value*/ 8)).is_none());
    assert_eq!(cache.len(), 1);
}

#[test]
fn empty_global_cache_floor_is_not_rolled_back() {
    let mut cache = FeatureCacheV1::default();
    cache
        .try_invalidate_generation(generation(/*value*/ 12))
        .expect("initial fleet fence");
    let before = cache.clone();
    assert_eq!(
        cache.try_invalidate_generation(generation(/*value*/ 11)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    cache.invalidate_generation(generation(/*value*/ 11));
    assert_eq!(cache, before, "stale cutover preserves empty-scope fence");

    let older = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 11),
        digest("encoder"),
        digest("input"),
        vec![1, 2],
    )
    .expect("snapshot");
    assert_eq!(
        cache.insert(id("scope:unseen"), older),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
}

#[test]
fn batch_digest_binds_cell_identity_even_when_request_and_scope_match() {
    let first = request(/*index*/ 1, "scope:a");
    let mut substituted = first.clone();
    substituted.cell_id = id("cell:substituted");
    assert_ne!(digest_batch(&[first]), digest_batch(&[substituted]));
}

#[test]
fn batch_digest_frames_variable_length_request_and_scope_ids() {
    let mut first = request(/*index*/ 1, "scope:a");
    first.request_id = id("request:a");
    first.scope_id = id("scope:b");
    let mut substituted = first.clone();
    substituted.request_id = id("request:as");
    substituted.scope_id = id("cope:b");

    // These were identical under the old unframed concatenation scheme.
    assert_eq!(
        format!("{}{}", first.request_id.as_str(), first.scope_id.as_str()),
        format!(
            "{}{}",
            substituted.request_id.as_str(),
            substituted.scope_id.as_str()
        )
    );
    assert_ne!(digest_batch(&[first]), digest_batch(&[substituted]));
}

#[test]
fn group_digest_distinguishes_ambiguous_id_concatenations() {
    // The V1 unframed digest treated ("ab", "c") and ("a", "bc")
    // as the same request/scope byte stream. V2 must reject this alias.
    let original = QueuedCellRequestV1 {
        request_id: id("ab"),
        cell_id: id("cell:a"),
        scope_id: id("c"),
        feature_generation: generation(/*value*/ 1),
    };
    let different_boundary = QueuedCellRequestV1 {
        request_id: id("a"),
        scope_id: id("bc"),
        ..original.clone()
    };
    assert_ne!(
        digest_batch(std::slice::from_ref(&original)),
        digest_batch(&[different_boundary])
    );

    // A cell change is a different routed operation even if request,
    // scope and feature generation are identical.
    let different_cell = QueuedCellRequestV1 {
        cell_id: id("cell:b"),
        ..original.clone()
    };
    assert_ne!(
        digest_batch(std::slice::from_ref(&original)),
        digest_batch(&[different_cell])
    );

    // Preserve order and distinguish one-item batches from two-item batches.
    assert_ne!(
        digest_batch(std::slice::from_ref(&original)),
        digest_batch(&[original.clone(), original])
    );
}
