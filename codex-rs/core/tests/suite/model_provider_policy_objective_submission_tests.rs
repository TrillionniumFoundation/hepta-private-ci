//! Real Core admission/queue/lifecycle/HTTP; source and policy are explicit
//! qualification fixtures. No production Allow or source identity is inferred.

use std::future::Future;
use std::task::Poll;
use std::time::Duration;

use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_protocol::error::CodexErr;
use codex_protocol::protocol::EventMsg;
use codex_protocol::turn_input::NotSubmittedReason;
use codex_protocol::turn_input::StartIfIdleSubmission;
use core_test_support::wait_for_event;
use pretty_assertions::assert_eq;
use tokio::time::timeout;

use super::*;

#[path = "model_provider_policy_objective_submission_fixture.rs"]
mod fixture;
use fixture::Harness;
use fixture::StartGate;
use fixture::request;

#[test]
fn cancelled_waiter_does_not_leak_a_late_ordered_not_submitted_reservation() -> Result<()> {
    // One runtime thread makes the cancellation point deterministic: the next
    // queued dispatcher cannot run while this test polls and drops its caller.
    // Keep the same large actual Core stack used by the surrounding HTTP suite.
    std::thread::Builder::new().stack_size(16 * 1024 * 1024).spawn(|| -> Result<()> {
        tokio::runtime::Builder::new_current_thread().enable_all().build()?.block_on(async {
            let h = Harness::new(None, 2).await?;
            let response = mount_sse_once(&h.server, sse(vec![
                ev_response_created("late-routing-response"), ev_completed("late-routing-response"),
            ])).await;
            let started = h.test.codex.start_objective_memory_turn_if_idle(
                request("late-routing-active-client", "hold the real original turn active"),
                &h.owner, h.factory.clone(),
            ).await.map_err(CodexErr::from)?;
            let StartIfIdleSubmission::Started { turn_id } = started else { panic!("first turn not started"); };
            timeout(Duration::from_secs(10), h.policy.wait_for_terminal_count(1)).await?;
            let mut submit = Box::pin(h.test.codex.start_objective_memory_turn_if_idle(
                request("late-routing-cancelled-client", "cancel before the queued NotSubmitted reply"),
                &h.owner, h.factory.clone(),
            ));
            timeout(Duration::from_secs(5), async {
                loop {
                    let pending = std::future::poll_fn(|context| {
                        Poll::Ready(submit.as_mut().poll(context).is_pending())
                    }).await;
                    assert!(pending, "the caller must not receive its routing decision before cancellation");
                    if h.factory.scopes.lock().expect("actual Core scopes").len() == 2 { break; }
                    tokio::task::yield_now().await;
                }
            }).await?;
            assert!(h.owner.stage("capacity-probe-thread", "before-ordered-terminal", h.source.clone()).is_err());
            drop(submit);
            // An ordinary input is the FIFO barrier: it reaches the same actual
            // ordered queue after the abandoned Objective call and is refused
            // by the original active turn. No synthetic callback retires it.
            let barrier = h.test.codex.start_turn_if_idle_and_wait_for_persisted_admission(
                request("late-routing-barrier-client", "observe the real ordered queue frontier"),
            ).await.map_err(CodexErr::from)?;
            assert_eq!(barrier, StartIfIdleSubmission::NotSubmitted { reason: NotSubmittedReason::NotIdle });
            let next = h.test.codex.start_objective_memory_turn_if_idle(
                request("late-routing-next-client", "reuse only the actually retired spare slot"),
                &h.owner, h.factory.clone(),
            ).await.map_err(CodexErr::from)?;
            assert_eq!(next, StartIfIdleSubmission::NotSubmitted { reason: NotSubmittedReason::NotIdle });
            assert_eq!(h.factory.scopes.lock().expect("actual scopes").len(), 3);
            assert_eq!(h.source.attempts().len(), 1);
            assert_eq!(response.requests().len(), 1);
            assert_eq!(h.policy.begin_count.load(Ordering::SeqCst), 1);
            h.policy.terminal_release.add_permits(1);
            timeout(Duration::from_secs(10), wait_for_event(&h.test.codex,
                |event| matches!(event, EventMsg::TurnComplete(complete) if complete.turn_id == turn_id))).await?;
            h.test.codex.flush_rollout().await?;
            let rollout = std::fs::read_to_string(h.test.codex.rollout_path().expect("actual rollout"))?;
            assert!(rollout.contains("hold the real original turn active"));
            assert!(!rollout.contains("cancel before the queued NotSubmitted reply"));
            assert!(!rollout.contains("observe the real ordered queue frontier"));
            assert!(!rollout.contains("reuse only the actually retired spare slot"));
            Ok(())
        })
    })?.join().expect("actual current-thread Core routing regression")
}

