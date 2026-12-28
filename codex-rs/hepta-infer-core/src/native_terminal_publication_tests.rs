use super::*;
use pretty_assertions::assert_eq;

fn prepared_owner() -> NativeTerminalOwnerBinding {
    NativeTerminalOwnerBinding {
        owner: owner_binding(),
        owner_revision: 2,
        authority_epoch: 7,
        fence_digest: "9".repeat(/*n*/ 64),
        deadline_ms: 30_000,
        effect_entered: false,
    }
}

fn entered_owner() -> NativeTerminalOwnerBinding {
    NativeTerminalOwnerBinding {
        owner_revision: 3,
        effect_entered: true,
        ..prepared_owner()
    }
}

fn prepare(control: &mut DurableInferenceControl) {
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control.bind_native_owner("r1", owner_binding()).unwrap();
    control
        .bind_native_terminal_owner("r1", prepared_owner())
        .unwrap();
}

fn begin(control: &mut DurableInferenceControl) {
    prepare(control);
    control.dispatch_native("r1", dispatch()).unwrap();
    control
        .bind_native_terminal_owner("r1", entered_owner())
        .unwrap();
    control.native_started("r1", "turn-1".to_string()).unwrap();
}

fn ready_output(status: NativeRunStatus, tokens: Option<u64>) -> NativeRunOutput {
    let mut observed = output(status, tokens);
    observed.owner_authority = NativeOwnerAuthority::ObservedReady;
    observed
}

#[test]
fn full_terminal_owner_is_durable_before_entry_and_cannot_change_identity() {
    let path = path("terminal-owner-prepared");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    prepare(&mut control);
    let prepared = control.native_record("r1").unwrap().clone();
    assert_eq!(prepared.terminal_owner, Some(prepared_owner()));
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&prepared));
    assert!(
        control
            .bind_native_terminal_owner("r1", entered_owner())
            .is_err()
    );
    control.dispatch_native("r1", dispatch()).unwrap();
    let before = control.native_record("r1").unwrap().clone();
    let bytes = read_held_journal(&mut control, &path).unwrap();
    let mutations: &[fn(&mut NativeTerminalOwnerBinding)] = &[
        |value| value.owner.run_id.push_str("-other"),
        |value| value.owner.generation += 1,
        |value| value.owner.expected_revision += 1,
        |value| value.owner.request_digest = "d".repeat(/*n*/ 64),
        |value| value.owner.context_digest = "d".repeat(/*n*/ 64),
        |value| value.owner.compilation_receipt_digest = "d".repeat(/*n*/ 64),
        |value| value.authority_epoch += 1,
        |value| value.fence_digest = "d".repeat(/*n*/ 64),
        |value| value.deadline_ms += 1,
        |value| value.owner_revision += 1,
    ];
    for mutate in mutations {
        let mut changed = entered_owner();
        mutate(&mut changed);
        assert!(control.bind_native_terminal_owner("r1", changed).is_err());
        assert_eq!(control.native_record("r1"), Some(&before));
        assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    }
    let entered = control
        .bind_native_terminal_owner("r1", entered_owner())
        .unwrap();
    assert_eq!(entered.owner_binding, Some(owner_binding()));
    assert_eq!(entered.terminal_owner, Some(entered_owner()));
    assert!(
        control
            .bind_native_terminal_owner("r1", prepared_owner())
            .is_err()
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn prepared_owner_keeps_negative_abort_but_entered_owner_cannot_claim_no_effect() {
    let path = path("terminal-owner-abort");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    prepare(&mut control);
    let stopped = control
        .stop_native_before_dispatch("r1", "cancelled".to_string())
        .unwrap();
    assert_eq!(stopped.state, NativeReservationState::AbortPendingOwner);
    assert_eq!(stopped.terminal_owner, Some(prepared_owner()));
    assert!(stopped.terminal_publication.is_none());
    control
        .acknowledge_native_owner_abort(
            "r1",
            owner_binding(),
            "cancelled".to_string(),
            /*owner_revision*/ 3,
        )
        .unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        control.native_record("r1").unwrap().state,
        NativeReservationState::Released
    );
    drop(control);
    std::fs::remove_file(path).unwrap();

    let path = super::path("terminal-owner-entered-no-abort");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    prepare(&mut control);
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    control
        .bind_native_terminal_owner("r1", entered_owner())
        .unwrap();
    let before = control.native_record("r1").unwrap().clone();
    let bytes = read_held_journal(&mut control, &path).unwrap();
    assert!(
        control
            .abort_native_before_effect(token, "cancelled".to_string())
            .is_err()
    );
    assert_eq!(control.native_record("r1"), Some(&before));
    assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn terminal_outbox_is_atomic_with_observation_and_replayable() {
    let path = path("terminal-outbox");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let settled = control
        .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(11)))
        .unwrap();
    let publication = settled.terminal_publication.as_ref().unwrap();
    assert_eq!(publication.phase, NativeTerminalPublicationPhase::Succeeded);
    assert!(publication.terminal_observed);
    assert!(publication.pending());
    let digest = publication.publication_digest.clone();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&settled));
    let failed = control
        .record_native_terminal_publication_failure("r1", &digest, &"a".repeat(/*n*/ 64))
        .unwrap();
    assert_eq!(failed.terminal_publication.as_ref().unwrap().attempts, 1);
    let acknowledged = control
        .acknowledge_native_terminal_publication("r1", &digest, /*owner_revision*/ 4)
        .unwrap();
    let publication = acknowledged.terminal_publication.as_ref().unwrap();
    assert_eq!(publication.attempts, 2);
    assert_eq!(publication.acknowledged_revision, Some(4));
    assert!(!publication.pending());
    let bytes = read_held_journal(&mut control, &path).unwrap();
    assert_eq!(
        control
            .acknowledge_native_terminal_publication("r1", &digest, /*owner_revision*/ 4,)
            .unwrap(),
        acknowledged
    );
    assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&acknowledged));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn late_completed_under_non_success_boundaries_never_publishes_success() {
    for boundary in [
        NativeBoundaryStatus::Cancelled,
        NativeBoundaryStatus::TimedOut,
        NativeBoundaryStatus::Quarantined,
    ] {
        let path = path("terminal-outbox-boundary");
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        begin(&mut control);
        let mut observed = ready_output(NativeRunStatus::Completed, Some(1));
        observed.boundary_status = boundary;
        let settled = control.settle_native("r1", observed).unwrap();
        let publication = settled.terminal_publication.unwrap();
        assert_eq!(
            publication.phase,
            NativeTerminalPublicationPhase::Indeterminate
        );
        assert!(!publication.terminal_observed);
        assert!(publication.pending());
        drop(control);
        std::fs::remove_file(path).unwrap();
    }
}

