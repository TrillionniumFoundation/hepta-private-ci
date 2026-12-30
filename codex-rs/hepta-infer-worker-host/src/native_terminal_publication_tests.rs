#![cfg(test)]

use super::*;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use pretty_assertions::assert_eq;

#[path = "native_terminal_publication_fixture.rs"]
mod fixture;
use fixture::*;

#[path = "native_terminal_recovery_tests.rs"]
mod recovery_tests;

#[tokio::test]
async fn delivery_failure_survives_cold_reopen_and_retries_only_the_notice() {
    let (_directory, path, mut control) = fixture(/*entered*/ true);
    let settled = control
        .settle_native("r1", output(NativeRunStatus::Completed))
        .unwrap();
    let original = settled.terminal_publication.as_ref().unwrap().clone();
    let owner = FakeOwner::new();
    owner.fail_observe(true);
    assert!(
        drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
            .await
            .is_err()
    );
    let failed = control.native_record("r1").unwrap().clone();
    let pending = failed.terminal_publication.as_ref().unwrap();
    assert!(pending.pending());
    assert_eq!(pending.attempts, 1);
    assert!(pending.last_error_digest.is_some());
    assert_eq!(pending.publication_digest, original.publication_digest);
    assert_eq!(failed.dispatch, settled.dispatch);
    assert_eq!(failed.observation, settled.observation);
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&failed));
    owner.fail_observe(false);
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    assert!(!done.terminal_publication.as_ref().unwrap().pending());
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .acknowledged_revision,
        Some(4)
    );
    assert_eq!(done.observation, settled.observation);
    assert_eq!(
        owner.notices(),
        vec![Sent(3, AgentRunPhase::Succeeded, true); 2]
    );
    assert_eq!(owner.effect_reads(), 0);
    assert!(ensure_returnable(&done).is_ok());
}

#[tokio::test]
async fn committed_lost_reply_recovers_exact_history_without_resending() {
    let (_directory, _path, mut control) = fixture(/*entered*/ true);
    control
        .settle_native("r1", output(NativeRunStatus::Completed))
        .unwrap();
    let owner = FakeOwner::new();
    owner.lose_reply();
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    assert_eq!(
        owner.notices(),
        vec![Sent(3, AgentRunPhase::Succeeded, true)]
    );
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .acknowledged_revision,
        Some(4)
    );
    assert!(ensure_returnable(&done).is_ok());
    let unchanged = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    assert_eq!(unchanged, done);
    assert_eq!(owner.notices().len(), 1);
}

#[tokio::test]
async fn immutable_history_rejects_wrong_binding_and_never_accepts_a_newer_head() {
    let mutations: &[fn(&mut CodexRunRevisionReceipt)] = &[
        |value| value.binding.generation += 1,
        |value| value.binding.request_digest = "f".repeat(/*n*/ 64),
        |value| value.owner.authority_epoch += 1,
        |value| value.owner.fence_digest = "f".repeat(/*n*/ 64),
        |value| value.owner.deadline_ms += 1,
        |value| value.receipt.revision += 1,
        |value| value.expected_revision += 1,
        |value| value.receipt.idempotent = false,
        |value| value.incarnation = 0,
        |value| value.owner.body_digest = "0".repeat(/*n*/ 64),
    ];
    for mutate in mutations {
        let (_directory, _path, mut control) = fixture(/*entered*/ true);
        let before = control
            .settle_native("r1", output(NativeRunStatus::Completed))
            .unwrap();
        let mut bad = history(
            /*expected*/ 3,
            AgentRunPhase::Succeeded,
            /*observed*/ true,
            /*state*/ false,
        );
        mutate(&mut bad);
        let notice = before.terminal_publication.as_ref().unwrap();
        assert!(validate_history(notice, &bad).is_err());
        assert!(
            apply_history(
                &mut NativeRunControl::Direct(&mut control),
                "r1",
                notice,
                &bad
            )
            .await
            .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&before));
        let owner = FakeOwner::new();
        owner.head(receipt(
            /*revision*/ 19,
            AgentRunPhase::Succeeded,
            /*observed*/ true,
        ));
        assert!(
            drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
                .await
                .is_err()
        );
        let pending = control
            .native_record("r1")
            .unwrap()
            .terminal_publication
            .as_ref()
            .unwrap();
        assert!(pending.pending());
        assert_eq!(pending.owner.owner_revision, 3);
        assert_eq!(pending.acknowledged_revision, None);
    }
}

