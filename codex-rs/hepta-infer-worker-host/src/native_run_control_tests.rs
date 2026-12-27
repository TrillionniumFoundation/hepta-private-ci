use super::*;
use crate::native_app_server::NativeWorkerConfig;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::path::PathBuf;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn fixture(label: &str) -> (AppServerModelDriver, PathBuf) {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let path = std::env::temp_dir().join(format!("hepta-native-host-{label}-{nonce}.journal"));
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: path.with_extension("nonexistent-socket"),
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001").unwrap(),
        generation: 1,
        model: "model".to_string(),
        timeout: Duration::from_secs(5),
    })
    .unwrap();
    (driver, path)
}

fn request(driver: &AppServerModelDriver) -> NativeRequest {
    NativeRequest {
        request_id: "r1".to_string(),
        principal_id: driver.config.agent_id.to_string(),
        worker_generation: 1,
        model: "model".to_string(),
        payload_digest: digest(
            &serde_json::to_vec(&(
                "hepta.native-request.v1",
                "prompt",
                Option::<String>::None,
                &driver.config.agentd_socket,
                driver.config.timeout.as_millis(),
            ))
            .unwrap(),
        ),
    }
}

fn admission() -> NativeAdmission {
    NativeAdmission {
        request_id: "r1".to_string(),
        maximum_in_flight: 1,
    }
}