#[test]
fn pending_unknown_keeps_late_terminal_and_ack_enqueues_it_atomically() {
    let directory = path("terminal-outbox-late").with_extension("directory");
    std::fs::create_dir(&directory).unwrap();
    let journal = directory.join("control.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let unknown = control
        .settle_native(
            "r1",
            ready_output(NativeRunStatus::Indeterminate, /*tokens*/ None),
        )
        .unwrap();
    let first = unknown.terminal_publication.as_ref().unwrap().clone();
    assert_eq!(first.phase, NativeTerminalPublicationPhase::Indeterminate);
    let completed = control
        .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(13)))
        .unwrap();
    assert_eq!(completed.terminal_publication, Some(first.clone()));
    assert!(completed.observation.as_ref().unwrap().terminal_observed);
    assert_eq!(
        record_headroom(&completed),
        2 * TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES
    );
    control.compact_native_journal().unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&completed));
    let next = control
        .acknowledge_native_terminal_publication(
            "r1",
            &first.publication_digest,
            /*owner_revision*/ 4,
        )
        .unwrap();
    let second = next.terminal_publication.as_ref().unwrap();
    assert_eq!(second.phase, NativeTerminalPublicationPhase::Succeeded);
    assert_eq!(second.owner.owner_revision, 4);
    assert!(second.pending());
    assert_ne!(second.publication_digest, first.publication_digest);
    assert_eq!(next.observation, completed.observation);
    assert_eq!(
        record_headroom(&next),
        TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES
    );
    let digest = second.publication_digest.clone();
    let done = control
        .acknowledge_native_terminal_publication("r1", &digest, /*owner_revision*/ 5)
        .unwrap();
    assert_eq!(record_headroom(&done), 0);
    control.compact_native_journal().unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&done));
    drop(control);
    std::fs::remove_dir_all(directory).unwrap();
}

