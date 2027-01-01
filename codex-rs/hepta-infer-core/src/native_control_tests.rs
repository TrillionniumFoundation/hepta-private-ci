use super::*;
use crate::fixture::FixtureError;
use crate::fixture::FixtureValue;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn path(label: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .required_value()
        .as_nanos();
    std::env::temp_dir().join(format!("hepta-native-{label}-{nonce}.journal"))
}

fn request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.to_string(),
        principal_id: "agent-1".to_string(),
        worker_generation: 4,
        model: "actual-model".to_string(),
        payload_digest: "a".repeat(64),
    }
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "thread-1".to_string(),
        model_provider: "provider".to_string(),
        context_digest: "b".repeat(64),
        owner_context_digest: Some("c".repeat(64)),
        codex_payload_digest: Some("e".repeat(64)),
        codex_request_digest: Some("c".repeat(64)),
        app_server_version: Some("1.2.3".to_string()),
        protocol_id: Some("codex.app-server.v2".to_string()),
        codex_source_admission_digest: Some("f".repeat(64)),
        codex_home_digest: Some("1".repeat(64)),
        codex_connection_id: Some(7),
        codex_session_id: Some("session-1".to_string()),
        codex_deadline_ms: Some(10_000),
        codex_authority_epoch: Some(9),
        codex_revocation_revision: Some(3),
        codex_revocation_head_sha256: Some("3".repeat(64)),
        codex_authority_witness_sha256: Some("2".repeat(64)),
    }
}

fn output(status: NativeRunStatus, tokens: Option<u64>) -> NativeRunOutput {
    NativeRunOutput {
        thread_id: "thread-1".to_string(),
        turn_id: "turn-1".to_string(),
        model: "actual-model".to_string(),
        model_provider: "provider".to_string(),
        terminal_observed: status != NativeRunStatus::Indeterminate,
        boundary_status: match status {
            NativeRunStatus::Completed => NativeBoundaryStatus::Succeeded,
            NativeRunStatus::Failed => NativeBoundaryStatus::Failed,
            NativeRunStatus::Interrupted => NativeBoundaryStatus::Interrupted,
            NativeRunStatus::Indeterminate => NativeBoundaryStatus::Indeterminate,
        },
        status,
        output: "observed text".to_string(),
        observed_output_tokens: tokens,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::Unverified,
        codex_terminal_correlation_digest: (status != NativeRunStatus::Indeterminate)
            .then(|| "d".repeat(64)),
    }
}

fn start(control: &mut DurableInferenceControl, id: &str) {
    control.reserve_native(request(id), 1).required_value();
    control.dispatch_native(id, dispatch()).required_value();
    control
        .native_started(id, "turn-1".to_string())
        .required_value();
}

#[test]
fn completed_owner_ready_without_codex_witness_is_not_success() {
    let mut observed = output(NativeRunStatus::Completed, Some(1));
    observed.owner_authority = NativeOwnerAuthority::ObservedReady;
    observed.codex_terminal_correlation_digest = None;
    assert!(!observed.succeeded());

    observed.codex_terminal_correlation_digest = Some("d".repeat(64));
    assert!(observed.succeeded());
}

