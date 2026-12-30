use super::*;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[path = "native_terminal_publication_tests.rs"]
mod terminal_publication_tests;

#[path = "native_turn_material_tests.rs"]
mod material_tests;

#[path = "native_maintenance_tests.rs"]
mod maintenance;

#[path = "native_incremental_tests.rs"]
mod incremental;

fn path(label: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    std::env::temp_dir().join(format!("hepta-native-{label}-{nonce}.journal"))
}

// Read the complete committed bytes without opening a competing Windows handle.
// This module is test-only. Keep the owner lock held and restore its seek position.
fn read_held_journal(
    control: &mut DurableInferenceControl,
    path: &std::path::Path,
) -> std::io::Result<Vec<u8>> {
    #[cfg(windows)]
    {
        use std::io::Read;
        use std::io::Seek;
        use std::io::SeekFrom;

        assert_eq!(control.path.as_path(), path, "the original journal path");
        let position = control.file.stream_position()?;
        let result: std::io::Result<Vec<u8>> = (|| {
            control.file.rewind()?;
            let mut bytes = Vec::new();
            control.file.read_to_end(&mut bytes)?;
            Ok(bytes)
        })();
        control.file.seek(SeekFrom::Start(position))?;
        result
    }
    #[cfg(not(windows))]
    {
        let _ = control;
        std::fs::read(path)
    }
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
    control
        .reserve_native(request(id), /*maximum_in_flight*/ 1)
        .unwrap();
    control.dispatch_native(id, dispatch()).unwrap();
    control.native_started(id, "turn-1".to_string()).unwrap();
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
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let reserved = control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    assert_eq!(
        control
            .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
            .unwrap(),
        reserved
    );
    let mut changed = request("r1");
    changed.worker_generation += 1;
    assert_eq!(
        control.reserve_native(changed, /*maximum_in_flight*/ 1),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.reserve_native(request("r1"), /*maximum_in_flight*/ 2),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    control.dispatch_native("r1", dispatch()).unwrap();
    let expected = control.native_record("r1").unwrap().clone();
    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        reopened
            .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
            .unwrap(),
        expected
    );
    assert_eq!(
        reopened.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        reopened.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn unknown_execution_holds_slot_and_late_terminal_settles_real_usage() {
    let path = path("unknown");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    let unknown = control
        .settle_native(
            "r1",
            output(NativeRunStatus::Indeterminate, /*tokens*/ None),
        )
        .unwrap();
    assert_eq!(unknown.state, NativeReservationState::Indeterminate);
    assert_eq!(unknown.observation.unwrap().observed_output_tokens, None);
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    // No synthetic u32 cap is allowed to erase an actually observed overrun.
    let terminal = output(NativeRunStatus::Completed, Some(u64::from(u32::MAX) + 1));
    let settled = control.settle_native("r1", terminal.clone()).unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert_eq!(control.settle_native("r1", terminal).unwrap(), settled);
    control
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&settled));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn cancellation_intent_and_terminal_failure_do_not_invent_zero_usage() {
    let path = path("cancel");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    let cancelling = control.cancel_native("r1").unwrap();
    assert_eq!(control.cancel_native("r1").unwrap(), cancelling);
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    let terminal = output(NativeRunStatus::Interrupted, /*tokens*/ None);
    let interrupted = control.settle_native("r1", terminal.clone()).unwrap();
    assert_eq!(interrupted.state, NativeReservationState::Released);
    assert!(interrupted.cancel_requested);
    assert_eq!(interrupted.observation, Some(terminal));
    start(&mut control, "r2");
    let failed = control
        .settle_native("r2", output(NativeRunStatus::Failed, /*tokens*/ None))
        .unwrap();
    assert_eq!(failed.observation.unwrap().observed_output_tokens, None);
    assert_eq!(failed.state, NativeReservationState::Released);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn completed_after_durable_cancel_keeps_terminal_facts_without_authorizing_success() {
    let path = path("cancelled-completion");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    control.cancel_native("r1").unwrap();
    let mut completed = output(NativeRunStatus::Completed, Some(19));
    completed.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert!(completed.succeeded());

    // Preserve the literal historical event on disk. Reading it must apply
    // the cancellation restriction without rewriting older evidence.
    let event = Event::Observe {
        protected_output: None,
        request_id: "r1".to_string(),
        output: completed.clone(),
    };
    control
        .append(&format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).unwrap()
        ))
        .unwrap();
    drop(control);
    let historical = std::fs::read(&path).unwrap();
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let settled = control.native_record("r1").unwrap().clone();
    let observed = settled.observation.as_ref().unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert!(settled.cancel_requested);
    assert_eq!(observed.status, NativeRunStatus::Completed);
    assert_eq!(observed.boundary_status, NativeBoundaryStatus::Cancelled);
    assert_eq!(observed.observed_output_tokens, Some(19));
    assert_eq!(observed.output, completed.output);
    assert!(!observed.succeeded());
    assert_eq!(
        control.settle_native("r1", completed.clone()).unwrap(),
        settled
    );
    drop(control);
    assert_eq!(std::fs::read(&path).unwrap(), historical);

    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r2");
    control.cancel_native("r2").unwrap();
    let live = control.settle_native("r2", completed).unwrap();
    assert_eq!(live.state, NativeReservationState::Released);
    assert_eq!(live.observation, settled.observation);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn missing_terminal_usage_can_be_completed_without_changing_the_outcome() {
    let path = path("late-usage");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    control
        .settle_native("r1", output(NativeRunStatus::Completed, /*tokens*/ None))
        .unwrap();
    let settled = control
        .settle_native("r1", output(NativeRunStatus::Completed, Some(27)))
        .unwrap();
    assert_eq!(
        control.settle_native(
            /*request_id*/ "r1",
            output(NativeRunStatus::Completed, /*tokens*/ None)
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
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&settled));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn pre_dispatch_stop_releases_without_claiming_provider_terminal() {
    let path = path("before");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let stopped = control
        .stop_native_before_dispatch("r1", "cancelled".to_string())
        .unwrap();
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
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&stopped));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn post_dispatch_pre_turn_stop_is_durable_and_releases_without_provider_terminal() {
    let path = path("finalize-stop");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    let stopped = control
        .stop_native_before_turn_start(token, "cognitive final-use revalidation failed".to_string())
        .unwrap();
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(stopped.turn_id, None);
    assert_eq!(stopped.observation, None);
    assert!(stopped.dispatch.is_some());

    control
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();
    let (_, too_late_token) = control
        .dispatch_native_with_pre_effect_abort("r2", dispatch())
        .unwrap();
    control.native_started("r2", "turn-1".to_string()).unwrap();
    assert_eq!(
        control.stop_native_before_turn_start(too_late_token, "too late".to_string()),
        Err(Error::InvalidTransition)
    );

    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&stopped));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn one_shot_pre_effect_abort_releases_only_the_live_write_ahead() {
    let path = path("pre-effect-abort");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    let stopped = control
        .abort_native_before_effect(token, "final-use denied before send".to_string())
        .unwrap();
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(
        stopped.pre_dispatch_stop.as_deref(),
        Some("final-use denied before send")
    );
    assert_eq!(stopped.observation, None);
    control
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();

    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("r1"), Some(&stopped));
    assert_eq!(
        reopened.stop_native_before_dispatch("r1", "already stopped".to_string()),
        Err(Error::InvalidTransition)
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn lost_pre_effect_abort_token_becomes_reconcile_only_on_reopen() {
    let path = path("pre-effect-recovery");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    drop(token);
    drop(control);

    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        reopened.native_record("r1").unwrap().state,
        NativeReservationState::Dispatching
    );
    assert_eq!(
        reopened.stop_native_before_dispatch("r1", "recovered".to_string()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        reopened.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn explicit_dispatch_rejection_releases_without_claiming_provider_terminal() {
    let path = path("dispatch-rejected");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control.dispatch_native("r1", dispatch()).unwrap();
    let rejection = NativeDispatchRejection {
        status: NativeDispatchRejectionStatus::Overloaded,
        reason: "Server overloaded; retry later.".to_string(),
        response_digest: "e".repeat(64),
        retry_safe_before_admission: true,
    };
    let rejected = control
        .reject_native_before_start("r1", rejection.clone())
        .unwrap();
    assert_eq!(rejected.state, NativeReservationState::Released);
    assert_eq!(rejected.dispatch_rejection, Some(rejection));
    assert_eq!(rejected.observation, None);
    assert_eq!(rejected.turn_id, None);
    control
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();
    drop(control);

    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&rejected));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn generic_dispatch_rejection_holds_slot_when_pre_admission_is_not_proven() {
    let path = path("dispatch-rejected-unknown");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control.dispatch_native("r1", dispatch()).unwrap();
    let rejection = NativeDispatchRejection {
        status: NativeDispatchRejectionStatus::Rejected,
        reason: "application error after dispatch".to_string(),
        response_digest: "f".repeat(64),
        retry_safe_before_admission: false,
    };
    let rejected = control
        .reject_native_before_start("r1", rejection.clone())
        .unwrap();
    assert_eq!(rejected.state, NativeReservationState::Indeterminate);
    assert_eq!(rejected.dispatch_rejection, Some(rejection));
    assert_eq!(rejected.observation, None);
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn codex_bound_terminal_requires_adapter_correlation_witness() {
    let path = path("terminal-witness");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    let mut dishonest = output(NativeRunStatus::Completed, Some(1));
    dishonest.codex_terminal_correlation_digest = None;
    assert_eq!(
        control.settle_native("r1", dishonest),
        Err(Error::TerminalObservationMissing)
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn journal_byte_budget_rejects_before_append_and_replay_checks_actual_bytes() {
    use std::io::Write;

    use codex_hepta_types::Digest32;

    use crate::durable_control::capture::native_capture_request_v1;

    let path = path("byte-budget");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    // Retain a completed capture at its original native record cut. This is a
    // real shared-journal history which native-only compaction cannot replace.
    start(&mut control, "capture-owner");
    let mut captured_output = output(NativeRunStatus::Completed, Some(0));
    captured_output.owner_authority = NativeOwnerAuthority::ObservedReady;
    let captured_native = control
        .settle_native("capture-owner", captured_output)
        .unwrap();
    let capture = native_capture_request_v1(
        &captured_native,
        Digest32::of_bytes(b"ledger"),
        Digest32::of_bytes(b"observer"),
        Digest32::of_bytes(b"predecessor"),
        "{}".to_string(),
    )
    .unwrap();
    control.begin_native_capture(capture.clone()).unwrap();
    let captured = control
        .record_native_capture_response(
            "capture-owner",
            &capture.attempt_id,
            &capture.request_digest,
            "{}".to_string(),
        )
        .unwrap();
    assert_eq!(control.capture.pending_response_bytes(), 0);
    start(&mut control, "r1");
    let mut observed = output(NativeRunStatus::Completed, Some(0));
    observed.output = "x".repeat(1024 * 1024);
    let mut rejected = false;
    for tokens in 0..128 {
        observed.observed_output_tokens = Some(tokens);
        // Token-only refinements deliberately use a small event. Change a
        // permitted observation field so every iteration persists the payload.
        observed.stop_reason = Some(format!("byte-budget-{tokens}"));
        let before = control.native_record("r1").unwrap().clone();
        let bytes_before = std::fs::metadata(&path).unwrap().len();
        match control.settle_native("r1", observed.clone()) {
            Ok(_) => continue,
            Err(error) => {
                assert_eq!(error, Error::CapacityExceeded);
                assert_eq!(control.native_record("r1"), Some(&before));
                assert_eq!(std::fs::metadata(&path).unwrap().len(), bytes_before);
                assert!(bytes_before > super::super::MAX_JOURNAL_BYTES / 2);
                assert_eq!(control.native.checkpoint_generation, 0);
                assert_eq!(
                    control.native_capture_record("capture-owner").unwrap(),
                    Some(&captured)
                );
                rejected = true;
                break;
            }
        }
    }
    assert!(
        rejected,
        "the fixture must reach the real journal byte limit"
    );
    let expected = control.native_record("r1").unwrap().clone();
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&expected));
    assert_eq!(
        control.native_capture_record("capture-owner").unwrap(),
        Some(&captured)
    );
    drop(control);
    // A syntactically valid extra observation still exceeds the total budget.
    let event = Event::Observe {
        protected_output: None,
        request_id: "r1".to_string(),
        output: observed,
    };
    let json = serde_json::to_string(&event).unwrap();
    let mut file = std::fs::OpenOptions::new()
        .append(true)
        .open(&path)
        .unwrap();
    writeln!(file, "{JOURNAL_PREFIX}{json}").unwrap();
    drop(file);
    let oversized_bytes = std::fs::metadata(&path).unwrap().len();
    assert!(oversized_bytes > super::super::MAX_JOURNAL_BYTES);
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(std::fs::metadata(&path).unwrap().len(), oversized_bytes);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn oversized_and_incomplete_lines_are_rejected_without_truncation() {
    let path = path("line-budget");
    let mut oversized = vec![b'x'; super::super::MAX_JOURNAL_LINE_BYTES + 1];
    oversized.push(b'\n');
    std::fs::write(&path, &oversized).unwrap();
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(
        std::fs::metadata(&path).unwrap().len(),
        oversized.len() as u64
    );
    std::fs::remove_file(&path).unwrap();
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    drop(control);
    let file = std::fs::OpenOptions::new().write(true).open(&path).unwrap();
    let truncated_length = file.metadata().unwrap().len() - 1;
    file.set_len(truncated_length).unwrap();
    drop(file);
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(Error::CorruptJournal("incomplete line"))
    ));
    assert_eq!(std::fs::metadata(&path).unwrap().len(), truncated_length);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn late_completed_releases_slot_without_erasing_authority_loss() {
    let path = path("authority-loss");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    control.cancel_native("r1").unwrap();
    let mut interrupted_observation = output(NativeRunStatus::Indeterminate, Some(42));
    interrupted_observation.owner_authority = NativeOwnerAuthority::Lost {
        reason: "owner generation fenced".to_string(),
    };
    control
        .settle_native("r1", interrupted_observation.clone())
        .unwrap();
    let mut terminal = interrupted_observation;
    terminal.status = NativeRunStatus::Completed;
    terminal.boundary_status = NativeBoundaryStatus::Quarantined;
    terminal.terminal_observed = true;
    terminal.codex_terminal_correlation_digest = Some("d".repeat(64));
    let settled = control.settle_native("r1", terminal.clone()).unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert!(settled.cancel_requested);
    assert_eq!(settled.observation, Some(terminal.clone()));
    assert!(!terminal.succeeded());
    control
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();
    let mut dishonest_upgrade = terminal;
    dishonest_upgrade.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert_eq!(
        control.settle_native("r1", dishonest_upgrade),
        Err(Error::Conflict)
    );
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&settled));
    assert!(
        !control
            .native_record("r1")
            .unwrap()
            .observation
            .as_ref()
            .unwrap()
            .succeeded()
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn legacy_journal_completion_without_authority_cannot_be_replayed_as_success() {
    let path = path("legacy-authority");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    start(&mut control, "r1");
    let mut old_output = output(NativeRunStatus::Completed, Some(19));
    old_output.owner_authority = NativeOwnerAuthority::ObservedReady;
    let event = Event::Observe {
        protected_output: None,
        request_id: "r1".to_string(),
        output: old_output,
    };
    let mut json = serde_json::to_value(event).unwrap();
    json["Observe"]["output"]
        .as_object_mut()
        .unwrap()
        .remove("owner_authority");
    // Write an actual pre-upgrade observation record with the field absent.
    control
        .append(&format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&json).unwrap()
        ))
        .unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let mut replayed = control
        .native_record("r1")
        .unwrap()
        .observation
        .clone()
        .unwrap();
    assert_eq!(replayed.owner_authority, NativeOwnerAuthority::Unverified);
    assert_eq!(replayed.status, NativeRunStatus::Completed);
    assert_eq!(replayed.observed_output_tokens, Some(19));
    assert!(!replayed.succeeded());
    // Later token evidence must not retroactively authorize the old attempt.
    replayed.observed_output_tokens = Some(20);
    control.settle_native("r1", replayed.clone()).unwrap();
    replayed.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert_eq!(control.settle_native("r1", replayed), Err(Error::Conflict));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn historical_codex_dispatch_without_frontier_reopens_but_cannot_upgrade_to_success() {
    let path = path("historical-codex-frontier");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let mut historical = dispatch();
    historical.codex_authority_epoch = None;
    historical.codex_revocation_revision = None;
    historical.codex_revocation_head_sha256 = None;
    control.dispatch_native("r1", historical).unwrap();
    control.native_started("r1", "turn-1".to_string()).unwrap();
    drop(control);

    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let reopened = control.native_record("r1").unwrap();
    assert_eq!(
        reopened
            .dispatch
            .as_ref()
            .unwrap()
            .codex_revocation_revision,
        None
    );

    let mut observed = output(NativeRunStatus::Completed, Some(7));
    observed.owner_authority = NativeOwnerAuthority::ObservedReady;
    let settled = control.settle_native("r1", observed).unwrap();
    let terminal = settled.observation.unwrap();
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
    std::fs::remove_file(path).unwrap();
}

#[test]
fn native_incremental_slot_counter_replays_across_many_released_records() {
    let location = path("native-incremental-slots");
    {
        let mut owner = DurableInferenceControl::open(&location, /*capacity*/ 512).unwrap();
        for index in 0..128 {
            let id = format!("released-{index}");
            owner
                .reserve_native(request(&id), /*maximum_in_flight*/ 1)
                .unwrap();
            assert_eq!(
                owner
                    .reserve_native(
                        request(&format!("blocked-{index}")),
                        /*maximum_in_flight*/ 1
                    )
                    .unwrap_err()
                    .to_string(),
                Error::CapacityExceeded.to_string()
            );
            let released = owner
                .stop_native_before_dispatch(&id, "proven-before-effect".to_string())
                .unwrap();
            assert_eq!(released.state, NativeReservationState::Released);
        }
        owner
            .reserve_native(request("active"), /*maximum_in_flight*/ 1)
            .unwrap();
    }
    {
        let mut recovered = DurableInferenceControl::open(&location, /*capacity*/ 512).unwrap();
        assert_eq!(
            recovered
                .reserve_native(request("fenced"), /*maximum_in_flight*/ 1)
                .unwrap_err()
                .to_string(),
            Error::CapacityExceeded.to_string()
        );
        recovered
            .stop_native_before_dispatch("active", "proven-before-effect".to_string())
            .unwrap();
        recovered
            .reserve_native(request("after-reopen"), /*maximum_in_flight*/ 1)
            .unwrap();
    }
    std::fs::remove_file(location).unwrap();
}

fn owner_binding() -> NativeOwnerBinding {
    NativeOwnerBinding {
        run_id: "run.1".to_string(),
        generation: 4,
        expected_revision: 2,
        request_digest: "c".repeat(/*n*/ 64),
        context_digest: "7".repeat(/*n*/ 64),
        compilation_receipt_digest: "8".repeat(/*n*/ 64),
    }
}

#[test]
fn pre_effect_outbox_retains_capacity_until_exact_owner_ack_is_durable() {
    use pretty_assertions::assert_eq;
    let path = path("owner-outbox");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let physical = dispatch();
    control.bind_native_owner("r1", owner_binding()).unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", physical)
        .unwrap();
    let pending = control
        .abort_native_before_effect(token, "cancelled".to_string())
        .unwrap();
    assert_eq!(pending.state, NativeReservationState::AbortPendingOwner);
    assert!(pending.turn_id.is_none());
    assert!(pending.observation.is_none());
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert!(control.cancel_native("r1").is_err());
    assert!(
        control
            .settle_native("r1", output(NativeRunStatus::Completed, /*tokens*/ None))
            .is_err()
    );
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&pending));
    assert!(
        control
            .dispatch_native_with_pre_effect_abort("r1", dispatch())
            .is_err()
    );
    for (reason, revision) in [("changed", 3), ("cancelled", 4)] {
        assert!(
            control
                .acknowledge_native_owner_abort("r1", owner_binding(), reason.to_string(), revision)
                .is_err()
        );
    }
    let released = control
        .acknowledge_native_owner_abort(
            "r1",
            owner_binding(),
            "cancelled".to_string(),
            /*owner_revision*/ 3,
        )
        .unwrap();
    assert_eq!(released.state, NativeReservationState::Released);
    assert_eq!(
        control
            .acknowledge_native_owner_abort(
                "r1",
                owner_binding(),
                "cancelled".to_string(),
                /*owner_revision*/ 3
            )
            .unwrap(),
        released
    );
    control
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&released));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn reserved_owner_abort_is_recoverable_without_a_provider_dispatch() {
    use pretty_assertions::assert_eq;
    let path = path("reserved-owner");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let pending = control
        .stop_native_with_owner("r1", owner_binding(), "preflight denied".to_string())
        .unwrap();
    assert_eq!(pending.state, NativeReservationState::AbortPendingOwner);
    assert!(pending.dispatch.is_none());
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&pending));
    let mut wrong = owner_binding();
    wrong.request_digest = "d".repeat(/*n*/ 64);
    assert!(
        control
            .acknowledge_native_owner_abort(
                "r1",
                wrong,
                "preflight denied".to_string(),
                /*owner_revision*/ 3
            )
            .is_err()
    );
    control
        .acknowledge_native_owner_abort(
            "r1",
            owner_binding(),
            "preflight denied".to_string(),
            /*owner_revision*/ 3,
        )
        .unwrap();
    assert!(control.dispatch_native("r1", dispatch()).is_err());
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn owner_abort_checkpoint_preserves_charge_and_rejects_changed_ack_without_writes() {
    use pretty_assertions::assert_eq;
    let directory = path("owner-checkpoint").with_extension("directory");
    std::fs::create_dir(&directory).unwrap();
    let journal = directory.join("control.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let pending = control
        .stop_native_with_owner("r1", owner_binding(), "preflight denied".to_string())
        .unwrap();
    control.compact_native_journal().unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&pending));
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    let before_bytes = read_held_journal(&mut control, &journal).unwrap();
    let mutations: &[fn(&mut NativeOwnerBinding)] = &[
        |v| v.run_id.push_str("-other"),
        |v| v.generation += 1,
        |v| v.expected_revision += 1,
        |v| v.request_digest = "d".repeat(/*n*/ 64),
        |v| v.context_digest = "d".repeat(/*n*/ 64),
        |v| v.compilation_receipt_digest = "d".repeat(/*n*/ 64),
    ];
    for mutate in mutations {
        let mut changed = owner_binding();
        mutate(&mut changed);
        assert!(
            control
                .acknowledge_native_owner_abort(
                    "r1",
                    changed,
                    "preflight denied".to_string(),
                    /*owner_revision*/ 3,
                )
                .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&pending));
        assert_eq!(
            read_held_journal(&mut control, &journal).unwrap(),
            before_bytes
        );
    }
    let released = control
        .acknowledge_native_owner_abort(
            "r1",
            owner_binding(),
            "preflight denied".to_string(),
            /*owner_revision*/ 3,
        )
        .unwrap();
    let committed_bytes = read_held_journal(&mut control, &journal).unwrap();
    assert_eq!(
        control
            .acknowledge_native_owner_abort(
                "r1",
                owner_binding(),
                "preflight denied".to_string(),
                /*owner_revision*/ 3,
            )
            .unwrap(),
        released
    );
    assert_eq!(
        read_held_journal(&mut control, &journal).unwrap(),
        committed_bytes
    );
    control.compact_native_journal().unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&released));
    assert!(released.observation.is_none());
    drop(control);
    std::fs::remove_dir_all(directory).unwrap();
}

#[test]
fn public_owner_stop_cannot_replace_the_dispatch_token_or_change_codex_binding() {
    use pretty_assertions::assert_eq;
    let path = path("owner-public-stop");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let bound = control.bind_native_owner("r1", owner_binding()).unwrap();
    let mut wrong = dispatch();
    wrong.codex_request_digest = Some("d".repeat(/*n*/ 64));
    assert!(
        control
            .dispatch_native_with_pre_effect_abort("r1", wrong)
            .is_err()
    );
    assert_eq!(control.native_record("r1"), Some(&bound));
    let (dispatched, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    assert!(
        control
            .stop_native_with_owner(
                "r1",
                owner_binding(),
                "cannot manufacture proof".to_string(),
            )
            .is_err()
    );
    assert_eq!(control.native_record("r1"), Some(&dispatched));
    let pending = control
        .abort_native_before_effect(token, "original local proof".to_string())
        .unwrap();
    assert_eq!(pending.state, NativeReservationState::AbortPendingOwner);
    assert!(pending.observation.is_none());
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}