#[test]
fn wrong_terminal_digest_or_revision_never_writes_and_usage_keeps_pending_identity() {
    let path = path("terminal-outbox-ack-binding");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let mut observed = ready_output(NativeRunStatus::Completed, /*tokens*/ None);
    let first = control.settle_native("r1", observed.clone()).unwrap();
    let publication = first.terminal_publication.as_ref().unwrap().clone();
    assert_eq!(
        record_headroom(&first),
        USAGE_HEADROOM_BYTES + TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES
    );
    let bytes = read_held_journal(&mut control, &path).unwrap();
    for (digest, revision) in [
        ("e".repeat(/*n*/ 64), 4),
        (publication.publication_digest.clone(), 3),
        (publication.publication_digest.clone(), 5),
    ] {
        assert!(
            control
                .acknowledge_native_terminal_publication("r1", &digest, revision,)
                .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&first));
        assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    }
    observed.observed_output_tokens = Some(14);
    let refined = control.settle_native("r1", observed.clone()).unwrap();
    assert_eq!(refined.terminal_publication, Some(publication.clone()));
    assert_eq!(
        record_headroom(&refined),
        TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES
    );
    let acknowledged = control
        .acknowledge_native_terminal_publication(
            "r1",
            &publication.publication_digest,
            /*owner_revision*/ 4,
        )
        .unwrap();
    observed.observed_output_tokens = Some(15);
    let refined_again = control.settle_native("r1", observed).unwrap();
    assert_eq!(
        refined_again.terminal_publication,
        acknowledged.terminal_publication
    );
    assert_eq!(record_headroom(&refined_again), 0);
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&refined_again));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn terminal_failures_retain_ack_headroom_and_reject_changed_intent() {
    let path = path("terminal-outbox-headroom");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let settled = control
        .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(7)))
        .unwrap();
    let digest = settled
        .terminal_publication
        .as_ref()
        .unwrap()
        .publication_digest
        .clone();
    let before = record_headroom(&settled);
    let failed = control
        .record_native_terminal_publication_failure("r1", &digest, &"e".repeat(/*n*/ 64))
        .unwrap();
    assert_eq!(record_headroom(&failed), before);
    let bytes = read_held_journal(&mut control, &path).unwrap();
    assert!(
        control
            .record_native_terminal_publication_failure(
                "r1",
                &"f".repeat(/*n*/ 64),
                &"e".repeat(/*n*/ 64),
            )
            .is_err()
    );
    assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    let event = Event::TerminalPublicationAcknowledged {
        request_id: "r1".to_string(),
        publication_digest: digest.clone(),
        owner_revision: 4,
    };
    let encoded = format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(&event).unwrap()
    );
    assert!((encoded.len() as u64) < before);
    let acknowledged = control
        .acknowledge_native_terminal_publication("r1", &digest, /*owner_revision*/ 4)
        .unwrap();
    assert_eq!(record_headroom(&acknowledged), 0);
    assert_eq!(acknowledged.observation, settled.observation);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn prepared_cold_record_waits_for_verified_entry_without_recreating_dispatch() {
    let path = path("terminal-outbox-unobserved-entry");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    prepare(&mut control);
    control.dispatch_native("r1", dispatch()).unwrap();
    let mut unknown = ready_output(NativeRunStatus::Indeterminate, /*tokens*/ None);
    unknown.turn_id.clear();
    unknown.output.clear();
    let before = control.settle_native("r1", unknown).unwrap();
    assert!(!before.terminal_owner.as_ref().unwrap().effect_entered);
    assert!(before.terminal_publication.is_none());
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert!(
        control
            .dispatch_native_with_pre_effect_abort("r1", dispatch())
            .is_err()
    );
    // This writer-port input represents an independently verified entry
    // receipt. Core neither sends nor reconstructs that external RPC.
    let reconciled = control
        .bind_native_terminal_owner("r1", entered_owner())
        .unwrap();
    assert_eq!(reconciled.state, NativeReservationState::Indeterminate);
    assert_eq!(reconciled.observation, before.observation);
    assert!(reconciled.terminal_publication.as_ref().unwrap().pending());
    assert_eq!(
        reconciled.terminal_publication.as_ref().unwrap().phase,
        NativeTerminalPublicationPhase::Indeterminate
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn checkpoint_rejects_changed_terminal_intent_and_ack_metadata() {
    let path = path("terminal-outbox-checkpoint-identity");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let settled = control
        .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(9)))
        .unwrap();
    assert!(validate_checkpoint_record(&settled).is_ok());
    let mutations: &[fn(&mut NativeRunRecord)] = &[
        |value| value.terminal_owner = None,
        |value| value.terminal_publication = None,
        |value| {
            value
                .terminal_publication
                .as_mut()
                .unwrap()
                .publication_digest = "e".repeat(/*n*/ 64)
        },
        |value| {
            value
                .terminal_publication
                .as_mut()
                .unwrap()
                .owner
                .owner_revision += 1
        },
        |value| {
            value.terminal_publication.as_mut().unwrap().phase =
                NativeTerminalPublicationPhase::Failed
        },
        |value| {
            value
                .terminal_publication
                .as_mut()
                .unwrap()
                .terminal_observed = false
        },
        |value| {
            value
                .terminal_publication
                .as_mut()
                .unwrap()
                .acknowledged_revision = Some(4)
        },
        |value| value.terminal_publication.as_mut().unwrap().attempts = 1,
    ];
    for mutate in mutations {
        let mut changed = settled.clone();
        mutate(&mut changed);
        assert!(validate_checkpoint_record(&changed).is_err());
    }
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn cancellation_and_owner_loss_cannot_publish_late_provider_success() {
    for cancel_requested in [false, true] {
        let path = path("terminal-outbox-owner-boundary");
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        begin(&mut control);
        if cancel_requested {
            control.cancel_native("r1").unwrap();
        }
        let mut observed = ready_output(NativeRunStatus::Completed, Some(17));
        if !cancel_requested {
            observed.owner_authority = NativeOwnerAuthority::Lost {
                reason: "owner no longer ready".to_string(),
            };
        }
        let settled = control.settle_native("r1", observed).unwrap();
        assert!(settled.observation.as_ref().unwrap().terminal_observed);
        assert!(!settled.observation.as_ref().unwrap().succeeded());
        let publication = settled.terminal_publication.as_ref().unwrap();
        assert_eq!(
            publication.phase,
            NativeTerminalPublicationPhase::Indeterminate
        );
        assert!(!publication.terminal_observed);
        drop(control);
        let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert_eq!(control.native_record("r1"), Some(&settled));
        drop(control);
        std::fs::remove_file(path).unwrap();
    }
}

#[test]
fn terminal_qualification_loss_retains_both_fixed_intents_and_only_exact_winner() {
    for status in [
        NativeRunStatus::Completed,
        NativeRunStatus::Failed,
        NativeRunStatus::Interrupted,
    ] {
        for stop_reason_only in [false, true] {
            if stop_reason_only && status != NativeRunStatus::Completed {
                continue;
            }
            for original_won in [false, true] {
                let directory = path("terminal-outbox-qualified-race").with_extension("directory");
                std::fs::create_dir(&directory).unwrap();
                let journal = directory.join("control.journal");
                let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
                begin(&mut control);
                let mut observed = ready_output(status, Some(1));
                let first = control.settle_native("r1", observed.clone()).unwrap();
                let original = first.terminal_publication.as_ref().unwrap().clone();
                assert!(original.terminal_observed);
                drop(control);
                let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
                if stop_reason_only {
                    observed.stop_reason =
                        Some("qualification withdrawn after observation".to_string());
                } else {
                    observed.owner_authority = NativeOwnerAuthority::Lost {
                        reason: "owner lost after terminal observation".to_string(),
                    };
                }
                let degraded = control.settle_native("r1", observed.clone()).unwrap();
                let current = degraded.terminal_publication.as_ref().unwrap();
                assert_eq!(current.phase, NativeTerminalPublicationPhase::Indeterminate);
                assert!(!current.terminal_observed);
                assert!(current.qualification_lost);
                assert!(current.pending());
                assert_ne!(current.publication_digest, original.publication_digest);
                let prior = current.superseded_terminal.as_ref().unwrap();
                assert_eq!(prior.publication_digest, original.publication_digest);
                assert_eq!(prior.basis, original.basis);
                assert_eq!(prior.phase, original.phase);
                assert_eq!(current.owner, original.owner);
                assert!(!degraded.observation.as_ref().unwrap().succeeded());
                let current_digest = current.publication_digest.clone();
                control.compact_native_journal().unwrap();
                drop(control);
                let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
                assert_eq!(control.native_record("r1"), Some(&degraded));
                let (winner, loser) = if original_won {
                    (&original.publication_digest, &current_digest)
                } else {
                    (&current_digest, &original.publication_digest)
                };
                let mut acknowledged = control
                    .acknowledge_native_terminal_publication(
                        "r1", winner, /*owner_revision*/ 4,
                    )
                    .unwrap();
                let receipt = acknowledged.terminal_publication.as_ref().unwrap();
                assert_eq!(
                    receipt.acknowledged_digest.as_deref(),
                    Some(winner.as_str())
                );
                assert!(!receipt.pending());
                assert!(receipt.qualification_lost);
                assert_eq!(acknowledged.observation, degraded.observation);
                assert!(!acknowledged.observation.as_ref().unwrap().succeeded());
                assert_eq!(record_headroom(&acknowledged), 0);
                let mut advanced = acknowledged.terminal_owner.clone().unwrap();
                advanced.owner_revision += 1;
                if original_won {
                    let before = read_held_journal(&mut control, &journal).unwrap();
                    assert_eq!(
                        control.bind_native_terminal_owner("r1", advanced),
                        Err(Error::Conflict)
                    );
                    assert_eq!(control.native_record("r1"), Some(&acknowledged));
                    assert_eq!(read_held_journal(&mut control, &journal).unwrap(), before);
                } else {
                    acknowledged = control.bind_native_terminal_owner("r1", advanced).unwrap();
                    assert_eq!(
                        acknowledged.terminal_owner.as_ref().unwrap().owner_revision,
                        5
                    );
                }
                let bytes = read_held_journal(&mut control, &journal).unwrap();
                assert_eq!(
                    control
                        .acknowledge_native_terminal_publication(
                            "r1", winner, /*owner_revision*/ 4,
                        )
                        .unwrap(),
                    acknowledged
                );
                assert!(
                    control
                        .acknowledge_native_terminal_publication(
                            "r1", loser, /*owner_revision*/ 4,
                        )
                        .is_err()
                );
                assert_eq!(read_held_journal(&mut control, &journal).unwrap(), bytes);
                observed.observed_output_tokens = Some(2);
                let refined = control.settle_native("r1", observed).unwrap();
                assert_eq!(
                    refined.terminal_publication,
                    acknowledged.terminal_publication
                );
                control.compact_native_journal().unwrap();
                drop(control);
                let control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
                assert_eq!(control.native_record("r1"), Some(&refined));
                drop(control);
                std::fs::remove_dir_all(directory).unwrap();
            }
        }
    }
}

#[test]
fn loss_after_ack_preserves_delivery_without_restoring_current_qualification() {
    for stop_reason_only in [false, true] {
        let path = path("terminal-outbox-loss-after-ack");
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        begin(&mut control);
        let mut observed = ready_output(NativeRunStatus::Completed, Some(3));
        let settled = control.settle_native("r1", observed.clone()).unwrap();
        let digest = settled
            .terminal_publication
            .as_ref()
            .unwrap()
            .publication_digest
            .clone();
        control
            .acknowledge_native_terminal_publication("r1", &digest, /*owner_revision*/ 4)
            .unwrap();
        if stop_reason_only {
            observed.stop_reason = Some("qualification withdrawn".to_string());
        } else {
            observed.owner_authority = NativeOwnerAuthority::Lost {
                reason: "owner loss after confirmed delivery".to_string(),
            };
        }
        let updated = control.settle_native("r1", observed).unwrap();
        let publication = updated.terminal_publication.as_ref().unwrap();
        assert!(!publication.pending());
        assert!(publication.qualification_lost);
        assert_eq!(publication.publication_digest, digest);
        assert_eq!(
            publication.acknowledged_digest.as_deref(),
            Some(digest.as_str())
        );
        assert_eq!(publication.acknowledged_revision, Some(4));
        assert!(!updated.observation.as_ref().unwrap().succeeded());
        assert_eq!(record_headroom(&updated), 0);
        drop(control);
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert_eq!(control.native_record("r1"), Some(&updated));
        let bytes = read_held_journal(&mut control, &path).unwrap();
        assert_eq!(
            control
                .acknowledge_native_terminal_publication("r1", &digest, /*owner_revision*/ 4,)
                .unwrap(),
            updated
        );
        assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
        drop(control);
        std::fs::remove_file(path).unwrap();
    }
}

#[test]
fn terminal_stop_reason_cannot_be_removed_to_upgrade_qualification() {
    let path = path("terminal-outbox-sticky-stop");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let mut observed = ready_output(NativeRunStatus::Completed, Some(5));
    observed.stop_reason = Some("terminal did not qualify".to_string());
    let settled = control.settle_native("r1", observed.clone()).unwrap();
    assert!(!settled.observation.as_ref().unwrap().succeeded());
    assert_eq!(
        settled.terminal_publication.as_ref().unwrap().phase,
        NativeTerminalPublicationPhase::Indeterminate
    );
    let bytes = read_held_journal(&mut control, &path).unwrap();
    observed.stop_reason = None;
    assert_eq!(control.settle_native("r1", observed), Err(Error::Conflict));
    assert_eq!(control.native_record("r1"), Some(&settled));
    assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    let mut changed = settled.clone();
    changed.observation.as_mut().unwrap().stop_reason = None;
    assert!(validate_checkpoint_record(&changed).is_err());
    drop(control);
    std::fs::remove_file(path).unwrap();
}

fn state_winner_for(
    publication: &NativeTerminalPublication,
    phase: NativeTerminalOwnerState,
) -> NativeTerminalStateWinner {
    NativeTerminalStateWinner {
        owner: publication.owner.clone(),
        resulting_revision: publication.owner.owner_revision + 1,
        phase,
        receipt_digest: "b".repeat(/*n*/ 64),
    }
}

#[test]
fn exact_cancel_winner_retires_unknown_notice_without_late_success_or_fake_ack() {
    let directory = path("terminal-state-cancel").with_extension("directory");
    std::fs::create_dir(&directory).unwrap();
    let journal = directory.join("control.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let unknown = control
        .settle_native(
            "r1",
            ready_output(NativeRunStatus::Indeterminate, /*tokens*/ None),
        )
        .unwrap();
    let old = unknown.terminal_publication.as_ref().unwrap().clone();
    let completed = control
        .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(13)))
        .unwrap();
    let winner = state_winner_for(&old, NativeTerminalOwnerState::Cancelling);
    let reconciled = control
        .reconcile_native_terminal_state_winner("r1", &old.publication_digest, winner.clone())
        .unwrap();
    let current = reconciled.terminal_publication.as_ref().unwrap().clone();
    assert_eq!(reconciled.observation, completed.observation);
    assert_eq!(reconciled.cancel_requested, completed.cancel_requested);
    assert_eq!(current.owner.owner_revision, 4);
    assert_eq!(current.phase, NativeTerminalPublicationPhase::Indeterminate);
    assert!(!current.terminal_observed);
    assert!(current.basis.owner_state_advanced);
    assert!(current.basis.owner_state_history_digest.is_some());
    assert!(current.pending());
    assert_eq!(current.retired_state_winners.len(), 1);
    assert_eq!(
        current.retired_state_winners[0].intent.publication_digest,
        old.publication_digest
    );
    assert_eq!(current.retired_state_winners[0].winner, winner);
    assert!(current.acknowledged_digest.is_none());
    assert_eq!(
        record_headroom(&reconciled),
        TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES - TERMINAL_STATE_WINNER_HEADROOM_BYTES
    );
    let bytes = read_held_journal(&mut control, &journal).unwrap();
    assert!(
        control
            .acknowledge_native_terminal_publication(
                "r1",
                &old.publication_digest,
                /*owner_revision*/ 4,
            )
            .is_err()
    );
    assert_eq!(read_held_journal(&mut control, &journal).unwrap(), bytes);
    control.compact_native_journal().unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&reconciled));
    let done = control
        .acknowledge_native_terminal_publication(
            "r1",
            &current.publication_digest,
            /*owner_revision*/ 5,
        )
        .unwrap();
    assert_eq!(
        done.terminal_publication.as_ref().unwrap().phase,
        NativeTerminalPublicationPhase::Indeterminate
    );
    assert!(
        !done
            .terminal_publication
            .as_ref()
            .unwrap()
            .terminal_observed
    );
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .retired_state_winners,
        current.retired_state_winners
    );
    let bytes = read_held_journal(&mut control, &journal).unwrap();
    assert_eq!(
        control
            .reconcile_native_terminal_state_winner("r1", &old.publication_digest, winner,)
            .unwrap(),
        done
    );
    assert_eq!(read_held_journal(&mut control, &journal).unwrap(), bytes);
    assert_eq!(record_headroom(&done), 0);
    drop(control);
    std::fs::remove_dir_all(directory).unwrap();
}

