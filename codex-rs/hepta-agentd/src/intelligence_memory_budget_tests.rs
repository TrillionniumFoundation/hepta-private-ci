//! Blocking-read scheduling tests, not model selection or CURRENT qualification.

use super::*;

use std::sync::Arc;

use pretty_assertions::assert_eq;

#[tokio::test(flavor = "current_thread")]
async fn canonical_final_memory_read_is_bounded_without_blocking_async_host() {
    let (mut value, trust) = signed::signed_fixture();
    value.request.budget = CanonicalBudgetV1 {
        total_micros: 7_000_000,
        objective_micros: 1_000_000,
        utility_micros: 1_000_000,
        neural_micros: 1_000_000,
        prompt_micros: 1_000_000,
        intuition_micros: 1_000_000,
        context_micros: 1_000_000,
        evaluation_micros: 1_000_000,
    };
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut owner) = ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let input = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let output = owner
        .tick_for_canonical(&value.request, input)
        .expect("real model tick");
    assert!(!output.tick.abstain);
    let before = files.snapshot();
    let temp = tempfile::tempdir().expect("authority directory");
    let authority = temp.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = Arc::new(
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
            .expect("runner")
            .with_evaluation_trust(trust)
            .expect("qualification evaluator trust"),
    );
    let inputs = memory_inputs(
        value.inputs,
        owner.canonical_source(),
        output.tick.checkpoint_after,
    );
    let composition = product_test_coordinator().composition().clone();
    let mut blocked = files.block_second_read();
    let worker_runner = Arc::clone(&runner);
    let host_thread = std::thread::current().id();
    let preparation = tokio::spawn(async move {
        worker_runner
            .prepare_memory_for_composition(&composition, value.request, inputs)
            .await
    });
    let read_thread = timeout(
        Duration::from_secs(5),
        blocked.entered.take().expect("one entry observation"),
    )
    .await
    .expect("actual final witness read reached")
    .expect("read thread observed");
    assert_ne!(
        read_thread, host_thread,
        "final synchronous I/O is off the async host"
    );
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    let result = timeout(Duration::from_secs(10), preparation)
        .await
        .expect("the original total deadline remains effective")
        .expect("preparation task joined");
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    blocked.release();
    timeout(
        Duration::from_secs(3),
        blocked.finished.take().expect("one completion"),
    )
    .await
    .expect("bounded original witness completion")
    .expect("completion observed");
    let permits = timeout(
        Duration::from_secs(3),
        Arc::clone(&runner.worker_slots).acquire_many_owned(MAX_CANONICAL_OWNER_WORKERS as u32),
    )
    .await
    .expect("the real blocking worker eventually releases its permit")
    .expect("semaphore remains open");
    drop(permits);
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
    assert_eq!(
        files.snapshot(),
        before,
        "timeout never appends a model/journal/witness record"
    );
    files.close_probes();
    drop(owner);
}

#[tokio::test(flavor = "current_thread")]
async fn bounded_owner_phases_keep_one_permit_and_do_not_restart_the_deadline() {
    let temp = tempfile::tempdir().expect("private root");
    let runner = AgentdIntelligenceProductRunnerV1::new(
        temp.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("runner");
    let deadline = tokio::time::Instant::now() + Duration::from_secs(5);
    let worker = runner
        .spawn_owner_work(|permit| (7_u32, permit))
        .expect("first phase");
    let (value, permit) = AgentdIntelligenceProductRunnerV1::await_owner_work(deadline, worker)
        .await
        .expect("first phase completes within the request deadline");
    assert_eq!(value, 7);
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    // This models elapsed request work between the two bounded phases. The
    // completed second result must not win over the same, expired deadline.
    tokio::time::sleep_until(deadline).await;
    let worker = tokio::task::spawn_blocking(move || {
        let _permit = permit;
        11_u32
    });
    let result = AgentdIntelligenceProductRunnerV1::await_owner_work(deadline, worker).await;
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    let permits = timeout(
        Duration::from_secs(3),
        Arc::clone(&runner.worker_slots).acquire_many_owned(MAX_CANONICAL_OWNER_WORKERS as u32),
    )
    .await
    .expect("all bounded phases finish")
    .expect("open semaphore");
    drop(permits);
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}
