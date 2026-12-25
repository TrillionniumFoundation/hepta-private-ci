//! Original framed-batch, cache and compatible-index owner assertions.
use pretty_assertions::assert_eq;

use super::*;

#[test]
fn group_digest_binds_cell_identity_and_length_framed_request_scope() {
    let original = request(/*index*/ 1, "scope:a");
    let mut different_cell = original.clone();
    different_cell.cell_id = id("cell:other");
    assert_ne!(
        digest_batch(std::slice::from_ref(&original)),
        digest_batch(&[different_cell]),
        "the selected cell must be included in the batch receipt"
    );

    // Under V1 both inputs serialized as b"abc" followed by generation 1.
    let ambiguous_left = QueuedCellRequestV1 {
        request_id: id("ab"),
        cell_id: id("cell:1"),
        scope_id: id("c"),
        feature_generation: generation(/*value*/ 1),
    };
    let ambiguous_right = QueuedCellRequestV1 {
        request_id: id("a"),
        cell_id: id("cell:1"),
        scope_id: id("bc"),
        feature_generation: generation(/*value*/ 1),
    };
    assert_ne!(
        digest_batch(&[ambiguous_left]),
        digest_batch(&[ambiguous_right]),
        "request/scope boundaries must be unambiguous"
    );

    let mut different_generation = original.clone();
    different_generation.feature_generation = generation(/*value*/ 2);
    assert_ne!(
        digest_batch(std::slice::from_ref(&original)),
        digest_batch(&[different_generation])
    );
    assert_ne!(
        digest_batch(std::slice::from_ref(&original)),
        digest_batch(&[original, request(/*index*/ 2, "scope:b")]),
        "batch length and all members must be bound"
    );
}

#[test]
fn cache_rejects_conflicting_feature_identity_without_eviction() {
    let scope = id("scope:a");
    let encoder = digest("encoder");
    let input = digest("same-input");
    let first = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 1),
        encoder,
        input,
        vec![1, 2],
    )
    .expect("first snapshot");
    let key = FeatureCacheKeyV1 {
        scope_id: scope.clone(),
        encoder_digest: encoder,
        input_digest: input,
    };
    let mut cache = FeatureCacheV1::default();
    cache
        .insert(scope.clone(), first.clone())
        .expect("initial admission");
    cache
        .insert(scope.clone(), first.clone())
        .expect("identical replay is idempotent");

    let substituted = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 1),
        encoder,
        input,
        vec![1, 3],
    )
    .expect("substituted features");
    assert_eq!(
        cache.insert(scope.clone(), substituted),
        Err(CellWorkerError::FeatureSnapshotConflict)
    );
    assert_eq!(cache.get(&key, generation(/*value*/ 1)), Some(&first));
    assert_eq!(cache.len(), 1);

    let successor = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 2),
        encoder,
        input,
        vec![3, 4],
    )
    .expect("successor features");
    assert_eq!(
        cache.insert(scope.clone(), successor.clone()),
        Err(CellWorkerError::FeatureSnapshotConflict)
    );
    assert_eq!(cache.get(&key, generation(/*value*/ 1)), Some(&first));
    assert!(cache.get(&key, generation(/*value*/ 2)).is_none());

    // Reconfiguration is explicit: the owner first fences the old generation.
    cache.invalidate_generation(generation(/*value*/ 2));
    cache
        .insert(scope, successor.clone())
        .expect("fresh generation after invalidation");
    assert_eq!(cache.get(&key, generation(/*value*/ 2)), Some(&successor));
    assert!(cache.get(&key, generation(/*value*/ 1)).is_none());
}

#[test]
fn compatible_index_rejects_cross_model_cell_alias_until_retirement() {
    let original = CompatibleModelKeyV1 {
        model_digest: digest("model:a"),
        encoder_digest: digest("encoder:a"),
        output_width: 8,
    };
    let alternate = CompatibleModelKeyV1 {
        model_digest: digest("model:b"),
        encoder_digest: digest("encoder:b"),
        output_width: 8,
    };
    let cell = id("cell:stable");
    let mut index = CompatibleModelIndexV1::default();
    index
        .register(original.clone(), cell.clone())
        .expect("first registration");
    index
        .register(original.clone(), cell.clone())
        .expect("identical registration is idempotent");
    assert_eq!(
        index.register(alternate.clone(), cell.clone()),
        Err(CellWorkerError::CellModelConflict)
    );
    assert_eq!(index.lookup(&original), vec![cell.clone()]);
    assert!(index.lookup(&alternate).is_empty());

    assert!(!index.unregister(&alternate, &cell));
    assert_eq!(index.lookup(&original), vec![cell.clone()]);
    assert!(index.unregister(&original, &cell));
    assert!(!index.unregister(&original, &cell));
    assert!(index.lookup(&original).is_empty());
    index
        .register(alternate.clone(), cell.clone())
        .expect("new key after explicit retirement");
    assert_eq!(index.lookup(&alternate), vec![cell]);
}

#[test]
fn compatible_index_retirement_keeps_other_cells_and_reclaims_empty_keys() {
    let key = CompatibleModelKeyV1 {
        model_digest: digest("model:shared"),
        encoder_digest: digest("encoder:shared"),
        output_width: 8,
    };
    let mut index = CompatibleModelIndexV1::default();
    for number in 0..128 {
        let cell = id(&format!("cell:transient:{number}"));
        index.register(key.clone(), cell.clone()).expect("register");
        assert!(index.unregister(&key, &cell));
        assert!(index.lookup(&key).is_empty());
    }
    index
        .register(key.clone(), id("cell:keep"))
        .expect("register");
    index
        .register(key.clone(), id("cell:retire"))
        .expect("register");
    assert!(index.unregister(&key, &id("cell:retire")));
    assert_eq!(index.lookup(&key), vec![id("cell:keep")]);
}

#[test]
fn model_invalidation_releases_exact_cell_binding_and_preserves_other_owners() {
    let retired = CompatibleModelKeyV1 {
        model_digest: digest("model:retired"),
        encoder_digest: digest("encoder:retired"),
        output_width: 8,
    };
    let current = CompatibleModelKeyV1 {
        model_digest: digest("model:current"),
        encoder_digest: digest("encoder:current"),
        output_width: 16,
    };
    let cell = id("cell:rebind");
    let kept = id("cell:keep");
    let mut index = CompatibleModelIndexV1::default();
    index
        .register(retired.clone(), cell.clone())
        .expect("retired owner");
    index
        .register(current.clone(), kept.clone())
        .expect("unrelated owner");
    assert_eq!(index.invalidate_model(retired.model_digest), 1);
    assert_eq!(index.invalidate_model(retired.model_digest), 0);
    assert_eq!(index.entry_count, 1);
    assert!(index.lookup(&retired).is_empty());
    assert_eq!(index.lookup(&current), vec![kept.clone()]);
    assert_eq!(
        index.register(retired.clone(), kept.clone()),
        Err(CellWorkerError::CellModelConflict)
    );
    index
        .register(current.clone(), cell.clone())
        .expect("rebind retired cell");
    assert_eq!(index.entry_count, 2);
    assert!(!index.unregister(&retired, &cell));
    assert!(index.unregister(&current, &cell));
    assert_eq!(index.lookup(&current), vec![kept]);
    assert_eq!(index.entry_count, 1);
}