#[test]
fn core_allocates_objective_scope_before_actual_admission_and_http() -> Result<()> {
    run_http_policy_test(async {
        let h = Harness::new(None, 2).await?;
        h.policy.terminal_release.add_permits(4);
        let response = mount_sse_once(
            &h.server,
            sse(vec![
                ev_response_created("objective-submit-response"),
                ev_completed("objective-submit-response"),
            ]),
        )
        .await;
        let submission = h
            .test
            .codex
            .start_objective_memory_turn_if_idle(
                request(
                    "objective-submit-client",
                    "durable original Objective request",
                ),
                &h.owner,
                h.factory.clone(),
            )
            .await
            .map_err(CodexErr::from)?;
        let StartIfIdleSubmission::Started { turn_id } = submission else {
            panic!("idle request was not started");
        };
        timeout(Duration::from_secs(10), wait_for_event(&h.test.codex,
            |event| matches!(event, EventMsg::TurnComplete(complete) if complete.turn_id == turn_id))).await?;
        let scopes = h.factory.scopes.lock().expect("allocated scopes").clone();
        assert_eq!(scopes.len(), 1);
        assert_eq!(scopes[0].1, turn_id);
        let attempts = h.source.attempts();
        assert_eq!(attempts.len(), 1);
        let binding = attempts[0]
            .guard
            .lock()
            .expect("original guard")
            .clone()
            .expect("actual finalized binding");
        assert_eq!((binding.thread_id, binding.turn_id), scopes[0]);
        assert_eq!(response.requests().len(), 1);
        assert_eq!(h.policy.begin_count.load(Ordering::SeqCst), 1);
        assert_eq!(h.policy.terminal_count.load(Ordering::SeqCst), 1);
        assert_eq!(
            *attempts[0].terminals.lock().expect("same attempt terminal"),
            vec![EncodedRequestTerminal::Completed {
                response_id: "objective-submit-response".to_owned()
            },]
        );
        h.test.codex.flush_rollout().await?;
        let rollout =
            std::fs::read_to_string(h.test.codex.rollout_path().expect("actual rollout"))?;
        assert!(rollout.contains("durable original Objective request"));
        assert!(!rollout.contains("observer-source-"));
        Ok(())
    })
}

#[test]
fn a_different_registry_owner_or_absent_policy_cannot_construct_or_submit_the_source() -> Result<()>
{
    run_http_policy_test(async {
        let h = Harness::new(None, 2).await?;
        let different = ObjectiveMemoryInputOwnerV1::new(2).expect("different owner");
        assert!(
            h.test
                .codex
                .start_objective_memory_turn_if_idle(
                    request("wrong-owner-client", "must not submit"),
                    &different,
                    h.factory.clone(),
                )
                .await
                .is_err()
        );
        h.policy.set_active(false);
        assert!(
            h.test
                .codex
                .start_objective_memory_turn_if_idle(
                    request("inactive-policy-client", "must not submit"),
                    &h.owner,
                    h.factory.clone(),
                )
                .await
                .is_err()
        );
        assert!(h.factory.scopes.lock().expect("no construction").is_empty());
        assert!(h.source.attempts().is_empty());
        assert!(
            h.server
                .received_requests()
                .await
                .unwrap_or_default()
                .is_empty()
        );
        Ok(())
    })
}

