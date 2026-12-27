use super::*;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use pretty_assertions::assert_eq;
use std::path::Path;

#[derive(Clone)]
struct HistoryCase {
    name: &'static str,
    observed: bool,
    started: bool,
    tokens: Option<u64>,
    boundary: NativeBoundaryStatus,
    owner: NativeOwnerAuthority,
    stop: Option<&'static str>,
    cancel: bool,
    expected_boundary: NativeBoundaryStatus,
    expected_owner: NativeOwnerAuthority,
    expected_stop: Option<&'static str>,
}

pub(super) fn seed_history(
    path: &Path,
    actual: &NativeRunRecord,
    turn_id: Option<&str>,
    observation: Option<NativeRunOutput>,
    cancel: bool,
) -> Result<NativeRunRecord> {
    let mut journal = DurableInferenceControl::open(path, /*capacity*/ 8)?;
    let request_id = &actual.request.request_id;
    journal.reserve_native(actual.request.clone(), /*maximum_in_flight*/ 1)?;
    journal.dispatch_native(
        request_id,
        actual.dispatch.clone().ok_or("missing actual dispatch")?,
    )?;
    if let Some(turn_id) = turn_id {
        journal.native_started(request_id, turn_id.to_string())?;
    }
    if cancel {
        journal.cancel_native(request_id)?;
    }
    if let Some(observation) = observation {
        journal.settle_native(request_id, observation)?;
    }
    let record = journal
        .native_record(request_id)
        .cloned()
        .ok_or("missing seeded history")?;
    drop(journal);
    Ok(record)
}