#[tokio::test]
async fn reopened_dispatch_and_completed_duplicate_never_connect_to_provider() {
    let (driver, path) = fixture("reopen");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request(&driver), 1).unwrap();
    control
        .dispatch_native(
            "r1",
            NativeDispatch {
                thread_id: "thread-1".to_string(),
                model_provider: "provider".to_string(),
                context_digest: "a".repeat(64),
                owner_context_digest: None,
                codex_payload_digest: None,
                codex_request_digest: None,
                app_server_version: None,
                protocol_id: None,
                codex_source_admission_digest: None,
                codex_home_digest: None,
                codex_connection_id: None,
                codex_session_id: None,
                codex_deadline_ms: None,
                codex_authority_epoch: None,
                codex_revocation_revision: None,
                codex_revocation_head_sha256: None,
                codex_authority_witness_sha256: None,
            },
        )
        .unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    let cancellation = CancellationToken::new();
    // The nonexistent socket makes any accidental second dispatch fail.
    let unknown = driver
        .run(
            &mut control,
            admission(),
            "prompt".to_string(),
            None,
            &cancellation,
        )
        .await
        .unwrap();
    assert_eq!(unknown.status, NativeRunStatus::Indeterminate);
    assert_eq!(unknown.observed_output_tokens, None);
    assert!(!unknown.terminal_observed);
    assert_eq!(
        control.native_record("r1").unwrap().state,
        NativeReservationState::Indeterminate
    );
    assert_eq!(
        driver
            .run(
                &mut control,
                admission(),
                "prompt".to_string(),
                None,
                &cancellation
            )
            .await
            .unwrap(),
        unknown
    );
    assert!(
        driver
            .run(
                &mut control,
                admission(),
                "changed prompt".to_string(),
                None,
                &cancellation
            )
            .await
            .is_err()
    );
    let terminal = NativeRunOutput {
        turn_id: "turn-1".to_string(),
        status: NativeRunStatus::Failed,
        boundary_status:
            codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus::Failed,
        terminal_observed: true,
        observed_output_tokens: Some(17),
        stop_reason: Some("observed terminal failure".to_string()),
        codex_terminal_correlation_digest: None,
        ..unknown
    };
    control.settle_native("r1", terminal.clone()).unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    assert_eq!(
        driver
            .run(
                &mut control,
                admission(),
                "prompt".to_string(),
                None,
                &cancellation
            )
            .await
            .unwrap(),
        terminal
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[tokio::test]
async fn pre_dispatch_cancellation_and_connection_failure_release_without_usage_claims() {
    for cancelled in [true, false] {
        let (driver, path) = fixture(if cancelled { "cancel" } else { "connection" });
        let mut control = DurableInferenceControl::open(&path, 8).unwrap();
        let cancellation = CancellationToken::new();
        if cancelled {
            cancellation.cancel();
        }
        assert!(
            driver
                .run(
                    &mut control,
                    admission(),
                    "prompt".to_string(),
                    None,
                    &cancellation
                )
                .await
                .is_err()
        );
        let stopped = control.native_record("r1").unwrap().clone();
        assert_eq!(stopped.state, NativeReservationState::Released);
        assert_eq!(stopped.observation, None);
        assert!(stopped.pre_dispatch_stop.is_some());
        drop(control);
        let mut control = DurableInferenceControl::open(&path, 8).unwrap();
        assert!(
            driver
                .run(
                    &mut control,
                    admission(),
                    "prompt".to_string(),
                    None,
                    &CancellationToken::new()
                )
                .await
                .is_err()
        );
        assert_eq!(control.native_record("r1"), Some(&stopped));
        drop(control);
        std::fs::remove_file(path).unwrap();
    }
}

#[tokio::test]
async fn reopened_explicit_dispatch_rejection_never_connects_or_becomes_unknown() {
    use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
    use codex_hepta_infer_core::durable_control::native::NativeDispatchRejectionStatus;

    let (driver, path) = fixture("rejected-reopen");
    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    control.reserve_native(request(&driver), 1).unwrap();
    control
        .dispatch_native(
            "r1",
            NativeDispatch {
                thread_id: "thread-1".to_string(),
                model_provider: "provider".to_string(),
                context_digest: "a".repeat(64),
                owner_context_digest: None,
                codex_payload_digest: Some("d".repeat(64)),
                codex_request_digest: Some("b".repeat(64)),
                app_server_version: Some("1.2.3".to_string()),
                protocol_id: Some("codex.app-server.v2".to_string()),
                codex_source_admission_digest: Some("e".repeat(64)),
                codex_home_digest: Some("f".repeat(64)),
                codex_connection_id: Some(9),
                codex_session_id: Some("session-1".to_string()),
                codex_deadline_ms: Some(10_000),
                codex_authority_epoch: None,
                codex_revocation_revision: None,
                codex_revocation_head_sha256: None,
                codex_authority_witness_sha256: Some("1".repeat(64)),
            },
        )
        .unwrap();
    control
        .reject_native_before_start(
            "r1",
            NativeDispatchRejection {
                status: NativeDispatchRejectionStatus::Overloaded,
                reason: "Server overloaded; retry later.".to_string(),
                response_digest: "c".repeat(64),
                retry_safe_before_admission: true,
            },
        )
        .unwrap();
    drop(control);

    let mut control = DurableInferenceControl::open(&path, 8).unwrap();
    let error = driver
        .run(
            &mut control,
            admission(),
            "prompt".to_string(),
            None,
            &CancellationToken::new(),
        )
        .await
        .expect_err("explicit rejection must be returned without reconnecting");
    assert!(
        error
            .to_string()
            .contains("explicitly rejected before start")
    );
    let record = control.native_record("r1").unwrap();
    assert_eq!(record.state, NativeReservationState::Released);
    assert!(record.dispatch_rejection.is_some());
    assert_eq!(record.observation, None);

    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn intelligence_handoff_is_committed_to_native_admission_identity() {
    let socket = std::path::Path::new("/tmp/native-owner.sock");
    let none = native_source_payload_digest(
        "prompt", &None, socket, /*timeout_ms*/ 5000, /*intelligence*/ None,
        /*teacher_profile*/ None,
    )
    .unwrap();
    let original = NativeIntelligenceRunBinding {
        run_id: "intelligence-run".to_string(),
        expected_revision: 2,
        context_digest: "a".repeat(64),
        envelope_digest: "b".repeat(64),
    };
    let bound = native_source_payload_digest(
        "prompt",
        &None,
        socket,
        /*timeout_ms*/ 5000,
        Some(&original),
        /*teacher_profile*/ None,
    )
    .unwrap();
    assert_ne!(none, bound);
    for field in 0..4 {
        let mut changed = original.clone();
        match field {
            0 => changed.run_id.push_str("-other"),
            1 => changed.expected_revision += 1,
            2 => changed.context_digest = "c".repeat(64),
            _ => changed.envelope_digest = "d".repeat(64),
        }
        assert_ne!(
            bound,
            native_source_payload_digest(
                "prompt",
                &None,
                socket,
                /*timeout_ms*/ 5000,
                Some(&changed),
                /*teacher_profile*/ None
            )
            .unwrap()
        );
    }
    assert_eq!(
        none,
        digest(
            &serde_json::to_vec(&(
                "hepta.native-request.v1",
                "prompt",
                Option::<String>::None,
                socket,
                5000_u128,
            ))
            .unwrap()
        )
    );
}

#[tokio::test]
async fn changed_teacher_profile_conflicts_before_any_physical_replay() {
    use crate::native_app_server::NativeTeacherProfileV1;
    use crate::native_app_server::NativeTurnCaptureCapacityV1;
    use crate::native_app_server::NativeTurnObservationOwnerV1;
    use codex_hepta_types::StableId;
    use std::sync::Arc;

    let (driver, path) = fixture("teacher-profile");
    let profile = NativeTeacherProfileV1::new(vec![
        StableId::new("read").unwrap(),
        StableId::new("abstain").unwrap(),
    ])
    .unwrap();
    let mut original = request(&driver);
    original.payload_digest = native_source_payload_digest(
        "prompt",
        &None,
        &driver.config.agentd_socket,
        driver.config.timeout.as_millis(),
        /*intelligence*/ None,
        Some(&profile),
    )
    .unwrap();
    let mut durable = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    durable
        .reserve_native(original.clone(), /*maximum_in_flight*/ 1)
        .unwrap();
    durable
        .stop_native_before_dispatch("r1", "fixture stopped".into())
        .unwrap();
    let same_owner = NativeTurnObservationOwnerV1::new(
        driver.config.agent_id.clone(),
        driver.config.generation,
        driver.config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 8192,
        },
    )
    .unwrap()
    .with_teacher_profile(profile.clone());
    let driver = driver.with_observation_owner(Arc::new(same_owner)).unwrap();
    let same = driver
        .run(
            &mut durable,
            admission(),
            "prompt".into(),
            /*context_query*/ None,
            &CancellationToken::new(),
        )
        .await
        .unwrap_err();
    assert_eq!(
        same.to_string(),
        "request stopped before dispatch: fixture stopped"
    );
    let changed = NativeTeacherProfileV1::new(vec![
        StableId::new("abstain").unwrap(),
        StableId::new("read").unwrap(),
    ])
    .unwrap();
    assert_ne!(profile.digest(), changed.digest());
    let owner = NativeTurnObservationOwnerV1::new(
        driver.config.agent_id.clone(),
        driver.config.generation,
        driver.config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 8192,
        },
    )
    .unwrap()
    .with_teacher_profile(changed);
    let driver = driver.with_observation_owner(Arc::new(owner)).unwrap();
    let before = durable.native_record("r1").unwrap().clone();
    let error = driver
        .run(
            &mut durable,
            admission(),
            "prompt".into(),
            /*context_query*/ None,
            &CancellationToken::new(),
        )
        .await
        .unwrap_err();
    assert_eq!(
        error.downcast_ref::<codex_hepta_infer_core::durable_control::Error>(),
        Some(&codex_hepta_infer_core::durable_control::Error::Conflict),
    );
    assert_eq!(durable.native_record("r1"), Some(&before));
    assert_eq!(before.request, original);
    drop(durable);
    std::fs::remove_file(path).unwrap();
}

