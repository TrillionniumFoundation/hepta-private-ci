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

fn snapshot() -> ImmutableFeatureSnapshotV1 {
    ImmutableFeatureSnapshotV1::new(generation(1), digest("encoder"), vec![1, 2, 3])
        .fixture_value("snapshot")
}

#[test]
fn zero_delta_preserves_the_no_update_baseline() {
    let head = CellAdapterHeadV1::new(id("cell:a"), id("organ:a"), generation(1), vec![2, 3, 5], 7)
        .fixture_value("head");
    let successor = head.with_delta(&[0, 0, 0]).fixture_value("zero delta");
    assert_eq!(head.activate(&snapshot()), successor.activate(&snapshot()));
}

#[test]
fn shared_snapshot_is_reused_by_multiple_heads() {
    let snapshot = snapshot();
    let first =
        CellAdapterHeadV1::new(id("cell:a"), id("organ:a"), generation(1), vec![1, 1, 1], 0)
            .fixture_value("head");
    let second =
        CellAdapterHeadV1::new(id("cell:b"), id("organ:a"), generation(1), vec![1, 1, 1], 0)
            .fixture_value("head");
    assert_eq!(
        first
            .activate(&snapshot)
            .fixture_value("activation")
            .feature_generation,
        generation(1)
    );
    assert_eq!(
        second
            .activate(&snapshot)
            .fixture_value("activation")
            .feature_generation,
        generation(1)
    );
    let stale = ImmutableFeatureSnapshotV1::new(generation(2), digest("encoder"), vec![1, 2, 3])
        .fixture_value("successor snapshot");
    assert_eq!(
        first.activate(&stale),
        Err(CellBatchError::GenerationMismatch)
    );
}

#[test]
fn feature_and_activation_batches_preserve_generation() {
    let first = snapshot();
    let second = ImmutableFeatureSnapshotV1::new(generation(1), digest("encoder"), vec![3, 2, 1])
        .fixture_value("snapshot");
    let batch = FeatureBatchV1::new(vec![first, second]).fixture_value("feature batch");
    let head = CellAdapterHeadV1::new(id("cell:a"), id("organ:a"), generation(1), vec![1, 1, 1], 0)
        .fixture_value("head");
    let activations = head
        .activate_batch(&batch)
        .fixture_value("activation batch");
    assert_eq!(activations.feature_generation, generation(1));
    assert_eq!(activations.activations.len(), 2);
    assert_eq!(FeatureBatchV1::new(vec![]), Err(CellBatchError::EmptyBatch));
}

#[test]
fn state_migration_is_exact_successor_only() {
    let state = CellStateV1 {
        cell_id: id("cell:a"),
        generation: generation(1),
        hidden_state_digest: digest("state"),
    };
    assert_eq!(
        state.migrate_to(generation(2)).fixture_value("successor"),
        CellStateV1 {
            cell_id: id("cell:a"),
            generation: generation(2),
            hidden_state_digest: digest("state"),
        }
    );
    assert_eq!(
        state.migrate_to(generation(3)),
        Err(CellBatchError::GenerationNotSuccessor)
    );
}

#[test]
fn queue_is_bounded_and_round_robin_fair() {
    let mut queue = FairCellQueueV1::new(3).fixture_value("queue");
    for (index, scope) in [(1, "scope:a"), (2, "scope:a"), (3, "scope:b")] {
        queue
            .push(QueuedCellRequestV1 {
                request_id: id(&format!("request:{index}")),
                cell_id: id(&format!("cell:{index}")),
                scope_id: id(scope),
                feature_generation: generation(1),
            })
            .fixture_value("enqueue");
    }
    assert_eq!(
        queue.push(QueuedCellRequestV1 {
            request_id: id("request:4"),
            cell_id: id("cell:4"),
            scope_id: id("scope:a"),
            feature_generation: generation(1),
        }),
        Err(CellBatchError::QueueFull)
    );
    let first = queue.drain_batch(2);
    assert_eq!(first[0].scope_id, id("scope:a"));
    assert_eq!(first[1].scope_id, id("scope:b"));
    assert_eq!(queue.len(), 1);
}

#[test]
fn queue_releases_idle_scope_metadata_and_reuses_retired_scopes() {
    let mut queue = FairCellQueueV1::new(2).fixture_value("queue");
    for index in 0..64 {
        let request = QueuedCellRequestV1 {
            request_id: id(&format!("request:{index}")),
            cell_id: id("cell"),
            scope_id: id(&format!("scope:{index}")),
            feature_generation: generation(1),
        };
        queue.push(request.clone()).fixture_value("enqueue");
        assert_eq!(queue.drain_batch(1), vec![request]);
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
                feature_generation: generation(2),
            })
            .fixture_value("reuse retired scope");
    }
    let first = queue.drain_batch(1);
    assert_eq!(first[0].scope_id, id("scope:0"));
    assert_eq!(queue.queues.len(), 1);
    let second = queue.drain_batch(1);
    assert_eq!(second[0].scope_id, id("scope:1"));
    assert!(queue.queues.is_empty());
}
