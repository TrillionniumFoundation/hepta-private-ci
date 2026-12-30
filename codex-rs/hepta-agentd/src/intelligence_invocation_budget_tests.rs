use super::*;
use std::future::Future;
use std::future::poll_fn;
use std::sync::mpsc;
use std::task::Poll;

fn reserve(
    runner: &AgentdIntelligenceProductRunnerV1,
    record: &RunStartRecordV1,
) -> Result<AgentdInvocationBudgetV1, AgentdIntelligenceProductError> {
    AgentdInvocationBudgetV1::reserve_published(runner, record, AgentdInvocationStartV1::capture()?)
}

use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use ed25519_dalek::SigningKey;

struct ReleaseOnDrop(Option<mpsc::SyncSender<()>>);

impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        if let Some(sender) = self.0.take() {
            let _ = sender.send(());
        }
    }
}

fn fixture() -> (tempfile::TempDir, AgentdIntelligenceProductRunnerV1, RunStartRecordV1) {
    let root = tempfile::tempdir().expect("private authority root");
    let signing = SigningKey::from_bytes(&[19; 32]);
    let runner = AgentdIntelligenceProductRunnerV1::new(
        root.path().join("unprovisioned.json"),
        crate::IntelligenceAuthorityVerifierV1 {
            signer_id: "budget-test-host".to_string(),
            verifying_key: signing.verifying_key().to_bytes(),
        },
    ).expect("bounded runner");
    let mut record = crate::objective_runtime::test_run_start_record(
        "run:budget-test",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let now = super::super::wall_clock_ms().expect("clock");
    record.admission.deadline_unix_micros = (now + 30_000) * 1_000;
    record.authentication.expires_at_ms = now + 20_000;
    (root, runner, record)
}

#[tokio::test]
async fn real_budget_expiry_after_start_closes_an_independently_live_coordinator_run() {
    let (_root, runner, record) = fixture();
    let mut budget = reserve(&runner, &record).unwrap();
    budget.cap_total(50_000).unwrap();
    let start_ms = super::super::wall_clock_ms().unwrap();
    // This focused boundary fixture deliberately keeps the coordinator's wall
    // deadline later than the budget. It is not a prepared production run.
    let mut coordinator = crate::AgentRunCoordinator::compose_runtime(crate::RuntimeComposition {
        agent_id: "agent.budget-cleanup".to_string(),
        supervisor_generation: 1,
        agentd_generation: 1,
        configuration_digest: "1".repeat(64),
        ports_digest: "2".repeat(64),
        max_active_runs: 1,
    }).unwrap();
    let admitted = coordinator.start_run(start_ms, crate::RunSnapshot {
        run_id: "run.budget-cleanup".to_string(),
        request_digest: "3".repeat(64),
        objective_digest: "4".repeat(64),
        body_digest: "5".repeat(64),
        artifact_set_digest: "6".repeat(64),
        authority_epoch: 1,
        generation: 1,
        fence_digest: "7".repeat(64),
        deadline_ms: record.authentication.expires_at_ms,
    }).unwrap();
    budget.require_live().expect("new run was created while budget was live");
    tokio::time::sleep_until(tokio::time::Instant::from_std(budget.deadline() + Duration::from_millis(1))).await;
    let error = budget.require_live().expect_err("original real budget elapsed");
    assert!(matches!(error, AgentdIntelligenceProductError::TimedOut));
    assert!(super::super::wall_clock_ms().unwrap() < admitted.deadline_ms);
    let failure = coordinator.complete_context_admission(start_ms, &admitted, Err(error)).unwrap_err();
    assert!(matches!(failure.source, AgentdIntelligenceProductError::TimedOut));
    assert_eq!(failure.cleanup, None);
    let closed = crate::RunReceipt {
        revision: 2,
        phase: crate::RunPhase::Cancelled,
        cancel_reason: Some("canonical_context_admission_failed".to_string()),
        terminal_observed: true,
        ..admitted
    };
    assert_eq!(coordinator.run(&closed.run_id), Some(closed.clone()));
    assert_eq!(coordinator.active_run_count(), 0);
    assert_eq!(coordinator.mark_dispatched(start_ms, &closed.run_id, closed.revision), Err(crate::AgentRunError::ContextRequired));
}

#[tokio::test]
async fn published_budget_caps_both_signed_limits_and_never_restarts_elapsed_time() {
    let (_root, runner, mut record) = fixture();
    let mut budget = reserve(&runner, &record).unwrap();
    assert_eq!(budget.runtime_deadline_ms().unwrap(), record.authentication.expires_at_ms);
    let original = budget.started.monotonic;
    tokio::time::sleep(Duration::from_millis(5)).await;
    budget.cap_total(50_000).unwrap();
    assert_eq!(budget.deadline(), original + Duration::from_micros(50_000));
    tokio::time::sleep_until(tokio::time::Instant::from_std(budget.deadline())).await;
    assert!(matches!(budget.require_live(), Err(AgentdIntelligenceProductError::TimedOut)));
    drop(budget);
    record.admission.deadline_unix_micros = (super::super::wall_clock_ms().unwrap() + 10_000) * 1_000;
    let budget = reserve(&runner, &record).unwrap();
    assert_eq!(budget.runtime_deadline_ms().unwrap(), record.admission.deadline_unix_micros / 1_000);
    drop(budget);
    record.authentication.expires_at_ms = u64::MAX;
    let capped = reserve(&runner, &record).expect("earlier durable cutoff needs no overflow");
    assert_eq!(capped.runtime_deadline_ms().unwrap(), record.admission.deadline_unix_micros / 1_000);
}

#[tokio::test]
async fn inherited_budget_reaches_real_owner_checks_without_a_second_permit() {
    let (_root, runner, record) = fixture();
    let invocation = crate::intelligence_product::unprepared_invocation_fixture();
    let budget = reserve(&runner, &record).unwrap();
    let held = Arc::clone(&runner.worker_slots)
        .try_acquire_many_owned(3)
        .expect("occupy every other slot");
    let result = runner.prepare_published_for_run_start(
        &record,
        invocation.request,
        invocation.inputs,
        None,
        budget,
    ).await;
    assert!(matches!(result, Err(AgentdIntelligenceProductError::Canonical(_))));
    assert_eq!(runner.worker_slots.available_permits(), 1);
    drop(held);
    assert_eq!(runner.worker_slots.available_permits(), 4);
}

#[tokio::test]
async fn timed_out_and_dropped_invocation_workers_hold_all_slots_until_actual_completion() {
    let (_root, runner, record) = fixture();
    let mut releases = Vec::new();
    let mut waiting = Vec::new();
    for index in 0..4 {
        let mut budget = reserve(&runner, &record).unwrap();
        budget.cap_total(2_000_000).unwrap();
        let (release_tx, release_rx) = mpsc::sync_channel(1);
        releases.push(ReleaseOnDrop(Some(release_tx)));
        let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
        waiting.push(tokio::spawn(budget.run(move || {
            entered_tx.send(()).expect("observe actual blocking worker");
            release_rx.recv_timeout(Duration::from_secs(5)).expect("release on all test exits");
            index
        })));
        tokio::time::timeout(Duration::from_secs(1), entered_rx).await.unwrap().unwrap();
    }
    let cancelled = waiting.pop().unwrap();
    cancelled.abort();
    assert!(matches!(cancelled.await, Err(error) if error.is_cancelled()));
    for waiter in waiting {
        assert!(matches!(waiter.await.unwrap(), Err(AgentdIntelligenceProductError::TimedOut)));
    }
    assert_eq!(runner.worker_slots.available_permits(), 0);
    assert!(matches!(
        reserve(&runner, &record),
        Err(AgentdIntelligenceProductError::Busy)
    ));
    drop(releases);
    tokio::time::timeout(Duration::from_secs(2), async {
        while runner.worker_slots.available_permits() != 4 {
            tokio::task::yield_now().await;
        }
    }).await.expect("all released workers really finish");
}

#[tokio::test]
async fn expired_completed_work_and_panicking_work_cannot_return_prepared_success() {
    let completed = tokio::task::spawn_blocking(|| 17);
    let observed = completed.abort_handle();
    tokio::time::timeout(Duration::from_secs(2), async {
        while !observed.is_finished() {
            tokio::task::yield_now().await;
        }
    }).await.unwrap();
    assert!(matches!(
        await_owner_work(completed, Instant::now()).await,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    let (_root, runner, record) = fixture();
    let budget = reserve(&runner, &record).unwrap();
    let result = budget.run::<_, ()>(|| panic!("bounded test worker panic")).await;
    assert!(matches!(result, Err(AgentdIntelligenceProductError::WorkerCrashed)));
    assert_eq!(runner.worker_slots.available_permits(), 4);
}

#[tokio::test]
async fn pending_owner_wait_rechecks_deadline_when_completion_and_timer_are_both_ready() {
    let (release_tx, release_rx) = mpsc::sync_channel(1);
    let release = ReleaseOnDrop(Some(release_tx));
    let worker = tokio::task::spawn_blocking(move || {
        release_rx.recv_timeout(Duration::from_secs(5)).expect("test always releases its worker");
        17
    });
    let observed = worker.abort_handle();
    let deadline = Instant::now() + Duration::from_millis(100);
    let mut waiting = Box::pin(await_owner_work(worker, deadline));
    poll_fn(|cx| {
        assert!(matches!(waiting.as_mut().poll(cx), Poll::Pending));
        Poll::Ready(())
    }).await;
    // Do not poll the tested future while the original timer expires and its
    // actual worker finishes. Its entry check has already run exactly once.
    tokio::time::sleep_until(tokio::time::Instant::from_std(deadline)).await;
    drop(release);
    tokio::time::timeout(Duration::from_secs(2), async {
        while !observed.is_finished() {
            tokio::task::yield_now().await;
        }
    }).await.expect("real worker completion");
    poll_fn(|cx| {
        let Poll::Ready(result) = waiting.as_mut().poll(cx) else {
            panic!("both the worker and original timer are ready");
        };
        assert!(matches!(result, Err(AgentdIntelligenceProductError::TimedOut)));
        Poll::Ready(())
    }).await;
}

#[tokio::test]
async fn preparation_time_before_provider_return_is_charged_to_the_original_origin() {
    let (_root, runner, record) = fixture();
    let now = AgentdInvocationStartV1::capture().unwrap();
    // Controlled earlier capture: no wall sleep and no claim of a real host pause.
    let earlier = AgentdInvocationStartV1 {
        monotonic: now.monotonic - Duration::from_secs(2),
        unix_micros: now.unix_micros - 2_000_000,
    };
    let mut budget = AgentdInvocationBudgetV1::reserve_published(&runner, &record, earlier).unwrap();
    assert!(matches!(budget.cap_total(1_000_000), Err(AgentdIntelligenceProductError::TimedOut)));
    drop(budget);
    assert_eq!(runner.worker_slots.available_permits(), 4);
}

#[tokio::test]
async fn provider_factory_and_owner_share_one_slot_without_reacquisition() {
    let (_root, runner, record) = fixture();
    let budget = reserve(&runner, &record).unwrap();
    let held = Arc::clone(&runner.worker_slots).try_acquire_many_owned(3).unwrap();
    let (built, budget) = budget.run(|| 17).await.unwrap();
    assert_eq!(built, 17);
    assert_eq!(runner.worker_slots.available_permits(), 0);
    let (opened, budget) = budget.run(|| 29).await.unwrap();
    assert_eq!(opened, 29);
    let invocation = crate::intelligence_product::unprepared_invocation_fixture();
    let result = runner.prepare_published_for_run_start(
        &record, invocation.request, invocation.inputs, None, budget,
    ).await;
    // The original authority owner remains absent. Reaching its rejection, as
    // opposed to Busy, proves the same permit crossed both preceding workers.
    assert!(matches!(result, Err(AgentdIntelligenceProductError::Canonical(_))));
    assert_eq!(runner.worker_slots.available_permits(), 1);
    drop(held);
    assert_eq!(runner.worker_slots.available_permits(), 4);
}
