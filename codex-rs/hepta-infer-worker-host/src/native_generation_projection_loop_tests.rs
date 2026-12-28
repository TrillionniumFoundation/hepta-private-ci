//! One finite integration case using the concrete numeric provider.
//! Fixed Q24 weights are test models, not admitted deployment weights.
//! Existing Cell/Native owners and local SSE facilities perform every effect.
use super::*;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::native_ndu_record_digest_v1;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

const REFINED: &str = r#"{"answer":"first answer","detail":"actual first detail"}"#;
const COMPLETED: &str = r#"{"answer":"final answer","detail":"actual final detail"}"#;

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
    responses::sse(vec![
        responses::ev_response_created(&format!("numeric-loop-{index}")),
        responses::ev_message_item_added(&format!("numeric-message-{index}"), ""),
        responses::ev_output_text_delta(text),
        responses::ev_assistant_message(&format!("numeric-message-{index}"), text),
        responses::ev_completed(&format!("numeric-loop-{index}")),
    ])
}

fn loop_fixture(
    config: &NativeWorkerConfig,
) -> issuer::Result<(
    NativeGenerationNduPolicyV1,
    NativeProjectionStepProviderV1<NumericCellPort>,
)> {
    // This initial query supplies static principal/model identity only.
    // The original Native loop, not this helper, constructs both executed queries.
    let query = initial_query(config, "numeric-loop-template")?;
    let encoder = encoder()?;
    let template = numeric_template(&query, &encoder);
    let host = Host::new(unix_ms()? + 60_000);
    let mut mask = vec![0; 32];
    mask[0] = 1;
    // Definition construction only; not an encoded proof or a dispatched input.
    let dummy = sequence(
        template.clone(),
        vec![0; 64],
        mask,
        vec![FeatureCoordinatesV3::default(); 32],
        host.context.deadline_unix_ms,
    );
    let base = provider(dummy, 528);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(5, 0)?,
        d("source-frontier"),
    )?;
    let mut specs = native_table(&reader, query.principal_id());
    for row in &mut specs {
        row.definition.runtime.encoder_digest = template.base.encoder_digest;
        row.definition.runtime.input_feature_dimension = 64;
    }
    let utility = UtilityProfile {
        profile_id: id("projection-numeric-loop-fixture"),
        axis_registry_digest: d("projection test axes"),
        normalization_manifest_digest: d(
            "projection test normalization: exact Q24; DP units; declared uncertainty",
        ),
        dimensions: vec![(id("value"), AxisDirection::Maximize)],
        risk_ceilings: vec![],
        resource_ceilings: vec![AxisLimit {
            axis: id("modeled-units"),
            maximum: FixedQ32::from_raw(3_i64 << 32),
        }],
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("real-q24-fixture")],
        },
    };
    // Complete heads for the fixed profile: both initial refinements and both emits.
    let heads = vec![
        head("abstain", &template, 0)?,
        head("native:state:0:refine:0", &template, Q)?,
        head("native:state:0:refine:1", &template, -Q)?,
        head("native:state:1:emit", &template, Q)?,
        head("native:state:2:emit", &template, Q)?,
    ];
    let model = NativeProjectionConsequenceModelV1::new(
        heads,
        id("real-q24-fixture"),
        id("value"),
        id("modeled-units"),
        FixedQ32::ONE,
        utility.axis_registry_digest,
        utility.normalization_manifest_digest,
    )?;
    let policy = NativeGenerationNduPolicyV1::new(
        query.profile_digest(),
        specs[0].definition.semantic_digest()?,
        specs[0].scope.clone(),
        template,
        utility.clone(),
        None,
        legacy_evaluation_policy(&utility)?,
    )?
    .with_projection(encoder.contract().clone(), model.digest())?;
    let port = NumericCellPort {
        inner: NativeCellHost {
            host,
            specs,
            latest: None,
            committed: 0,
        },
        refuse: false,
    };
    Ok((
        policy,
        NativeProjectionStepProviderV1::new(port, encoder, model),
    ))
}

fn unhex(text: &str) -> issuer::Result<Vec<u8>> {
    if text.len() % 2 != 0 {
        return Err("odd hex evidence".into());
    }
    text.as_bytes()
        .chunks_exact(2)
        .map(|pair| Ok(u8::from_str_radix(std::str::from_utf8(pair)?, 16)?))
        .collect()
}

