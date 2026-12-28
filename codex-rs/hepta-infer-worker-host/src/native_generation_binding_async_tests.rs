//! Three integration cases use the existing real Agent/App Server loop and
//! original Unix FinalUse issuer with a local deterministic SSE backend.
//! No pretrained weights or production numeric policy is claimed.
use super::*;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

const COMPLETE: &str = r#"{"answer":"observed answer","detail":"observed detail"}"#;
fn codex_executable() -> issuer::Result<std::path::PathBuf> {
    if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        Ok(std::path::PathBuf::from(path))
    } else if codex_utils_cargo_bin::runfiles_available() {
        let name = format!("codex{}", std::env::consts::EXE_SUFFIX);
        Ok(codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            std::path::Path::new(&name),
        )?)
    } else {
        Ok(codex_utils_cargo_bin::cargo_bin("codex")?)
    }
}
fn response(text: &str, index: usize) -> String {
    let id = format!("native-current-cell-{index}");
    let message = format!("native-current-message-{index}");
    responses::sse(vec![
        responses::ev_response_created(&id),
        responses::ev_message_item_added(&message, ""),
        responses::ev_output_text_delta(text),
        responses::ev_assistant_message(&message, text),
        responses::ev_completed(&id),
    ])
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_step_real_loop_refreshes_state_and_evaluates_again_at_final_use()
-> issuer::Result<()> {
    let server = responses::start_mock_server().await;
    let observed =
        responses::mount_sse_sequence(&server, vec![response(COMPLETE, 0), response(COMPLETE, 1)])
            .await;
    let temporary = tempfile::tempdir()?;
    let executable = codex_executable()?;
    let host = CognitiveTestHost::start(
        temporary.path().join("agent"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
        "mock-model",
        &format!("{}/v1", server.uri()),
        &executable,
    )
    .await?;
    let authority_directory = tempfile::tempdir()?;
    let (authorizer, issuer_task) =
        crate::final_use_authorizer::tests::independent_test_authorizer(
            authority_directory.path(),
            2,
        )
        .await?;
    let config = native_config(host.control_socket().to_path_buf(), host.agent_id().clone());
    let policy = native_policy(&config, native_profile()?.digest())?;
    let mut provider = TestProvider::new(&policy, Fault::None)?;
    let driver =
        AppServerModelDriver::new(config)?.with_turn_start_authorizer(Arc::new(authorizer));
    let mut durable = DurableInferenceControl::open(temporary.path().join("native"), 16)?;
    let output = driver
        .run_generation_with_provider(
            &mut durable,
            native_admission("current-v1"),
            "task".into(),
            native_profile()?,
            &policy,
            Some(&mut provider),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(
        (output.status, output.steps.len(), output.remaining_units),
        (NativeGenerationStatusV1::Completed, 2, 0)
    );
    assert_eq!(
        output.output_digest,
        Some(Digest32::of_bytes(COMPLETE.as_bytes()).to_string())
    );
    assert!(output.steps.iter().all(|step| {
        step.execution
            .as_ref()
            .is_some_and(NativeRunOutput::succeeded)
    }));
    assert_eq!(provider.cells.committed, 2);
    assert_eq!(
        provider
            .seen
            .iter()
            .map(|row| (row.0, row.1, row.2, row.3))
            .collect::<Vec<_>>(),
        vec![
            (1, "admission", 0, 3),
            (1, "effect", 0, 3),
            (2, "admission", 2, 1),
            (2, "effect", 2, 1)
        ]
    );
    assert_eq!(provider.seen[0].4, provider.seen[1].4);
    assert_eq!(provider.seen[2].4, provider.seen[3].4);
    assert_ne!(provider.seen[0].4, provider.seen[2].4);
    assert_eq!(provider.seen[2].5, Digest32::of_bytes(COMPLETE.as_bytes()));
    let requests = observed.requests();
    assert_eq!(requests.len(), 2);
    assert!(
        requests[1]
            .body_json()
            .to_string()
            .contains("observed detail")
    );
    for step in &output.steps {
        let record = durable
            .native_record(&step.request_id)
            .ok_or("missing native record")?;
        assert!(
            record
                .observation
                .as_ref()
                .is_some_and(NativeRunOutput::succeeded)
        );
        let numeric = durable
            .native_ndu_final_use(&step.request_id)?
            .ok_or("fresh numerical evidence was not durably saved before this actual send")?;
        let body: serde_json::Value = serde_json::from_str(&numeric.evidence_json)?;
        assert_eq!(body["native_request_id"], json!(step.request_id));
        assert_eq!(
            body["schema"],
            json!("hepta.native-generation.ndu-final-use.v1")
        );
        let contributions = body["contribution_set"]["contributions"]
            .as_array()
            .unwrap();
        assert_eq!(
            body["evaluation"]["evaluated_candidates"]
                .as_array()
                .unwrap()
                .len(),
            contributions.len()
        );
        assert!(
            contributions
                .iter()
                .all(|row| row["utility"][0]["raw_q32"].is_string())
        );
        assert_eq!(body["physical_generation_cost"], serde_json::Value::Null);
        assert!(
            record
                .dispatch
                .as_ref()
                .is_some_and(|value| value.codex_authority_epoch.is_some()
                    && value.codex_authority_witness_sha256.is_some())
        );
    }
    assert_eq!(
        provider
            .cells
            .latest
            .as_ref()
            .ok_or("last Cell")?
            .1
            .state()
            .revision,
        2
    );
    issuer_task.await??;
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_step_exact_candidate_local_seal_uses_fresh_binding_without_new_turn()
-> issuer::Result<()> {
    let server = responses::start_mock_server().await;
    let observed = responses::mount_sse_sequence(&server, vec![response(COMPLETE, 0)]).await;
    let temporary = tempfile::tempdir()?;
    let executable = codex_executable()?;
    let host = CognitiveTestHost::start(
        temporary.path().join("agent"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
        "mock-model",
        &format!("{}/v1", server.uri()),
        &executable,
    )
    .await?;
    let authority_directory = tempfile::tempdir()?;
    let (authorizer, issuer_task) =
        crate::final_use_authorizer::tests::independent_test_authorizer(
            authority_directory.path(),
            1,
        )
        .await?;
    let config = native_config(host.control_socket().to_path_buf(), host.agent_id().clone());
    let policy = native_policy(&config, native_profile_v2()?.digest())?;
    let mut provider = TestProvider::new(&policy, Fault::None)?;
    let driver =
        AppServerModelDriver::new(config)?.with_turn_start_authorizer(Arc::new(authorizer));
    let mut durable = DurableInferenceControl::open(temporary.path().join("native"), 16)?;
    let output = driver
        .run_generation_exact_candidate_with_provider(
            &mut durable,
            native_admission("current-v2"),
            "task".into(),
            native_profile_v2()?,
            &policy,
            Some(&mut provider),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(
        (output.status, output.steps.len(), output.remaining_units),
        (NativeGenerationStatusV1::Completed, 2, 0)
    );
    assert!(
        output.steps[0]
            .execution
            .as_ref()
            .is_some_and(NativeRunOutput::succeeded)
    );
    assert!(output.steps[1].execution.is_none());
    assert_eq!(
        provider
            .seen
            .iter()
            .map(|row| (row.0, row.1, row.2))
            .collect::<Vec<_>>(),
        vec![(1, "admission", 0), (1, "effect", 0), (2, "local", 2)]
    );
    assert_eq!(provider.cells.committed, 2);
    let completed = output
        .completion
        .as_ref()
        .ok_or("original local completion absent")?;
    assert_eq!(completed.phase,
        codex_hepta_infer_core::durable_control::native_candidate::NativeCandidatePhaseV1::Committed);
    assert_eq!(completed.output_bytes, COMPLETE.as_bytes());
    assert_eq!(
        completed.source.request.request_id,
        output.steps[0].request_id
    );
    assert_eq!(observed.requests().len(), 1);
    issuer_task.await??;
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_step_stale_later_cell_and_final_use_refusal_preserve_original_abort()
-> issuer::Result<()> {
    let server = responses::start_mock_server().await;
    let observed = responses::mount_sse_sequence(&server, vec![response(COMPLETE, 0)]).await;
    let temporary = tempfile::tempdir()?;
    let executable = codex_executable()?;
    let host = CognitiveTestHost::start(
        temporary.path().join("agent"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
        "mock-model",
        &format!("{}/v1", server.uri()),
        &executable,
    )
    .await?;
    let authority_directory = tempfile::tempdir()?;
    let (authorizer, issuer_task) =
        crate::final_use_authorizer::tests::independent_test_authorizer(
            authority_directory.path(),
            2,
        )
        .await?;
    let config = native_config(host.control_socket().to_path_buf(), host.agent_id().clone());
    let policy = native_policy(&config, native_profile()?.digest())?;
    let driver =
        AppServerModelDriver::new(config)?.with_turn_start_authorizer(Arc::new(authorizer));
    let mut durable = DurableInferenceControl::open(temporary.path().join("native"), 16)?;
    let mut stale = TestProvider::new(&policy, Fault::StaleSecondAdmission)?;
    let output = driver
        .run_generation_with_provider(
            &mut durable,
            native_admission("stale-second"),
            "task".into(),
            native_profile()?,
            &policy,
            Some(&mut stale),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(
        (output.status, output.steps.len(), output.remaining_units),
        (NativeGenerationStatusV1::Rejected, 2, 0)
    );
    assert!(
        output.steps[0]
            .execution
            .as_ref()
            .is_some_and(NativeRunOutput::succeeded)
    );
    assert!(output.steps[1].execution.is_none());
    assert!(output.output_digest.is_none());
    assert!(durable.native_record(&output.steps[1].request_id).is_none());
    assert_eq!(stale.cells.committed, 1);
    let mut refused = TestProvider::new(&policy, Fault::DenyFinalUse)?;
    let output = driver
        .run_generation_with_provider(
            &mut durable,
            native_admission("effect-refused"),
            "task".into(),
            native_profile()?,
            &policy,
            Some(&mut refused),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(
        (output.status, output.steps.len(), output.remaining_units),
        (NativeGenerationStatusV1::Rejected, 1, 1)
    );
    let record = durable
        .native_record(&output.steps[0].request_id)
        .ok_or("original abort absent")?;
    assert_eq!(
        record.state,
        codex_hepta_infer_core::durable_control::native::NativeReservationState::Released
    );
    assert!(
        record
            .pre_dispatch_stop
            .as_deref()
            .is_some_and(|value| value.contains("current-resource NDU refusal"))
    );
    assert!(record.observation.is_none() && record.turn_id.is_none());
    assert!(
        record
            .dispatch
            .as_ref()
            .is_some_and(|value| value.codex_authority_epoch.is_some())
    );
    assert_eq!(refused.cells.committed, 1);
    assert_eq!(observed.requests().len(), 1);
    issuer_task.await??;
    host.shutdown().await;
    Ok(())
}
