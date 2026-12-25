use std::sync::atomic::Ordering;

use codex_api::EncodedRequestTerminal;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::ExtensionData;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_extension_api::TurnAbortInput;
use codex_extension_api::TurnErrorInput;
use codex_extension_api::TurnLifecycleContributor;
use codex_extension_api::TurnStopInput;
use codex_protocol::protocol::CodexErrorInfo;
use codex_protocol::protocol::TurnAbortReason;
use pretty_assertions::assert_eq;

#[path = "objective_memory_host_fixture.rs"]
mod fixture;

use fixture::Fault;
use fixture::Fixture;

#[tokio::test]
async fn ordered_not_submitted_retires_only_the_exact_unclaimed_host_scope() {
    let f = Fixture::new(Fault::None, 1);
    f.owner()
        .withdraw("thread", "turn")
        .expect("cancelled unclaimed reservation");
    f.host
        .on_ordered_turn_input_not_submitted(&ExtensionData::new("other-thread"), "turn")
        .expect("unrelated thread has no reservation");
    assert!(
        f.owner()
            .stage("thread", "new-turn", f.source.clone())
            .is_err()
    );
    let different = ObjectiveMemoryInputOwnerV1::new(1).expect("unrelated owner");
    different
        .host()
        .on_ordered_turn_input_not_submitted(&f.thread, "turn")
        .expect("unrelated owner has no reservation");
    assert!(
        f.owner()
            .stage("thread", "new-turn", f.source.clone())
            .is_err()
    );
    f.host
        .on_ordered_turn_input_not_submitted(&f.thread, "turn")
        .expect("real unclaimed routing terminal");
    f.host
        .on_ordered_turn_input_not_submitted(&f.thread, "turn")
        .expect("same terminal remains harmless");
    f.owner()
        .stage("thread", "new-turn", f.source.clone())
        .expect("exact unclaimed capacity retired");
    let next = ExtensionData::new("new-turn");
    assert!(f.host.is_active(&f.thread, &next));
    assert!(
        f.host
            .on_ordered_turn_input_not_submitted(&f.thread, "new-turn")
            .is_err()
    );
    assert!(
        f.owner()
            .stage("thread", "another-turn", f.source.clone())
            .is_err()
    );
}

#[tokio::test]
async fn scope_reservations_bound_capacity_and_refuse_late_source_insertion() {
    assert!(ObjectiveMemoryInputOwnerV1::new(0).is_err());
    assert!(ObjectiveMemoryInputOwnerV1::new(4097).is_err());
    let f = Fixture::new(Fault::None, 2);
    let other = ExtensionData::new("ordinary-turn");
    assert!(!f.host.is_active(&f.thread, &other));
    assert!(
        f.owner()
            .stage("thread", "ordinary-turn", f.source.clone())
            .is_err()
    );
    assert!(
        f.owner()
            .stage("thread", "third-turn", f.source.clone())
            .is_err()
    );
    assert!(f.owner().stage("thread", "turn", f.source.clone()).is_err());
    assert!(f.host.is_active(&f.thread, &f.turn));
    f.host
        .on_turn_stop(TurnStopInput {
            session_store: &f.session,
            thread_store: &f.thread,
            turn_store: &other,
        })
        .await;
    f.owner()
        .stage("thread", "third-turn", f.source.clone())
        .expect("completed ordinary scope released capacity");
    assert!(f.host.is_active(&f.thread, &other)); // Retained old turn is a refusal.
}

#[tokio::test]
async fn withdrawn_scope_cannot_abstain_or_fall_back_to_an_unbound_turn() {
    let f = Fixture::new(Fault::None, 1);
    f.owner()
        .withdraw("thread", "turn")
        .expect("withdraw before first claim");
    assert!(f.host.is_active(&f.thread, &f.turn));
    assert!(f.host.contribute(f.input()).await.is_err());
    assert_eq!(f.probe.contributions.load(Ordering::SeqCst), 0);
    assert!(f.owner().stage("thread", "turn", f.source.clone()).is_err());
    assert!(
        f.owner()
            .stage("thread", "new-turn", f.source.clone())
            .is_err()
    );
}

#[tokio::test]
async fn stop_and_abort_release_capacity_but_cannot_reopen_retained_turns() {
    for abort in [false, true] {
        let f = Fixture::new(Fault::None, 1);
        assert!(f.host.is_active(&f.thread, &f.turn));
        if abort {
            f.host
                .on_turn_abort(TurnAbortInput {
                    reason: TurnAbortReason::Interrupted,
                    session_store: &f.session,
                    thread_store: &f.thread,
                    turn_store: &f.turn,
                })
                .await;
        } else {
            f.host
                .on_turn_stop(TurnStopInput {
                    session_store: &f.session,
                    thread_store: &f.thread,
                    turn_store: &f.turn,
                })
                .await;
        }
        f.owner()
            .stage("thread", "new-turn", f.source.clone())
            .expect("actual terminal lifecycle released slot");
        assert!(f.host.contribute(f.input()).await.is_err());
    }
}

