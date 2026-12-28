//! Proven absence may requeue only after the concurrent fresh admission is refused.
#![allow(
    clippy::expect_used,
    reason = "actual original-owner absence race fixture"
)]

use codex_hepta_automation::AsyncAuthorizedEffectDriver;
use codex_hepta_automation::AuthorizedEffectDriverError;
use codex_hepta_automation::AuthorizedEffectFuture;
use codex_hepta_automation::AuthorizedEffectOutcome;
use codex_hepta_automation::AuthorizedEffectProviderReceipt;
use codex_hepta_automation::AuthorizedEffectRecovery;
use codex_hepta_automation::AuthorizedProviderEffectRequest;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowReconcileOutcome;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowStepState;
use codex_hepta_automation::TaskFlowTransition;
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

struct AbsentDriver {
    entered: Arc<Notify>,
    release: Arc<Notify>,
}

impl AsyncAuthorizedEffectDriver for AbsentDriver {
    fn dispatch<'a>(
        &'a mut self,
        _request: AuthorizedProviderEffectRequest<'a>,
    ) -> AuthorizedEffectFuture<'a> {
        Box::pin(async move {
            self.entered.notify_one();
            self.release.notified().await;
            // This registered test driver never performs any provider action.
            Err(AuthorizedEffectDriverError::BeforeProviderContact)
        })
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn effect_clock_absence_requeues_only_after_other_fresh_admission_is_refused() {
    let fixture = Fixture::new();
    let absent = intent();
    let mut entered = absent.clone();
    entered.attempt = 2;
    let store = queued_store(&fixture, &absent.run_id).await;
    let observer = AutomationStore::open(&fixture.layout)
        .await
        .expect("second SQLite owner");
    let security = Security::new(
        binding(&absent),
        "one-absent",
        Clock::new(/*now*/ 1_000),
        /*expiry*/ 5_000,
    );
    let entered_grant = signed_grant(binding(&entered), "one-entered", /*expiry*/ 5_000);
    let authority = security.authority.clone();
    let task_authority = authority.clone();
    let absent_grant = security.signed.clone();
    let absent_entry = Arc::new(Notify::new());
    let absent_release = Arc::new(Notify::new());
    let mut absent_driver = AbsentDriver {
        entered: absent_entry.clone(),
        release: absent_release.clone(),
    };
    let witness = fixture._temp.path().join("only-actual-effect");
    let mut entered_driver = FileDriver::new(witness.clone());
    let calls = entered_driver.calls.clone();
    let absent_task = absent.clone();
    let entered_task = entered.clone();
    let (start_second, second_start) = oneshot::channel();
    let (second_done_sender, second_done) = oneshot::channel();
    let running = tokio::spawn(async move {
        let owner = fence();
        let claim = store
            .claim_taskflow_run_with_authority_clock(
                &task_authority,
                &absent_task.run_id,
                &owner,
                /*lease_duration_ms*/ 100,
            )
            .await
            .expect("original lease");
        activate(&store, &claim, &absent_task).await;
        let digest = entered_task.digest().expect("second intent");
        store
            .prepare_taskflow_step(
                &entered_task.run_id,
                &entered_task.step_id,
                entered_task.attempt,
                &owner,
                &digest,
                &entered_task.payload_digest,
                "entered-prepare",
                /*now_ms*/ 1_000,
            )
            .await
            .expect("prepare second");
        store
            .claim_taskflow_step(
                &entered_task.run_id,
                &entered_task.step_id,
                entered_task.attempt,
                &owner,
                &digest,
                &entered_task.payload_digest,
                "entered-claim",
                /*now_ms*/ 1_000,
            )
            .await
            .expect("claim second");
        let absent_binding = binding(&absent_task);
        let entered_binding = binding(&entered_task);
        let (absent_result, entered_result) = tokio::join!(
            claim.execute_authorized_effect_async(
                &mut absent_driver,
                &absent_task,
                EFFECT_PAYLOAD,
                &absent_grant,
                &absent_binding,
                "record-absence",
            ),
            async {
                second_start
                    .await
                    .expect("absence attempt already admitted");
                let result = claim
                    .execute_authorized_effect_async(
                        &mut entered_driver,
                        &entered_task,
                        EFFECT_PAYLOAD,
                        &entered_grant,
                        &entered_binding,
                        "record-entered",
                    )
                    .await;
                second_done_sender
                    .send(())
                    .expect("second admission resolved");
                result
            },
        );
        (absent_result, entered_result, entered_driver)
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), absent_entry.notified())
        .await
        .expect("first admitted driver");
    let retained = observer
        .taskflow_run(&absent.run_id)
        .await
        .expect("run")
        .expect("present");
    assert_eq!(retained.state, TaskFlowRunState::Running);
    assert_eq!(
        retained.fencing_token.as_deref(),
        Some(fence().fencing_token.as_str())
    );
    let pending = observer
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("one unfinished original attempt");
    assert_eq!(pending.len(), 1);
    start_second.send(()).expect("attempt concurrent admission");
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), second_done)
        .await
        .expect("second admission resolves")
        .expect("second admission notification");
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert!(!witness.exists());
    assert_eq!(
        observer
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("first attempt remains unchanged"),
        pending
    );
    assert_eq!(
        observer
            .taskflow_run(&absent.run_id)
            .await
            .expect("same retained owner")
            .expect("present"),
        retained
    );
    assert!(
        observer
            .authorized_taskflow_effect_attempt(&entered.run_id, &entered.step_id, entered.attempt)
            .await
            .expect("rejected second admission")
            .is_none()
    );
    assert_eq!(
        authority
            .capacity()
            .expect("only the absence attempt consumed a grant")
            .used_nonces,
        1
    );
    absent_release.notify_one();
    let (absent_result, entered_result, mut entered_driver) =
        tokio::time::timeout(Duration::from_secs(/*secs*/ 3), running)
            .await
            .expect("both owner operations finish")
            .expect("task");
    assert!(absent_result.is_err());
    assert!(entered_result.is_err());
    let requeued = observer
        .taskflow_run(&absent.run_id)
        .await
        .expect("absence projection")
        .expect("present");
    assert_eq!(requeued.state, TaskFlowRunState::Queued);
    assert!(requeued.owner_id.is_none());
    assert!(requeued.fencing_token.is_none());
    assert!(requeued.lease_expires_at_ms.is_none());
    assert!(!requeued.cancel_requested);
    let absent_step = observer
        .read_taskflow_step(&absent.run_id, &absent.step_id, absent.attempt, &fence())
        .await
        .expect("retained original absence")
        .expect("step");
    assert_eq!(absent_step.state, TaskFlowStepState::Reconciled);
    assert_eq!(
        absent_step.final_outcome,
        Some(TaskFlowReconcileOutcome::Cancelled)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert!(!witness.exists());

    // The refused second attempt did not cross the barrier. Only the retained
    // absence permits this new generation and a distinct, newly signed attempt.
    observer.close().await;
    let observer = AutomationStore::open(&fixture.layout)
        .await
        .expect("cold original store after proven absence");
    assert_eq!(
        observer
            .taskflow_run(&absent.run_id)
            .await
            .expect("cold absence projection")
            .expect("present"),
        requeued
    );
    let mut next_owner = fence();
    next_owner.generation = 2;
    next_owner.fencing_token = "authorized-effect-next-fence".into();
    let mut next = entered.clone();
    next.attempt = 3;
    let next_binding = binding(&next);
    let next_grant = signed_grant(next_binding.clone(), "after-absence", /*expiry*/ 5_000);
    let claim = observer
        .claim_taskflow_run_with_authority_clock(
            &authority,
            &next.run_id,
            &next_owner,
            /*lease_duration_ms*/ 100,
        )
        .await
        .expect("legitimate new generation after retained absence");
    observer
        .apply_taskflow_command(
            &TaskFlowCommand::new(
                &next.run_id,
                "after-absence-start",
                next_owner.clone(),
                claim.run().revision,
                TaskFlowTransition::Start,
                /*now_ms*/ 1_000,
            )
            .expect("next start"),
        )
        .await
        .expect("new generation starts under its own fence");
    let digest = next.digest().expect("new attempt digest");
    observer
        .prepare_taskflow_step(
            &next.run_id,
            &next.step_id,
            next.attempt,
            &next_owner,
            &digest,
            &next.payload_digest,
            "after-absence-prepare",
            /*now_ms*/ 1_000,
        )
        .await
        .expect("prepare new attempt");
    observer
        .claim_taskflow_step(
            &next.run_id,
            &next.step_id,
            next.attempt,
            &next_owner,
            &digest,
            &next.payload_digest,
            "after-absence-claim",
            /*now_ms*/ 1_000,
        )
        .await
        .expect("claim new attempt");
    claim
        .execute_authorized_effect_async(
            &mut entered_driver,
            &next,
            EFFECT_PAYLOAD,
            &next_grant,
            &next_binding,
            "after-absence-record",
        )
        .await
        .expect("one legitimate actual effect retains its uncertain receipt");
    observer
        .recover_authorized_taskflow_effect(
            &next.run_id,
            &next.step_id,
            next.attempt,
            &next_owner,
            AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                provider_ack: None,
                outcome: AuthorizedEffectOutcome::Succeeded,
                receipt_digest: Sha256Digest::for_bytes(
                    &std::fs::read(&witness).expect("actual original witness"),
                ),
            }),
            /*observed_at_ms*/ 1_000,
        )
        .await
        .expect("one non-absent effect may settle after the original absence receipt");
    assert_eq!(
        observer
            .taskflow_run(&next.run_id)
            .await
            .expect("run")
            .expect("present")
            .state,
        TaskFlowRunState::Succeeded
    );
    assert_eq!(
        observer
            .read_taskflow_step(&absent.run_id, &absent.step_id, absent.attempt, &fence())
            .await
            .expect("historical absence still belongs to its original fence")
            .expect("step"),
        absent_step
    );
    assert!(
        observer
            .authorized_taskflow_effect_attempt(&entered.run_id, &entered.step_id, entered.attempt)
            .await
            .expect("refused attempt was never dispatched")
            .is_none()
    );
    assert_eq!(
        std::fs::read(witness).expect("one physical effect"),
        EFFECT_PAYLOAD
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        authority
            .capacity()
            .expect("two actual grants, no retry or refund")
            .used_nonces,
        2
    );
}
