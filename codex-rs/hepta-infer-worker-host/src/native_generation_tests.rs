use super::*;
use crate::native_app_server::NativeWorkerConfig;
use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::time::Duration;

fn profile_data() -> serde_json::Value {
    json!({
        "schema_version": 1,
        "fields": [
            {"name":"answer", "required":true, "minimum_bytes":1, "maximum_bytes":128},
            {"name":"detail", "required":false, "minimum_bytes":1, "maximum_bytes":128}
        ],
        "states": [
            {"field_mask":0, "emission":null, "refinements":[
                {"cost_units":1, "utility_charge":0.0, "instruction":"produce the answer", "outcomes":[{"probability":1.0, "next_state":1}]},
                {"cost_units":2, "utility_charge":0.0, "instruction":"produce optional detail with the answer", "outcomes":[{"probability":1.0, "next_state":2}]}
            ]},
            {"field_mask":1, "emission":{"utility":0.4, "cost_units":1, "instruction":"emit the answer portfolio"}, "refinements":[]},
            {"field_mask":3, "emission":{"utility":0.9, "cost_units":1, "instruction":"emit the full portfolio"}, "refinements":[]}
        ],
        "initial_state":0, "budget_units":3, "horizon":1,
        "utility":{"kind":"expected_value"}, "maximum_output_bytes":1024
    })
}

fn profile() -> Result<NativeGenerationProfileV1> {
    NativeGenerationProfileV1::from_json(&serde_json::to_vec(&profile_data())?)
}

fn minimum_byte_profile(
    fields: Vec<serde_json::Value>,
    maximum_output_bytes: usize,
) -> serde_json::Value {
    let full_mask = (1_u16 << fields.len()) - 1;
    json!({
        "schema_version": 1,
        "fields": fields,
        "states": [
            {"field_mask":0, "emission":null, "refinements":[
                {"cost_units":1, "utility_charge":0.0, "instruction":"generate fields", "outcomes":[{"probability":1.0, "next_state":1}]}
            ]},
            {"field_mask":full_mask, "emission":{"utility":1.0, "cost_units":1, "instruction":"emit fields"}, "refinements":[]}
        ],
        "initial_state":0, "budget_units":2, "horizon":1,
        "utility":{"kind":"expected_value"}, "maximum_output_bytes":maximum_output_bytes
    })
}

fn admission(request_id: &str) -> NativeGenerationAdmissionV1 {
    NativeGenerationAdmissionV1 {
        session_id: 9,
        request: NativeAdmission {
            request_id: request_id.into(),
            maximum_in_flight: 1,
        },
    }
}

