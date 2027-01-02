//! Original encoder-isolation and bounded scope-retirement regressions.
use pretty_assertions::assert_eq;

use super::*;

#[test]
fn feature_batch_rejects_mixed_encoder_artifacts_even_in_one_generation() {
    let first = snapshot();
    let second = fixture_snapshot(
        generation(/*value*/ 1),
        digest("different-encoder"),
        "src:123",
        vec![1, 2, 3],
    )
    .fixture_value("second snapshot");
    assert_eq!(
        FeatureBatchV1::new(vec![first, second]),
        Err(CellBatchError::EncoderMismatch)
    );
}

#[test]
fn drained_scopes_do_not_accumulate_across_request_churn() {
    // One outstanding request is sufficient to generate unbounded metadata
    // without eager removal of empty per-scope lanes.
    let mut queue = FairCellQueueV1::new(/*maximum_items*/ 1).fixture_value("bounded queue");
    for index in 0..4096 {
        let scope = id(&format!("scope:{index}"));
        queue
            .push(QueuedCellRequestV1 {
                request_id: id(&format!("request:{index}")),
                cell_id: id("cell:worker"),
                scope_id: scope.clone(),
                feature_generation: generation(/*value*/ 1),
            })
            .fixture_value("enqueue unique scope");
        assert_eq!(queue.queues.len(), 1);
        let batch = queue.drain_batch(/*maximum*/ 1);
        assert_eq!(batch.len(), 1);
        assert_eq!(batch[0].scope_id, scope);
        assert!(queue.is_empty());
        assert!(queue.queues.is_empty(), "drained scope must be retired");
        assert!(queue.ready_scopes.is_empty());
        assert!(queue.request_ids.is_empty());
    }
}

#[test]
fn draining_one_scope_keeps_other_scope_round_robin_ready() {
    let mut queue = FairCellQueueV1::new(/*maximum_items*/ 3).fixture_value("bounded queue");
    for (index, scope) in [(1, "scope:a"), (2, "scope:b"), (3, "scope:b")] {
        queue
            .push(QueuedCellRequestV1 {
                request_id: id(&format!("request:{index}")),
                cell_id: id("cell:worker"),
                scope_id: id(scope),
                feature_generation: generation(/*value*/ 1),
            })
            .fixture_value("enqueue");
    }
    assert_eq!(queue.drain_batch(/*maximum*/ 1)[0].scope_id, id("scope:a"));
    assert!(!queue.queues.contains_key(&id("scope:a")));
    assert_eq!(queue.queues.len(), 1);
    assert_eq!(queue.drain_batch(/*maximum*/ 2).len(), 2);
    assert!(queue.queues.is_empty());
    assert!(queue.ready_scopes.is_empty());
}

#[test]
fn transient_scopes_are_reclaimed_after_drain() {
    let mut queue = FairCellQueueV1::new(/*maximum_items*/ 2).fixture_value("queue");
    for index in 0..4_096 {
        let scope = id(&format!("scope:transient:{index}"));
        queue
            .push(QueuedCellRequestV1 {
                request_id: id(&format!("request:transient:{index}")),
                cell_id: id("cell:transient"),
                scope_id: scope.clone(),
                feature_generation: generation(/*value*/ 1),
            })
            .fixture_value("enqueue transient scope");
        let drained = queue.drain_batch(/*maximum*/ 1);
        assert_eq!(drained.len(), 1);
        assert_eq!(drained[0].scope_id, scope);
        assert!(queue.is_empty());
        assert!(
            queue.queues.is_empty(),
            "processed scope must not retain an empty queue"
        );
        assert!(queue.ready_scopes.is_empty());
        assert!(queue.request_ids.is_empty());
    }
}

#[test]
fn partially_drained_scopes_preserve_round_robin_and_reclaim_on_completion() {
    let mut queue = FairCellQueueV1::new(/*maximum_items*/ 3).fixture_value("queue");
    for (number, scope) in [(1, "scope:a"), (2, "scope:a"), (3, "scope:b")] {
        queue
            .push(QueuedCellRequestV1 {
                request_id: id(&format!("request:{number}")),
                cell_id: id("cell:shared"),
                scope_id: id(scope),
                feature_generation: generation(/*value*/ 1),
            })
            .fixture_value("enqueue scope");
    }
    let first = queue.drain_batch(/*maximum*/ 2);
    assert_eq!(
        first
            .iter()
            .map(|request| request.scope_id.as_str())
            .collect::<Vec<_>>(),
        vec!["scope:a", "scope:b"]
    );
    assert_eq!(queue.queues.len(), 1);
    assert!(queue.queues.contains_key(&id("scope:a")));
    assert_eq!(queue.len(), 1);
    let last = queue.drain_batch(/*maximum*/ 2);
    assert_eq!(last.len(), 1);
    assert_eq!(last[0].request_id, id("request:2"));
    assert!(queue.queues.is_empty());
    assert!(queue.ready_scopes.is_empty());
    assert!(queue.request_ids.is_empty());
}