#[test]
fn repeated_ordered_not_submitted_replies_do_not_steer_or_leak_scope_capacity() -> Result<()> {
    run_http_policy_test(async {
        let h = Harness::new(None, 2).await?;
        let response = mount_sse_once(
            &h.server,
            sse(vec![
                ev_response_created("busy-objective-response"),
                ev_completed("busy-objective-response"),
            ]),
        )
        .await;
        let started = h
            .test
            .codex
            .start_objective_memory_turn_if_idle(
                request(
                    "active-objective-client",
                    "keep the original turn active at its real terminal",
                ),
                &h.owner,
                h.factory.clone(),
            )
            .await
            .map_err(CodexErr::from)?;
        let StartIfIdleSubmission::Started { turn_id } = started else {
            panic!("first turn not started");
        };
        timeout(Duration::from_secs(10), h.policy.wait_for_terminal_count(1)).await?;
        // The original policy terminal owner holds the first turn active.
        // Two ordered refusals must reuse the one spare routing slot.
        for client in ["busy-objective-client-a", "busy-objective-client-b"] {
            let result = timeout(
                Duration::from_secs(5),
                h.test.codex.start_objective_memory_turn_if_idle(
                    request(client, "not accepted into the running turn"),
                    &h.owner,
                    h.factory.clone(),
                ),
            )
            .await?
            .map_err(CodexErr::from)?;
            assert_eq!(
                result,
                StartIfIdleSubmission::NotSubmitted {
                    reason: NotSubmittedReason::NotIdle
                }
            );
        }
        assert_eq!(h.source.attempts().len(), 1);
        assert_eq!(response.requests().len(), 1);
        h.policy.terminal_release.add_permits(1);
        timeout(Duration::from_secs(10), wait_for_event(&h.test.codex,
            |event| matches!(event, EventMsg::TurnComplete(complete) if complete.turn_id == turn_id))).await?;
        h.test.codex.flush_rollout().await?;
        let rollout = std::fs::read_to_string(h.test.codex.rollout_path().expect("rollout"))?;
        assert!(!rollout.contains("not accepted into the running turn"));
        Ok(())
    })
}

#[test]
fn cancellation_after_real_turn_claim_keeps_a_refusal_until_actual_lifecycle_retirement()
-> Result<()> {
    run_http_policy_test(async {
        let gate = StartGate::new();
        let h = Harness::new(Some(gate.clone()), 2).await?;
        h.policy.terminal_release.add_permits(4);
        let mut submit = Box::pin(h.test.codex.start_objective_memory_turn_if_idle(
            request(
                "cancelled-objective-client",
                "cancel before original durable admission completes",
            ),
            &h.owner,
            h.factory.clone(),
        ));
        tokio::select! {
            result = &mut submit => panic!("submission completed before the real lifecycle gate: {result:?}"),
            permit = timeout(Duration::from_secs(5), gate.entered.acquire()) => { permit??.forget(); }
        }
        let scopes = h
            .factory
            .scopes
            .lock()
            .expect("real allocated scope")
            .clone();
        assert_eq!(scopes.len(), 1);
        drop(submit);
        assert!(
            h.owner
                .stage(&scopes[0].0, &scopes[0].1, h.source.clone())
                .is_err()
        );
        gate.release.add_permits(1);
        timeout(
            Duration::from_secs(10),
            wait_for_event(&h.test.codex, |event| {
                matches!(event, EventMsg::TurnComplete(_))
            }),
        )
        .await?;
        assert!(h.source.attempts().is_empty());
        assert_eq!(h.policy.begin_count.load(Ordering::SeqCst), 0);
        assert!(
            h.server
                .received_requests()
                .await
                .unwrap_or_default()
                .is_empty()
        );
        Ok(())
    })
}

#[test]
fn policy_withdrawal_after_scope_claim_cannot_bypass_required_memory_before_http() -> Result<()> {
    run_http_policy_test(async {
        let gate = StartGate::new();
        let h = Harness::new(Some(gate.clone()), 2).await?;
        let mut submit = Box::pin(h.test.codex.start_objective_memory_turn_if_idle(
            request(
                "withdrawn-policy-objective-client",
                "admitted request still needs its original provider policy",
            ),
            &h.owner,
            h.factory.clone(),
        ));
        tokio::select! {
            result = &mut submit => panic!("submission completed before the real lifecycle gate: {result:?}"),
            permit = timeout(Duration::from_secs(5), gate.entered.acquire()) => { permit??.forget(); }
        }
        h.policy.set_active(false);
        gate.release.add_permits(1);
        let result = timeout(Duration::from_secs(5), submit)
            .await?
            .map_err(CodexErr::from)?;
        assert!(matches!(result, StartIfIdleSubmission::Started { .. }));
        timeout(
            Duration::from_secs(10),
            wait_for_event(&h.test.codex, |event| {
                matches!(event, EventMsg::TurnComplete(_))
            }),
        )
        .await?;
        assert!(h.source.attempts().is_empty());
        assert_eq!(h.policy.begin_count.load(Ordering::SeqCst), 0);
        assert!(
            h.server
                .received_requests()
                .await
                .unwrap_or_default()
                .is_empty()
        );
        Ok(())
    })
}