#[tokio::test]
async fn turn_error_preserves_the_original_scope_for_a_fresh_attempt() {
    let f = Fixture::new(Fault::None, 1);
    assert!(f.host.is_active(&f.thread, &f.turn));
    f.host
        .on_turn_error(TurnErrorInput {
            turn_id: "turn",
            error: CodexErrorInfo::ServerOverloaded,
            session_store: &f.session,
            thread_store: &f.thread,
            turn_store: &f.turn,
        })
        .await;
    assert!(
        f.owner()
            .stage("thread", "new-turn", f.source.clone())
            .is_err()
    );
    assert!(
        f.host
            .contribute(f.input())
            .await
            .expect("original scope remains current")
            .is_some()
    );
}

#[tokio::test]
async fn a_staged_source_must_supply_its_own_active_exact_scope_and_both_gates() {
    for fault in [
        Fault::Inactive,
        Fault::Abstain,
        Fault::WrongSource,
        Fault::NoGuard,
        Fault::NoObserver,
    ] {
        let f = Fixture::new(fault, 1);
        assert!(f.host.is_active(&f.thread, &f.turn));
        assert!(f.host.contribute(f.input()).await.is_err());
    }
    let f = Fixture::new(Fault::None, 1);
    let mut input = f.input();
    input.turn_id = "different-turn";
    assert!(f.host.contribute(input).await.is_err());
    let replacement = ObjectiveMemoryInputOwnerV1::new(1).expect("separate owner");
    assert!(f.host.is_active(&f.thread, &f.turn));
    assert!(replacement.host().contribute(f.input()).await.is_err());
}

#[tokio::test]
async fn withdrawal_during_source_contribution_is_rechecked_before_returning_a_proposal() {
    let f = Fixture::new(Fault::DuringContribution, 1);
    assert!(f.host.contribute(f.input()).await.is_err());
    assert_eq!(f.probe.contributions.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn finalized_guard_preserves_exact_binding_and_rechecks_withdrawal_after_await() {
    let f = Fixture::new(Fault::DuringGuard, 1);
    let proposal = f
        .host
        .contribute(f.input())
        .await
        .expect("proposal")
        .expect("staged source");
    let (_, guard, observer) = proposal.into_attempt_parts();
    let binding = f.binding();
    assert!(
        guard
            .expect("original guard retained")
            .revalidate_for_provider_attempt(binding.clone())
            .await
            .is_err()
    );
    assert_eq!(
        *f.probe.bindings.lock().expect("actual finalized facts"),
        vec![binding]
    );
    assert_eq!(f.probe.guards.load(Ordering::SeqCst), 1);
    assert!(
        observer
            .expect("original observer retained")
            .observe_encoded_body(b"actual encoded request")
            .await
            .is_err()
    );
    assert!(f.probe.bodies.lock().expect("bodies").is_empty());
}

#[tokio::test]
async fn finalized_guard_refuses_a_different_actual_turn_before_the_original_guard() {
    let f = Fixture::new(Fault::None, 1);
    let proposal = f
        .host
        .contribute(f.input())
        .await
        .expect("proposal")
        .expect("staged source");
    let (_, guard, _) = proposal.into_attempt_parts();
    let mut binding = f.binding();
    binding.turn_id = "different-actual-turn".to_owned();
    assert!(
        guard
            .expect("guard")
            .revalidate_for_provider_attempt(binding)
            .await
            .is_err()
    );
    assert_eq!(f.probe.guards.load(Ordering::SeqCst), 0);
    assert!(f.probe.bindings.lock().expect("bindings").is_empty());
}

#[tokio::test]
async fn final_byte_observer_rechecks_scope_after_the_original_observer_await() {
    let f = Fixture::new(Fault::DuringBody, 1);
    let proposal = f
        .host
        .contribute(f.input())
        .await
        .expect("proposal")
        .expect("staged source");
    let (_, guard, observer) = proposal.into_attempt_parts();
    guard
        .expect("guard")
        .revalidate_for_provider_attempt(f.binding())
        .await
        .expect("scope current at guard");
    assert!(
        observer
            .expect("observer")
            .observe_encoded_body(b"actual encoded request")
            .await
            .is_err()
    );
    assert_eq!(
        *f.probe.bodies.lock().expect("body"),
        vec![b"actual encoded request".to_vec()]
    );
}

#[tokio::test]
async fn weak_host_cannot_keep_original_owner_alive_or_suppress_an_actual_terminal() {
    let mut f = Fixture::new(Fault::None, 1);
    let proposal = f
        .host
        .contribute(f.input())
        .await
        .expect("proposal")
        .expect("staged source");
    let (_, guard, observer) = proposal.into_attempt_parts();
    guard
        .expect("guard")
        .revalidate_for_provider_attempt(f.binding())
        .await
        .expect("exact guard");
    let observer = observer.expect("observer");
    observer
        .observe_encoded_body(b"actual encoded request")
        .await
        .expect("current scope");
    drop(f.owner.take());
    assert!(f.probe.owner.upgrade().is_none());
    assert!(f.host.require_available().is_err());
    assert!(f.host.is_active(&f.thread, &f.turn));
    assert!(f.host.contribute(f.input()).await.is_err());
    assert!(
        observer
            .observe_encoded_body(b"another request")
            .await
            .is_err()
    );
    let terminal = EncodedRequestTerminal::Indeterminate {
        reason_code: "actual_stream_lost".to_owned(),
    };
    observer
        .observe_terminal(terminal.clone())
        .await
        .expect("already-dispatched terminal must survive owner retirement");
    assert_eq!(*f.probe.terminals.lock().expect("terminal"), vec![terminal]);
}
