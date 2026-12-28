//! Both real Native loops consume complete continuation through the concrete Q24 provider.
//! The local SSE model and full future table are fixed test data, not deployment weights.
use super::*;
use crate::native_app_server::NativeGenerationBindingFutureV1;
use crate::native_app_server::NativeGenerationContinuationV1;
use crate::native_app_server::NativeGenerationStepProviderV1;
use codex_hepta_ndu::GenerationContinuationPayoffsV1;
use codex_hepta_ndu::GenerationContinuationReceiptV1;
use codex_hepta_ndu::GenerationContinuationScopeV1;
use codex_hepta_ndu::GenerationUtilityV1;
use pretty_assertions::assert_eq;

const ANSWER: &str = r#"{"answer":"first forecast answer"}"#;
const FINAL: &str = r#"{"answer":"final forecast answer"}"#;

fn forecast(digest: Digest32) -> NativeGenerationContinuationV1 {
    let scope = GenerationContinuationScopeV1 {
        objective_digest: d("fixed whole-future utility"),
        utility_unit_digest: d("fixed normalized future utility"),
        physical_profile_digest: digest,
        value_model_digest: d("complete three-state test payoff table"),
        task_digest: Digest32::of_bytes(b"task"),
        observation_digest: Digest32::of_bytes(b"task"),
        utility: GenerationUtilityV1::ExpectedValue,
    };
    NativeGenerationContinuationV1 {
        expected_scope: scope,
        payoffs: GenerationContinuationPayoffsV1 {
            scope,
            terminal_utilities: vec![None, Some(0.8), Some(0.2)],
            refinement_charges: vec![vec![0.1, 0.0], vec![], vec![]],
        },
    }
}

/// Test instrumentation only. Every input/evaluation is returned by the
/// original concrete numeric provider; no test receipt or Cell proof is made.
struct ObservedProvider {
    actual: NativeProjectionStepProviderV1<NumericCellPort>,
    queries: Vec<(
        &'static str,
        u64,
        GenerationContinuationReceiptV1,
        Vec<u8>,
        Digest32,
    )>,
}

impl NativeGenerationStepProviderV1 for ObservedProvider {
    fn produce<'a>(
        &'a mut self,
        policy: &'a NativeGenerationNduPolicyV1,
        query: &'a NativeGenerationStepQueryV1,
        use_at: &'a NativeGenerationUseV1,
    ) -> NativeGenerationBindingFutureV1<'a> {
        Box::pin(async move {
            let receipt = query
                .continuation()
                .ok_or("real loop omitted continuation")?;
            let result = self.actual.produce(policy, query, use_at).await?;
            let stage = match use_at {
                NativeGenerationUseV1::Admission { .. } => "admission",
                NativeGenerationUseV1::LocalSeal { .. } => "local_seal",
                NativeGenerationUseV1::FinalUse(_) => "final_use",
            };
            self.queries.push((
                stage,
                query.decision().version,
                receipt,
                query.encoder_input_bytes().to_vec(),
                result.binding_digest(),
            ));
            Ok(result)
        })
    }
}

fn exact_policy(
    old: &NativeGenerationNduPolicyV1,
    digest: Digest32,
) -> issuer::Result<NativeGenerationNduPolicyV1> {
    Ok(NativeGenerationNduPolicyV1::new(
        digest,
        old.cell_definition(),
        old.cell_scope().clone(),
        old.source_template().clone(),
        old.utility().clone(),
        old.scalarization().cloned(),
        old.evaluation().clone(),
    )?
    .with_projection(
        old.projection_contract()
            .ok_or("original projection contract")?
            .clone(),
        old.consequence_model_digest()
            .ok_or("original numeric model")?,
    )?)
}

