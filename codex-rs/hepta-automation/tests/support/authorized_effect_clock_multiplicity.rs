//! A second unfinished effect must not consume a grant or disturb the first owner.
#![allow(
    clippy::expect_used,
    reason = "actual original-owner single unfinished effect fixture"
)]

use codex_hepta_automation::AuthorizedEffectOutcome;
use codex_hepta_automation::AuthorizedEffectProviderReceipt;
use codex_hepta_automation::AuthorizedEffectRecovery;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowStepState;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::sync::Notify;
use tokio::sync::oneshot;

use super::super::EFFECT_PAYLOAD;
use super::super::Fixture;
use super::super::binding;
use super::super::fence;
use super::super::intent;
use super::driver::FileDriver;
use super::driver::activate;
use super::driver::queued_store;
use super::fixture::Clock;
use super::fixture::Security;
use super::fixture::signed_grant;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn effect_clock_second_unfinished_effect_keeps_original_fence_and_receipt() {
    let fixture = Fixture::new();
    let first = intent();
    let mut second = first.clone();
    second.attempt = 2;
    let store = queued_store(&fixture, &first.run_id).await;
    let observer = AutomationStore::open(&fixture.layout)
        .await
        .expect("second owner connection");
    let clock = Clock::new(/*now*/ 1_000);
    let security = Security::new(
        binding(&first),
        "multiple-first",
        clock,
        /*expiry*/ 5_000,
    );
    let second_grant = signed_grant(binding(&second), "multiple-second", /*expiry*/ 5_000);
    let authority = security.authority.clone();
    let task_authority = authority.clone();
    let first_grant = security.signed.clone();
    let path_a = fixture._temp.path().join("actual-effect-a");
    let path_b = fixture._temp.path().join("actual-effect-b");
    let mut driver_a = FileDriver::new(path_a.clone());
    let mut driver_b = FileDriver::new(path_b.clone());
    let calls_a = driver_a.calls.clone();
    let calls_b = driver_b.calls.clone();
    let entered_a = Arc::new(Notify::new());
    let release_a = Arc::new(Notify::new());
    driver_a.pause = Some((entered_a.clone(), release_a.clone()));
    let first_task = first.clone();
    let second_task = second.clone();
    let (ready_sender, ready) = oneshot::channel();
    let (start_second, second_start) = oneshot::channel();
    let (second_done_sender, second_done) = oneshot::channel();
    let running = tokio::spawn(async move {
        let owner = fence();
        let claim = store
            .claim_taskflow_run_with_authority_clock(
                &task_authority,
                &first_task.run_id,
                &owner,
                /*lease_duration_ms*/ 100,
            )
            .await
            .expect("one original typed lease");
        activate(&store, &claim, &first_task).await;
        let digest = second_task.digest().expect("second exact intent");
        store
            .prepare_taskflow_step(
                &second_task.run_id,
                &second_task.step_id,
                second_task.attempt,
                &owner,
                &digest,
                &second_task.payload_digest,
                "second-prepare",
                /*now_ms*/ 1_000,
            )
            .await
            .expect("second intent");
        store
            .claim_taskflow_step(
                &second_task.run_id,
                &second_task.step_id,
                second_task.attempt,
                &owner,
                &digest,
                &second_task.payload_digest,
                "second-claim",
                /*now_ms*/ 1_000,
            )
            .await
            .expect("second step");
        ready_sender.send(()).expect("controller ready");
        let first_binding = binding(&first_task);
        let second_binding = binding(&second_task);
        tokio::join!(
            claim.execute_authorized_effect_async(
                &mut driver_a,
                &first_task,
                EFFECT_PAYLOAD,
                &first_grant,
                &first_binding,
                "record-first",
            ),
            async {
                second_start.await.expect("first effect already admitted");
                let result = claim
                    .execute_authorized_effect_async(
                        &mut driver_b,
                        &second_task,
                        EFFECT_PAYLOAD,
                        &second_grant,
                        &second_binding,
                        "record-second",
                    )
                    .await;
                second_done_sender
                    .send(())
                    .expect("second admission resolved");
                result
            },
        )
    });
    ready.await.expect("both original steps prepared");
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), entered_a.notified())
        .await
        .expect("first physical entry");
    let admitted = observer
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("first original attempt");
    assert_eq!(admitted.len(), 1);
    let owned = observer
        .taskflow_run(&first.run_id)
        .await
        .expect("original run")
        .expect("present");
    assert_eq!(owned.state, TaskFlowRunState::Running);
    assert_eq!(
        owned.fencing_token.as_deref(),
        Some(fence().fencing_token.as_str())
    );
    start_second.send(()).expect("attempt the second admission");
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), second_done)
        .await
        .expect("second admission resolves")
        .expect("second admission notification");
    assert_eq!(calls_a.load(Ordering::SeqCst), 1);
    assert_eq!(calls_b.load(Ordering::SeqCst), 0);
    assert!(!path_b.exists());
    assert_eq!(
        observer
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("only the original attempt remains"),
        admitted
    );
    assert_eq!(
        observer
            .taskflow_run(&first.run_id)
            .await
            .expect("retained original run")
            .expect("present"),
        owned
    );
    assert!(
        observer
            .authorized_taskflow_effect_attempt(&second.run_id, &second.step_id, second.attempt)
            .await
            .expect("second admission had no durable effect")
            .is_none()
    );
    assert_eq!(
        observer
            .read_taskflow_step(&second.run_id, &second.step_id, second.attempt, &fence())
            .await
            .expect("uncontacted second step")
            .expect("step")
            .state,
        TaskFlowStepState::Claimed
    );
    assert_eq!(
        authority
            .capacity()
            .expect("second grant was not consumed")
            .used_nonces,
        1
    );
    release_a.notify_one();
    let (result_a, result_b) = tokio::time::timeout(Duration::from_secs(/*secs*/ 3), running)
        .await
        .expect("both owner operations return")
        .expect("task");
    result_a.expect("first original indeterminate receipt");
    assert!(result_b.is_err());
    let retained = observer
        .taskflow_run(&first.run_id)
        .await
        .expect("recoverable run")
        .expect("present");
    assert_eq!(retained.state, TaskFlowRunState::Indeterminate);
    assert_eq!(
        retained.fencing_token.as_deref(),
        Some(fence().fencing_token.as_str())
    );
    observer
        .recover_authorized_taskflow_effect(
            &first.run_id,
            &first.step_id,
            first.attempt,
            &fence(),
            AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                provider_ack: None,
                outcome: AuthorizedEffectOutcome::Succeeded,
                receipt_digest: Sha256Digest::for_bytes(EFFECT_PAYLOAD),
            }),
            /*observed_at_ms*/ 1_000,
        )
        .await
        .expect("the sole entered effect may settle from its provider evidence");
    assert_eq!(
        observer
            .taskflow_run(&first.run_id)
            .await
            .expect("settled original run")
            .expect("present")
            .state,
        TaskFlowRunState::Succeeded
    );
    assert_eq!(
        observer
            .read_taskflow_step(&first.run_id, &first.step_id, first.attempt, &fence())
            .await
            .expect("retained terminal receipt")
            .expect("step")
            .state,
        TaskFlowStepState::Reconciled
    );
    assert_eq!(
        std::fs::read(path_a).expect("first original effect"),
        EFFECT_PAYLOAD
    );
    assert!(!path_b.exists());
    assert_eq!(calls_a.load(Ordering::SeqCst), 1);
    assert_eq!(calls_b.load(Ordering::SeqCst), 0);
    assert_eq!(
        authority
            .capacity()
            .expect("one consumed grant, no retries")
            .used_nonces,
        1
    );
}