#[tokio::test]
async fn cold_enter_query_uses_original_revision_then_reconciles_external_cancel() {
    let (_directory, path, mut control) = fixture(/*entered*/ false);
    let mut unknown = output(NativeRunStatus::Indeterminate);
    unknown.turn_id.clear();
    unknown.output.clear();
    let prior = control.settle_native("r1", unknown).unwrap();
    assert!(prior.terminal_publication.is_none());
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let owner = FakeOwner::new();
    owner.insert(history(
        /*expected*/ 3,
        AgentRunPhase::Cancelling,
        /*observed*/ false,
        /*state*/ true,
    ));
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    let notice = done.terminal_publication.as_ref().unwrap();
    assert!(done.terminal_owner.as_ref().unwrap().effect_entered);
    assert_eq!(done.owner_binding, prior.owner_binding);
    assert_eq!(notice.retired_state_winners.len(), 1);
    assert_eq!(notice.retired_state_winners[0].owner.owner_revision, 3);
    assert_eq!(notice.owner.owner_revision, 4);
    assert_eq!(notice.acknowledged_revision, Some(5));
    assert_eq!(done.observation, prior.observation);
    assert_eq!(owner.effect_reads(), 1);
    assert_eq!(
        owner.notices(),
        vec![Sent(4, AgentRunPhase::Indeterminate, false)]
    );
    assert!(ensure_capture_qualified(&done).is_err());
}

#[tokio::test]
async fn cold_missing_effect_receipt_stays_unknown_without_a_new_entry() {
    let (_directory, path, control) = fixture(/*entered*/ false);
    let before = control.native_record("r1").unwrap().clone();
    drop(control);
    let bytes = std::fs::read(&path).unwrap();
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&before));
    let owner = FakeOwner::new();
    owner.remove_effect();
    assert!(
        drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
            .await
            .is_err()
    );
    assert_eq!(control.native_record("r1"), Some(&before));
    drop(control);
    assert_eq!(std::fs::read(&path).unwrap(), bytes);
    assert!(owner.notices().is_empty());
    assert_eq!(owner.effect_reads(), 1);
}

#[tokio::test]
async fn superseded_success_is_never_sent_and_a_historical_ack_cannot_restore_it() {
    for original_won in [false, true] {
        let (_directory, _path, mut control) = fixture(/*entered*/ true);
        let before = control
            .settle_native("r1", output(NativeRunStatus::Completed))
            .unwrap();
        let original = before.terminal_publication.as_ref().unwrap().clone();
        let mut lost = before.observation.clone().unwrap();
        lost.owner_authority = NativeOwnerAuthority::Lost {
            reason: "owner withdrawn".to_string(),
        };
        let degraded = control.settle_native("r1", lost).unwrap();
        let owner = FakeOwner::new();
        if original_won {
            owner.insert(history(
                /*expected*/ 3,
                AgentRunPhase::Succeeded,
                /*observed*/ true,
                /*state*/ false,
            ));
        }
        let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
            .await
            .unwrap();
        let notice = done.terminal_publication.as_ref().unwrap();
        assert!(!notice.pending());
        assert!(notice.qualification_lost);
        assert_eq!(done.observation, degraded.observation);
        assert!(ensure_returnable(&done).is_err());
        assert!(ensure_capture_qualified(&done).is_err());
        if original_won {
            assert!(owner.notices().is_empty());
            assert_eq!(
                notice.acknowledged_digest.as_deref(),
                Some(original.publication_digest.as_str())
            );
        } else {
            assert_eq!(
                owner.notices(),
                vec![Sent(3, AgentRunPhase::Indeterminate, false)]
            );
        }
    }
}