#[test]
fn state_winner_retains_both_pending_qualified_intents_without_erasing_provider_facts() {
    for phase in [
        NativeTerminalOwnerState::Cancelling,
        NativeTerminalOwnerState::Indeterminate,
    ] {
        let path = path("terminal-state-qualified");
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        begin(&mut control);
        let success = control
            .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(9)))
            .unwrap();
        let old = success.terminal_publication.as_ref().unwrap().clone();
        let mut lost = success.observation.as_ref().unwrap().clone();
        lost.owner_authority = NativeOwnerAuthority::Lost {
            reason: "owner unavailable".to_string(),
        };
        let lost = control.settle_native("r1", lost).unwrap();
        let fallback = lost.terminal_publication.as_ref().unwrap().clone();
        let winner = state_winner_for(&fallback, phase);
        let reconciled = control
            .reconcile_native_terminal_state_winner("r1", &fallback.publication_digest, winner)
            .unwrap();
        let publication = reconciled.terminal_publication.as_ref().unwrap();
        assert_eq!(reconciled.observation, lost.observation);
        assert!(publication.qualification_lost);
        assert!(publication.pending());
        assert_eq!(
            publication.phase,
            NativeTerminalPublicationPhase::Indeterminate
        );
        assert!(!publication.terminal_observed);
        assert_eq!(publication.retired_state_winners.len(), 1);
        assert_eq!(
            publication.retired_state_winners[0]
                .intent
                .publication_digest,
            fallback.publication_digest
        );
        assert_eq!(
            publication.retired_state_winners[0]
                .superseded_terminal
                .as_ref()
                .unwrap()
                .publication_digest,
            old.publication_digest
        );
        let bytes = read_held_journal(&mut control, &path).unwrap();
        for digest in [&old.publication_digest, &fallback.publication_digest] {
            assert!(
                control
                    .acknowledge_native_terminal_publication(
                        "r1", digest, /*owner_revision*/ 4,
                    )
                    .is_err()
            );
            assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
        }
        let digest = publication.publication_digest.clone();
        let done = control
            .acknowledge_native_terminal_publication("r1", &digest, /*owner_revision*/ 5)
            .unwrap();
        assert!(
            done.terminal_publication
                .as_ref()
                .unwrap()
                .qualification_lost
        );
        assert_eq!(done.observation, lost.observation);
        drop(control);
        let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert_eq!(control.native_record("r1"), Some(&done));
        drop(control);
        std::fs::remove_file(path).unwrap();
    }
}

