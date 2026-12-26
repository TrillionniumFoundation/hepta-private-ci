//! Real Agentd/App Server and source-owner path with authored provider responses.
//! This verifies transport and permission boundaries, not teacher quality or PoUW.
use super::*;

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_passive_final_source_preserves_request_and_current_replay() -> Result<()> {
    const TEST: &str = "native_app_server::tests::passive_source_tests::real_passive_final_source_preserves_request_and_current_replay";
    const COMPLETED: &str = "native passive source regression completed";
    if super::run_native_worker_test_in_child(TEST, COMPLETED).await? {
        return Ok(());
    }

    use codex_hepta_agentd::test_support::CognitiveTestHost;
    use codex_hepta_contracts::Sha256Digest;
    use codex_hepta_memory::CognitiveAccess;
    use codex_hepta_memory::CognitiveStore;
    use codex_hepta_memory::FederationConsumerAccess;
    use codex_hepta_memory::SharedExperienceGrantV1;
    use codex_hepta_memory::SharedExperiencePurposeV1;
    use core_test_support::responses;

    const MODEL: &str = "mock-model";
    const REQUEST: &str = "native-passive-source";
    const PROMPT: &str = "Reply to this ordinary visible input.";
    const FINAL: &str = "可见最终回答，without a finite action schema.\n\"Keep these bytes.\"";
    let server = responses::start_mock_server().await;
    let mut commentary =
        responses::ev_assistant_message("passive-comment", "visible commentary before the answer");
    commentary["item"]["phase"] = serde_json::json!("commentary");
    let mut added = responses::ev_message_item_added("passive-final", "");
    added["item"]["phase"] = serde_json::json!("final_answer");
    let mut final_item = responses::ev_assistant_message("passive-final", FINAL);
    final_item["item"]["phase"] = serde_json::json!("final_answer");
    let fixture = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("resp-passive"),
            responses::ev_message_item_added("passive-comment", ""),
            responses::ev_output_text_delta("visible commentary before the answer"),
            commentary,
            added,
            responses::ev_output_text_delta(FINAL),
            final_item,
            responses::ev_completed("resp-passive"),
        ]),
    )
    .await;

    let temporary = super::native_worker_tempdir()?;
    let root = temporary.path().join("h");
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    // The same source-built CLI rule as the original physical worker test.
    // A test harness executable cannot stand in for the actual Codex helpers.
    let executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        std::path::PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            std::path::Path::new(&format!("codex{}", std::env::consts::EXE_SUFFIX)),
        )?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    let host = CognitiveTestHost::start(
        root,
        agent_id,
        MODEL,
        &format!("{}/v1", server.uri()),
        &executable,
    )
    .await?;
    let authority_directory = tempfile::tempdir()?;
    let (authorizer, issuer) = crate::final_use_authorizer::tests::independent_test_authorizer(
        authority_directory.path(),
        1,
    )
    .await?;
    let authorizer = Arc::new(authorizer);
    let make_owner = || {
        NativeTurnObservationOwnerV1::new(
            host.agent_id().clone(),
            1,
            MODEL.to_string(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 2,
                maximum_payload_bytes: 1024 * 1024,
            },
        )
        .map(|value| {
            value
                .with_passive_visible_capture()
                .with_durable_material_capture()
        })
    };
    let make_config = || NativeWorkerConfig {
        agentd_socket: host.control_socket().to_path_buf(),
        agent_id: host.agent_id().clone(),
        generation: 1,
        model: MODEL.to_string(),
        timeout: Duration::from_secs(20),
    };
    let capture = Arc::new(make_owner()?);
    let driver = AppServerModelDriver::new(make_config())?
        .with_turn_start_authorizer(authorizer.clone())
        .with_observation_owner(capture.clone())?;
    let journal = temporary.path().join("journal");
    let mut durable = DurableInferenceControl::open(&journal, 8)?;
    let result = driver
        .run(
            &mut durable,
            NativeAdmission {
                request_id: REQUEST.into(),
                maximum_in_flight: 1,
            },
            PROMPT.into(),
            None,
            &CancellationToken::new(),
        )
        .await?;
    assert!(result.succeeded());
    assert_eq!(fixture.requests().len(), 1);
    let observed = capture
        .take(REQUEST)?
        .ok_or("missing physical passive capture")?;
    assert!(observed.has_plain_visible_input_profile());
    assert!(observed.teacher_profile_digest().is_none());
    assert!(observed.teacher_answer().is_none());
    let request: TurnStartParams = serde_json::from_slice(observed.request_payload())?;
    assert!(request.output_schema.is_none());
    assert!(request.additional_context.is_none());
    let unchanged = TurnStartParams {
        thread_id: request.thread_id.clone(),
        client_user_message_id: Some(REQUEST.into()),
        input: vec![UserInput::Text {
            text: PROMPT.into(),
            text_elements: Vec::new(),
        }],
        environments: Some(Vec::new()),
        ..Default::default()
    };
    assert_eq!(observed.request_payload(), serde_json::to_vec(&unchanged)?);
    let answer = observed
        .passive_answer()
        .ok_or("missing actual visible final item")?;
    let projection: serde_json::Value = serde_json::from_slice(answer.message_payload())?;
    assert_eq!(projection[0], result.thread_id);
    assert_eq!(projection[1], result.turn_id);
    assert_eq!(projection[2], "passive-final");
    assert_eq!(projection[3], "final_answer");
    assert_eq!(projection[4], FINAL);
    assert_ne!(
        result.output, FINAL,
        "merged commentary is not the final target"
    );
    assert_eq!(
        answer.request_digest(),
        codex_request_digest(observed.binding())
    );
    assert_eq!(
        answer.terminal_payload_digest(),
        Digest32::of_bytes(observed.terminal_payload())
    );
    assert_eq!(
        Some(answer.terminal_correlation_digest().to_string()),
        result.codex_terminal_correlation_digest
    );
    assert_eq!(
        answer.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let material = durable
        .native_turn_material(REQUEST)?
        .ok_or("missing original material")?
        .clone();
    let base = material
        .completion
        .as_ref()
        .and_then(|value| value.observed.as_ref())
        .ok_or("missing original post-settle material")?;
    assert_eq!(base.observation_digest, observed.digest());
    assert!(material.input.teacher_profile_digest.is_none());
    assert!(
        base.teacher_message_json.is_none(),
        "v1 historical material does not impersonate a passive projection"
    );

    let layout =
        codex_hepta_paths::HeptaFleetRoot::parse(temporary.path().join("h").join("fleet"))?
            .layout()
            .agent(host.agent_id());
    let store = CognitiveStore::open(&layout).await?;
    let access = CognitiveAccess::agent_private(host.agent_id().clone());
    let saved_at = i64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())?;
    assert!(
        observed
            .save_plain_for_replay(&store, &access, saved_at)
            .await
            .is_err(),
        "the original finite source entry must not silently accept a passive source"
    );
    let consumer = FederationConsumerAccess::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
        Sha256Digest::for_bytes(b"passive-source-consumer-workspace"),
    );
    let wrong_owner = CognitiveAccess::agent_private(consumer.agent_id().clone());
    assert!(
        observed
            .save_passive_plain_for_replay(&store, &wrong_owner, saved_at)
            .await
            .is_err()
    );
    let saved = observed
        .save_passive_plain_for_replay(&store, &access, saved_at)
        .await?;
    assert_eq!(
        saved.source_profile(),
        "hepta.native.plain-passive-visible-source-memory.v1"
    );
    let document: serde_json::Value = serde_json::from_str(&saved.memory().content)?;
    assert_eq!(
        document["request_json"].as_str().unwrap().as_bytes(),
        observed.request_payload()
    );
    assert_eq!(
        document["passive_message_json"]
            .as_str()
            .unwrap()
            .as_bytes(),
        answer.message_payload()
    );
    assert_eq!(document["authority_mask"], 0);
    assert!(document.get("teacher_action_id").is_none());
    let duplicate = observed
        .save_passive_plain_for_replay(&store, &access, saved_at)
        .await
        .expect_err("the original Memory create remains create-only");
    let partial = duplicate
        .downcast_ref::<NativePlainTurnSaveFailureV1>()
        .ok_or("missing original partial ACK")?;
    assert_eq!(
        partial.phase(),
        NativePlainTurnSavePhaseV1::MemoryNotAcknowledged
    );
    assert!(
        partial
            .stable_key()
            .starts_with("native-plain-passive-turn:")
    );
    assert_eq!(
        partial.acknowledged_source(),
        saved.memory().citations.first()
    );
    let purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: "native.passive.visible.research".into(),
        artifact_consumer: consumer.agent_id().clone(),
    };
    assert!(
        saved
            .admit_replay(
                &store,
                &consumer,
                &Sha256Digest::for_bytes(b"absent-policy"),
                &purpose
            )
            .await
            .is_err()
    );
    let grant = store
        .grant_shared_experience(
            &access,
            &SharedExperienceGrantV1 {
                memory_id: saved.memory().id.memory_id.clone(),
                memory_revision: saved.memory().id.revision,
                consumer: consumer.clone(),
                purpose: purpose.clone(),
                expires_at_unix_seconds: saved_at + 3600,
            },
            0,
        )
        .await?;
    store.close().await;
    let store = CognitiveStore::open(&layout).await?;
    let wrong_workspace = FederationConsumerAccess::new(
        consumer.agent_id().clone(),
        Sha256Digest::for_bytes(b"wrong-passive-workspace"),
    );
    assert!(
        saved
            .admit_replay(&store, &wrong_workspace, grant.policy_id(), &purpose)
            .await
            .is_err()
    );
    let replay = saved
        .admit_replay(&store, &consumer, grant.policy_id(), &purpose)
        .await?;
    assert_eq!(replay.source_profile(), saved.source_profile());
    let exported = replay.read_observation(&store).await?;
    assert_eq!(exported.passive_answer().unwrap().digest(), answer.digest());
    store.revoke_shared_experience(&access, &grant).await?;
    assert!(replay.read_observation(&store).await.is_err());
    assert!(
        saved
            .admit_replay(&store, &consumer, grant.policy_id(), &purpose)
            .await
            .is_err()
    );
    assert_eq!(
        exported.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    store.close().await;

    drop(durable);
    let mut reopened = DurableInferenceControl::open(&journal, 8)?;
    assert_eq!(reopened.native_turn_material(REQUEST)?, Some(&material));
    let cold_capture = Arc::new(make_owner()?);
    let cold_driver = AppServerModelDriver::new(make_config())?
        .with_turn_start_authorizer(authorizer)
        .with_observation_owner(cold_capture.clone())?;
    let replayed = cold_driver
        .run(
            &mut reopened,
            NativeAdmission {
                request_id: REQUEST.into(),
                maximum_in_flight: 1,
            },
            PROMPT.into(),
            None,
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(replayed, result);
    assert!(
        cold_capture.get(REQUEST)?.is_none(),
        "cold JSON does not mint a live passive projection"
    );
    assert_eq!(
        fixture.requests().len(),
        1,
        "save, refusal and cold recovery never recall the teacher"
    );
    drop(reopened);
    issuer.await??;
    host.shutdown().await;
    println!("\n{COMPLETED}");
    Ok(())
}