async fn run_case(exact: bool) -> issuer::Result<()> {
    let server = responses::start_mock_server().await;
    let bodies = if exact {
        vec![response(ANSWER, 0)]
    } else {
        vec![response(ANSWER, 0), response(FINAL, 1)]
    };
    let observed = responses::mount_sse_sequence(&server, bodies).await;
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
    let dispatches = if exact { 1 } else { 2 };
    let (authorizer, issuer_task) =
        crate::final_use_authorizer::tests::independent_test_authorizer(
            authority_directory.path(),
            dispatches,
        )
        .await?;
    let config = native_config(host.control_socket().to_path_buf(), host.agent_id().clone());
    let (old_policy, actual) = loop_fixture(&config)?;
    let digest = if exact {
        native_profile_v2()?.digest()
    } else {
        native_profile()?.digest()
    };
    let policy = exact_policy(&old_policy, digest)?;
    let mut provider = ObservedProvider {
        actual,
        queries: Vec::new(),
    };
    let driver =
        AppServerModelDriver::new(config)?.with_turn_start_authorizer(Arc::new(authorizer));
    let journal = temporary.path().join("native");
    let mut durable = DurableInferenceControl::open(&journal, 16)?;
    let unchanged = std::fs::read(&journal)?;
    let mut incomplete = forecast(digest);
    incomplete.payoffs.refinement_charges[0].pop();
    // This calls the actual entry but must stop before any producer or owner effect.
    if exact {
        assert!(
            driver
                .run_generation_exact_candidate_with_continuation(
                    &mut durable,
                    native_admission("incomplete"),
                    "task".into(),
                    native_profile_v2()?,
                    incomplete,
                    &policy,
                    Some(&mut provider),
                    &CancellationToken::new()
                )
                .await
                .is_err()
        );
    } else {
        assert!(
            driver
                .run_generation_with_continuation(
                    &mut durable,
                    native_admission("incomplete"),
                    "task".into(),
                    native_profile()?,
                    incomplete,
                    &policy,
                    Some(&mut provider),
                    &CancellationToken::new()
                )
                .await
                .is_err()
        );
    }
    assert!(provider.queries.is_empty());
    assert_eq!(provider.actual.work(), &NativeProjectionWorkV1::default());
    assert!(observed.requests().is_empty());
    assert_eq!(std::fs::read(&journal)?, unchanged);
    let mut local_completion = None;
    let (status, remaining, output_digest, steps): (_, _, _, Vec<_>) = if exact {
        let output = driver
            .run_generation_exact_candidate_with_continuation(
                &mut durable,
                native_admission("continuation-exact"),
                "task".into(),
                native_profile_v2()?,
                forecast(digest),
                &policy,
                Some(&mut provider),
                &CancellationToken::new(),
            )
            .await?;
        local_completion = output.completion;
        (
            output.status,
            output.remaining_units,
            output.output_digest,
            output
                .steps
                .into_iter()
                .map(|step| {
                    (
                        step.version,
                        step.state_before,
                        step.action,
                        step.modeled_cost_units,
                        step.modeled_value,
                        step.request_id,
                        step.execution,
                    )
                })
                .collect(),
        )
    } else {
        let output = driver
            .run_generation_with_continuation(
                &mut durable,
                native_admission("continuation-native"),
                "task".into(),
                native_profile()?,
                forecast(digest),
                &policy,
                Some(&mut provider),
                &CancellationToken::new(),
            )
            .await?;
        (
            output.status,
            output.remaining_units,
            output.output_digest,
            output
                .steps
                .into_iter()
                .map(|step| {
                    (
                        step.version,
                        step.state_before,
                        step.action,
                        step.modeled_cost_units,
                        step.modeled_value,
                        step.request_id,
                        step.execution,
                    )
                })
                .collect(),
        )
    };
    assert_eq!(
        (status, remaining, steps.len()),
        (NativeGenerationStatusV1::Completed, 1, 2)
    );
    assert_eq!(
        (steps[0].0, steps[0].1, steps[0].2, steps[0].3),
        (1, 0, NativeGenerationActionV1::Refine { index: 0 }, 1)
    );
    assert_eq!(steps[0].4.to_bits(), (0.8_f64 - 0.1).to_bits());
    assert_eq!(
        (steps[1].0, steps[1].1, steps[1].2, steps[1].3),
        (2, 1, NativeGenerationActionV1::Emit, 1)
    );
    assert_eq!(steps[1].4.to_bits(), 0.8_f64.to_bits());
    let final_text = if exact { ANSWER } else { FINAL };
    assert_eq!(
        output_digest,
        Some(Digest32::of_bytes(final_text.as_bytes()).to_string())
    );
    assert_eq!(observed.requests().len(), usize::from(dispatches));

    let stages: Vec<_> = provider.queries.iter().map(|r| (r.0, r.1)).collect();
    assert_eq!(
        stages,
        if exact {
            vec![("admission", 1), ("final_use", 1), ("local_seal", 2)]
        } else {
            vec![
                ("admission", 1),
                ("final_use", 1),
                ("admission", 2),
                ("final_use", 2),
            ]
        }
    );
    let receipt = provider.queries[0].2;
    assert_eq!(receipt.scope(), forecast(digest).expected_scope);
    assert_eq!(
        (
            receipt.initial().session_id,
            receipt.initial().state,
            receipt.initial().remaining_units,
            receipt.initial().remaining_refinements
        ),
        (9, 0, 3, 1)
    );
    assert_eq!(
        (receipt.terminal_values(), receipt.refinement_charges()),
        (2, 2)
    );
    assert!(!receipt.admitted_model_digest().is_zero());
    assert_eq!(provider.queries[0].3, provider.queries[1].3);
    for (_, version, bound, bytes, _) in &provider.queries {
        assert_eq!(*bound, receipt);
        assert!(bytes.len() <= 32 * 128);
        let q: serde_json::Value = serde_json::from_slice(bytes)?;
        assert_eq!(
            q[0],
            json!("hepta.native-generation.cell-continuation-input.v1")
        );
        assert_eq!(
            q[2]["admitted_model_digest"],
            json!(receipt.admitted_model_digest().to_string())
        );
        assert_eq!(
            q[2]["scope"]["physical_profile_digest"],
            json!(digest.to_string())
        );
        assert_eq!(
            q[2]["scope"]["task_digest"],
            json!(Digest32::of_bytes(b"task").to_string())
        );
        assert_eq!(q[1][0], json!("hepta.native-generation.cell-input.v1"));
        assert_eq!(q[1][3][0], json!(version));
        assert_eq!(
            q[1][3][1],
            json!(if *version == 1 { "refine:0" } else { "emit" })
        );
        assert_eq!(q[1][3][7], json!(if *version == 1 { "" } else { ANSWER }));
        if exact && *version == 2 {
            assert_eq!(q[1][3][5], serde_json::Value::Null);
        }
    }
    assert_eq!(
        (
            provider.actual.work().encoder_calls_completed,
            provider.actual.work().reader_calls_completed
        ),
        (2, 2)
    );
    let mut saved = Vec::new();
    for step in steps.iter().take(usize::from(dispatches)) {
        let output = step.6.as_ref().ok_or("real output missing")?;
        assert!(output.succeeded());
        assert_eq!(output.output, if step.0 == 1 { ANSWER } else { FINAL });
        let record = durable
            .native_record(&step.5)
            .ok_or("original owner record")?;
        assert_eq!(record.state, NativeReservationState::Released);
        assert_eq!(record.observation.as_ref(), Some(output));
        let evidence = durable
            .native_ndu_final_use(&step.5)?
            .ok_or("original synced FinalUse")?;
        let body: serde_json::Value = serde_json::from_str(&evidence.evidence_json)?;
        let actual_query = provider
            .queries
            .iter()
            .find(|r| r.0 == "final_use" && r.1 == step.0)
            .ok_or("actual FinalUse query")?;
        let raw = body["source"]["query_json_utf8"]
            .as_str()
            .ok_or("saved complete query")?;
        assert_eq!(raw.as_bytes(), actual_query.3.as_slice());
        assert_eq!(
            body["source"]["query_digest"],
            json!(Digest32::of_bytes(raw.as_bytes()).to_string())
        );
        assert_eq!(
            body["numeric_producer"]["encoding"]["query_digest"],
            body["source"]["query_digest"]
        );
        assert_eq!(
            body["numeric_producer"]["new_numeric_forward_for_final_use"],
            json!(false)
        );
        assert_eq!(body["cell_owner"]["revision"], json!(step.0.to_string()));
        let dispatched: NativeRunRecord = serde_json::from_value(body["native_record"].clone())?;
        assert_eq!(dispatched.state, NativeReservationState::Dispatching);
        assert!(dispatched.turn_id.is_none() && dispatched.observation.is_none());
        assert_eq!(dispatched.request, record.request);
        assert_eq!(
            evidence.owner_record_digest,
            native_ndu_record_digest_v1(&dispatched)?.to_string()
        );
        saved.push((step.5.clone(), record.clone(), evidence.clone()));
    }
    if exact {
        let completion = local_completion.ok_or("exact local completion missing")?;
        assert!(steps[1].6.is_none());
        assert_eq!(completion.phase,
            codex_hepta_infer_core::durable_control::native_candidate::NativeCandidatePhaseV1::Committed);
        assert_eq!(completion.output_bytes, ANSWER.as_bytes());
        assert_eq!(completion.source.request.request_id, steps[0].5);
        let local = provider.queries.last().ok_or("local continuation query")?;
        let before_observation = Digest32::of_bytes(ANSWER.as_bytes());
        let decision_bytes = serde_json::to_vec(&json!({
            "session_id": 9, "version": 2, "before_version": 1, "state": 1,
            "remaining_refinements": 0, "remaining_units": 2,
            "observation_digest": before_observation.to_string(),
            "action": "seal_observed_native_candidate",
            "value_bits": 0.8_f64.to_bits(), "cost_units": 1,
        }))?;
        let original =
            Digest32::of_parts(&[b"hepta.native-candidate.decision.v1\0", &decision_bytes]);
        let expected = Digest32::of_parts(&[
            b"hepta.native-candidate.current-ndu-decision.v1\0",
            original.as_array(),
            local.4.as_array(),
        ]);
        assert_eq!(completion.binding.decision_digest, expected.to_string());
        assert!(durable.native_record(&steps[1].5).is_none());
    }
    drop(durable);
    let reopened = DurableInferenceControl::open(&journal, 16)?;
    for (request, record, evidence) in &saved {
        assert_eq!(reopened.native_record(request), Some(record));
        assert_eq!(reopened.native_ndu_final_use(request)?, Some(evidence));
    }
    assert_eq!(observed.requests().len(), usize::from(dispatches));
    issuer_task.await??;
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_continuation_real_numeric_loop_binds_complete_model_before_each_send()
-> issuer::Result<()> {
    run_case(false).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_continuation_exact_loop_keeps_local_emit_and_bound_actual_output()
-> issuer::Result<()> {
    run_case(true).await
}