#[test]
fn two_exact_state_winners_survive_replay_and_reject_a_third_or_changed_binding() {
    let directory = path("terminal-state-chain").with_extension("directory");
    std::fs::create_dir(&directory).unwrap();
    let journal = directory.join("control.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let mut record = control
        .settle_native(
            "r1",
            ready_output(NativeRunStatus::Indeterminate, /*tokens*/ None),
        )
        .unwrap();
    let observation = record.observation.clone();
    for phase in [
        NativeTerminalOwnerState::Cancelling,
        NativeTerminalOwnerState::Indeterminate,
    ] {
        let prior = record.terminal_publication.as_ref().unwrap().clone();
        let winner = state_winner_for(&prior, phase);
        let event = Event::TerminalStateWinner {
            request_id: "r1".to_string(),
            publication_digest: prior.publication_digest.clone(),
            winner: winner.clone(),
        };
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).unwrap()
        );
        let previous_headroom = record_headroom(&record);
        record = control
            .reconcile_native_terminal_state_winner("r1", &prior.publication_digest, winner)
            .unwrap();
        assert_eq!(
            previous_headroom - record_headroom(&record),
            TERMINAL_STATE_WINNER_HEADROOM_BYTES
        );
        assert!((encoded.len() as u64) < previous_headroom - record_headroom(&record));
        assert_eq!(record.observation, observation);
        assert!(record.terminal_publication.as_ref().unwrap().pending());
    }
    let publication = record.terminal_publication.as_ref().unwrap().clone();
    assert_eq!(publication.retired_state_winners.len(), 2);
    assert_eq!(publication.owner.owner_revision, 5);
    assert_eq!(
        publication.retired_state_winners[0]
            .winner
            .resulting_revision,
        4
    );
    assert_eq!(
        publication.retired_state_winners[1]
            .winner
            .resulting_revision,
        5
    );
    let bytes = read_held_journal(&mut control, &journal).unwrap();
    for phase in [
        NativeTerminalOwnerState::Cancelling,
        NativeTerminalOwnerState::Indeterminate,
    ] {
        let winner = state_winner_for(&publication, phase);
        assert!(
            control
                .reconcile_native_terminal_state_winner(
                    "r1",
                    &publication.publication_digest,
                    winner,
                )
                .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&record));
        assert_eq!(read_held_journal(&mut control, &journal).unwrap(), bytes);
    }
    control.compact_native_journal().unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&record));
    let done = control
        .acknowledge_native_terminal_publication(
            "r1",
            &publication.publication_digest,
            /*owner_revision*/ 6,
        )
        .unwrap();
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .retired_state_winners,
        publication.retired_state_winners
    );
    drop(control);
    std::fs::remove_dir_all(directory).unwrap();
}