#[tokio::test]
async fn an_in_flight_success_reply_acks_history_without_returning_newly_lost_output() {
    let (_directory, _path, mut control) = fixture(/*entered*/ true);
    let before = control
        .settle_native("r1", output(NativeRunStatus::Completed))
        .unwrap();
    let sent = before.terminal_publication.as_ref().unwrap().clone();
    let mut changed = before.observation.unwrap();
    changed.stop_reason = Some("qualification withdrawn while RPC was pending".to_string());
    let lost = control.settle_native("r1", changed).unwrap();
    apply_reply(
        &mut NativeRunControl::Direct(&mut control),
        "r1",
        &sent,
        &receipt(
            /*revision*/ 4,
            AgentRunPhase::Succeeded,
            /*observed*/ true,
        ),
    )
    .await
    .unwrap();
    let done = control.native_record("r1").unwrap();
    assert_eq!(done.observation, lost.observation);
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .acknowledged_digest
            .as_deref(),
        Some(sent.publication_digest.as_str())
    );
    assert!(ensure_returnable(done).is_err());
    assert!(
        super::super::control::normalized_live_output(
            done.clone(),
            Some(("secret".to_string(), u64::MAX))
        )
        .is_err()
    );
}

#[tokio::test]
async fn two_owner_state_winners_retire_notices_without_faking_delivery_or_success() {
    let (_directory, path, mut control) = fixture(/*entered*/ true);
    let completed = control
        .settle_native("r1", output(NativeRunStatus::Completed))
        .unwrap();
    let owner = FakeOwner::new();
    owner.insert(history(
        /*expected*/ 3,
        AgentRunPhase::Cancelling,
        /*observed*/ false,
        /*state*/ true,
    ));
    owner.insert(history(
        /*expected*/ 4,
        AgentRunPhase::Indeterminate,
        /*observed*/ false,
        /*state*/ true,
    ));
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    let notice = done.terminal_publication.as_ref().unwrap();
    assert_eq!(notice.retired_state_winners.len(), 2);
    assert!(notice.basis.owner_state_advanced);
    assert_eq!(notice.phase, NativeTerminalPublicationPhase::Indeterminate);
    assert!(!notice.terminal_observed);
    assert_eq!(notice.acknowledged_revision, Some(6));
    assert_eq!(done.observation, completed.observation);
    assert!(done.observation.as_ref().unwrap().succeeded());
    assert!(ensure_returnable(&done).is_err());
    assert!(ensure_capture_qualified(&done).is_err());
    assert_eq!(
        owner.notices(),
        vec![Sent(5, AgentRunPhase::Indeterminate, false)]
    );
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&done));
}

#[tokio::test]
async fn late_terminal_facts_are_drained_after_the_original_unknown_notice() {
    let (_directory, _path, mut control) = fixture(/*entered*/ true);
    let pending = control
        .settle_native("r1", output(NativeRunStatus::Indeterminate))
        .unwrap();
    let completed = control
        .settle_native("r1", output(NativeRunStatus::Completed))
        .unwrap();
    assert_eq!(pending.terminal_publication, completed.terminal_publication);
    let owner = FakeOwner::new();
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    assert_eq!(
        owner.notices(),
        vec![
            Sent(3, AgentRunPhase::Indeterminate, false),
            Sent(4, AgentRunPhase::Succeeded, true)
        ]
    );
    assert_eq!(done.observation, completed.observation);
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .acknowledged_revision,
        Some(5)
    );
    assert!(ensure_returnable(&done).is_ok());
}

#[tokio::test]
async fn physical_failure_is_delivered_and_usage_refinement_does_not_republish() {
    let (_directory, _path, mut control) = fixture(/*entered*/ true);
    let original = output(NativeRunStatus::Failed);
    let settled = control.settle_native("r1", original.clone()).unwrap();
    let evidence = history(
        /*expected*/ 3,
        AgentRunPhase::Failed,
        /*observed*/ true,
        /*state*/ false,
    );
    assert_ne!(
        evidence.owner.request_digest,
        evidence.binding.request_digest
    );
    assert!(validate_history(settled.terminal_publication.as_ref().unwrap(), &evidence).is_ok());
    let owner = FakeOwner::new();
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    assert!(ensure_returnable(&done).is_ok());
    assert_eq!(owner.notices(), vec![Sent(3, AgentRunPhase::Failed, true)]);
    let mut refined = original;
    refined.observed_output_tokens = Some(9);
    let refined = control.settle_native("r1", refined).unwrap();
    assert_eq!(refined.terminal_publication, done.terminal_publication);
    let unchanged = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    assert_eq!(unchanged, refined);
    assert_eq!(owner.notices().len(), 1);
}