fn bounded_input(deadline: std::time::Instant, deadline_ms: u64) -> NativeBoundedIntelligenceRunV1 {
    NativeBoundedIntelligenceRunV1 {
        admission: admission(),
        prompt: "prompt".to_string(),
        context_query: None,
        intelligence: NativeIntelligenceRunBinding {
            run_id: "run:canonical".to_string(),
            expected_revision: 2,
            context_digest: "a".repeat(/*n*/ 64),
            envelope_digest: "b".repeat(/*n*/ 64),
        },
        deadline,
        deadline_ms,
    }
}

#[tokio::test]
async fn canonical_deadline_refuses_before_any_native_reservation() {
    for monotonic_expired in [true, false] {
        let (driver, path) = fixture("canonical-expired");
        let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert!(control.native_record("r1").is_none());
        drop(control);
        let before = std::fs::read(&path).unwrap();
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        let now_ms = super::super::unix_time_ms().unwrap();
        let (deadline, wall) = if monotonic_expired {
            (std::time::Instant::now(), now_ms + 5_000)
        } else {
            (
                std::time::Instant::now() + Duration::from_secs(/*secs*/ 5),
                now_ms,
            )
        };
        let result = driver
            .run_intelligence_until(
                &mut control,
                bounded_input(deadline, wall),
                &CancellationToken::new(),
            )
            .await;
        assert!(result.is_err());
        assert!(control.native_record("r1").is_none());
        drop(control);
        assert_eq!(std::fs::read(&path).unwrap(), before);
        std::fs::remove_file(path).unwrap();
    }
}