#[test]
fn pending_state_reconciliation_rejects_inexact_identity_and_checkpoint_history() {
    let path = path("terminal-state-invalid");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let entered = control.native_record("r1").unwrap().clone();
    let mut blind = entered_owner();
    blind.owner_revision += 1;
    let bytes = read_held_journal(&mut control, &path).unwrap();
    assert!(control.bind_native_terminal_owner("r1", blind).is_err());
    assert_eq!(control.native_record("r1"), Some(&entered));
    assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    let pending = control
        .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(3)))
        .unwrap();
    let publication = pending.terminal_publication.as_ref().unwrap().clone();
    let valid = state_winner_for(&publication, NativeTerminalOwnerState::Cancelling);
    let mutations: &[fn(&mut NativeTerminalStateWinner)] = &[
        |winner| winner.owner.owner.run_id.push_str("-other"),
        |winner| winner.owner.owner.generation += 1,
        |winner| winner.owner.owner.expected_revision += 1,
        |winner| winner.owner.owner.request_digest = "f".repeat(/*n*/ 64),
        |winner| winner.owner.owner.context_digest = "f".repeat(/*n*/ 64),
        |winner| winner.owner.owner.compilation_receipt_digest = "f".repeat(/*n*/ 64),
        |winner| winner.owner.authority_epoch += 1,
        |winner| winner.owner.fence_digest = "f".repeat(/*n*/ 64),
        |winner| winner.owner.deadline_ms += 1,
        |winner| winner.owner.owner_revision += 1,
        |winner| winner.owner.effect_entered = false,
        |winner| winner.resulting_revision += 1,
        |winner| winner.receipt_digest.clear(),
    ];
    let bytes = read_held_journal(&mut control, &path).unwrap();
    for mutate in mutations {
        let mut wrong = valid.clone();
        mutate(&mut wrong);
        assert!(
            control
                .reconcile_native_terminal_state_winner(
                    "r1",
                    &publication.publication_digest,
                    wrong,
                )
                .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&pending));
        assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    }
    let reconciled = control
        .reconcile_native_terminal_state_winner("r1", &publication.publication_digest, valid)
        .unwrap();
    assert!(
        reconciled
            .terminal_publication
            .as_ref()
            .unwrap()
            .qualification_lost
    );
    let mutations: &[fn(&mut NativeTerminalPublication)] = &[
        |publication| publication.retired_state_winners.clear(),
        |publication| {
            publication.retired_state_winners[0]
                .winner
                .resulting_revision += 1
        },
        |publication| {
            publication.retired_state_winners[0].winner.phase =
                NativeTerminalOwnerState::Indeterminate
        },
        |publication| {
            publication.retired_state_winners[0].winner.receipt_digest = "f".repeat(/*n*/ 64)
        },
        |publication| {
            publication.retired_state_winners[0]
                .intent
                .publication_digest = "f".repeat(/*n*/ 64)
        },
        |publication| publication.retired_state_winners[0].owner.owner.generation += 1,
        |publication| publication.basis.owner_state_advanced = false,
        |publication| publication.basis.owner_state_history_digest = None,
        |publication| publication.qualification_lost = false,
    ];
    for mutate in mutations {
        let mut changed = reconciled.clone();
        mutate(changed.terminal_publication.as_mut().unwrap());
        assert!(validate_terminal_state(&changed).is_err());
    }
    assert_eq!(control.native_record("r1"), Some(&reconciled));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn exact_state_history_keeps_failed_and_cancelled_terminals_but_blocks_success() {
    for phase in [
        NativeTerminalOwnerState::Cancelling,
        NativeTerminalOwnerState::Indeterminate,
    ] {
        for (status, expected_phase, expected_terminal) in [
            (
                NativeRunStatus::Completed,
                NativeTerminalPublicationPhase::Indeterminate,
                false,
            ),
            (
                NativeRunStatus::Failed,
                NativeTerminalPublicationPhase::Failed,
                true,
            ),
            (
                NativeRunStatus::Interrupted,
                NativeTerminalPublicationPhase::Cancelled,
                true,
            ),
        ] {
            let path = path("terminal-state-phase");
            let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
            begin(&mut control);
            let before = control
                .settle_native("r1", ready_output(status, Some(4)))
                .unwrap();
            let old = before.terminal_publication.as_ref().unwrap().clone();
            let winner = state_winner_for(&old, phase);
            let reconciled = control
                .reconcile_native_terminal_state_winner("r1", &old.publication_digest, winner)
                .unwrap();
            let publication = reconciled.terminal_publication.as_ref().unwrap().clone();
            assert_eq!(publication.phase, expected_phase);
            assert_eq!(publication.terminal_observed, expected_terminal);
            assert!(publication.basis.owner_state_advanced);
            assert!(publication.qualification_lost);
            assert_eq!(reconciled.observation, before.observation);
            assert_eq!(
                publication.retired_state_winners[0]
                    .intent
                    .publication_digest,
                old.publication_digest
            );
            let done = control
                .acknowledge_native_terminal_publication(
                    "r1",
                    &publication.publication_digest,
                    /*owner_revision*/ 5,
                )
                .unwrap();
            assert_eq!(
                done.terminal_publication.as_ref().unwrap().phase,
                expected_phase
            );
            assert!(
                done.terminal_publication
                    .as_ref()
                    .unwrap()
                    .qualification_lost
            );
            drop(control);
            let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
            assert_eq!(control.native_record("r1"), Some(&done));
            drop(control);
            std::fs::remove_file(path).unwrap();
        }
    }
}

