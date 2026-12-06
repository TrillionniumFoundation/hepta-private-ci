use super::*;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn path(label: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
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
        pre_effect_abort_digest: None,
        agent_run_id: None,
        agent_dispatch_binding_digest: None,
        agent_expected_dispatch_revision: None,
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
    control.reserve_native(request(id), 1).unwrap();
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
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    let reserved = control.reserve_native(request("r1"), 1).unwrap();
    assert_eq!(control.reserve_native(request("r1"), 1).unwrap(), reserved);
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
    control.dispatch_native("r1", dispatch()).unwrap();
    let expected = control.native_record("r1").unwrap().clone();
    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(reopened.reserve_native(request("r1"), 1).unwrap(), expected);
    assert_eq!(
        reopened.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        reopened.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    drop(reopened);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn unknown_execution_holds_slot_and_late_terminal_settles_real_usage() {
    let path = path("unknown");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    start(&mut control, "r1");
    let unknown = control
        .settle_native("r1", output(NativeRunStatus::Indeterminate, None))
        .unwrap();
    assert_eq!(unknown.state, NativeReservationState::Indeterminate);
    assert_eq!(unknown.observation.unwrap().observed_output_tokens, None);
    assert_eq!(
        control.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    // No synthetic u32 cap is allowed to erase an actually observed overrun.
    let terminal = output(NativeRunStatus::Completed, Some(u64::from(u32::MAX) + 1));
    let settled = control.settle_native("r1", terminal.clone()).unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert_eq!(control.settle_native("r1", terminal).unwrap(), settled);
    control.reserve_native(request("r2"), 1).unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&settled));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn cancellation_intent_and_terminal_failure_do_not_invent_zero_usage() {
    let path = path("cancel");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    start(&mut control, "r1");
    let cancelling = control.cancel_native("r1").unwrap();
    assert_eq!(control.cancel_native("r1").unwrap(), cancelling);
    assert_eq!(
        control.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    let terminal = output(NativeRunStatus::Interrupted, None);
    let interrupted = control.settle_native("r1", terminal.clone()).unwrap();
    assert_eq!(interrupted.state, NativeReservationState::Released);
    assert!(interrupted.cancel_requested);
    assert_eq!(interrupted.observation, Some(terminal));
    start(&mut control, "r2");
    let failed = control
        .settle_native("r2", output(NativeRunStatus::Failed, None))
        .unwrap();
    assert_eq!(failed.observation.unwrap().observed_output_tokens, None);
    assert_eq!(failed.state, NativeReservationState::Released);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn missing_terminal_usage_can_be_completed_without_changing_the_outcome() {
    let path = path("late-usage");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    start(&mut control, "r1");
    control
        .settle_native("r1", output(NativeRunStatus::Completed, None))
        .unwrap();
    let settled = control
        .settle_native("r1", output(NativeRunStatus::Completed, Some(27)))
        .unwrap();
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
    let control = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&settled));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn pre_dispatch_stop_releases_without_claiming_provider_terminal() {
    let path = path("before");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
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
    let control = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&stopped));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn post_dispatch_pre_turn_stop_is_durable_and_releases_without_provider_terminal() {
    let path = path("finalize-stop");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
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

    control.reserve_native(request("r2"), 1).unwrap();
    let (_, too_late_token) = control
        .dispatch_native_with_pre_effect_abort("r2", dispatch())
        .unwrap();
    control.native_started("r2", "turn-1".to_string()).unwrap();
    assert_eq!(
        control.stop_native_before_turn_start(too_late_token, "too late".to_string()),
        Err(Error::InvalidTransition)
    );

    drop(control);
    let control = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&stopped));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn one_shot_pre_effect_abort_releases_only_the_live_write_ahead() {
    let path = path("pre-effect-abort");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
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
    control.reserve_native(request("r2"), 1).unwrap();

    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, 8).unwrap();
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
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    drop(token);
    drop(control);

    let mut reopened = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(
        reopened.native_record("r1").unwrap().state,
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
    std::fs::remove_file(path).unwrap();
}

#[test]
fn explicit_dispatch_rejection_releases_without_claiming_provider_terminal() {
    let path = path("dispatch-rejected");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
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
    control.reserve_native(request("r2"), 1).unwrap();
    drop(control);

    let control = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&rejected));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn generic_dispatch_rejection_holds_slot_when_pre_admission_is_not_proven() {
    let path = path("dispatch-rejected-unknown");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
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
        control.reserve_native(request("r2"), 1),
        Err(Error::CapacityExceeded)
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn codex_bound_terminal_requires_adapter_correlation_witness() {
    let path = path("terminal-witness");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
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
    let path = path("byte-budget");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    start(&mut control, "r1");
    let mut observed = output(NativeRunStatus::Completed, Some(0));
    observed.output = "x".repeat(1024 * 1024);
    for tokens in 0..128 {
        observed.observed_output_tokens = Some(tokens);
        let before = control.native_record("r1").unwrap().clone();
        let bytes_before = std::fs::metadata(&path).unwrap().len();
        match control.settle_native("r1", observed.clone()) {
            Ok(_) => continue,
            Err(error) => {
                assert_eq!(error, Error::CapacityExceeded);
                assert_eq!(control.native_record("r1"), Some(&before));
                assert_eq!(std::fs::metadata(&path).unwrap().len(), bytes_before);
                assert!(bytes_before > super::super::MAX_JOURNAL_BYTES / 2);
                break;
            }
        }
    }
    let expected = control.native_record("r1").unwrap().clone();
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&expected));
    drop(control);
    // A syntactically valid extra observation still exceeds the total budget.
    let event = Event::Observe {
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
    assert!(matches!(
        DurableInferenceControl::open(&path, 8),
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
        DurableInferenceControl::open(&path, 8),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(
        std::fs::metadata(&path).unwrap().len(),
        oversized.len() as u64
    );
    std::fs::remove_file(&path).unwrap();
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
    drop(control);
    let file = std::fs::OpenOptions::new().write(true).open(&path).unwrap();
    let truncated_length = file.metadata().unwrap().len() - 1;
    file.set_len(truncated_length).unwrap();
    drop(file);
    assert!(matches!(
        DurableInferenceControl::open(&path, 8),
        Err(Error::CorruptJournal("incomplete line"))
    ));
    assert_eq!(std::fs::metadata(&path).unwrap().len(), truncated_length);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn late_completed_releases_slot_without_erasing_authority_loss() {
    let path = path("authority-loss");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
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
    control.reserve_native(request("r2"), 1).unwrap();
    let mut dishonest_upgrade = terminal;
    dishonest_upgrade.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert_eq!(
        control.settle_native("r1", dishonest_upgrade),
        Err(Error::Conflict)
    );
    drop(control);
    let control = DurableInferenceControl::open(&path, 8).unwrap();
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
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    start(&mut control, "r1");
    let mut old_output = output(NativeRunStatus::Completed, Some(19));
    old_output.owner_authority = NativeOwnerAuthority::ObservedReady;
    let event = Event::Observe {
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
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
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
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request("r1"), 1).unwrap();
    let mut historical = dispatch();
    historical.codex_authority_epoch = None;
    historical.codex_revocation_revision = None;
    historical.codex_revocation_head_sha256 = None;
    control.dispatch_native("r1", historical).unwrap();
    control.native_started("r1", "turn-1".to_string()).unwrap();
    drop(control);

    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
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

fn owner_dispatch_binding() -> NativeOwnerDispatchBinding {
    NativeOwnerDispatchBinding {
        run_id: "run.pending".to_string(),
        pre_dispatch_revision: 2,
        dispatch_digest: "c".repeat(/*n*/ 64),
        generation: 7,
        context_digest: "a".repeat(/*n*/ 64),
        compilation_receipt_digest: "b".repeat(/*n*/ 64),
    }
}

fn dispatch_for_owner(binding: &NativeOwnerDispatchBinding) -> NativeDispatch {
    let mut value = dispatch();
    value.agent_run_id = Some(binding.run_id.clone());
    value.agent_dispatch_binding_digest = Some(binding.dispatch_digest.clone());
    value.agent_expected_dispatch_revision = Some(binding.pre_dispatch_revision);
    value
}

#[test]
fn two_phase_pre_effect_abort_reopens_with_exact_owner_and_spent_proof() {
    let journal = path("abort-pending");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let binding = owner_dispatch_binding();
    let (dispatched, token) = control
        .dispatch_native_with_pre_effect_abort_bound(
            "r1",
            dispatch_for_owner(&binding),
            binding.clone(),
        )
        .unwrap();
    let proof_digest = token.proof_digest();
    assert_eq!(dispatched.owner_dispatch, Some(binding));
    assert_eq!(dispatched.pre_effect_abort_proof, None);
    assert!(
        !std::fs::read_to_string(&journal)
            .unwrap()
            .contains("\"nonce\"")
    );
    let pending = control
        .prepare_native_abort_before_effect(token, "owner fence drift".to_string())
        .unwrap();
    assert_eq!(pending.state, NativeReservationState::Dispatching);
    assert!(pending.pre_effect_abort_pending);
    assert_eq!(
        pending
            .pre_effect_abort_proof
            .as_ref()
            .unwrap()
            .proof_digest(),
        proof_digest
    );
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(
        control.complete_native_abort_before_effect("r1"),
        Err(Error::InvalidTransition)
    );
    assert_eq!(control.native_record("r1"), Some(&pending));
    let pending = control
        .bind_native_abort_owner(
            "r1",
            NativeAbortOwnerAttempt {
                expected_revision: 3,
                cancel_reason: "owner fence drift".to_string(),
            },
        )
        .unwrap();
    drop(control);

    let mut reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("r1"), Some(&pending));
    let mut expected = pending;
    expected.revision += 1;
    expected.state = NativeReservationState::Released;
    expected.pre_effect_abort_pending = false;
    let released = reopened.complete_native_abort_before_effect("r1").unwrap();
    assert_eq!(released, expected);
    let bytes = std::fs::metadata(&journal).unwrap().len();
    assert_eq!(
        reopened.complete_native_abort_before_effect("r1").unwrap(),
        expected
    );
    assert_eq!(std::fs::metadata(&journal).unwrap().len(), bytes);
    assert_eq!(
        reopened.settle_native("r1", output(NativeRunStatus::Completed, Some(9))),
        Err(Error::InvalidTransition)
    );
    assert_eq!(reopened.native_record("r1"), Some(&expected));
    reopened
        .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
        .unwrap();
    drop(reopened);
    std::fs::remove_file(journal).unwrap();
}

#[test]
fn pending_abort_fences_every_effect_and_observation_transition_after_reopen() {
    let journal = path("abort-fence");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    let pending = control
        .prepare_native_abort_before_effect(token, "final-use denied".to_string())
        .unwrap();
    drop(control);
    let mut reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    let bytes = std::fs::metadata(&journal).unwrap().len();
    assert_eq!(
        reopened.native_started("r1", "turn-1".to_string()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(reopened.cancel_native("r1"), Err(Error::InvalidTransition));
    assert_eq!(
        reopened.reject_native_before_start(
            "r1",
            NativeDispatchRejection {
                status: NativeDispatchRejectionStatus::Overloaded,
                reason: "overloaded".to_string(),
                response_digest: "d".repeat(/*n*/ 64),
                retry_safe_before_admission: true,
            }
        ),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        reopened.settle_native("r1", output(NativeRunStatus::Completed, Some(9))),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        reopened.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(reopened.native_record("r1"), Some(&pending));
    assert_eq!(std::fs::metadata(&journal).unwrap().len(), bytes);
    drop(reopened);
    std::fs::remove_file(journal).unwrap();
}

#[test]
fn mixed_durable_owner_binding_is_rejected_without_mutating_reservation() {
    let journal = path("abort-owner-binding");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    let reserved = control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let binding = owner_dispatch_binding();
    let exact_dispatch = dispatch_for_owner(&binding);
    let bytes = std::fs::metadata(&journal).unwrap().len();
    for variant in 0..4 {
        let mut mixed = binding.clone();
        match variant {
            0 => mixed.run_id.push_str("-other"),
            1 => mixed.dispatch_digest = "d".repeat(/*n*/ 64),
            2 => mixed.pre_dispatch_revision += 1,
            3 => mixed.generation = 0,
            _ => unreachable!(),
        }
        assert!(
            control
                .dispatch_native_with_pre_effect_abort_bound("r1", exact_dispatch.clone(), mixed)
                .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&reserved));
        assert_eq!(std::fs::metadata(&journal).unwrap().len(), bytes);
    }
    drop(control);
    std::fs::remove_file(journal).unwrap();
}

#[test]
fn pending_abort_proof_cannot_be_substituted_from_another_live_journal() {
    let first_path = path("abort-proof-first");
    let second_path = path("abort-proof-second");
    let mut first = DurableInferenceControl::open(&first_path, /*capacity*/ 8).unwrap();
    let mut second = DurableInferenceControl::open(&second_path, /*capacity*/ 8).unwrap();
    first
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    second
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let (_, foreign_token) = first
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    let (exact, token) = second
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    let bytes = std::fs::metadata(&second_path).unwrap().len();
    assert_eq!(
        second.prepare_native_abort_before_effect(foreign_token, "foreign".to_string()),
        Err(Error::AssignmentMismatch)
    );
    assert_eq!(second.native_record("r1"), Some(&exact));
    assert_eq!(std::fs::metadata(&second_path).unwrap().len(), bytes);
    second
        .prepare_native_abort_before_effect(token, "exact".to_string())
        .unwrap();
    drop(first);
    drop(second);
    std::fs::remove_file(first_path).unwrap();
    std::fs::remove_file(second_path).unwrap();
}

#[test]
fn replay_rejects_a_tampered_spent_abort_nonce() {
    let journal = path("abort-proof-replay");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    control
        .prepare_native_abort_before_effect(token, "exact".to_string())
        .unwrap();
    drop(control);
    let original = std::fs::read_to_string(&journal).unwrap();
    let mut replaced = false;
    let mut tampered = String::new();
    for line in original.lines() {
        if let Some(json) = line.strip_prefix(JOURNAL_PREFIX) {
            let mut event: serde_json::Value = serde_json::from_str(json).unwrap();
            if let Some(prepare) = event.get_mut("PrepareAbortBeforeEffect") {
                let nonce = prepare["proof"]["nonce"].as_array_mut().unwrap();
                let first = nonce[0].as_u64().unwrap();
                nonce[0] = serde_json::json!(first ^ 1);
                replaced = true;
            }
            tampered.push_str(JOURNAL_PREFIX);
            tampered.push_str(&serde_json::to_string(&event).unwrap());
        } else {
            tampered.push_str(line);
        }
        tampered.push('\n');
    }
    assert!(replaced);
    std::fs::write(&journal, tampered).unwrap();
    assert!(matches!(
        DurableInferenceControl::open(&journal, /*capacity*/ 8),
        Err(Error::AssignmentMismatch)
    ));
    std::fs::remove_file(journal).unwrap();
}

#[test]
fn owner_abort_cas_binding_advances_only_with_the_lifecycle_revision() {
    let journal = path("abort-owner-cas");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let binding = owner_dispatch_binding();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort_bound("r1", dispatch_for_owner(&binding), binding)
        .unwrap();
    control
        .prepare_native_abort_before_effect(token, "local final-use denial".to_string())
        .unwrap();
    let first = NativeAbortOwnerAttempt {
        expected_revision: 3,
        cancel_reason: "local final-use denial".to_string(),
    };
    let first_record = control
        .bind_native_abort_owner("r1", first.clone())
        .unwrap();
    let bytes = std::fs::metadata(&journal).unwrap().len();
    assert_eq!(
        control
            .bind_native_abort_owner("r1", first.clone())
            .unwrap(),
        first_record
    );
    assert_eq!(std::fs::metadata(&journal).unwrap().len(), bytes);
    let mut changed_reason = first.clone();
    changed_reason.cancel_reason = "rewritten without owner transition".to_string();
    assert_eq!(
        control.bind_native_abort_owner("r1", changed_reason),
        Err(Error::Conflict)
    );
    let mut stale = first;
    stale.expected_revision = 2;
    assert_eq!(
        control.bind_native_abort_owner("r1", stale),
        Err(Error::Conflict)
    );
    assert_eq!(control.native_record("r1"), Some(&first_record));
    let draining = NativeAbortOwnerAttempt {
        expected_revision: 4,
        cancel_reason: "owner drain".to_string(),
    };
    let updated = control
        .bind_native_abort_owner("r1", draining.clone())
        .unwrap();
    assert_eq!(updated.pre_effect_abort_owner, Some(draining));
    assert_eq!(
        updated.pre_dispatch_stop.as_deref(),
        Some("local final-use denial")
    );
    let expired = NativeAbortOwnerAttempt {
        expected_revision: 5,
        cancel_reason: "owner drain".to_string(),
    };
    let after_expiry = control
        .bind_native_abort_owner("r1", expired.clone())
        .unwrap();
    assert_eq!(after_expiry.pre_effect_abort_owner, Some(expired.clone()));
    let mut invalid = expired;
    invalid.expected_revision = 6;
    assert_eq!(
        control.bind_native_abort_owner("r1", invalid),
        Err(Error::AssignmentMismatch)
    );
    assert_eq!(control.native_record("r1"), Some(&after_expiry));
    drop(control);
    std::fs::remove_file(journal).unwrap();
}

#[test]
fn cancelled_owner_predecessor_is_retained_without_inventing_an_abort_rpc() {
    let journal = path("abort-cancelled-predecessor");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let binding = owner_dispatch_binding();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort_bound("r1", dispatch_for_owner(&binding), binding)
        .unwrap();
    let pending = control
        .prepare_native_abort_before_effect(token, "local dispatch denied".to_string())
        .unwrap();
    let mut predecessor = NativeCancelledOwnerPredecessor {
        revision: 4,
        cancel_reason: "owner deadline".to_string(),
    };
    assert_eq!(
        control.complete_native_abort_before_owner_dispatch("r1", predecessor.clone()),
        Err(Error::AssignmentMismatch)
    );
    assert_eq!(control.native_record("r1"), Some(&pending));
    predecessor.revision = 3;
    let completed = control
        .complete_native_abort_before_owner_dispatch("r1", predecessor.clone())
        .unwrap();
    assert_eq!(completed.state, NativeReservationState::Released);
    assert_eq!(completed.pre_effect_abort_owner, None);
    assert_eq!(
        completed.pre_effect_abort_owner_predecessor,
        Some(predecessor.clone())
    );
    assert_eq!(
        completed.pre_dispatch_stop.as_deref(),
        Some("local dispatch denied")
    );
    drop(control);
    let mut reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("r1"), Some(&completed));
    let bytes = std::fs::metadata(&journal).unwrap().len();
    assert_eq!(
        reopened
            .complete_native_abort_before_owner_dispatch("r1", predecessor.clone())
            .unwrap(),
        completed
    );
    assert_eq!(std::fs::metadata(&journal).unwrap().len(), bytes);
    predecessor.cancel_reason = "different reason".to_string();
    assert_eq!(
        reopened.complete_native_abort_before_owner_dispatch("r1", predecessor),
        Err(Error::InvalidTransition)
    );
    assert_eq!(reopened.native_record("r1"), Some(&completed));
    drop(reopened);
    std::fs::remove_file(journal).unwrap();
}
