use pretty_assertions::assert_eq;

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

fn fixture_snapshot(
    generation: Generation,
    encoder_digest: Digest32,
    source_input: &str,
    features: Vec<i64>,
) -> Result<ImmutableFeatureSnapshotV1, CellBatchError> {
    ImmutableFeatureSnapshotV1::new_for_input(
        generation,
        encoder_digest,
        digest(source_input),
        features,
    )
}

fn snapshot() -> ImmutableFeatureSnapshotV1 {
    fixture_snapshot(
        generation(/*value*/ 1),
        digest("encoder"),
        "src:123",
        vec![1, 2, 3],
    )
    .expect("snapshot")
}

#[test]
fn zero_delta_preserves_the_no_update_baseline() {
    let head = CellAdapterHeadV1::new(
        id("cell:a"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![2, 3, 5],
        /*bias*/ 7,
    )
    .expect("head");
    let successor = head.with_delta(&[0, 0, 0]).expect("zero delta");
    assert_eq!(head.activate(&snapshot()), successor.activate(&snapshot()));
}

#[test]
fn shared_snapshot_is_reused_by_multiple_heads() {
    let snapshot = snapshot();
    let first = CellAdapterHeadV1::new(
        id("cell:a"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![1, 1, 1],
        /*bias*/ 0,
    )
    .expect("head");
    let second = CellAdapterHeadV1::new(
        id("cell:b"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![1, 1, 1],
        /*bias*/ 0,
    )
    .expect("head");
    assert_eq!(
        first
            .activate(&snapshot)
            .expect("activation")
            .feature_generation,
        generation(/*value*/ 1)
    );
    assert_eq!(
        second
            .activate(&snapshot)
            .expect("activation")
            .feature_generation,
        generation(/*value*/ 1)
    );
    let stale = fixture_snapshot(
        generation(/*value*/ 2),
        digest("encoder"),
        "src:123",
        vec![1, 2, 3],
    )
    .expect("successor snapshot");
    assert_eq!(
        first.activate(&stale),
        Err(CellBatchError::GenerationMismatch)
    );
}

#[test]
fn feature_and_activation_batches_preserve_generation() {
    let first = snapshot();
    let second = fixture_snapshot(
        generation(/*value*/ 1),
        digest("encoder"),
        "src:321",
        vec![3, 2, 1],
    )
    .expect("snapshot");
    let batch = FeatureBatchV1::new(vec![first, second]).expect("feature batch");
    let head = CellAdapterHeadV1::new(
        id("cell:a"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![1, 1, 1],
        /*bias*/ 0,
    )
    .expect("head");
    let activations = head.activate_batch(&batch).expect("activation batch");
    assert_eq!(activations.feature_generation, generation(/*value*/ 1));
    assert_eq!(activations.activations.len(), 2);
    assert_eq!(FeatureBatchV1::new(vec![]), Err(CellBatchError::EmptyBatch));
}

#[test]
fn state_migration_is_exact_successor_only() {
    let state = CellStateV1 {
        cell_id: id("cell:a"),
        generation: generation(/*value*/ 1),
        hidden_state_digest: digest("state"),
    };
    assert_eq!(
        state
            .migrate_to(generation(/*value*/ 2))
            .expect("successor"),
        CellStateV1 {
            cell_id: id("cell:a"),
            generation: generation(/*value*/ 2),
            hidden_state_digest: digest("state"),
        }
    );
    assert_eq!(
        state.migrate_to(generation(/*value*/ 3)),
        Err(CellBatchError::GenerationNotSuccessor)
    );
}

#[test]
fn queue_is_bounded_and_round_robin_fair() {
    let mut queue = FairCellQueueV1::new(/*maximum_items*/ 3).expect("queue");
    for (index, scope) in [(1, "scope:a"), (2, "scope:a"), (3, "scope:b")] {
        queue
            .push(QueuedCellRequestV1 {
                request_id: id(&format!("request:{index}")),
                cell_id: id(&format!("cell:{index}")),
                scope_id: id(scope),
                feature_generation: generation(/*value*/ 1),
            })
            .expect("enqueue");
    }
    assert_eq!(
        queue.push(QueuedCellRequestV1 {
            request_id: id("request:4"),
            cell_id: id("cell:4"),
            scope_id: id("scope:a"),
            feature_generation: generation(/*value*/ 1),
        }),
        Err(CellBatchError::QueueFull)
    );
    let first = queue.drain_batch(/*maximum*/ 2);
    assert_eq!(first[0].scope_id, id("scope:a"));
    assert_eq!(first[1].scope_id, id("scope:b"));
    assert_eq!(queue.len(), 1);
}

#[test]
fn queue_releases_idle_scope_metadata_and_reuses_retired_scopes() {
    let mut queue = FairCellQueueV1::new(/*maximum_items*/ 2).expect("queue");
    for index in 0..64 {
        let request = QueuedCellRequestV1 {
            request_id: id(&format!("request:{index}")),
            cell_id: id("cell"),
            scope_id: id(&format!("scope:{index}")),
            feature_generation: generation(/*value*/ 1),
        };
        queue.push(request.clone()).expect("enqueue");
        assert_eq!(queue.drain_batch(/*maximum*/ 1), vec![request]);
    }
    assert!(queue.is_empty());
    assert!(queue.queues.is_empty(), "idle scopes must not accumulate");
    assert!(queue.ready_scopes.is_empty());
    assert!(queue.request_ids.is_empty());

    for scope in ["scope:0", "scope:1"] {
        queue
            .push(QueuedCellRequestV1 {
                request_id: id(scope),
                cell_id: id("cell"),
                scope_id: id(scope),
                feature_generation: generation(/*value*/ 2),
            })
            .expect("reuse retired scope");
    }
    let first = queue.drain_batch(/*maximum*/ 1);
    assert_eq!(first[0].scope_id, id("scope:0"));
    assert_eq!(queue.queues.len(), 1);
    let second = queue.drain_batch(/*maximum*/ 1);
    assert_eq!(second[0].scope_id, id("scope:1"));
    assert!(queue.queues.is_empty());
}

#[path = "cell_batch_original_owner_tests.rs"]
mod original_owners;

#[path = "cell_batch_source_family_tests.rs"]
mod source_families;