#[test]
fn an_exact_terminal_ack_winner_cannot_later_be_replaced_by_owner_state() {
    let path = path("terminal-state-after-ack");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    begin(&mut control);
    let settled = control
        .settle_native("r1", ready_output(NativeRunStatus::Completed, Some(5)))
        .unwrap();
    let publication = settled.terminal_publication.as_ref().unwrap().clone();
    let acknowledged = control
        .acknowledge_native_terminal_publication(
            "r1",
            &publication.publication_digest,
            /*owner_revision*/ 4,
        )
        .unwrap();
    let bytes = read_held_journal(&mut control, &path).unwrap();
    for phase in [
        NativeTerminalOwnerState::Cancelling,
        NativeTerminalOwnerState::Indeterminate,
    ] {
        assert!(
            control
                .reconcile_native_terminal_state_winner(
                    "r1",
                    &publication.publication_digest,
                    state_winner_for(&publication, phase),
                )
                .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&acknowledged));
        assert_eq!(read_held_journal(&mut control, &path).unwrap(), bytes);
    }
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn maximum_state_winner_encoding_fits_its_reserved_bytes_and_keeps_final_ack_space() {
    let mut owner = entered_owner();
    owner.owner.run_id = "A".repeat(/*n*/ 128);
    owner.owner.generation = u64::MAX;
    owner.owner.expected_revision = u64::MAX - 3;
    owner.owner_revision = u64::MAX - 2;
    owner.authority_epoch = u64::MAX;
    owner.deadline_ms = u64::MAX;
    let event = Event::TerminalStateWinner {
        request_id: "A".repeat(/*n*/ 128),
        publication_digest: "f".repeat(/*n*/ 64),
        winner: NativeTerminalStateWinner {
            owner,
            resulting_revision: u64::MAX - 1,
            phase: NativeTerminalOwnerState::Indeterminate,
            receipt_digest: "f".repeat(/*n*/ 64),
        },
    };
    let encoded = format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(&event).unwrap()
    );
    assert!((encoded.len() as u64) < TERMINAL_STATE_WINNER_HEADROOM_BYTES);
    let remaining =
        TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES - 2 * TERMINAL_STATE_WINNER_HEADROOM_BYTES;
    let acknowledgement = Event::TerminalPublicationAcknowledged {
        request_id: "A".repeat(/*n*/ 128),
        publication_digest: "f".repeat(/*n*/ 64),
        owner_revision: u64::MAX,
    };
    let encoded = format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(&acknowledgement).unwrap()
    );
    assert!((encoded.len() as u64) < remaining);
}
