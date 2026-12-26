use super::*;

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone() -> Result<()> {
    const TEST: &str = "native_app_server::tests::original_material_tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone";
    const COMPLETED: &str = "native original teacher material regression completed";
    if super::run_native_worker_test_in_child(TEST, COMPLETED).await? {
        return Ok(());
    }

    use std::sync::Arc;

    use codex_hepta_agentd::test_support::CognitiveTestHost;
    use codex_hepta_infer_core::durable_control::DurableInferenceControl;
    use codex_hepta_infer_core::durable_control::native::NativeReservationState;
    use core_test_support::responses;

    const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
    const MODEL: &str = "mock-model";
    const ACCEPT_REQUEST_ID: &str = "cognitive-final-use-accept";
    const RACE_REQUEST_ID: &str = "cognitive-final-use-race";
    const CORRECTION_REQUEST_ID: &str = "cognitive-final-use-correction-race";
    const ACCEPT_MEMORY: &str = "verified lemon orchard worker positive marker";
    const RACE_MEMORY: &str = "verified nectarine orchard final-use marker";
    const CORRECTION_MEMORY: &str = "verified kumquat orchard final-use marker";
    const CORRECTED_MEMORY: &str = "corrected kumquat orchard final-use marker";

    let server = responses::start_mock_server().await;
    // A real transport with a mocked provider: visible-answer provenance is
    // tested here; the authored action is not a quality/usefulness experiment.
    let mut commentary_message =
        responses::ev_assistant_message("msg-cognitive-worker", "fresh context accepted");
    commentary_message["item"]["phase"] = serde_json::json!("commentary");
    let mut final_added = responses::ev_message_item_added("msg-teacher-final", "");
    final_added["item"]["phase"] = serde_json::json!("final_answer");
    let mut final_message =
        responses::ev_assistant_message("msg-teacher-final", r#"{"action_id":"read"}"#);
    final_message["item"]["phase"] = serde_json::json!("final_answer");
    let response = responses::sse(vec![
        responses::ev_response_created("resp-cognitive-worker"),
        responses::ev_message_item_added("msg-cognitive-worker", ""),
        responses::ev_output_text_delta("fresh context accepted"),
        commentary_message,
        final_added,
        responses::ev_output_text_delta(r#"{"action_id":"read"}"#),
        final_message,
        responses::ev_completed("resp-cognitive-worker"),
    ]);
    let response_mock = responses::mount_sse_once(&server, response).await;

    // Keep the real Unix socket within Darwin's address limit while retaining
    // independent sibling paths for the agent state and the worker journal.
    let temporary = super::native_worker_tempdir()?;
    let root = temporary.path().join("h");
    let agent_id = codex_hepta_contracts::AgentId::parse(AGENT_ID)?;
    // This is a physical Agentd/App Server integration test: a real
    // source-built Codex CLI is required for hidden exec-server helpers.
    // Never substitute the Rust test harness for the Codex executable.
    let codex_executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        std::path::PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        let binary_name = format!("codex{}", std::env::consts::EXE_SUFFIX);
        codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            std::path::Path::new(&binary_name),
        )?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    let host = CognitiveTestHost::start(
        root,
        agent_id,
        MODEL,
        &format!("{}/v1", server.uri()),
        &codex_executable,
    )
    .await?;
    let _accepted_memory = host
        .seed_verified_memory("worker-final-use-accept", ACCEPT_MEMORY)
        .await?;

    let authority_directory = tempfile::tempdir()?;
    let (authorizer, issuer) = crate::final_use_authorizer::tests::independent_test_authorizer(
        authority_directory.path(),
        6,
    )
    .await?;
    let teacher_profile =
        NativeTeacherProfileV1::new(vec![StableId::new("read")?, StableId::new("abstain")?])?;
    let cell_profile = cell_sample_tests::profile()?;
    let capture = Arc::new(
        NativeTurnObservationOwnerV1::new(
            host.agent_id().clone(),
            1,
            MODEL.to_string(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 1,
                maximum_payload_bytes: 1024 * 1024,
            },
        )?
        .with_teacher_profile(teacher_profile.clone())
        .with_durable_material_capture()
        .with_lexical_input_capture(NativeLexicalCaptureCapacityV1 {
            maximum_records: 1,
            maximum_feature_bytes: (257 + 64) * 8,
        })?
        .with_finite_cell_inputs(
            cell_profile.clone(),
            NativeCellInputCapacityV1 {
                maximum_records: 1,
                maximum_numeric_bytes: (257 + 64 + 64) * 8,
            },
        )?,
    );
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: host.control_socket().to_path_buf(),
        agent_id: host.agent_id().clone(),
        generation: 1,
        model: MODEL.to_string(),
        timeout: Duration::from_secs(20),
    })?
    .with_turn_start_authorizer(Arc::new(authorizer))
    .with_observation_owner(Arc::clone(&capture))?;
    let journal = temporary.path().join("journal");
    let mut durable = DurableInferenceControl::open(&journal, 8)
        .map_err(|error| format!("open physical worker journal: {error}"))?;

    let accepted = driver
        .run(
            &mut durable,
            NativeAdmission {
                request_id: ACCEPT_REQUEST_ID.to_string(),
                maximum_in_flight: 1,
            },
            "answer from the verified memory".to_string(),
            Some("lemon".to_string()),
            &CancellationToken::new(),
        )
        .await?;
    assert!(
        accepted.succeeded(),
        "fresh context must reach a successful real TurnStart"
    );
    assert!(accepted.output.contains("fresh context accepted"));
    let accepted_record = durable
        .native_record(ACCEPT_REQUEST_ID)
        .cloned()
        .ok_or("missing durable accepted native record")?;
    assert_eq!(accepted_record.state, NativeReservationState::Released);
    assert!(accepted_record.dispatch.is_some());
    assert!(accepted_record.turn_id.is_some());
    assert_eq!(accepted_record.observation.as_ref(), Some(&accepted));
    assert_eq!(accepted_record.pre_dispatch_stop, None);

    let captured = capture
        .get(ACCEPT_REQUEST_ID)?
        .ok_or("missing observed native turn")?;
    assert!(
        capture.pre_target_cell_input(ACCEPT_REQUEST_ID)?.is_none(),
        "a Cognitive-context request cannot enter the narrow plain Cell profile"
    );
    assert_eq!(captured.owner(), host.agent_id());
    assert_eq!(captured.generation(), 1);
    assert_eq!(
        captured.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let submitted: TurnStartParams = serde_json::from_slice(captured.request_payload())?;
    let material = durable
        .native_turn_material(ACCEPT_REQUEST_ID)?
        .ok_or("missing pre-send material")?
        .clone();
    assert_eq!(
        material.input.request_json.as_bytes(),
        captured.request_payload()
    );
    assert_eq!(
        material.input.teacher_profile_digest,
        Some(teacher_profile.digest())
    );
    let completed_material = material
        .completion
        .as_ref()
        .and_then(|value| value.observed.as_ref())
        .ok_or("missing post-settle material")?;
    assert_eq!(completed_material.observation_digest, captured.digest());
    assert_eq!(
        completed_material.terminal_json.as_bytes(),
        captured.terminal_payload()
    );
    assert_eq!(
        completed_material
            .teacher_message_json
            .as_deref()
            .map(str::as_bytes),
        captured
            .teacher_answer()
            .map(super::super::teacher_capture::NativeVisibleTeacherAnswerV1::message_payload)
    );
    assert_eq!(
        material.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let lines = std::fs::read_to_string(&journal)?;
    let input_line = lines
        .lines()
        .position(|line| {
            line.starts_with("native-turn-material-v1|") && line.contains("\"kind\":\"input\"")
        })
        .ok_or("missing durable input event")?;
    let started_line = lines
        .lines()
        .position(|line| line.starts_with("native-v1|") && line.contains("\"Started\""))
        .ok_or("missing original started event")?;
    let output_line = lines
        .lines()
        .position(|line| line.starts_with("native-v1|") && line.contains("\"Observe\""))
        .ok_or("missing original terminal event")?;
    let material_line = lines
        .lines()
        .position(|line| {
            line.starts_with("native-turn-material-v1|") && line.contains("\"kind\":\"complete\"")
        })
        .ok_or("missing durable material completion")?;
    assert!(input_line < started_line && output_line < material_line);
    assert_eq!(
        submitted.output_schema.as_ref(),
        Some(teacher_profile.output_schema())
    );
    let answer = captured
        .teacher_answer()
        .ok_or("missing physical visible teacher answer")?;
    assert_eq!(answer.action_id().as_str(), "read");
    assert_eq!(answer.item_id().as_str(), "msg-teacher-final");
    assert_eq!(answer.profile_digest(), teacher_profile.digest());
    assert_eq!(
        answer.request_digest(),
        codex_request_digest(captured.binding())
    );
    assert_eq!(
        Some(answer.terminal_correlation_digest().to_string()),
        accepted.codex_terminal_correlation_digest
    );
    assert!(
        serde_json::from_str::<serde_json::Value>(&accepted.output).is_err(),
        "the mixed delta output must not be mistaken for the final item label"
    );
    assert_eq!(submitted.thread_id, accepted.thread_id);
    assert_eq!(
        submitted.client_user_message_id.as_deref(),
        Some(ACCEPT_REQUEST_ID)
    );
    assert_eq!(
        submitted.input,
        vec![UserInput::Text {
            text: "answer from the verified memory".into(),
            text_elements: Vec::new(),
        }]
    );
    assert!(String::from_utf8_lossy(captured.request_payload()).contains(ACCEPT_MEMORY));
    let completed: TurnCompletedNotification = serde_json::from_slice(captured.terminal_payload())?;
    assert_eq!(completed.thread_id, accepted.thread_id);
    assert_eq!(completed.turn.id, accepted.turn_id);
    assert_eq!(completed.turn.status, TurnStatus::Completed);
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(captured.output_payload())?,
        accepted
    );
    assert_eq!(
        Digest32::of_bytes(captured.request_payload()).to_string(),
        accepted_record
            .dispatch
            .as_ref()
            .unwrap()
            .codex_payload_digest
            .as_ref()
            .unwrap()
            .as_str()
    );

    assert_eq!(
        response_mock.requests().len(),
        1,
        "only the fresh-context run may reach the physical Responses API",
    );
    let requests = server.received_requests().await.unwrap_or_default();
    assert!(
        requests.iter().any(|request| {
            request.url.path().ends_with("/responses")
                && String::from_utf8_lossy(&request.body).contains(ACCEPT_MEMORY)
        }),
        "physical model request must contain the exact verified cognitive context"
    );

    let race_memory = host
        .seed_verified_memory("worker-final-use-race", RACE_MEMORY)
        .await?;
    let hook = Arc::new(FinalRevalidationTestHook {
        request_id: RACE_REQUEST_ID,
        reached: tokio::sync::Notify::new(),
        release: tokio::sync::Notify::new(),
    });
    install_final_revalidation_test_hook(Arc::clone(&hook));
    let cancellation = CancellationToken::new();
    let worker = driver.run(
        &mut durable,
        NativeAdmission {
            request_id: RACE_REQUEST_ID.to_string(),
            maximum_in_flight: 1,
        },
        "answer using the verified context".to_string(),
        Some("nectarine".to_string()),
        &cancellation,
    );
    let mutation = async {
        hook.reached.notified().await;
        let result = host
            .tombstone(&race_memory, "revoked during final-use race")
            .await;
        hook.release.notify_one();
        result
    };
    let coordinated = async {
        let (worker_result, mutation_result) = tokio::join!(worker, mutation);
        mutation_result?;
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(worker_result)
    };
    let worker_result = match tokio::time::timeout(Duration::from_secs(30), coordinated).await {
        Ok(result) => result?,
        Err(_) => return Err("timed out coordinating cognitive final-use race".into()),
    };
    assert!(
        worker_result.is_err(),
        "a tombstone committed after durable dispatch must stop the run before TurnStart"
    );

    let stopped = durable
        .native_record(RACE_REQUEST_ID)
        .cloned()
        .ok_or("missing durable native race record")?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert!(stopped.dispatch.is_some());
    assert_eq!(stopped.turn_id, None);
    assert_eq!(stopped.observation, None);
    assert!(
        stopped
            .pre_dispatch_stop
            .as_deref()
            .is_some_and(|reason| reason.contains("cognitive final-use revalidation failed"))
    );

    let correction_memory = host
        .seed_verified_memory("worker-final-use-correction-race", CORRECTION_MEMORY)
        .await?;
    let correction_hook = Arc::new(FinalRevalidationTestHook {
        request_id: CORRECTION_REQUEST_ID,
        reached: tokio::sync::Notify::new(),
        release: tokio::sync::Notify::new(),
    });
    install_final_revalidation_test_hook(Arc::clone(&correction_hook));
    let correction_cancellation = CancellationToken::new();
    let correction_worker = driver.run(
        &mut durable,
        NativeAdmission {
            request_id: CORRECTION_REQUEST_ID.to_string(),
            maximum_in_flight: 1,
        },
        "answer using the verified corrected context".to_string(),
        Some("kumquat".to_string()),
        &correction_cancellation,
    );
    let correction = async {
        correction_hook.reached.notified().await;
        let result = host.correct(&correction_memory, CORRECTED_MEMORY).await;
        correction_hook.release.notify_one();
        result
    };
    let coordinated_correction = async {
        let (worker_result, correction_result) = tokio::join!(correction_worker, correction);
        correction_result?;
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(worker_result)
    };
    let correction_result =
        match tokio::time::timeout(Duration::from_secs(30), coordinated_correction).await {
            Ok(result) => result?,
            Err(_) => {
                return Err("timed out coordinating cognitive final-use correction race".into());
            }
        };
    assert!(
        correction_result.is_err(),
        "a correction committed after durable dispatch must stop the run before TurnStart"
    );
    let correction_stopped = durable
        .native_record(CORRECTION_REQUEST_ID)
        .cloned()
        .ok_or("missing durable native correction-race record")?;
    assert_eq!(correction_stopped.state, NativeReservationState::Released);
    assert!(correction_stopped.dispatch.is_some());
    assert_eq!(correction_stopped.turn_id, None);
    assert_eq!(correction_stopped.observation, None);
    assert!(
        correction_stopped
            .pre_dispatch_stop
            .as_deref()
            .is_some_and(|reason| reason.contains("cognitive final-use revalidation failed"))
    );
    let physical_provider_requests = server.received_requests().await.unwrap_or_default();
    assert_eq!(
        physical_provider_requests
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        1,
        "tombstone/correction races must not add a physical Responses API request",
    );

    drop(durable);
    let mut reopened = DurableInferenceControl::open(&journal, 8)
        .map_err(|error| format!("reopen journal after physical worker checks: {error}"))?;
    assert_eq!(
        reopened.native_turn_material(ACCEPT_REQUEST_ID)?,
        Some(&material)
    );
    assert_eq!(
        reopened.native_record(ACCEPT_REQUEST_ID),
        Some(&accepted_record)
    );
    assert_eq!(reopened.native_record(RACE_REQUEST_ID), Some(&stopped));
    assert_eq!(
        reopened.native_record(CORRECTION_REQUEST_ID),
        Some(&correction_stopped)
    );

    assert!(capture.get(RACE_REQUEST_ID)?.is_none());
    assert!(capture.get(CORRECTION_REQUEST_ID)?.is_none());
    let second_response = responses::sse(vec![
        responses::ev_response_created("resp-native-capture-full"),
        responses::ev_message_item_added("msg-native-capture-full", ""),
        responses::ev_output_text_delta("capacity does not stop the model"),
        responses::ev_assistant_message(
            "msg-native-capture-full",
            "capacity does not stop the model",
        ),
        responses::ev_completed("resp-native-capture-full"),
    ]);
    let second_mock = responses::mount_sse_once(&server, second_response).await;
    let full_id = "native-capture-capacity-refusal";
    let second = driver
        .run(
            &mut reopened,
            NativeAdmission {
                request_id: full_id.to_string(),
                maximum_in_flight: 1,
            },
            "a separately authorized second turn".into(),
            None,
            &CancellationToken::new(),
        )
        .await?;
    assert!(
        second.succeeded(),
        "full observation cache must not stop the real ordinary turn"
    );
    assert_eq!(second_mock.requests().len(), 1);
    assert!(capture.get(full_id)?.is_none());
    assert!(
        reopened
            .native_turn_material(full_id)?
            .and_then(|record| record.completion.as_ref())
            .is_some_and(|completion| completion.observed.is_none())
    );
    assert_eq!(capture.capacity_refusals()?, 1);
    assert_eq!(
        capture.get(ACCEPT_REQUEST_ID)?.unwrap().digest(),
        captured.digest()
    );
    let replay = driver
        .run(
            &mut reopened,
            NativeAdmission {
                request_id: full_id.to_string(),
                maximum_in_flight: 1,
            },
            "a separately authorized second turn".into(),
            None,
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(replay, second);
    assert_eq!(second_mock.requests().len(), 1);
    assert!(
        capture.get(full_id)?.is_none(),
        "journal replay must not synthesize provenance"
    );
    assert_eq!(capture.capacity_refusals()?, 1);
    let unlabelled = capture
        .take_pre_target_cell_input(full_id)?
        .ok_or("missing actual pre-target input for the unlabelled turn")?;
    assert_eq!(unlabelled.batch().generation().get(), 7);
    capture.take_lexical_input(full_id)?;

    // Saving is explicit. A real Cognitive-context turn cannot claim the narrow
    // plain profile even though its visible final answer is otherwise valid.
    let replay_layout =
        codex_hepta_paths::HeptaFleetRoot::parse(temporary.path().join("h").join("fleet"))?
            .layout()
            .agent(host.agent_id());
    let replay_store = codex_hepta_memory::CognitiveStore::open(&replay_layout).await?;
    let replay_owner = codex_hepta_memory::CognitiveAccess::agent_private(host.agent_id().clone());
    assert!(!captured.has_plain_visible_input_profile());
    assert!(
        captured
            .save_plain_for_replay(
                &replay_store,
                &replay_owner,
                i64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())?
            )
            .await
            .is_err()
    );
    replay_store.close().await;
    capture.take(ACCEPT_REQUEST_ID)?;
    for (request_id, prompt, oversized) in [
        (
            "native-plain-source",
            "choose an action from this visible input".to_string(),
            false,
        ),
        (
            "native-plain-source-large",
            "\"".repeat(MAX_PROMPT_BYTES / 2),
            true,
        ),
    ] {
        let mut added = responses::ev_message_item_added("plain-final", "");
        added["item"]["phase"] = serde_json::json!("final_answer");
        let mut final_item =
            responses::ev_assistant_message("plain-final", r#"{"action_id":"read"}"#);
        final_item["item"]["phase"] = serde_json::json!("final_answer");
        let fixture = responses::mount_sse_once(
            &server,
            responses::sse(vec![
                responses::ev_response_created("resp-plain-source"),
                added,
                responses::ev_output_text_delta(r#"{"action_id":"read"}"#),
                final_item,
                responses::ev_completed("resp-plain-source"),
            ]),
        )
        .await;
        let before_send = (!oversized).then(|| {
            Arc::new(FinalRevalidationTestHook {
                request_id,
                reached: tokio::sync::Notify::new(),
                release: tokio::sync::Notify::new(),
            })
        });
        if let Some(hook) = &before_send {
            install_final_revalidation_test_hook(Arc::clone(hook));
        }
        let cancellation = CancellationToken::new();
        let worker = driver.run(
            &mut reopened,
            NativeAdmission {
                request_id: request_id.to_string(),
                maximum_in_flight: 1,
            },
            prompt,
            None,
            &cancellation,
        );
        let inspect_before_send = async {
            let Some(hook) = &before_send else {
                return Ok::<_, Box<dyn std::error::Error + Send + Sync>>(None);
            };
            hook.reached.notified().await;
            let input = capture.pre_target_cell_input(request_id);
            let output = capture.get(request_id);
            let physical_requests = fixture.requests().len();
            hook.release.notify_one();
            let input = input?.ok_or("missing real batch before physical teacher send")?;
            if output?.is_some() || physical_requests != 0 {
                return Err("pre-target inspection occurred after a teacher request/output".into());
            }
            Ok(Some(input))
        };
        let (result, pre_target) = tokio::time::timeout(Duration::from_secs(30), async {
            tokio::join!(worker, inspect_before_send)
        })
        .await
        .map_err(|_| "timed out observing the original pre-send Cell boundary")?;
        let result = result?;
        let pre_target = pre_target?;
        assert!(result.succeeded());
        assert_eq!(fixture.requests().len(), 1);
        let actual = capture
            .take(request_id)?
            .ok_or("missing physical plain turn capture")?;
        assert!(actual.has_plain_visible_input_profile());
        assert!(actual.teacher_answer().is_some());
        if oversized {
            assert!(capture.pre_target_cell_input(request_id)?.is_none());
            assert_eq!(
                capture.cell_input_capture_refusals()?,
                1,
                "full optional input storage must not suppress or retry the teacher"
            );
            // Raw material fits, but serializing the exact request JSON inside
            // the Memory document expands the quotes past the original bound.
            let raw_bytes = actual.request_payload().len()
                + actual.terminal_payload().len()
                + actual.output_payload().len()
                + actual.teacher_answer().unwrap().message_payload().len();
            assert!(raw_bytes <= 64 * 1024, "raw material was {raw_bytes} bytes");
            let store = codex_hepta_memory::CognitiveStore::open(&replay_layout).await?;
            let error = actual
                .save_plain_for_replay(
                    &store,
                    &replay_owner,
                    i64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())?,
                )
                .await
                .expect_err("exact serialized input cannot fit the Memory document");
            assert!(error.to_string().contains("64 KiB Memory document bound"));
            assert!(
                reopened
                    .native_record(request_id)
                    .unwrap()
                    .observation
                    .as_ref()
                    .unwrap()
                    .succeeded()
            );
            store.close().await;
        } else {
            let pre_target = pre_target.ok_or("missing inspected pre-target batch")?;
            assert_eq!(
                capture.pre_target_cell_input(request_id)?.unwrap().digest(),
                pre_target.digest()
            );
            cell_sample_tests::exercise_current_cell_sample(&actual, &pre_target, &cell_profile)
                .await?;
            plain_replay_tests::exercise_current_replay(&actual, &replay_layout).await?;
        }
        assert_eq!(
            fixture.requests().len(),
            1,
            "saving or refusing Memory must not call the teacher"
        );
    }

    // A separate default-schema driver exercises the real pre-target hook with
    // ordinary visible text. This is transport/source coverage, not model quality.
    let lexical_authority_directory = tempfile::tempdir()?;
    let (lexical_authorizer, lexical_issuer) =
        crate::final_use_authorizer::tests::independent_test_authorizer(
            lexical_authority_directory.path(),
            2,
        )
        .await?;
    let lexical_capture = Arc::new(
        NativeTurnObservationOwnerV1::new(
            host.agent_id().clone(),
            1,
            MODEL.to_string(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 2,
                maximum_payload_bytes: 1024 * 1024,
            },
        )?
        .with_lexical_input_capture(NativeLexicalCaptureCapacityV1 {
            maximum_records: 1,
            maximum_feature_bytes: (257 + 64) * 8,
        })?,
    );
    let lexical_driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: host.control_socket().to_path_buf(),
        agent_id: host.agent_id().clone(),
        generation: 1,
        model: MODEL.to_string(),
        timeout: Duration::from_secs(20),
    })?
    .with_turn_start_authorizer(Arc::new(lexical_authorizer))
    .with_observation_owner(Arc::clone(&lexical_capture))?;
    let lexical_journal = temporary.path().join("lexical-journal");
    let mut lexical_control = DurableInferenceControl::open(&lexical_journal, 2)?;
    let mut first_result = None;
    let mut first_input_digest = None;
    for (id, prompt) in [
        ("native-lexical-first", "ABé"),
        ("native-lexical-full", "second input"),
    ] {
        let fixture = responses::mount_sse_once(
            &server,
            responses::sse(vec![
                responses::ev_response_created("resp-lexical-input"),
                responses::ev_message_item_added("msg-lexical", ""),
                responses::ev_output_text_delta("ordinary visible reply"),
                responses::ev_assistant_message("msg-lexical", "ordinary visible reply"),
                responses::ev_completed("resp-lexical-input"),
            ]),
        )
        .await;
        let result = lexical_driver
            .run(
                &mut lexical_control,
                NativeAdmission {
                    request_id: id.to_string(),
                    maximum_in_flight: 1,
                },
                prompt.to_string(),
                None,
                &CancellationToken::new(),
            )
            .await?;
        assert!(result.succeeded());
        assert_eq!(fixture.requests().len(), 1);
        let observation = lexical_capture
            .get(id)?
            .ok_or("missing ordinary observed turn")?;
        let actual: TurnStartParams = serde_json::from_slice(observation.request_payload())?;
        assert!(
            actual.output_schema.is_none(),
            "lexical capture must not constrain teacher output"
        );
        assert!(
            matches!(actual.input.as_slice(), [UserInput::Text { text, text_elements }]
            if text == prompt && text_elements.is_empty())
        );
        assert!(
            observation.teacher_answer().is_none(),
            "ordinary text is not a finite action label"
        );
        if id == "native-lexical-first" {
            let input = lexical_capture
                .lexical_input(id)?
                .ok_or("missing real pre-send input projection")?;
            assert!(input.matches_observation(&observation)?);
            assert_eq!(
                input.payload_digest(),
                Digest32::of_bytes(observation.request_payload())
            );
            assert_eq!(input.text_digest(), Digest32::of_bytes(prompt.as_bytes()));
            assert_eq!(
                input.values_q24(NativeLexicalRecipeV1::ExactByte257)[65],
                1 << 22
            );
            assert_eq!(
                input.values_q24(NativeLexicalRecipeV1::ByteClass64)[16],
                1 << 23
            );
            assert_eq!(
                input.values_q24(NativeLexicalRecipeV1::ByteClass64)[63],
                4 * 512
            );
            first_input_digest = Some(input.digest());
            first_result = Some(result);
        } else {
            assert!(lexical_capture.lexical_input(id)?.is_none());
            assert_eq!(lexical_capture.lexical_capacity_refusals()?, 1);
            assert!(
                !lexical_capture
                    .lexical_input("native-lexical-first")?
                    .unwrap()
                    .matches_observation(&observation)?
            );
        }
    }
    assert_eq!(
        lexical_capture
            .lexical_input("native-lexical-first")?
            .unwrap()
            .digest(),
        first_input_digest.unwrap()
    );
    drop(lexical_control);
    let mut lexical_reopened = DurableInferenceControl::open(&lexical_journal, 2)?;
    let cold_capture = Arc::new(
        NativeTurnObservationOwnerV1::new(
            host.agent_id().clone(),
            1,
            MODEL.to_string(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 2,
                maximum_payload_bytes: 1024 * 1024,
            },
        )?
        .with_lexical_input_capture(NativeLexicalCaptureCapacityV1 {
            maximum_records: 1,
            maximum_feature_bytes: (257 + 64) * 8,
        })?,
    );
    let cold_driver = lexical_driver.with_observation_owner(Arc::clone(&cold_capture))?;
    let provider_count = server.received_requests().await.unwrap_or_default().len();
    let replayed = cold_driver
        .run(
            &mut lexical_reopened,
            NativeAdmission {
                request_id: "native-lexical-first".to_string(),
                maximum_in_flight: 1,
            },
            "ABé".to_string(),
            None,
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(replayed, first_result.unwrap());
    assert_eq!(
        server.received_requests().await.unwrap_or_default().len(),
        provider_count
    );
    assert!(
        cold_capture
            .lexical_input("native-lexical-first")?
            .is_none(),
        "durable JSON replay must not manufacture live pre-target provenance"
    );
    lexical_issuer.await??;

    drop(reopened);
    let _ = std::fs::remove_file(&journal);
    issuer.await??;
    host.shutdown().await;
    println!("\n{COMPLETED}");
    Ok(())
}