#[test]
fn text_bytes_define_state_and_self_reported_completion_is_rejected() -> Result<()> {
    let profile = profile()?;
    assert_eq!(profile.project_output(r#"{"answer":"first"}"#)?, 1);
    assert_eq!(
        profile.project_output(r#"{"answer":"first","detail":"more"}"#)?,
        2
    );
    for invalid in [
        r#"{"answer":"first","answer":"changed"}"#,
        r#"{"answer":12}"#,
        r#"{"answer":"first","completed":"true"}"#,
        r#"{"answer":"   "}"#,
        r#"{"next_state":"2"}"#,
        r#"{"answer":"first"} trailing"#,
    ] {
        assert!(
            profile.project_output(invalid).is_err(),
            "accepted {invalid}"
        );
    }
    Ok(())
}

#[test]
fn minimum_json_size_rejects_single_field_and_empty_object_limits() -> Result<()> {
    let fields =
        vec![json!({"name":"answer", "required":true, "minimum_bytes":1, "maximum_bytes":1})];
    // One byte cannot encode the initial empty object. Thirteen cannot encode
    // even the shortest complete value, {"answer":"x"}.
    for maximum_output_bytes in [1, 13] {
        let data = minimum_byte_profile(fields.clone(), maximum_output_bytes);
        let error = NativeGenerationProfileV1::from_json(&serde_json::to_vec(&data)?)
            .expect_err("impossible JSON output limit was admitted");
        assert!(error.to_string().contains("minimum JSON output"));
    }
    Ok(())
}

#[test]
fn minimum_json_size_rejects_the_combined_field_and_encoding_cost() -> Result<()> {
    let fields = vec![
        json!({"name":"a", "required":true, "minimum_bytes":2, "maximum_bytes":2}),
        json!({"name":"long_name", "required":true, "minimum_bytes":3, "maximum_bytes":3}),
    ];
    let shortest = serde_json::to_vec(&json!({"a":"xx", "long_name":"xxx"}))?;
    let data = minimum_byte_profile(fields, shortest.len() - 1);
    let error = NativeGenerationProfileV1::from_json(&serde_json::to_vec(&data)?)
        .expect_err("combined JSON output limit was admitted");
    assert!(error.to_string().contains("minimum JSON output"));
    Ok(())
}

#[test]
fn minimum_json_size_accepts_the_exact_constructible_boundary() -> Result<()> {
    let cases = [
        (
            vec![json!({"name":"answer", "required":true, "minimum_bytes":1, "maximum_bytes":1})],
            json!({"answer":"x"}),
        ),
        (
            vec![
                json!({"name":"a", "required":true, "minimum_bytes":2, "maximum_bytes":2}),
                json!({"name":"long_name", "required":true, "minimum_bytes":3, "maximum_bytes":3}),
            ],
            json!({"a":"xx", "long_name":"xxx"}),
        ),
    ];
    for (fields, shortest) in cases {
        let output = serde_json::to_string(&shortest)?;
        let data = minimum_byte_profile(fields, output.len());
        let profile = NativeGenerationProfileV1::from_json(&serde_json::to_vec(&data)?)?;
        assert_eq!(
            (
                profile.project_output("{}")?,
                profile.project_output(&output)?
            ),
            (0, 1)
        );
    }
    Ok(())
}

#[test]
fn contracts_reject_ambiguous_states_and_emission_without_required_fields() -> Result<()> {
    let mut ambiguous = profile_data();
    ambiguous["states"][2]["field_mask"] = json!(1);
    assert!(NativeGenerationProfileV1::from_json(&serde_json::to_vec(&ambiguous)?).is_err());
    let mut incomplete = profile_data();
    incomplete["states"][0]["emission"] = incomplete["states"][1]["emission"].clone();
    assert!(NativeGenerationProfileV1::from_json(&serde_json::to_vec(&incomplete)?).is_err());
    let mut changed = profile_data();
    changed["states"][0]["refinements"][1]["instruction"] = json!("a changed operation");
    assert_ne!(
        NativeGenerationProfileV1::from_json(&serde_json::to_vec(&changed)?)?.digest(),
        profile()?.digest()
    );
    Ok(())
}

#[tokio::test]
async fn cancellation_stops_without_a_provider_observation_or_retry() -> Result<()> {
    let temporary = tempfile::tempdir()?;
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: temporary.path().join("absent.sock"),
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001")?,
        generation: 1,
        model: "model".into(),
        timeout: Duration::from_secs(5),
    })?;
    let mut durable =
        DurableInferenceControl::open(temporary.path().join("journal"), /*capacity*/ 8)?;
    let cancellation = CancellationToken::new();
    cancellation.cancel();
    let output = driver
        .run_generation(
            &mut durable,
            admission("cancelled"),
            "write the answer".into(),
            profile()?,
            &cancellation,
        )
        .await?;
    assert_eq!(
        (
            output.status,
            output.remaining_units,
            output.output_digest.as_deref(),
            output.steps.len()
        ),
        (NativeGenerationStatusV1::Rejected, 1, None, 1)
    );
    assert!(output.steps[0].execution.is_none());
    let replay = driver
        .run_generation(
            &mut durable,
            admission("cancelled"),
            "write the answer".into(),
            profile()?,
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(
        (replay.status, replay.remaining_units, replay.steps),
        (NativeGenerationStatusV1::Rejected, 1, output.steps)
    );
    Ok(())
}

#[cfg(unix)]
#[tokio::test]
async fn transport_failure_preserves_the_attempt_and_modeled_charge_without_an_observation()
-> Result<()> {
    use tokio::io::AsyncReadExt;
    use tokio::net::UnixListener;
    use tokio::time::timeout;

    let temporary = tempfile::tempdir()?;
    let socket = temporary.path().join("agentd.sock");
    let listener = UnixListener::bind(&socket)?;
    let failure = tokio::spawn(async move {
        let (mut stream, _) = timeout(Duration::from_secs(5), listener.accept()).await??;
        let mut byte = [0];
        timeout(Duration::from_secs(5), stream.read_exact(&mut byte)).await??;
        drop(stream);
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(listener)
    });
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: socket,
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001")?,
        generation: 1,
        model: "model".into(),
        timeout: Duration::from_secs(5),
    })?;
    let mut durable =
        DurableInferenceControl::open(temporary.path().join("journal"), /*capacity*/ 8)?;
    let output = driver
        .run_generation(
            &mut durable,
            admission("transport-failure"),
            "write the answer".into(),
            profile()?,
            &CancellationToken::new(),
        )
        .await?;
    let listener = failure.await??;
    let namespace = Digest32::of_bytes(b"transport-failure");
    assert_eq!(
        output.steps,
        vec![NativeGenerationStepV1 {
            version: 1,
            state_before: 0,
            action: NativeGenerationActionV1::Refine { index: 1 },
            modeled_cost_units: 2,
            modeled_value: 0.9,
            request_id: format!("ndu:{namespace}:1"),
            execution: None,
        }]
    );
    assert_eq!(
        (
            output.status,
            output.remaining_units,
            output.output_digest.as_deref()
        ),
        (NativeGenerationStatusV1::Rejected, 1, None)
    );
    assert!(output.stop_reason.is_some());
    let record = durable
        .native_record(&output.steps[0].request_id)
        .ok_or("missing failed native reservation")?;
    assert!(record.pre_dispatch_stop.is_some());
    assert!(record.observation.is_none());
    let replay = driver
        .run_generation(
            &mut durable,
            admission("transport-failure"),
            "write the answer".into(),
            profile()?,
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(
        (replay.status, replay.remaining_units, replay.steps),
        (NativeGenerationStatusV1::Rejected, 1, output.steps)
    );
    assert!(
        timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    Ok(())
}

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_async_worker_binds_actions_validates_output_and_replays_without_dispatch()
-> Result<()> {
    use codex_hepta_agentd::test_support::CognitiveTestHost;
    use core_test_support::responses;
    use std::sync::Arc;

    const MODEL: &str = "mock-model";
    const COMPLETE: &str = r#"{"answer":"observed answer","detail":"observed detail"}"#;
    let server = responses::start_mock_server().await;
    let outcome: Result<()> = async {
        let bodies = [
            COMPLETE,
            COMPLETE,
            r#"{"answer":"missing supported detail"}"#,
        ]
        .iter()
        .enumerate()
        .map(|(index, text)| {
            let response = format!("response-generation-{index}");
            let message = format!("message-generation-{index}");
            responses::sse(vec![
                responses::ev_response_created(&response),
                responses::ev_message_item_added(&message, ""),
                responses::ev_output_text_delta(text),
                responses::ev_assistant_message(&message, text),
                responses::ev_completed(&response),
            ])
        })
        .collect();
        let observed = responses::mount_sse_sequence(&server, bodies).await;
        // The real control socket must also fit the macOS sockaddr_un path bound.
        let temporary = tempfile::tempdir_in("/tmp")?;
        let codex_executable =
            if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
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
            temporary.path().join("h"),
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
            MODEL,
            &format!("{}/v1", server.uri()),
            &codex_executable,
        )
        .await?;
        let authority_directory = tempfile::tempdir()?;
        let (authorizer, issuer) = crate::final_use_authorizer::tests::independent_test_authorizer(
            authority_directory.path(),
            /*expected_claims*/ 3,
        )
        .await?;
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: host.control_socket().to_path_buf(),
            agent_id: host.agent_id().clone(),
            generation: 1,
            model: MODEL.into(),
            timeout: Duration::from_secs(20),
        })?
        .with_turn_start_authorizer(Arc::new(authorizer));
        let journal = temporary.path().join("journal");
        let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 16)?;
        let oversized = minimum_byte_profile(
            vec![json!({
                "name":"answer", "required":true, "minimum_bytes":1, "maximum_bytes":10000
            })],
            /*maximum_output_bytes*/ 16384,
        );
        let before_rejection = durable.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?;
        let rejection = driver
            .run_generation(
                &mut durable,
                admission("capacity-rejected"),
                "x".repeat(24000),
                NativeGenerationProfileV1::from_json(&serde_json::to_vec(&oversized)?)?,
                &CancellationToken::new(),
            )
            .await
            .expect_err("unserializable continuation must reject before dispatch");
        assert!(rejection.to_string().contains("native prompt capacity"));
        assert!(observed.requests().is_empty());
        assert_eq!(
            durable.qualification_file_bytes(/*max_bytes*/ 1024 * 1024)?,
            before_rejection
        );
        let output = driver
            .run_generation(
                &mut durable,
                admission("portfolio"),
                "write the answer".into(),
                profile()?,
                &CancellationToken::new(),
            )
            .await?;
        let expected_digest = Digest32::of_bytes(COMPLETE.as_bytes()).to_string();
        assert_eq!(
            (
                output.status,
                output.remaining_units,
                output.steps.len(),
                output.output_digest.as_deref()
            ),
            (
                NativeGenerationStatusV1::Completed,
                0,
                2,
                Some(expected_digest.as_str())
            )
        );
        assert_eq!(
            (
                output.steps[0].action,
                output.steps[0].modeled_cost_units,
                output.steps[1].action
            ),
            (
                NativeGenerationActionV1::Refine { index: 1 },
                2,
                NativeGenerationActionV1::Emit
            )
        );
        assert!(output.steps.iter().all(|step| {
            step.execution
                .as_ref()
                .is_some_and(NativeRunOutput::succeeded)
        }));
        drop(durable);
        let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 16)?;
        let replay = driver
            .run_generation(
                &mut durable,
                admission("portfolio"),
                "write the answer".into(),
                profile()?,
                &CancellationToken::new(),
            )
            .await?;
        assert_eq!(replay, output);
        let mut changed = profile_data();
        changed["states"][0]["refinements"][1]["instruction"] = json!("changed fixed operation");
        let conflict = driver
            .run_generation(
                &mut durable,
                admission("portfolio"),
                "write the answer".into(),
                NativeGenerationProfileV1::from_json(&serde_json::to_vec(&changed)?)?,
                &CancellationToken::new(),
            )
            .await?;
        assert_eq!(
            (
                conflict.status,
                conflict.remaining_units,
                conflict.steps.len()
            ),
            (NativeGenerationStatusV1::Indeterminate, 1, 1)
        );
        assert!(conflict.steps[0].execution.is_none());
        let unsupported = driver
            .run_generation(
                &mut durable,
                admission("unsupported"),
                "write the answer".into(),
                profile()?,
                &CancellationToken::new(),
            )
            .await?;
        assert_eq!(
            (
                unsupported.status,
                unsupported.remaining_units,
                unsupported.steps.len(),
                unsupported.output_digest
            ),
            (NativeGenerationStatusV1::Failed, 1, 1, None)
        );
        assert!(
            unsupported.steps[0]
                .execution
                .as_ref()
                .is_some_and(NativeRunOutput::succeeded)
        );
        let requests = observed.requests();
        assert_eq!(requests.len(), 3);
        assert!(
            requests[0]
                .body_json()
                .to_string()
                .contains("produce optional detail with the answer")
        );
        assert!(
            requests[1]
                .body_json()
                .to_string()
                .contains("emit the full portfolio")
        );
        assert!(
            requests[1]
                .body_json()
                .to_string()
                .contains("observed detail")
        );
        issuer.await??;
        host.shutdown().await;
        Ok(())
    }
    .await;
    if let Err(error) = &outcome {
        eprintln!("native generation original failure before mock verification: {error:#}");
    }
    outcome
}

#[path = "native_generation_continuation_tests.rs"]
mod continuation_cases;