fn check_numeric_words(
    body: &serde_json::Value,
    index: usize,
    request_id: &str,
    policy: &NativeGenerationNduPolicyV1,
    work: &mut NativeProjectionWorkV1,
) -> issuer::Result<()> {
    let raw = body["source"]["query_json_utf8"]
        .as_str()
        .ok_or("whole query")?;
    let query: serde_json::Value = serde_json::from_str(raw)?;
    assert_eq!(query[0], json!("hepta.native-generation.cell-input.v1"));
    assert_eq!(query[2][1], json!(9));
    assert_eq!(query[2][2], json!(index));
    assert_eq!(query[2][3], json!([0, 2][index]));
    assert_eq!(query[2][4], json!([1, 0][index]));
    assert_eq!(query[2][5], json!([3, 1][index]));
    let previous = ["", REFINED][index];
    let previous_digest = Digest32::of_bytes(if index == 0 {
        b"task"
    } else {
        REFINED.as_bytes()
    });
    assert_eq!(query[2][6], json!(previous_digest.to_string()));
    assert_eq!(query[3][0], json!(index + 1));
    assert_eq!(query[3][1], json!(["refine:1", "emit"][index]));
    assert_eq!(query[3][2], json!([2, 1][index]));
    assert_eq!(query[3][4], json!(request_id));
    assert_eq!(query[3][6], json!("task"));
    assert_eq!(query[3][7], json!(previous));
    let prompt = query[3][5].as_str().ok_or("real prompt")?;
    let (_, envelope) = prompt.split_once('\n').ok_or("original prompt envelope")?;
    let prompt_json: serde_json::Value = serde_json::from_str(envelope)?;
    assert_eq!(prompt_json["previous_candidate"], json!(previous));
    assert_eq!(prompt_json["action"], query[3][1]);
    assert_eq!(prompt_json["task"], json!("task"));
    assert_eq!(
        query[1][0],
        json!(policy.source_template().base.principal_id.as_str())
    );
    assert_eq!(query[1][1], json!(1));
    assert_eq!(query[1][2], json!("mock-model"));
    assert_eq!(query[2][0], json!(policy.native_profile().to_string()));
    let expected_menu = if index == 0 {
        json!([
            ["native:state:0:refine:0", 1, true],
            ["native:state:0:refine:1", 2, true]
        ])
    } else {
        json!([["native:state:2:emit", 1, true]])
    };
    assert_eq!(query[4], expected_menu);
    assert_eq!(
        body["source"]["query_digest"],
        json!(Digest32::of_bytes(raw.as_bytes()).to_string())
    );
    let numeric = &body["numeric_producer"];
    let encoded = &numeric["encoding"];
    assert_eq!(
        numeric["profile"],
        json!("native-fixed-q24-projection-consequences.v1")
    );
    assert_eq!(numeric["new_numeric_forward_for_final_use"], json!(false));
    assert_eq!(
        numeric["semantic_model_validation"],
        serde_json::Value::Null
    );
    assert_eq!(encoded["query_digest"], body["source"]["query_digest"]);
    assert_eq!(
        encoded["identity_digest"],
        body["source"]["sequence_identity_digest"]
    );
    assert_eq!(
        encoded["canonical_stem_source_digest"],
        body["source"]["sequence_source_digest"]
    );
    assert_ne!(
        encoded["query_digest"],
        encoded["canonical_stem_source_digest"]
    );
    assert_eq!(
        encoded["model_identity"]["encoder_digest"],
        json!(
            policy
                .projection_contract()
                .ok_or("projection profile")?
                .encoder_digest()
                .to_string()
        )
    );
    assert_eq!(
        body["fixed_numeric_model_digest"],
        json!(
            policy
                .consequence_model_digest()
                .ok_or("numeric model")?
                .to_string()
        )
    );
    assert_eq!(
        numeric["model"]["model_digest"],
        body["fixed_numeric_model_digest"]
    );
    assert_eq!(
        numeric["model"]["original_observation"]["feature_content_digest"],
        encoded["content_digest"]
    );

    // Independent integer oracle, without a second Encoder/head invocation.
    let active = raw.len().div_ceil(128);
    assert!((1..=32).contains(&active));
    let mut values = vec![0_i64; 64];
    for (row, bytes) in raw.as_bytes().chunks(128).enumerate() {
        values[2 * row] = i64::from(bytes[0]) << 16;
        values[2 * row + 1] = i64::from(*bytes.get(1).unwrap_or(&0)) << 16;
    }
    let positive: Vec<_> = values
        .chunks(2)
        .take(active)
        .map(|row| row[0] / 2)
        .collect();
    let positive_q24 = rounded_mean(&positive);
    assert!(positive_q24 > 0);
    assert_eq!(encoded["shape"], json!([32, 2]));
    assert_eq!(encoded["source_bytes"], json!(raw.len()));
    assert_eq!(encoded["active_rows"], json!(active));
    let mut expected_wire = b"HCSQ0001".to_vec();
    expected_wire.extend(unhex(
        encoded["identity_digest"]
            .as_str()
            .ok_or("sequence digest")?,
    )?);
    expected_wire.extend(
        body["source"]["cell_source_expires_at_ms"]
            .as_str()
            .ok_or("source expiry")?
            .parse::<u64>()?
            .to_be_bytes(),
    );
    expected_wire.extend(32_u16.to_be_bytes());
    expected_wire.extend(2_u16.to_be_bytes());
    for value in &values {
        expected_wire.extend(value.to_be_bytes());
    }
    expected_wire.extend((0..32).map(|row| u8::from(row < active)));
    expected_wire.extend([0_u8; 32 * 12]);
    let actual_wire = unhex(
        body["source"]["hcsq_input_hex"]
            .as_str()
            .ok_or("actual Cell input")?,
    )?;
    assert_eq!(actual_wire, expected_wire);
    assert_eq!(
        body["source"]["hcsq_input_digest"],
        json!(Digest32::of_bytes(&actual_wire).to_string())
    );

    let expected: Vec<(&str, i64, u32)> = if index == 0 {
        vec![
            ("abstain", 0, 0),
            ("native:state:0:refine:0", positive_q24, 1),
            ("native:state:0:refine:1", -positive_q24, 2),
        ]
    } else {
        vec![("abstain", 0, 0), ("native:state:2:emit", positive_q24, 1)]
    };
    let rows = numeric["model"]["rows"]
        .as_array()
        .ok_or("actual head rows")?;
    let contributions = body["contribution_set"]["contributions"]
        .as_array()
        .ok_or("contributions")?;
    let evaluated = body["evaluation"]["evaluated_candidates"]
        .as_array()
        .ok_or("evaluated")?;
    assert_eq!(
        (rows.len(), contributions.len(), evaluated.len()),
        (expected.len(), expected.len(), expected.len())
    );
    assert_eq!(body["evaluation"]["rejected_candidates"], json!([]));
    for (name, score, units) in &expected {
        let row = rows
            .iter()
            .find(|row| row["candidate_id"] == json!(name))
            .ok_or("head absent")?;
        assert_eq!(row["score_q24"], json!(score.to_string()));
        assert_eq!(row["utility_raw_q32"], json!((score * 256).to_string()));
        assert_eq!(row["modeled_units"], json!(units));
        assert_eq!(row["eligible"], json!(true));
        for table in [contributions, evaluated] {
            let entry = table
                .iter()
                .find(|row| row["candidate_id"] == json!(name))
                .ok_or("complete evaluator candidate absent")?;
            assert_eq!(
                entry["utility"][0]["raw_q32"],
                json!((score * 256).to_string())
            );
            assert_eq!(
                entry["resource"][0]["raw_q32"],
                json!((i64::from(*units) << 32).to_string())
            );
        }
    }
    let active = active as u64;
    let heads = expected.len() as u64;
    let macs = active * 128 * 2;
    assert_eq!(encoded["encoder_macs"], json!(macs.to_string()));
    assert_eq!(
        numeric["model"]["reader_dot_macs"],
        json!((4 * active * 2 * heads).to_string())
    );
    assert_eq!(
        numeric["model"]["attention_products"],
        json!((heads * active * (active + 1)).to_string())
    );
    work.conversion_bytes += raw.len() as u64;
    work.encoder_calls_reserved += 1;
    work.encoder_calls_completed += 1;
    work.encoder_macs_reserved += macs;
    work.encoder_macs_completed += macs;
    work.reader_calls_reserved += 1;
    work.reader_calls_completed += 1;
    work.reader_dot_macs_reserved += 4 * active * 2 * heads;
    work.reader_attention_products_reserved += heads * active * (active + 1);
    assert_eq!(body["physical_generation_cost"], serde_json::Value::Null);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_projection_real_app_server_loop_persists_numerics_and_completes()
-> issuer::Result<()> {
    let server = responses::start_mock_server().await;
    let observed =
        responses::mount_sse_sequence(&server, vec![response(REFINED, 0), response(COMPLETED, 1)])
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
    let (policy, mut provider) = loop_fixture(&config)?;
    let driver =
        AppServerModelDriver::new(config)?.with_turn_start_authorizer(Arc::new(authorizer));
    let journal = temporary.path().join("native");
    let mut durable = DurableInferenceControl::open(&journal, 16)?;
    // Concrete provider directly; no TestProvider or fake NDU receipt wrapper.
    let output = driver
        .run_generation_with_provider(
            &mut durable,
            native_admission("numeric-loop"),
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
        Some(Digest32::of_bytes(COMPLETED.as_bytes()).to_string())
    );
    assert_eq!(output.stop_reason, None);
    assert_eq!(
        output
            .steps
            .iter()
            .map(|s| (s.version, s.state_before, s.action, s.modeled_cost_units))
            .collect::<Vec<_>>(),
        vec![
            (1, 0, NativeGenerationActionV1::Refine { index: 1 }, 2),
            (2, 2, NativeGenerationActionV1::Emit, 1)
        ]
    );
    assert_eq!(observed.requests().len(), 2);
    assert!(
        observed.requests()[1]
            .body_json()
            .to_string()
            .contains("actual first detail")
    );

    let mut expected_work = NativeProjectionWorkV1::default();
    let mut saved = Vec::new();
    let mut bodies = Vec::new();
    for (index, step) in output.steps.iter().enumerate() {
        let returned = step.execution.as_ref().ok_or("real Native output absent")?;
        assert!(returned.succeeded());
        assert_eq!(returned.output, [REFINED, COMPLETED][index]);
        let record = durable
            .native_record(&step.request_id)
            .ok_or("real native record")?;
        assert_eq!(record.state, NativeReservationState::Released);
        assert_eq!(record.observation.as_ref(), Some(returned));
        let evidence = durable
            .native_ndu_final_use(&step.request_id)?
            .ok_or("synced numeric evidence")?;
        let body: serde_json::Value = serde_json::from_str(&evidence.evidence_json)?;
        let dispatched: NativeRunRecord = serde_json::from_value(body["native_record"].clone())?;
        assert_eq!(dispatched.state, NativeReservationState::Dispatching);
        assert!(dispatched.turn_id.is_none() && dispatched.observation.is_none());
        assert_eq!(dispatched.request, record.request);
        assert!(dispatched.revision < record.revision);
        assert_eq!(
            evidence.owner_record_digest,
            native_ndu_record_digest_v1(&dispatched)?.to_string()
        );
        let dispatch = dispatched.dispatch.as_ref().ok_or("original dispatch")?;
        assert_eq!(
            body["final_use"]["request_digest"],
            json!(dispatch.codex_request_digest)
        );
        assert_eq!(
            body["final_use"]["payload_digest"],
            json!(dispatch.codex_payload_digest)
        );
        assert_eq!(
            body["cell_owner"]["revision"],
            json!((index + 1).to_string())
        );
        check_numeric_words(&body, index, &step.request_id, &policy, &mut expected_work)?;
        saved.push((step.request_id.clone(), evidence.clone(), record.clone()));
        bodies.push(body);
    }
    assert_eq!(provider.work(), &expected_work);
    assert_eq!(
        (
            provider.work().encoder_calls_completed,
            provider.work().reader_calls_completed
        ),
        (2, 2)
    );
    assert_ne!(
        bodies[0]["source"]["query_digest"],
        bodies[1]["source"]["query_digest"]
    );
    assert_ne!(
        bodies[0]["source"]["sequence_source_digest"],
        bodies[1]["source"]["sequence_source_digest"]
    );
    assert_eq!(
        bodies[0]["cell_owner"]["scope_digest"],
        bodies[1]["cell_owner"]["scope_digest"]
    );
    assert_eq!(
        bodies[0]["cell_owner"]["definition_digest"],
        bodies[1]["cell_owner"]["definition_digest"]
    );
    assert_eq!(
        bodies[0]["cell_owner"]["writer_epoch"],
        bodies[1]["cell_owner"]["writer_epoch"]
    );
    // A cold read validates the original event ordering; it does not dispatch.
    drop(durable);
    let reopened = DurableInferenceControl::open(&journal, 16)?;
    for (request, evidence, record) in &saved {
        assert_eq!(reopened.native_ndu_final_use(request)?, Some(evidence));
        assert_eq!(reopened.native_record(request), Some(record));
    }
    assert_eq!(observed.requests().len(), 2);
    issuer_task.await??;
    host.shutdown().await;
    Ok(())
}

#[path = "native_generation_continuation_loop_tests.rs"]
mod continuation_cases;
