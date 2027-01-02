use pretty_assertions::assert_eq;

use super::*;
use crate::fixture::FixtureValue;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture_value("valid id")
}

fn generation(value: u64) -> Generation {
    Generation::new(value).fixture_value("valid generation")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn request(index: u64, scope: &str) -> QueuedCellRequestV1 {
    QueuedCellRequestV1 {
        request_id: id(&format!("request:{index}")),
        cell_id: id(&format!("cell:{index}")),
        scope_id: id(scope),
        feature_generation: generation(/*value*/ 1),
    }
}

#[test]
fn router_is_deterministic_and_sorted() {
    let router =
        DeterministicRouterV1::new(vec![id("cell:b"), id("cell:a")]).fixture_value("router");
    let first = router.route(digest("seed"));
    assert_eq!(first, router.route(digest("seed")));
    assert_eq!(router.cells(), &[id("cell:a"), id("cell:b")]);
}

#[test]
fn router_bounds_raw_input_before_sort_and_deduplication() {
    // A repeated ID is still one logical cell, but the raw input must not
    // consume unbounded sort/dedup CPU before the capacity check.
    assert_eq!(
        DeterministicRouterV1::new(vec![id("cell:repeated"); MAX_INDEX_ENTRIES + 1]),
        Err(CellWorkerError::IndexCapacity)
    );

    let cells = (0..MAX_INDEX_ENTRIES)
        .map(|index| id(&format!("cell:bounded:{index:05}")))
        .collect::<Vec<_>>();
    let router = DeterministicRouterV1::new(cells).fixture_value("bounded router");
    assert_eq!(router.cells().len(), MAX_INDEX_ENTRIES);
    assert_eq!(
        DeterministicRouterV1::new(vec![id("cell:one"), id("cell:one")])
            .fixture_value("small duplicate set")
            .cells(),
        &[id("cell:one")]
    );
    assert_eq!(
        DeterministicRouterV1::new(Vec::new()),
        Err(CellWorkerError::EmptyCellSet)
    );
}

#[test]
fn stale_feature_generation_is_not_readable() {
    let snapshot =
        ImmutableFeatureSnapshotV1::encode(generation(/*value*/ 2), digest("encoder"), b"input")
            .fixture_value("snapshot");
    let key = FeatureCacheKeyV1 {
        scope_id: id("scope:a"),
        encoder_digest: snapshot.encoder_digest(),
        input_digest: snapshot.input_digest(),
    };
    let mut cache = FeatureCacheV1::default();
    cache
        .insert(key.clone().scope_id, snapshot)
        .fixture_value("cache");
    assert!(cache.get(&key, generation(/*value*/ 1)).is_none());
    assert!(cache.get(&key, generation(/*value*/ 2)).is_some());
    cache.invalidate_generation(generation(/*value*/ 2));
    assert_eq!(cache.len(), 1);
    assert_eq!(
        cache.try_invalidate_generation(generation(/*value*/ 1)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    cache.invalidate_generation(generation(/*value*/ 1));
    assert_eq!(
        cache.len(),
        1,
        "stale cutover must not destroy live features"
    );
    assert!(cache.get(&key, generation(/*value*/ 2)).is_some());
}

#[test]
fn compatible_model_index_is_stable() {
    let key = CompatibleModelKeyV1 {
        model_digest: digest("model"),
        encoder_digest: digest("encoder"),
        output_width: 8,
    };
    let mut index = CompatibleModelIndexV1::default();
    index
        .register(key.clone(), id("cell:b"))
        .fixture_value("register");
    index
        .register(key.clone(), id("cell:a"))
        .fixture_value("register");
    assert_eq!(index.lookup(&key), vec![id("cell:a"), id("cell:b")]);
}

#[test]
fn worker_microbatch_limit_matches_immutable_feature_batch() {
    assert_eq!(
        SharedWorkerPoolV1::new(/*maximum_queue*/ 16_384, MAX_BATCH_ITEMS + 1),
        Err(CellWorkerError::Queue(CellBatchError::BatchCapacity)),
        "one worker dispatch must not exceed the bounded feature microbatch",
    );
    assert_eq!(
        SharedWorkerPoolV1::new(/*maximum_queue*/ 16_384, usize::MAX),
        Err(CellWorkerError::Queue(CellBatchError::BatchCapacity)),
    );
    assert_eq!(
        SharedWorkerPoolV1::new(/*maximum_queue*/ 1, /*maximum_batch*/ 0),
        Err(CellWorkerError::ZeroBatchSize),
    );

    let mut pool = SharedWorkerPoolV1::new(MAX_BATCH_ITEMS + 1, MAX_BATCH_ITEMS)
        .fixture_value("maximum admissible microbatch");
    for number in 0..=MAX_BATCH_ITEMS {
        pool.submit(request(
            u64::try_from(number).fixture_value("bounded request index"),
            "scope:bounded",
        ))
        .fixture_value("bounded queue admission");
    }
    assert_eq!(pool.drain().requests.len(), MAX_BATCH_ITEMS);
    assert_eq!(pool.drain().requests.len(), 1);
    assert_eq!(
        pool.metrics().activations_drained,
        (MAX_BATCH_ITEMS + 1) as u64
    );
    assert_eq!(
        pool.metrics().activations_prepared,
        (MAX_BATCH_ITEMS + 1) as u64
    );
    assert_eq!(pool.metrics().groups_dequeued, 2);
    assert_eq!(pool.metrics().activations_dequeued, 1025);
    assert_eq!(pool.metrics().groups_committed, 0);
    assert_eq!(pool.metrics().activations_committed, 0);
}

#[test]
fn shared_pool_reports_group_and_drop_metrics() {
    let mut pool =
        SharedWorkerPoolV1::new(/*maximum_queue*/ 1, /*maximum_batch*/ 1).fixture_value("pool");
    pool.submit(request(/*index*/ 1, "scope:a"))
        .fixture_value("submit");
    assert_eq!(
        pool.submit(request(/*index*/ 2, "scope:b")),
        Err(CellWorkerError::Queue(CellBatchError::QueueFull))
    );
    let batch = pool.drain();
    assert_eq!(batch.requests.len(), 1);
    assert_eq!(pool.metrics().groups_dequeued, 1);
    assert_eq!(pool.metrics().activations_dequeued, 1);
    assert_eq!(pool.metrics().groups_prepared, 1);
    assert_eq!(pool.metrics().activations_prepared, 1);
    assert_eq!(pool.metrics().groups_drained, 1);
    assert_eq!(pool.metrics().activations_drained, 1);
    assert_eq!(pool.metrics().groups_committed, 0);
    assert_eq!(pool.metrics().activations_committed, 0);
    assert_eq!(pool.metrics().dropped_requests, 1);

    // Empty drains and additional unexecuted work must never fabricate a
    // durable group-commit receipt, even if the work was grouped successfully.
    assert!(pool.drain().requests.is_empty());
    assert_eq!(pool.metrics().groups_dequeued, 1);
    assert_eq!(pool.metrics().groups_committed, 0);
    assert_eq!(pool.metrics().groups_prepared, 1);
    pool.submit(request(/*index*/ 3, "scope:b"))
        .fixture_value("second submit");
    assert_eq!(pool.drain().requests.len(), 1);
    assert_eq!(pool.metrics().groups_prepared, 2);
    assert_eq!(pool.metrics().activations_prepared, 2);
    assert_eq!(pool.metrics().groups_drained, 2);
    assert_eq!(pool.metrics().groups_dequeued, 2);
    assert_eq!(pool.metrics().activations_dequeued, 2);
    assert_eq!(pool.metrics().activations_drained, 2);
    assert_eq!(pool.metrics().groups_committed, 0);
    assert_eq!(pool.metrics().activations_committed, 0);
}

fn committed_batch(requests: Vec<QueuedCellRequestV1>) -> SharedWorkerBatchV1 {
    let mut pool = SharedWorkerPoolV1::new(/*maximum_queue*/ 16, /*maximum_batch*/ 16)
        .fixture_value("worker pool");
    for request in requests {
        pool.submit(request).fixture_value("submit");
    }
    pool.drain()
}

#[test]
fn batch_digest_separates_identity_field_boundaries() {
    let first = QueuedCellRequestV1 {
        request_id: id("a"),
        cell_id: id("cell"),
        scope_id: id("bc"),
        feature_generation: generation(/*value*/ 1),
    };
    let second = QueuedCellRequestV1 {
        request_id: id("ab"),
        scope_id: id("c"),
        ..first.clone()
    };
    let first_batch = committed_batch(vec![first.clone()]);
    let second_batch = committed_batch(vec![second]);
    assert_ne!(first_batch.requests, second_batch.requests);
    assert_ne!(first_batch.group_digest, second_batch.group_digest);
    assert_eq!(first_batch, committed_batch(vec![first]));

    let first = QueuedCellRequestV1 {
        request_id: id("same"),
        cell_id: id("a"),
        scope_id: id("bc"),
        feature_generation: generation(/*value*/ 1),
    };
    let second = QueuedCellRequestV1 {
        cell_id: id("ab"),
        scope_id: id("c"),
        ..first.clone()
    };
    assert_ne!(
        committed_batch(vec![first]).group_digest,
        committed_batch(vec![second]).group_digest
    );
}

#[test]
fn batch_digest_binds_every_request_field_and_ordered_membership() {
    let first = request(/*index*/ 1, "scope:a");
    let baseline = committed_batch(vec![first.clone()]);
    let mut changed_request = first.clone();
    changed_request.request_id = id("other-request");
    let mut changed_cell = first.clone();
    changed_cell.cell_id = id("other-cell");
    let mut changed_scope = first.clone();
    changed_scope.scope_id = id("other-scope");
    let mut changed_generation = first.clone();
    changed_generation.feature_generation = generation(/*value*/ 2);
    for changed in [
        changed_request,
        changed_cell,
        changed_scope,
        changed_generation,
    ] {
        assert_ne!(
            baseline.group_digest,
            committed_batch(vec![changed]).group_digest
        );
    }
    let second = request(/*index*/ 2, "scope:a");
    let ordered = committed_batch(vec![first.clone(), second.clone()]);
    let reversed = committed_batch(vec![second, first]);
    assert_ne!(ordered.group_digest, reversed.group_digest);
    assert_ne!(baseline.group_digest, ordered.group_digest);
    assert_ne!(committed_batch(vec![]).group_digest, baseline.group_digest);
}

#[test]
fn cache_rejects_same_generation_equivocation_and_older_rewrites() {
    let encoder = digest("frozen-encoder");
    let input = digest("same-input");
    let snapshot = |number, values| {
        ImmutableFeatureSnapshotV1::new_for_input(generation(number), encoder, input, values)
            .fixture_value("valid immutable feature snapshot")
    };
    let scope = id("scope:a");
    let key = FeatureCacheKeyV1 {
        scope_id: scope.clone(),
        encoder_digest: encoder,
        input_digest: input,
    };
    let mut cache = FeatureCacheV1::default();
    let original = snapshot(2, vec![1, 2, 3]);
    cache
        .insert(scope.clone(), original.clone())
        .fixture_value("first insert");
    cache
        .insert(scope.clone(), original)
        .fixture_value("idempotent retry");

    assert_eq!(
        cache.insert(scope.clone(), snapshot(2, vec![3, 2, 1])),
        Err(CellWorkerError::FeatureSnapshotConflict),
        "same identity cannot produce two different feature vectors",
    );
    assert_eq!(
        cache
            .get(&key, generation(/*value*/ 2))
            .fixture_value("original remains")
            .features(),
        &[1, 2, 3],
    );

    cache
        .invalidate_scope_generation(scope.clone(), generation(/*value*/ 3))
        .fixture_value("explicit forward generation cutover");
    cache
        .insert(scope.clone(), snapshot(3, vec![4, 5, 6]))
        .fixture_value("forward generation replacement");
    assert_eq!(
        cache.insert(scope, snapshot(2, vec![1, 2, 3])),
        Err(CellWorkerError::StaleFeatureGeneration),
        "a retired generation must not replace the current snapshot",
    );
    assert!(cache.get(&key, generation(/*value*/ 2)).is_none());
    assert_eq!(
        cache
            .get(&key, generation(/*value*/ 3))
            .fixture_value("new generation remains")
            .features(),
        &[4, 5, 6],
    );
}

#[test]
fn cache_cutover_keeps_monotone_floor_across_scopes_and_eviction() {
    let encoder = digest("shared-encoder");
    let input = digest("frozen-input");
    let snapshot = |epoch| {
        ImmutableFeatureSnapshotV1::new_for_input(generation(epoch), encoder, input, vec![1, 2, 3])
            .fixture_value("valid feature")
    };
    let mut cache = FeatureCacheV1::default();
    cache
        .insert(id("scope:a"), snapshot(2))
        .fixture_value("seed generation");
    cache.invalidate_generation(generation(/*value*/ 3));
    assert!(cache.is_empty());

    // Eviction must not make a previously accepted stale generation writable.
    assert_eq!(
        cache.insert(id("scope:a"), snapshot(2)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    // Even a scope that has not cached a feature respects the cutover floor.
    assert_eq!(
        cache.insert(id("scope:new"), snapshot(2)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    cache
        .insert(id("scope:a"), snapshot(3))
        .fixture_value("current generation");
    assert_eq!(
        cache.try_invalidate_generation(generation(/*value*/ 2)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    cache.invalidate_generation(generation(/*value*/ 2));
    assert_eq!(
        cache.len(),
        1,
        "a stale cutover must leave live data intact"
    );

    // A stale invalidation request must not lower the epoch floor.
    assert_eq!(
        cache.insert(id("scope:new"), snapshot(2)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    cache
        .insert(id("scope:new"), snapshot(4))
        .fixture_value("forward generation");
}

#[test]
fn cache_watermark_spans_different_encoder_and_input_keys_within_scope() {
    let first = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 8),
        digest("encoder:a"),
        digest("input:a"),
        vec![4, 5],
    )
    .fixture_value("first snapshot");
    let previous = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 7),
        digest("encoder:b"),
        digest("input:b"),
        vec![6, 7],
    )
    .fixture_value("previous snapshot");
    let successor = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 9),
        digest("encoder:b"),
        digest("input:b"),
        vec![8, 9],
    )
    .fixture_value("successor snapshot");
    let mut cache = FeatureCacheV1::default();
    cache
        .insert(id("scope:a"), first)
        .fixture_value("seed scope");
    assert_eq!(
        cache.insert(id("scope:a"), previous.clone()),
        Err(CellWorkerError::StaleFeatureGeneration),
        "a different encoder must not evade the scope generation watermark",
    );
    // Independent scopes may have different generations before an explicit
    // global cutover is announced.
    cache
        .insert(id("scope:b"), previous.clone())
        .fixture_value("other scope");
    cache
        .insert(id("scope:a"), successor)
        .fixture_value("scope successor");
    assert_eq!(
        cache.insert(id("scope:a"), previous),
        Err(CellWorkerError::StaleFeatureGeneration),
        "a stale write cannot resurrect a retired encoder key",
    );
}

#[test]
fn scoped_feature_cache_cutover_preserves_unrelated_scopes() {
    let encoder = digest("encoder:shared");
    let make_snapshot = |epoch, input: &str| {
        ImmutableFeatureSnapshotV1::new_for_input(
            generation(epoch),
            encoder,
            digest(input),
            vec![10, 20, 30],
        )
        .fixture_value("valid immutable feature")
    };
    let scope_a = id("scope:a");
    let scope_b = id("scope:b");
    let key_a = FeatureCacheKeyV1 {
        scope_id: scope_a.clone(),
        encoder_digest: encoder,
        input_digest: digest("input:a"),
    };
    let key_b = FeatureCacheKeyV1 {
        scope_id: scope_b.clone(),
        encoder_digest: encoder,
        input_digest: digest("input:b"),
    };
    let mut cache = FeatureCacheV1::default();
    cache
        .insert(scope_a.clone(), make_snapshot(2, "input:a"))
        .fixture_value("scope A generation 2");
    cache
        .insert(scope_b.clone(), make_snapshot(1, "input:b"))
        .fixture_value("scope B independent generation 1");

    cache
        .invalidate_scope_generation(scope_a.clone(), generation(/*value*/ 3))
        .fixture_value("only A crosses its generation fence");
    assert!(cache.get(&key_a, generation(/*value*/ 2)).is_none());
    assert!(cache.get(&key_b, generation(/*value*/ 1)).is_some());
    assert_eq!(cache.len(), 1, "unrelated scope is not evicted");

    assert_eq!(
        cache.insert(scope_a.clone(), make_snapshot(2, "input:a")),
        Err(CellWorkerError::StaleFeatureGeneration),
        "retired scope A generation cannot reappear",
    );
    assert_eq!(
        cache.invalidate_scope_generation(scope_a.clone(), generation(/*value*/ 2)),
        Err(CellWorkerError::StaleFeatureGeneration),
        "stale cutover cannot lower scope A's watermark",
    );
    cache
        .insert(scope_a, make_snapshot(3, "input:a"))
        .fixture_value("A successor remains admissible");
    cache
        .insert(scope_b, make_snapshot(1, "input:b"))
        .fixture_value("B is unaffected by A's cutover");
    assert!(cache.get(&key_a, generation(/*value*/ 3)).is_some());
    assert!(cache.get(&key_b, generation(/*value*/ 1)).is_some());
}

#[test]
fn scoped_cutover_of_empty_scope_fences_old_reinsertion() {
    let mut cache = FeatureCacheV1::default();
    let scope = id("scope:empty");
    let snapshot = |epoch| {
        ImmutableFeatureSnapshotV1::new_for_input(
            generation(epoch),
            digest("encoder"),
            digest("original"),
            vec![1, 2],
        )
        .fixture_value("snapshot")
    };
    cache
        .invalidate_scope_generation(scope.clone(), generation(/*value*/ 7))
        .fixture_value("publish fence without cached key");
    assert!(cache.is_empty());
    assert_eq!(
        cache.insert(scope.clone(), snapshot(6)),
        Err(CellWorkerError::StaleFeatureGeneration),
    );
    cache
        .insert(scope.clone(), snapshot(7))
        .fixture_value("at-fence snapshot");
    cache
        .invalidate_scope_generation(scope, generation(/*value*/ 7))
        .fixture_value("idempotent exact cutover");
    assert_eq!(cache.len(), 1);
}

#[test]
fn new_scope_generation_fences_reads_of_stale_encoder_keys() {
    let mut cache = FeatureCacheV1::default();
    let scope = id("scope:learning");
    let old = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 4),
        digest("encoder:original"),
        digest("input:original"),
        vec![3, 4],
    )
    .fixture_value("old snapshot");
    let new = ImmutableFeatureSnapshotV1::new_for_input(
        generation(/*value*/ 5),
        digest("encoder:replacement"),
        digest("input:replacement"),
        vec![7, 8],
    )
    .fixture_value("new snapshot");
    let old_key = FeatureCacheKeyV1 {
        scope_id: scope.clone(),
        encoder_digest: old.encoder_digest(),
        input_digest: old.input_digest(),
    };
    let new_key = FeatureCacheKeyV1 {
        scope_id: scope.clone(),
        encoder_digest: new.encoder_digest(),
        input_digest: new.input_digest(),
    };
    cache.insert(scope.clone(), old).fixture_value("seed");
    assert!(cache.get(&old_key, generation(/*value*/ 4)).is_some());
    cache
        .insert(scope, new)
        .fixture_value("advance scope watermark");
    assert!(
        cache.get(&old_key, generation(/*value*/ 4)).is_none(),
        "stale snapshot must not remain readable after later scoped generation",
    );
    assert!(cache.get(&new_key, generation(/*value*/ 5)).is_some());
}

#[test]
fn shared_worker_does_not_mix_generations_or_skip_deferred_scope_heads() {
    let mut pool =
        SharedWorkerPoolV1::new(/*maximum_queue*/ 5, /*maximum_batch*/ 4).fixture_value("pool");
    let mut b1 = request(/*index*/ 2, "scope:b");
    b1.feature_generation = generation(/*value*/ 2);
    let mut a2 = request(/*index*/ 4, "scope:a");
    a2.feature_generation = generation(/*value*/ 2);
    let mut b2 = request(/*index*/ 5, "scope:b");
    b2.feature_generation = generation(/*value*/ 2);

    pool.submit(request(/*index*/ 1, "scope:a"))
        .fixture_value("first generation");
    pool.submit(b1).fixture_value("other generation");
    pool.submit(request(/*index*/ 3, "scope:c"))
        .fixture_value("compatible scope");
    pool.submit(a2).fixture_value("successor within same scope");
    pool.submit(b2)
        .fixture_value("successor within deferred scope");

    let first = pool.drain();
    assert_eq!(
        first
            .requests
            .iter()
            .map(|r| r.request_id.as_str())
            .collect::<Vec<_>>(),
        vec!["request:1", "request:3"],
    );
    assert!(
        first
            .requests
            .iter()
            .all(|r| r.feature_generation == generation(/*value*/ 1))
    );

    let second = pool.drain();
    assert_eq!(second.requests.len(), 3);
    assert!(
        second
            .requests
            .iter()
            .all(|r| r.feature_generation == generation(/*value*/ 2))
    );
    assert!(pool.drain().requests.is_empty());

    // An empty drain and deferred incompatible heads are not dropped.
    assert_eq!(pool.metrics().groups_dequeued, 2);
    assert_eq!(pool.metrics().activations_dequeued, 5);
    assert_eq!(pool.metrics().groups_prepared, 2);
    assert_eq!(pool.metrics().activations_prepared, 5);
    assert_eq!(pool.metrics().groups_drained, 2);
    assert_eq!(pool.metrics().activations_drained, 5);
    assert_eq!(pool.metrics().groups_committed, 0);
    assert_eq!(pool.metrics().activations_committed, 0);
    assert_eq!(pool.metrics().dropped_requests, 0);
}

#[test]
fn shared_worker_prioritizes_deferred_generation_after_a_full_batch() {
    let mut pool =
        SharedWorkerPoolV1::new(/*maximum_queue*/ 16, /*maximum_batch*/ 2).fixture_value("pool");
    let mut minority = request(/*index*/ 2, "scope:b");
    minority.feature_generation = generation(/*value*/ 2);
    pool.submit(request(/*index*/ 1, "scope:a"))
        .fixture_value("first scope");
    pool.submit(minority).fixture_value("deferred scope");
    pool.submit(request(/*index*/ 3, "scope:c"))
        .fixture_value("third scope");
    for (index, scope) in [
        (4, "scope:a"),
        (5, "scope:c"),
        (6, "scope:a"),
        (7, "scope:c"),
    ] {
        pool.submit(request(index, scope))
            .fixture_value("compatible backlog");
    }
    let first = pool.drain();
    assert_eq!(first.requests.len(), 2);
    assert!(
        first
            .requests
            .iter()
            .all(|r| r.feature_generation == generation(/*value*/ 1))
    );
    let next = pool.drain();
    assert_eq!(next.requests.len(), 1);
    assert_eq!(next.requests[0].request_id.as_str(), "request:2");
    assert_eq!(next.requests[0].feature_generation, generation(/*value*/ 2));
    assert_eq!(pool.drain().requests.len(), 2);
    assert_eq!(pool.drain().requests.len(), 2);
    assert!(pool.drain().requests.is_empty());
    assert_eq!(pool.metrics().activations_prepared, 7);
    assert_eq!(pool.metrics().activations_drained, 7);
    assert_eq!(pool.metrics().groups_committed, 0);
    assert_eq!(pool.metrics().activations_committed, 0);
    assert_eq!(pool.metrics().dropped_requests, 0);
}

#[test]
fn retired_model_and_cell_eviction_are_idempotent() {
    let old_model = digest("old-model");
    let new_model = digest("new-model");
    let old_key = CompatibleModelKeyV1 {
        model_digest: old_model,
        encoder_digest: digest("encoder"),
        output_width: 8,
    };
    let other_shape = CompatibleModelKeyV1 {
        model_digest: old_model,
        encoder_digest: digest("encoder"),
        output_width: 16,
    };
    let new_key = CompatibleModelKeyV1 {
        model_digest: new_model,
        encoder_digest: digest("encoder"),
        output_width: 8,
    };
    let mut index = CompatibleModelIndexV1::default();
    index
        .register(old_key.clone(), id("cell:a"))
        .fixture_value("old cell");
    index
        .register(old_key.clone(), id("cell:b"))
        .fixture_value("other cell");
    index
        .register(other_shape.clone(), id("cell:c"))
        .fixture_value("other shape");
    index
        .register(new_key.clone(), id("cell:d"))
        .fixture_value("new model");
    assert_eq!(index.entry_count, 4);

    assert!(index.unregister(&old_key, &id("cell:a")));
    assert!(!index.unregister(&old_key, &id("cell:a")));
    assert_eq!(index.lookup(&old_key), vec![id("cell:b")]);
    assert_eq!(index.entry_count, 3);

    assert_eq!(index.invalidate_model(old_model), 2);
    assert_eq!(index.invalidate_model(old_model), 0);
    assert!(index.lookup(&old_key).is_empty());
    assert!(index.lookup(&other_shape).is_empty());
    assert_eq!(index.lookup(&new_key), vec![id("cell:d")]);
    assert_eq!(index.entry_count, 1);
    assert_eq!(index.entries.len(), 1);

    for row in 1..MAX_INDEX_ENTRIES {
        index
            .register(new_key.clone(), id(&format!("capacity:{row}")))
            .fixture_value("fill the model index");
    }
    index
        .register(new_key.clone(), id("cell:d"))
        .fixture_value("a duplicate never consumes another slot");
    assert_eq!(
        index.register(old_key.clone(), id("new:cell")),
        Err(CellWorkerError::IndexCapacity),
    );
    assert!(index.unregister(&new_key, &id("cell:d")));
    index
        .register(old_key, id("new:cell"))
        .fixture_value("reuse freed slot");
    assert_eq!(index.invalidate_model(new_model), MAX_INDEX_ENTRIES - 1);
    assert_eq!(index.entry_count, 1);
}

#[path = "cell_worker_original_owner_tests.rs"]
mod original_owners;

#[path = "cell_worker_source_family_tests.rs"]
mod source_families;
