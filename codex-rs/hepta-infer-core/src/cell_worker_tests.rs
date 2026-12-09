use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("valid generation")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn request(index: u64, scope: &str) -> QueuedCellRequestV1 {
    QueuedCellRequestV1 {
        request_id: id(&format!("request:{index}")),
        cell_id: id(&format!("cell:{index}")),
        scope_id: id(scope),
        feature_generation: generation(1),
    }
}

#[test]
fn router_is_deterministic_and_sorted() {
    let router = DeterministicRouterV1::new(vec![id("cell:b"), id("cell:a")]).expect("router");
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
    let router = DeterministicRouterV1::new(cells).expect("bounded router");
    assert_eq!(router.cells().len(), MAX_INDEX_ENTRIES);
    assert_eq!(
        DeterministicRouterV1::new(vec![id("cell:one"), id("cell:one")])
            .expect("small duplicate set")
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
    let snapshot = ImmutableFeatureSnapshotV1::encode(generation(2), digest("encoder"), b"input")
        .expect("snapshot");
    let key = FeatureCacheKeyV1 {
        scope_id: id("scope:a"),
        encoder_digest: snapshot.encoder_digest(),
        input_digest: snapshot.input_digest(),
    };
    let mut cache = FeatureCacheV1::default();
    cache.insert(key.clone().scope_id, snapshot).expect("cache");
    assert!(cache.get(&key, generation(1)).is_none());
    assert!(cache.get(&key, generation(2)).is_some());
    cache.invalidate_generation(generation(2));
    assert_eq!(cache.len(), 1);
    cache.invalidate_generation(generation(1));
    assert_eq!(cache.len(), 0);
}

#[test]
fn compatible_model_index_is_stable() {
    let key = CompatibleModelKeyV1 {
        model_digest: digest("model"),
        encoder_digest: digest("encoder"),
        output_width: 8,
    };
    let mut index = CompatibleModelIndexV1::default();
    index.register(key.clone(), id("cell:b")).expect("register");
    index.register(key.clone(), id("cell:a")).expect("register");
    assert_eq!(index.lookup(&key), vec![id("cell:a"), id("cell:b")]);
}

#[test]
fn shared_pool_reports_group_and_drop_metrics() {
    let mut pool = SharedWorkerPoolV1::new(1, 1).expect("pool");
    pool.submit(request(1, "scope:a")).expect("submit");
    assert_eq!(
        pool.submit(request(2, "scope:b")),
        Err(CellWorkerError::Queue(CellBatchError::QueueFull))
    );
    let batch = pool.drain();
    assert_eq!(batch.requests.len(), 1);
    assert_eq!(pool.metrics().groups_committed, 1);
    assert_eq!(pool.metrics().activations_committed, 1);
    assert_eq!(pool.metrics().dropped_requests, 1);
}

fn committed_batch(requests: Vec<QueuedCellRequestV1>) -> SharedWorkerBatchV1 {
    let mut pool =
        SharedWorkerPoolV1::new(/*maximum_queue*/ 16, /*maximum_batch*/ 16).expect("worker pool");
    for request in requests {
        pool.submit(request).expect("submit");
    }
    pool.drain()
}

#[test]
fn batch_digest_separates_identity_field_boundaries() {
    let first = QueuedCellRequestV1 {
        request_id: id("a"),
        cell_id: id("cell"),
        scope_id: id("bc"),
        feature_generation: generation(1),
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
        feature_generation: generation(1),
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
    let first = request(1, "scope:a");
    let baseline = committed_batch(vec![first.clone()]);
    let mut changed_request = first.clone();
    changed_request.request_id = id("other-request");
    let mut changed_cell = first.clone();
    changed_cell.cell_id = id("other-cell");
    let mut changed_scope = first.clone();
    changed_scope.scope_id = id("other-scope");
    let mut changed_generation = first.clone();
    changed_generation.feature_generation = generation(2);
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
    let second = request(2, "scope:a");
    let ordered = committed_batch(vec![first.clone(), second.clone()]);
    let reversed = committed_batch(vec![second, first]);
    assert_ne!(ordered.group_digest, reversed.group_digest);
    assert_ne!(baseline.group_digest, ordered.group_digest);
    assert_ne!(committed_batch(vec![]).group_digest, baseline.group_digest);
}
