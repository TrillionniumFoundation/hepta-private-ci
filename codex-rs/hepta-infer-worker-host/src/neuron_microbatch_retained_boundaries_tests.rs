use super::*;
use pretty_assertions::assert_eq;

#[test]
fn wrong_owner_is_rejected_before_backend_or_metrics() {
    let fixture = Fixture::new();
    let mut worker = make_worker(&fixture);
    let mut backend = ReferenceNeuronBatchBackendV1::default();
    let foreign = NeuronMicrobatchPlanV1::freeze(
        id("other.worker"),
        snapshot(),
        /*deadline_unix_ms*/ 2_000,
        heads(),
    )
    .expect("valid plan owned by another worker");
    let before = (
        backend.batch_invocations,
        worker.metrics.recorded_sequence(),
        worker.metrics.completed_execution_count(),
        worker.attempted.clone(),
        worker.poisoned,
    );

    let rejected = worker.run_reference(
        /*now_unix_ms*/ 1_000,
        &foreign,
        &mut backend,
        NeuronHostResourceSampleV1::default(),
    );

    assert!(matches!(
        rejected,
        Err(NeuronMicrobatchErrorV1::WorkerMismatch)
    ));
    assert_eq!(
        (
            backend.batch_invocations,
            worker.metrics.recorded_sequence(),
            worker.metrics.completed_execution_count(),
            worker.attempted.clone(),
            worker.poisoned,
        ),
        before
    );

    let accepted = worker
        .run_reference(
            /*now_unix_ms*/ 1_000,
            &plan(),
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("owner rejection must not poison a valid plan");
    assert_eq!(
        (backend.batch_invocations, accepted.metric_sequence),
        (1, 1)
    );
}

#[test]
fn empty_head_batch_is_rejected_by_the_current_plan_constructor() {
    let rejected = NeuronMicrobatchPlanV1::freeze(
        id("worker.1"),
        snapshot(),
        /*deadline_unix_ms*/ 2_000,
        Vec::new(),
    );

    assert!(matches!(
        rejected,
        Err(NeuronMicrobatchErrorV1::InvalidPlan)
    ));
}

#[test]
fn oversized_head_batch_is_rejected_and_the_exact_limit_is_accepted() {
    let feature = snapshot();
    let mut too_many = (0..=MAX_BATCH)
        .map(|index| NeuronBatchHeadV1 {
            request_id: id(&format!("retained.request.{index}")),
            reservation_id: id(&format!("retained.reservation.{index}")),
            head_digest: Digest32::of_bytes(&index.to_be_bytes()),
            expected_width: 3,
        })
        .collect::<Vec<_>>();
    let rejected = NeuronMicrobatchPlanV1::freeze(
        id("worker.1"),
        Arc::clone(&feature),
        /*deadline_unix_ms*/ 2_000,
        too_many.clone(),
    );

    assert!(matches!(
        rejected,
        Err(NeuronMicrobatchErrorV1::InvalidPlan)
    ));

    too_many.pop().expect("one head above the batch limit");
    let boundary = NeuronMicrobatchPlanV1::freeze(
        id("worker.1"),
        feature,
        /*deadline_unix_ms*/ 2_000,
        too_many,
    )
    .expect("the exact batch limit remains valid");
    assert_eq!(boundary.size(), MAX_BATCH);
}