pub(super) async fn exercise_reconciliation(
    driver: &AppServerModelDriver,
    actual: &NativeRunRecord,
    directory: &Path,
) -> Result<()> {
    assert!(driver.persistent_thread_history);
    let accepted = actual.observation.as_ref().ok_or("missing actual output")?;
    assert_eq!(accepted.observed_output_tokens, Some(7));
    assert!(accepted.succeeded());
    let config = &driver.config;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        config.agent_id.clone(),
        config.generation,
        config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?);
    // A recovered request may read the actual turn, but has no fresh-turn
    // authorizer and must never populate this initially empty capture owner.
    let recovery = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: config.agentd_socket.clone(),
        agent_id: config.agent_id.clone(),
        generation: config.generation,
        model: config.model.clone(),
        timeout: config.timeout,
    })?
    .with_persistent_thread_history()
    .with_observation_owner(Arc::clone(&capture))?;
    let basic = HistoryCase {
        name: "known-usage",
        observed: true,
        started: true,
        tokens: accepted.observed_output_tokens,
        boundary: NativeBoundaryStatus::Indeterminate,
        owner: NativeOwnerAuthority::ObservedReady,
        stop: None,
        cancel: false,
        expected_boundary: NativeBoundaryStatus::Succeeded,
        expected_owner: NativeOwnerAuthority::ObservedReady,
        expected_stop: None,
    };
    let cases = [
        basic.clone(),
        HistoryCase {
            name: "missing-usage",
            tokens: None,
            ..basic.clone()
        },
        HistoryCase {
            name: "dispatch-without-turn-ack",
            observed: false,
            started: false,
            tokens: None,
            ..basic.clone()
        },
        HistoryCase {
            name: "observation-without-turn-ack",
            started: false,
            tokens: None,
            ..basic.clone()
        },
        HistoryCase {
            name: "lost-owner",
            boundary: NativeBoundaryStatus::Quarantined,
            owner: NativeOwnerAuthority::Lost {
                reason: "fixture owner loss before restart".to_string(),
            },
            stop: Some("retain the original owner-loss stop"),
            cancel: true,
            expected_boundary: NativeBoundaryStatus::Quarantined,
            expected_owner: NativeOwnerAuthority::Lost {
                reason: "fixture owner loss before restart".to_string(),
            },
            expected_stop: Some("retain the original owner-loss stop"),
            ..basic.clone()
        },
        HistoryCase {
            name: "cancelled",
            boundary: NativeBoundaryStatus::Cancelled,
            stop: Some("fixture user cancellation"),
            cancel: true,
            expected_boundary: NativeBoundaryStatus::Cancelled,
            expected_stop: Some("fixture user cancellation"),
            ..basic.clone()
        },
        HistoryCase {
            name: "timed-out",
            boundary: NativeBoundaryStatus::TimedOut,
            stop: Some("fixture deadline elapsed"),
            cancel: true,
            expected_boundary: NativeBoundaryStatus::TimedOut,
            expected_stop: Some("fixture deadline elapsed"),
            ..basic.clone()
        },
        HistoryCase {
            name: "cancel-intent-without-observation",
            observed: false,
            tokens: None,
            cancel: true,
            expected_boundary: NativeBoundaryStatus::Quarantined,
            expected_stop: Some("recovered cancellation intent; prior stop cause is unknown"),
            ..basic.clone()
        },
        HistoryCase {
            name: "cancel-intent-with-recovery-message",
            tokens: None,
            owner: NativeOwnerAuthority::Unverified,
            stop: Some(
                "reopened after possible dispatch; thread/read found no exact terminal evidence; reservation held, no replay",
            ),
            cancel: true,
            expected_boundary: NativeBoundaryStatus::Quarantined,
            expected_stop: Some(
                "reopened after possible dispatch; thread/read found no exact terminal evidence; reservation held, no replay; recovered cancellation intent; prior stop cause is unknown",
            ),
            ..basic.clone()
        },
        HistoryCase {
            name: "cancel-intent-without-cause",
            cancel: true,
            expected_boundary: NativeBoundaryStatus::Quarantined,
            expected_stop: Some("recovered cancellation intent; prior stop cause is unknown"),
            ..basic
        },
    ];

    for case in cases {
        // Only request/dispatch/turn identity and seven output tokens come from
        // the real fixture turn. Loss/cancellation histories are authored test
        // conditions, not assertions that this provider physically failed.
        let mut previous = accepted.clone();
        previous.status = NativeRunStatus::Indeterminate;
        previous.output.clear();
        previous.boundary_status = case.boundary;
        previous.observed_output_tokens = case.tokens;
        previous.terminal_observed = false;
        previous.stop_reason = case.stop.map(str::to_string);
        previous.owner_authority = case.owner.clone();
        previous.codex_terminal_correlation_digest = None;
        if !case.started {
            previous.turn_id.clear();
        }
        let path = directory.join(format!("reconcile-{}.journal", case.name));
        let before = seed_history(
            &path,
            actual,
            case.started.then_some(accepted.turn_id.as_str()),
            case.observed.then_some(previous),
            case.cancel,
        )?;
        let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
        assert_eq!(
            reopened.native_record(&actual.request.request_id),
            Some(&before)
        );
        let recovered = recovery
            .run(
                &mut reopened,
                NativeAdmission {
                    request_id: actual.request.request_id.clone(),
                    maximum_in_flight: 1,
                },
                "answer from the verified memory".to_string(),
                Some("lemon".to_string()),
                &CancellationToken::new(),
            )
            .await
            .map_err(|error| format!("recovery case {}: {error}", case.name))?;
        if recovered.codex_terminal_correlation_digest.is_none() {
            let diagnostic =
                persistent_history_tests::observe_thread_read(&recovery, actual, case.name).await;
            let returned = serde_json::to_string(&recovered)?;
            return Err(format!(
                "recovery case {}: missing actual thread/read terminal correlation; returned={}; subsequent diagnostic={}",
                case.name, truncate_utf8(&returned, 16 * 1024),
                match diagnostic {
                    Ok(Ok(_)) => "actual read returned a response".to_string(),
                    Ok(Err(error)) => error.to_string(),
                    Err(error) => error.to_string(),
                },
            ).into());
        }
        recovered
            .codex_terminal_correlation_digest
            .as_ref()
            .ok_or("missing actual thread/read terminal correlation")?
            .parse::<Digest32>()?;
        let mut expected = accepted.clone();
        expected.observed_output_tokens = case.tokens;
        expected.boundary_status = case.expected_boundary;
        expected.stop_reason = case.expected_stop.map(str::to_string);
        expected.owner_authority = case.expected_owner;
        expected.codex_terminal_correlation_digest =
            recovered.codex_terminal_correlation_digest.clone();
        assert_eq!(recovered, expected, "{}", case.name);
        assert_eq!(
            recovered.succeeded(),
            matches!(
                case.name,
                "known-usage"
                    | "missing-usage"
                    | "dispatch-without-turn-ack"
                    | "observation-without-turn-ack"
            ),
            "{}",
            case.name
        );
        let mut settled = before;
        settled.revision += 1;
        settled.state = NativeReservationState::Released;
        settled.turn_id = Some(accepted.turn_id.clone());
        settled.observation = Some(recovered);
        assert_eq!(
            reopened.native_record(&actual.request.request_id),
            Some(&settled)
        );
        drop(reopened);
        let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
        assert_eq!(
            reopened.native_record(&actual.request.request_id),
            Some(&settled)
        );
        let mut slot_probe = actual.request.clone();
        slot_probe.request_id = format!("unused-recovery-slot-{}", case.name);
        assert_eq!(
            reopened
                .reserve_native(slot_probe, /*maximum_in_flight*/ 1)?
                .state,
            NativeReservationState::Reserved
        );
        assert!(capture.get(&actual.request.request_id)?.is_none());
        assert_eq!(capture.capacity_refusals()?, 0);
    }

    let wrong_path = directory.join("reconcile-wrong-turn.journal");
    let before = seed_history(
        &wrong_path,
        actual,
        Some("different-recorded-turn"),
        /*observation*/ None,
        /*cancel*/ false,
    )?;
    let before_bytes = std::fs::read(&wrong_path)?;
    let mut reopened = DurableInferenceControl::open(&wrong_path, /*capacity*/ 8)?;
    assert!(
        recovery
            .run(
                &mut reopened,
                NativeAdmission {
                    request_id: actual.request.request_id.clone(),
                    maximum_in_flight: 1,
                },
                "answer from the verified memory".to_string(),
                Some("lemon".to_string()),
                &CancellationToken::new(),
            )
            .await
            .is_err()
    );
    assert_eq!(
        reopened.native_record(&actual.request.request_id),
        Some(&before)
    );
    let mut slot_probe = actual.request.clone();
    slot_probe.request_id = "wrong-turn-must-retain-slot".to_string();
    assert_eq!(
        reopened.reserve_native(slot_probe, /*maximum_in_flight*/ 1),
        Err(ControlError::CapacityExceeded)
    );
    assert_eq!(std::fs::read(&wrong_path)?, before_bytes);
    drop(reopened);
    let reopened = DurableInferenceControl::open(&wrong_path, /*capacity*/ 8)?;
    assert_eq!(
        reopened.native_record(&actual.request.request_id),
        Some(&before)
    );
    assert!(capture.get(&actual.request.request_id)?.is_none());
    assert_eq!(capture.capacity_refusals()?, 0);
    Ok(())
}
