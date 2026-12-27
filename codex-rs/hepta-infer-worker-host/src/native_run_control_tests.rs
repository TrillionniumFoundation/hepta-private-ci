use super::*;
use crate::native_app_server::NativeWorkerConfig;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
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
    use pretty_assertions::assert_eq;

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
    // The missing Agentd socket prevents an authenticated owner handoff.
    // Keep the admitted slot: there is no owner binding or negative ACK that
    // could justify releasing this intelligence request.
    assert!(
        driver
            .run_intelligence_until(&mut control, binding, &CancellationToken::new(),)
            .await
            .is_err()
    );
    let recorded = control.native_record("r1").unwrap().clone();
    assert_eq!(recorded.request.payload_digest, expected_digest);
    assert_eq!(recorded.state, NativeReservationState::Reserved);
    assert!(recorded.pre_dispatch_stop.is_none());
    assert!(recorded.owner_binding.is_none());
    assert!(recorded.owner_abort.is_none());
    assert!(recorded.dispatch.is_none());
    assert!(recorded.turn_id.is_none());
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

    // A same-identity preparation may fail again before dispatch. That does
    // not release its capacity or authorize a second request.
    let capacity_request = NativeRequest {
        request_id: "r2".to_string(),
        ..recorded.request.clone()
    };
    assert_eq!(
        control.reserve_native(capacity_request.clone(), /*maximum_in_flight*/ 1),
        Err(codex_hepta_infer_core::durable_control::Error::CapacityExceeded)
    );
    assert!(control.native_record("r2").is_none());
    drop(control);
    let retained_bytes = std::fs::read(&path).unwrap();

    // Rebuild both owners from the original configuration and durable journal.
    // The recovery-only entrypoint must refuse a never-dispatched reservation,
    // without fabricating a provider observation or an owner-abort ACK.
    let driver = AppServerModelDriver::new(driver.config).unwrap();
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&recorded));
    assert_eq!(
        control.reserve_native(capacity_request, /*maximum_in_flight*/ 1),
        Err(codex_hepta_infer_core::durable_control::Error::CapacityExceeded)
    );
    assert!(control.native_record("r2").is_none());
    assert_eq!(
        driver
            .resolve_indeterminate(&mut control, "r1", "prompt")
            .await
            .unwrap_err()
            .to_string(),
        "native request has no reconcile-only provider dispatch"
    );
    assert_eq!(control.native_record("r1"), Some(&recorded));
    drop(control);
    assert_eq!(std::fs::read(&path).unwrap(), retained_bytes);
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

#[cfg(unix)]
#[tokio::test]
async fn ordinary_preparation_uses_entry_deadline_and_cannot_replay() {
    use pretty_assertions::assert_eq;
    use tokio::net::UnixListener;
    use tokio::sync::oneshot;

    let temporary = tempfile::tempdir().unwrap();
    let root = std::fs::canonicalize(temporary.path()).unwrap();
    let journal = root.join("journal");
    let socket = root.join("owner.sock");
    let listener = UnixListener::bind(&socket).unwrap();
    let (release, mut stopped) = oneshot::channel::<()>();
    // Accept the real preparation connection but never fabricate an owner reply.
    let owner = tokio::spawn(async move {
        tokio::select! {
            accepted = listener.accept() => {
                let (stream, _) = accepted?;
                let _ = stopped.await;
                drop(stream);
            }
            _ = &mut stopped => {}
        }
        Ok::<(), std::io::Error>(())
    });
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: socket,
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001").unwrap(),
        generation: 1,
        model: "model".to_string(),
        timeout: Duration::from_millis(/*millis*/ 100),
    })
    .unwrap();
    let expected_request = request(&driver);
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    let result = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        driver.run(
            &mut control,
            admission(),
            "prompt".to_string(),
            /*context_query*/ None,
            &CancellationToken::new(),
        ),
    )
    .await;
    let _ = release.send(());
    owner.await.unwrap().unwrap();
    let error = result
        .expect("the entry budget must bound an unresponsive preparation RPC")
        .expect_err("preparation cannot obtain a new budget after the owner stalls");
    assert!(error.to_string().contains("execution deadline elapsed"));
    let recorded = control.native_record("r1").unwrap().clone();
    assert_eq!(recorded.request, expected_request);
    assert_eq!(recorded.state, NativeReservationState::Released);
    assert!(recorded.pre_dispatch_stop.is_some());
    assert!(recorded.dispatch.is_none());
    assert!(recorded.turn_id.is_none());
    assert!(recorded.observation.is_none());
    drop(control);
    let before = std::fs::read(&journal).unwrap();
    let mut reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    let repeated = driver
        .run(
            &mut reopened,
            admission(),
            "prompt".to_string(),
            /*context_query*/ None,
            &CancellationToken::new(),
        )
        .await
        .expect_err("the original stopped request must not reconnect to the owner");
    assert!(
        repeated
            .to_string()
            .starts_with("request stopped before dispatch:")
    );
    assert_eq!(reopened.native_record("r1"), Some(&recorded));
    drop(reopened);
    assert_eq!(std::fs::read(&journal).unwrap(), before);
}