#[test]
fn duplicate_reopen_preserves_exact_binding_and_reserves_only_once() {
    let path = path("duplicate");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    let reserved = control.reserve_native(request("r1"), 1).required_value();
    assert_eq!(
        control.reserve_native(request("r1"), 1).required_value(),
        reserved
    );
    let mut changed = request("r1");
    changed.worker_generation += 1;
    assert_eq!(control.reserve_native(changed, 1), Err(Error::Conflict));
    assert_eq!(
        control.reserve_native(request("r1"), 2),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    control.dispatch_native("r1", dispatch()).required_value();
    let expected = control.native_record("r1").required_value().clone();
    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(
        reopened.reserve_native(request("r1"), 1).required_value(),
        expected
    );
    assert_eq!(
        reopened.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        reopened.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    drop(reopened);
    std::fs::remove_file(path).required_value();
}

#[test]
fn unknown_execution_holds_slot_and_late_terminal_settles_real_usage() {
    let path = path("unknown");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    let unknown = control
        .settle_native("r1", output(NativeRunStatus::Indeterminate, None))
        .required_value();
    assert_eq!(unknown.state, NativeReservationState::Indeterminate);
    assert_eq!(
        unknown.observation.required_value().observed_output_tokens,
        None
    );
    assert_eq!(
        control.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    // No synthetic u32 cap is allowed to erase an actually observed overrun.
    let terminal = output(NativeRunStatus::Completed, Some(u64::from(u32::MAX) + 1));
    let settled = control
        .settle_native("r1", terminal.clone())
        .required_value();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert_eq!(
        control.settle_native("r1", terminal).required_value(),
        settled
    );
    control.reserve_native(request("r2"), 1).required_value();
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(control.native_record("r1"), Some(&settled));
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn cancellation_intent_and_terminal_failure_do_not_invent_zero_usage() {
    let path = path("cancel");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    let cancelling = control.cancel_native("r1").required_value();
    assert_eq!(control.cancel_native("r1").required_value(), cancelling);
    assert_eq!(
        control.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    let terminal = output(NativeRunStatus::Interrupted, None);
    let interrupted = control
        .settle_native("r1", terminal.clone())
        .required_value();
    assert_eq!(interrupted.state, NativeReservationState::Released);
    assert!(interrupted.cancel_requested);
    assert_eq!(interrupted.observation, Some(terminal));
    start(&mut control, "r2");
    let failed = control
        .settle_native("r2", output(NativeRunStatus::Failed, None))
        .required_value();
    assert_eq!(
        failed.observation.required_value().observed_output_tokens,
        None
    );
    assert_eq!(failed.state, NativeReservationState::Released);
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn completed_after_durable_cancel_keeps_terminal_facts_without_authorizing_success() {
    let path = path("cancelled-completion");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    control.cancel_native("r1").required_value();
    let mut completed = output(NativeRunStatus::Completed, Some(19));
    completed.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert!(completed.succeeded());

    // Preserve the literal historical event on disk. Reading it must apply
    // the cancellation restriction without rewriting older evidence.
    let event = Event::Observe {
        request_id: "r1".to_string(),
        output: completed.clone(),
    };
    control
        .append(&format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).required_value()
        ))
        .required_value();
    drop(control);
    let historical = std::fs::read(&path).required_value();
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    let settled = control.native_record("r1").required_value().clone();
    let observed = settled.observation.as_ref().required_value();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert!(settled.cancel_requested);
    assert_eq!(observed.status, NativeRunStatus::Completed);
    assert_eq!(observed.boundary_status, NativeBoundaryStatus::Cancelled);
    assert_eq!(observed.observed_output_tokens, Some(19));
    assert_eq!(observed.output, completed.output);
    assert!(!observed.succeeded());
    assert_eq!(
        control
            .settle_native("r1", completed.clone())
            .required_value(),
        settled
    );
    drop(control);
    assert_eq!(std::fs::read(&path).required_value(), historical);

    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r2");
    control.cancel_native("r2").required_value();
    let live = control.settle_native("r2", completed).required_value();
    assert_eq!(live.state, NativeReservationState::Released);
    assert_eq!(live.observation, settled.observation);
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn missing_terminal_usage_can_be_completed_without_changing_the_outcome() {
    let path = path("late-usage");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    control
        .settle_native("r1", output(NativeRunStatus::Completed, None))
        .required_value();
    let settled = control
        .settle_native("r1", output(NativeRunStatus::Completed, Some(27)))
        .required_value();
    assert_eq!(
        control.settle_native(
            /*request_id*/ "r1",
            output(NativeRunStatus::Completed, None)
        ),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.settle_native("r1", output(NativeRunStatus::Completed, Some(26))),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.settle_native("r1", output(NativeRunStatus::Failed, Some(27))),
        Err(Error::Conflict)
    );
    let mut mismatched = output(NativeRunStatus::Completed, Some(27));
    mismatched.turn_id = "another-turn".to_string();
    assert_eq!(
        control.settle_native("r1", mismatched),
        Err(Error::AssignmentMismatch)
    );
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(control.native_record("r1"), Some(&settled));
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn pre_dispatch_stop_releases_without_claiming_provider_terminal() {
    let path = path("before");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    let stopped = control
        .stop_native_before_dispatch("r1", "cancelled".to_string())
        .required_value();
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(stopped.observation, None);
    assert_eq!(
        control.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    start(&mut control, "r2");
    assert_eq!(
        control.stop_native_before_dispatch("r2", "cancelled".to_string()),
        Err(Error::InvalidTransition)
    );
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(control.native_record("r1"), Some(&stopped));
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn post_dispatch_pre_turn_stop_is_durable_and_releases_without_provider_terminal() {
    let path = path("finalize-stop");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .required_value();
    let stopped = control
        .stop_native_before_turn_start(token, "cognitive final-use revalidation failed".to_string())
        .required_value();
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(stopped.turn_id, None);
    assert_eq!(stopped.observation, None);
    assert!(stopped.dispatch.is_some());

    control.reserve_native(request("r2"), 1).required_value();
    let (_, too_late_token) = control
        .dispatch_native_with_pre_effect_abort("r2", dispatch())
        .required_value();
    control
        .native_started("r2", "turn-1".to_string())
        .required_value();
    assert_eq!(
        control.stop_native_before_turn_start(too_late_token, "too late".to_string()),
        Err(Error::InvalidTransition)
    );

    drop(control);
    let control = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(control.native_record("r1"), Some(&stopped));
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn one_shot_pre_effect_abort_releases_only_the_live_write_ahead() {
    let path = path("pre-effect-abort");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .required_value();
    let stopped = control
        .abort_native_before_effect(token, "final-use denied before send".to_string())
        .required_value();
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(
        stopped.pre_dispatch_stop.as_deref(),
        Some("final-use denied before send")
    );
    assert_eq!(stopped.observation, None);
    control.reserve_native(request("r2"), 1).required_value();

    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(reopened.native_record("r1"), Some(&stopped));
    assert_eq!(
        reopened.stop_native_before_dispatch("r1", "already stopped".to_string()),
        Err(Error::InvalidTransition)
    );
    drop(reopened);
    std::fs::remove_file(path).required_value();
}

#[test]
fn lost_pre_effect_abort_token_becomes_reconcile_only_on_reopen() {
    let path = path("pre-effect-recovery");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .required_value();
    drop(token);
    drop(control);

    let mut reopened = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(
        reopened.native_record("r1").required_value().state,
        NativeReservationState::Dispatching
    );
    assert_eq!(
        reopened.stop_native_before_dispatch("r1", "recovered".to_string()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        reopened.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    drop(reopened);
    std::fs::remove_file(path).required_value();
}

#[test]
fn explicit_dispatch_rejection_releases_without_claiming_provider_terminal() {
    let path = path("dispatch-rejected");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    control.dispatch_native("r1", dispatch()).required_value();
    let rejection = NativeDispatchRejection {
        status: NativeDispatchRejectionStatus::Overloaded,
        reason: "Server overloaded; retry later.".to_string(),
        response_digest: "e".repeat(64),
        retry_safe_before_admission: true,
    };
    let rejected = control
        .reject_native_before_start("r1", rejection.clone())
        .required_value();
    assert_eq!(rejected.state, NativeReservationState::Released);
    assert_eq!(rejected.dispatch_rejection, Some(rejection));
    assert_eq!(rejected.observation, None);
    assert_eq!(rejected.turn_id, None);
    control.reserve_native(request("r2"), 1).required_value();
    drop(control);

    let control = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(control.native_record("r1"), Some(&rejected));
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn generic_dispatch_rejection_holds_slot_when_pre_admission_is_not_proven() {
    let path = path("dispatch-rejected-unknown");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    control.dispatch_native("r1", dispatch()).required_value();
    let rejection = NativeDispatchRejection {
        status: NativeDispatchRejectionStatus::Rejected,
        reason: "application error after dispatch".to_string(),
        response_digest: "f".repeat(64),
        retry_safe_before_admission: false,
    };
    let rejected = control
        .reject_native_before_start("r1", rejection.clone())
        .required_value();
    assert_eq!(rejected.state, NativeReservationState::Indeterminate);
    assert_eq!(rejected.dispatch_rejection, Some(rejection));
    assert_eq!(rejected.observation, None);
    assert_eq!(
        control.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn codex_bound_terminal_requires_adapter_correlation_witness() {
    let path = path("terminal-witness");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    let mut dishonest = output(NativeRunStatus::Completed, Some(1));
    dishonest.codex_terminal_correlation_digest = None;
    assert_eq!(
        control.settle_native("r1", dishonest),
        Err(Error::TerminalObservationMissing)
    );
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn journal_byte_budget_rejects_before_append_and_replay_checks_actual_bytes() {
    use std::io::Write;
    let path = path("byte-budget");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    let mut observed = output(NativeRunStatus::Completed, Some(0));
    observed.output = "x".repeat(1024 * 1024);
    for tokens in 0..128 {
        observed.observed_output_tokens = Some(tokens);
        let before = control.native_record("r1").required_value().clone();
        let bytes_before = std::fs::metadata(&path).required_value().len();
        match control.settle_native("r1", observed.clone()) {
            Ok(_) => continue,
            Err(error) => {
                assert_eq!(error, Error::CapacityExceeded);
                assert_eq!(control.native_record("r1"), Some(&before));
                assert_eq!(
                    std::fs::metadata(&path).required_value().len(),
                    bytes_before
                );
                assert!(bytes_before > super::super::MAX_JOURNAL_BYTES / 2);
                break;
            }
        }
    }
    let expected = control.native_record("r1").required_value().clone();
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(control.native_record("r1"), Some(&expected));
    drop(control);
    // A syntactically valid extra observation still exceeds the total budget.
    let event = Event::Observe {
        request_id: "r1".to_string(),
        output: observed,
    };
    let json = serde_json::to_string(&event).required_value();
    let mut file = std::fs::OpenOptions::new()
        .append(true)
        .open(&path)
        .required_value();
    writeln!(file, "{JOURNAL_PREFIX}{json}").required_value();
    drop(file);
    let oversized_bytes = std::fs::metadata(&path).required_value().len();
    assert!(matches!(
        DurableInferenceControl::open(&path, 8),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(
        std::fs::metadata(&path).required_value().len(),
        oversized_bytes
    );
    std::fs::remove_file(path).required_value();
}

#[test]
fn oversized_and_incomplete_lines_are_rejected_without_truncation() {
    let path = path("line-budget");
    let mut oversized = vec![b'x'; super::super::MAX_JOURNAL_LINE_BYTES + 1];
    oversized.push(b'\n');
    std::fs::write(&path, &oversized).required_value();
    assert!(matches!(
        DurableInferenceControl::open(&path, 8),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(
        std::fs::metadata(&path).required_value().len(),
        oversized.len() as u64
    );
    std::fs::remove_file(&path).required_value();
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    drop(control);
    let file = std::fs::OpenOptions::new()
        .write(true)
        .open(&path)
        .required_value();
    let truncated_length = file.metadata().required_value().len() - 1;
    file.set_len(truncated_length).required_value();
    drop(file);
    assert!(matches!(
        DurableInferenceControl::open(&path, 8),
        Err(Error::CorruptJournal("incomplete line"))
    ));
    assert_eq!(
        std::fs::metadata(&path).required_value().len(),
        truncated_length
    );
    std::fs::remove_file(path).required_value();
}

#[test]
fn late_completed_releases_slot_without_erasing_authority_loss() {
    let path = path("authority-loss");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    control.cancel_native("r1").required_value();
    let mut interrupted_observation = output(NativeRunStatus::Indeterminate, Some(42));
    interrupted_observation.owner_authority = NativeOwnerAuthority::Lost {
        reason: "owner generation fenced".to_string(),
    };
    control
        .settle_native("r1", interrupted_observation.clone())
        .required_value();
    let mut terminal = interrupted_observation;
    terminal.status = NativeRunStatus::Completed;
    terminal.boundary_status = NativeBoundaryStatus::Quarantined;
    terminal.terminal_observed = true;
    terminal.codex_terminal_correlation_digest = Some("d".repeat(64));
    let settled = control
        .settle_native("r1", terminal.clone())
        .required_value();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert!(settled.cancel_requested);
    assert_eq!(settled.observation, Some(terminal.clone()));
    assert!(!terminal.succeeded());
    control.reserve_native(request("r2"), 1).required_value();
    let mut dishonest_upgrade = terminal;
    dishonest_upgrade.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert_eq!(
        control.settle_native("r1", dishonest_upgrade),
        Err(Error::Conflict)
    );
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).required_value();
    assert_eq!(control.native_record("r1"), Some(&settled));
    assert!(
        !control
            .native_record("r1")
            .required_value()
            .observation
            .as_ref()
            .required_value()
            .succeeded()
    );
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn legacy_journal_completion_without_authority_cannot_be_replayed_as_success() {
    let path = path("legacy-authority");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    start(&mut control, "r1");
    let mut old_output = output(NativeRunStatus::Completed, Some(19));
    old_output.owner_authority = NativeOwnerAuthority::ObservedReady;
    let event = Event::Observe {
        request_id: "r1".to_string(),
        output: old_output,
    };
    let mut json = serde_json::to_value(event).required_value();
    json["Observe"]["output"]
        .as_object_mut()
        .required_value()
        .remove("owner_authority");
    // Write an actual pre-upgrade observation record with the field absent.
    control
        .append(&format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&json).required_value()
        ))
        .required_value();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    let mut replayed = control
        .native_record("r1")
        .required_value()
        .observation
        .clone()
        .required_value();
    assert_eq!(replayed.owner_authority, NativeOwnerAuthority::Unverified);
    assert_eq!(replayed.status, NativeRunStatus::Completed);
    assert_eq!(replayed.observed_output_tokens, Some(19));
    assert!(!replayed.succeeded());
    // Later token evidence must not retroactively authorize the old attempt.
    replayed.observed_output_tokens = Some(20);
    control
        .settle_native("r1", replayed.clone())
        .required_value();
    replayed.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert_eq!(control.settle_native("r1", replayed), Err(Error::Conflict));
    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn historical_codex_dispatch_without_frontier_reopens_but_cannot_upgrade_to_success() {
    let path = path("historical-codex-frontier");
    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    control.reserve_native(request("r1"), 1).required_value();
    let mut historical = dispatch();
    historical.codex_authority_epoch = None;
    historical.codex_revocation_revision = None;
    historical.codex_revocation_head_sha256 = None;
    control.dispatch_native("r1", historical).required_value();
    control
        .native_started("r1", "turn-1".to_string())
        .required_value();
    drop(control);

    let mut control = DurableInferenceControl::open(&path, 8).required_value();
    let reopened = control.native_record("r1").required_value();
    assert_eq!(
        reopened
            .dispatch
            .as_ref()
            .required_value()
            .codex_revocation_revision,
        None
    );

    let mut observed = output(NativeRunStatus::Completed, Some(7));
    observed.owner_authority = NativeOwnerAuthority::ObservedReady;
    let settled = control.settle_native("r1", observed).required_value();
    let terminal = settled.observation.required_value();
    assert_eq!(terminal.status, NativeRunStatus::Completed);
    assert!(terminal.terminal_observed);
    assert_eq!(terminal.boundary_status, NativeBoundaryStatus::Quarantined);
    assert!(!terminal.succeeded());
    assert!(
        terminal
            .stop_reason
            .as_deref()
            .is_some_and(|reason| reason.contains("lacks claim-time authority frontier"))
    );

    drop(control);
    std::fs::remove_file(path).required_value();
}

#[test]
fn native_incremental_slot_counter_replays_across_many_released_records() {
    let location = path("native-incremental-slots");
    {
        let mut owner = DurableInferenceControl::open(&location, 512).required_value();
        for index in 0..128 {
            let id = format!("released-{index}");
            owner.reserve_native(request(&id), 1).required_value();
            assert_eq!(
                owner
                    .reserve_native(request(&format!("blocked-{index}")), 1)
                    .required_error()
                    .to_string(),
                Error::CapacityExceeded.to_string()
            );
            let released = owner
                .stop_native_before_dispatch(&id, "proven-before-effect".to_string())
                .required_value();
            assert_eq!(released.state, NativeReservationState::Released);
        }
        owner.reserve_native(request("active"), 1).required_value();
    }
    {
        let mut recovered = DurableInferenceControl::open(&location, 512).required_value();
        assert_eq!(
            recovered
                .reserve_native(request("fenced"), 1)
                .required_error()
                .to_string(),
            Error::CapacityExceeded.to_string()
        );
        recovered
            .stop_native_before_dispatch("active", "proven-before-effect".to_string())
            .required_value();
        recovered
            .reserve_native(request("after-reopen"), 1)
            .required_value();
    }
    std::fs::remove_file(location).required_value();
}