#[tokio::test]
async fn external_cancel_preserves_original_correlated_terminal_and_exact_next_revision() {
    let (_directory, _path, mut control) = fixture(/*entered*/ true);
    control.cancel_native("r1").unwrap();
    let mut interrupted = output(NativeRunStatus::Interrupted);
    interrupted.boundary_status = super::super::NativeBoundaryStatus::Cancelled;
    let settled = control.settle_native("r1", interrupted).unwrap();
    let owner = FakeOwner::new();
    owner.insert(history(
        /*expected*/ 3,
        AgentRunPhase::Cancelling,
        /*observed*/ false,
        /*state*/ true,
    ));
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    let notice = done.terminal_publication.as_ref().unwrap();
    assert_eq!(done.observation, settled.observation);
    assert_eq!(
        done.observation.as_ref().unwrap().status,
        NativeRunStatus::Interrupted
    );
    assert_eq!(
        done.observation.as_ref().unwrap().boundary_status,
        super::super::NativeBoundaryStatus::Cancelled
    );
    assert!(!done.observation.as_ref().unwrap().succeeded());
    assert!(done.observation.as_ref().unwrap().terminal_observed);
    assert!(done.cancel_requested);
    assert_eq!(notice.retired_state_winners.len(), 1);
    assert_eq!(notice.owner.owner_revision, 4);
    assert_eq!(notice.acknowledged_revision, Some(5));
    assert_eq!(
        owner.notices(),
        vec![Sent(4, AgentRunPhase::Cancelled, true)]
    );
    assert!(ensure_returnable(&done).is_ok());
    assert!(ensure_outcome_qualified(&done).is_ok());
    assert!(ensure_capture_qualified(&done).is_err());
}

#[tokio::test]
async fn external_unknown_observation_preserves_quarantined_facts_without_terminal_promotion() {
    let (_directory, _path, mut control) = fixture(/*entered*/ true);
    control.cancel_native("r1").unwrap();
    let mut interrupted = output(NativeRunStatus::Interrupted);
    interrupted.boundary_status = super::super::NativeBoundaryStatus::Quarantined;
    interrupted.stop_reason = Some("original owner requires terminal reconciliation".to_string());
    let settled = control.settle_native("r1", interrupted).unwrap();
    let owner = FakeOwner::new();
    let original_owner = history(
        /*expected*/ 3,
        AgentRunPhase::Indeterminate,
        /*observed*/ false,
        /*state*/ false,
    );
    owner.insert(original_owner.clone());
    let done = drive_publication(&mut NativeRunControl::Direct(&mut control), "r1", &owner)
        .await
        .unwrap();
    assert_eq!(done.observation, settled.observation);
    assert_eq!(
        done.observation.as_ref().unwrap().status,
        NativeRunStatus::Interrupted
    );
    assert_eq!(
        done.observation.as_ref().unwrap().boundary_status,
        super::super::NativeBoundaryStatus::Quarantined
    );
    assert!(done.observation.as_ref().unwrap().terminal_observed);
    assert!(!done.observation.as_ref().unwrap().succeeded());
    assert!(done.cancel_requested);
    assert!(owner.notices().is_empty());
    assert_eq!(
        owner.status("run.1").await.unwrap(),
        Some(original_owner.receipt)
    );
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .acknowledged_revision,
        Some(4)
    );
    assert!(ensure_returnable(&done).is_ok());
    assert!(ensure_outcome_qualified(&done).is_err());
    assert!(ensure_capture_qualified(&done).is_err());
}