#[tokio::test]
async fn canonical_deadline_is_bound_to_the_original_no_retry_record() {
    let (driver, path) = fixture("canonical-cutoff-binding");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let wall = super::super::unix_time_ms().unwrap() + 5_000;
    let deadline = std::time::Instant::now() + Duration::from_secs(/*secs*/ 5);
    let binding = bounded_input(deadline, wall);
    let original_digest = native_source_payload_digest(
        &binding.prompt,
        &binding.context_query,
        &driver.config.agentd_socket,
        driver.config.timeout.as_millis(),
        Some(&binding.intelligence),
        /*teacher_profile*/ None,
    )
    .unwrap();
    let expected_digest = digest(
        &serde_json::to_vec(&(
            "hepta.native-intelligence-original-deadline.v1",
            original_digest,
            wall,
        ))
        .unwrap(),
    );
    // The original fixture has no Agentd socket. The admitted attempt is
    // durably Released by the existing pre-dispatch failure path.
    assert!(
        driver
            .run_intelligence_until(&mut control, binding, &CancellationToken::new(),)
            .await
            .is_err()
    );
    let recorded = control.native_record("r1").unwrap().clone();
    assert_eq!(recorded.request.payload_digest, expected_digest);
    assert_eq!(recorded.state, NativeReservationState::Released);
    assert!(recorded.pre_dispatch_stop.is_some());
    assert!(recorded.observation.is_none());
    assert!(
        driver
            .run_intelligence_until(
                &mut control,
                bounded_input(deadline, wall + 1),
                &CancellationToken::new(),
            )
            .await
            .is_err()
    );
    assert_eq!(control.native_record("r1"), Some(&recorded));
    assert!(
        driver
            .run_intelligence_until(
                &mut control,
                bounded_input(deadline, wall),
                &CancellationToken::new(),
            )
            .await
            .is_err()
    );
    assert_eq!(control.native_record("r1"), Some(&recorded));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn unbounded_native_source_digest_keeps_the_existing_domain() {
    let (driver, _path) = fixture("ordinary-source");
    assert_eq!(
        native_source_payload_digest(
            "prompt",
            /*context_query*/ &None,
            &driver.config.agentd_socket,
            driver.config.timeout.as_millis(),
            /*intelligence*/ None,
            /*teacher_profile*/ None,
        )
        .unwrap(),
        request(&driver).payload_digest,
    );
}

#[test]
fn persistent_history_separates_identity_without_changing_default_domains() {
    let socket = std::path::Path::new("/tmp/native-owner.sock");
    let intelligence = NativeIntelligenceRunBinding {
        run_id: "history-intelligence".to_string(),
        expected_revision: 2,
        context_digest: "a".repeat(64),
        envelope_digest: "b".repeat(64),
    };
    for binding in [None, Some(&intelligence)] {
        let original = native_source_payload_digest(
            "prompt", &None, socket, /*timeout_ms*/ 5000, binding,
            /*teacher_profile*/ None,
        )
        .unwrap();
        assert_eq!(
            bind_thread_history(original.clone(), /*persistent*/ false).unwrap(),
            original
        );
        let persistent = bind_thread_history(original.clone(), /*persistent*/ true).unwrap();
        assert_ne!(persistent, original);
        assert_eq!(
            persistent,
            bind_thread_history(original, /*persistent*/ true).unwrap()
        );
    }
}

#[tokio::test]
async fn changing_history_mode_rejects_before_connecting_or_mutating_journal() {
    use codex_hepta_infer_core::durable_control::Error as ControlError;

    for original_persistent in [false, true] {
        let (driver, path) = fixture(if original_persistent {
            "history-persistent"
        } else {
            "history-ephemeral"
        });
        let mut original = request(&driver);
        original.payload_digest =
            bind_thread_history(original.payload_digest, original_persistent).unwrap();
        let mut journal = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        let record = journal
            .reserve_native(original, /*maximum_in_flight*/ 1)
            .unwrap();
        // Release the journal's exclusive file lock before inspecting its bytes.
        drop(journal);
        let before = std::fs::read(&path).unwrap();
        let mut journal = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        let changed = if original_persistent {
            driver
        } else {
            driver.with_persistent_thread_history()
        };
        let error = changed
            .run(
                &mut journal,
                admission(),
                "prompt".into(),
                /*context_query*/ None,
                &CancellationToken::new(),
            )
            .await
            .unwrap_err();
        assert_eq!(
            error.downcast_ref::<ControlError>(),
            Some(&ControlError::Conflict)
        );
        assert_eq!(journal.native_record("r1"), Some(&record));
        drop(journal);
        assert_eq!(std::fs::read(&path).unwrap(), before);
        std::fs::remove_file(path).unwrap();
    }
}

#[tokio::test]
async fn reopened_unsafe_rejection_reconciles_only_retained_history() {
    use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
    use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
    use codex_hepta_infer_core::durable_control::native::NativeDispatchRejectionStatus;

    for complete_binding in [false, true] {
        let (driver, path) = fixture(if complete_binding {
            "unsafe-rejection-owner-unavailable"
        } else {
            "unsafe-rejection-historical"
        });
        let original_request = request(&driver);
        let source_digest = original_request.payload_digest.clone();
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        control
            .reserve_native(original_request, /*maximum_in_flight*/ 1)
            .unwrap();
        control
            .dispatch_native(
                /*request_id*/ "r1",
                NativeDispatch {
                    thread_id: "thread-1".to_string(),
                    model_provider: "provider".to_string(),
                    context_digest: "a".repeat(/*n*/ 64),
                    owner_context_digest: None,
                    codex_payload_digest: complete_binding.then(|| "d".repeat(/*n*/ 64)),
                    codex_request_digest: complete_binding.then(|| "b".repeat(/*n*/ 64)),
                    app_server_version: complete_binding.then(|| "1.2.3".to_string()),
                    protocol_id: complete_binding.then(|| "codex.app-server.v2".to_string()),
                    codex_source_admission_digest: complete_binding.then_some(source_digest),
                    codex_home_digest: complete_binding.then(|| "f".repeat(/*n*/ 64)),
                    codex_connection_id: complete_binding.then_some(/*t*/ 9),
                    codex_session_id: complete_binding.then(|| "session-1".to_string()),
                    codex_deadline_ms: complete_binding.then_some(/*t*/ 10_000),
                    codex_authority_epoch: None,
                    codex_revocation_revision: None,
                    codex_revocation_head_sha256: None,
                    codex_authority_witness_sha256: complete_binding
                        .then(|| "1".repeat(/*n*/ 64)),
                },
            )
            .unwrap();
        let rejected = control
            .reject_native_before_start(
                /*request_id*/ "r1",
                NativeDispatchRejection {
                    status: NativeDispatchRejectionStatus::Rejected,
                    reason: "provider acceptance was not proven absent".to_string(),
                    response_digest: "c".repeat(/*n*/ 64),
                    retry_safe_before_admission: false,
                },
            )
            .unwrap();
        drop(control);
        let before = std::fs::read(&path).unwrap();
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        let result = driver
            .run(
                &mut control,
                admission(),
                "prompt".to_string(),
                /*context_query*/ None,
                &CancellationToken::new(),
            )
            .await;

        if complete_binding {
            // All required recovery fields must reach the real owner-health
            // gate. The unavailable owner cannot be replaced by a terminal DTO.
            let error = result.expect_err("reconciliation needs the actual owner");
            assert!(
                !error
                    .to_string()
                    .contains("explicitly rejected before start")
            );
            assert_eq!(control.native_record(/*request_id*/ "r1"), Some(&rejected));
            drop(control);
            assert_eq!(std::fs::read(&path).unwrap(), before);
            std::fs::remove_file(path).unwrap();
            continue;
        }

        // Historical dispatches lack the exact App Server recovery binding.
        // They remain uncertain, retain their response, and do not enter a turn.
        let unknown = result.expect("historical uncertainty remains observable");
        assert_eq!(unknown.status, NativeRunStatus::Indeterminate);
        assert!(!unknown.terminal_observed);
        assert!(!unknown.succeeded());
        let retained = control.native_record(/*request_id*/ "r1").unwrap().clone();
        assert_eq!(retained.state, NativeReservationState::Indeterminate);
        assert_eq!(retained.dispatch_rejection, rejected.dispatch_rejection);
        assert_eq!(
            driver
                .run(
                    &mut control,
                    admission(),
                    "prompt".to_string(),
                    /*context_query*/ None,
                    &CancellationToken::new(),
                )
                .await
                .unwrap(),
            unknown
        );
        assert_eq!(control.native_record(/*request_id*/ "r1"), Some(&retained));

        // Use the same explicit historical observation boundary as the existing
        // completed-duplicate control; no current-use authority is constructed.
        let terminal = NativeRunOutput {
            turn_id: "turn-1".to_string(),
            status: NativeRunStatus::Failed,
            boundary_status: NativeBoundaryStatus::Failed,
            terminal_observed: true,
            observed_output_tokens: Some(17),
            stop_reason: Some("later retained terminal failure".to_string()),
            ..unknown
        };
        control
            .settle_native(/*request_id*/ "r1", terminal.clone())
            .unwrap();
        drop(control);
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        let recovered = driver
            .run(
                &mut control,
                admission(),
                "prompt".to_string(),
                /*context_query*/ None,
                &CancellationToken::new(),
            )
            .await
            .unwrap();
        assert_eq!(recovered, terminal);
        assert!(!recovered.succeeded());
        let retained = control.native_record(/*request_id*/ "r1").unwrap();
        assert_eq!(retained.state, NativeReservationState::Released);
        assert_eq!(retained.dispatch_rejection, rejected.dispatch_rejection);
        drop(control);
        std::fs::remove_file(path).unwrap();
    }
}
