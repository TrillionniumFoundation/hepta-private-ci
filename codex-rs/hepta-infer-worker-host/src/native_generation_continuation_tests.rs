//! Complete-table admission and byte binding; no transport/model execution here.
use super::*;
use codex_hepta_ndu::GenerationContinuationPayoffsV1;
use codex_hepta_ndu::GenerationContinuationScopeV1;
use codex_hepta_ndu::GenerationUtilityV1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn continuation(profile: &NativeGenerationProfileV1) -> NativeGenerationContinuationV1 {
    let scope = GenerationContinuationScopeV1 {
        objective_digest: Digest32::of_bytes(b"fixture whole expected payoff"),
        utility_unit_digest: Digest32::of_bytes(b"fixture normalized utility"),
        physical_profile_digest: profile.digest(),
        value_model_digest: Digest32::of_bytes(b"fixture complete payoff producer"),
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

fn initial_config(profile: &NativeGenerationProfileV1) -> GenerationExecutionConfigV1 {
    GenerationExecutionConfigV1 {
        session_id: 9,
        task_digest: Digest32::of_bytes(b"task"),
        validator_digest: profile.digest(),
        initial_state: profile.initial_state(),
        initial_observation_digest: Digest32::of_bytes(b"task"),
    }
}

fn query(
    profile: &NativeGenerationProfileV1,
    decision: codex_hepta_ndu::GenerationExecutionDecisionV1,
) -> Result<NativeGenerationStepQueryV1> {
    let config = NativeWorkerConfig {
        agentd_socket: "/unused-continuation-test.sock".into(),
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001")?,
        generation: 1,
        model: "fixed-test-model".into(),
        timeout: Duration::from_secs(5),
    };
    let prompt = profile.prompt("task", &decision, "")?;
    NativeGenerationStepQueryV1::new(
        &config,
        profile,
        1,
        decision,
        "fixed:1".into(),
        "task",
        "",
        Some(&prompt),
    )
}

#[test]
fn native_continuation_complete_table_changes_original_plan_and_begin() -> Result<()> {
    let profile = profile()?;
    let original = GenerationExecutionSessionV1::new(initial_config(&profile), profile.model())?;
    let old = original.plan(original.snapshot())?;
    assert_eq!(
        (old.action, old.cost_units),
        (GenerationActionV1::Refine(1), 2)
    );
    let (mut control, receipt) =
        continuation(&profile).start(initial_config(&profile), &profile)?;
    let selected = control.plan(control.snapshot())?;
    assert_eq!(
        (selected.action, selected.cost_units),
        (GenerationActionV1::Refine(0), 1)
    );
    assert_eq!(selected.value.to_bits(), (0.8_f64 - 0.1).to_bits());
    assert_ne!(
        receipt.admitted_model_digest(),
        original.observed_path().finite_model_projection_digest()
    );
    assert_eq!(
        (receipt.terminal_values(), receipt.refinement_charges()),
        (2, 2)
    );
    assert_eq!(control.begin(selected.before)?, selected);
    assert_eq!(control.snapshot().remaining_units, 2);
    let actual = Digest32::of_bytes(br#"{"answer":"observed"}"#);
    assert!(
        control
            .observe_refinement(selected.version, 2, actual)
            .is_err()
    );
    control.observe_refinement(selected.version, 1, actual)?;
    let emit = control.plan(control.snapshot())?;
    assert_eq!(emit.action, GenerationActionV1::Emit);
    control.begin(emit.before)?;
    assert_eq!(control.phase(), GenerationExecutionPhaseV1::AwaitOutputs);
    assert!(control.completion().is_none());
    control.observe_emission(GenerationCompletionEvidenceV1 {
        session_id: 9,
        version: emit.version,
        task_digest: Digest32::of_bytes(b"task"),
        validator_digest: profile.digest(),
        output_digest: actual,
    })?;
    assert_eq!(control.phase(), GenerationExecutionPhaseV1::Sealed);
    assert_eq!(control.snapshot().remaining_units, 1);
    Ok(())
}

#[test]
fn native_continuation_wrong_scope_or_missing_slot_rejects_before_session() -> Result<()> {
    let profile = profile()?;
    for kind in 0..6 {
        let mut input = continuation(&profile);
        match kind {
            0 => {
                input.expected_scope.physical_profile_digest = Digest32::of_bytes(b"other");
                input.payoffs.scope = input.expected_scope;
            }
            1 => {
                input.expected_scope.task_digest = Digest32::of_bytes(b"other task");
                input.payoffs.scope = input.expected_scope;
            }
            2 => {
                input.expected_scope.observation_digest = Digest32::of_bytes(b"other observation");
                input.payoffs.scope = input.expected_scope;
            }
            3 => {
                input.payoffs.terminal_utilities.pop();
            }
            4 => {
                input.payoffs.refinement_charges[0].pop();
            }
            5 => {
                input.payoffs.terminal_utilities[0] = Some(0.5);
            }
            _ => unreachable!(),
        }
        assert!(
            input.start(initial_config(&profile), &profile).is_err(),
            "case {kind}"
        );
    }
    Ok(())
}

#[test]
fn native_continuation_query_keeps_default_bytes_and_binds_unvisited_payoffs() -> Result<()> {
    let profile = profile()?;
    let mut a = continuation(&profile);
    a.payoffs.terminal_utilities = vec![None, Some(0.4), Some(0.9)];
    a.payoffs.refinement_charges[0] = vec![0.0, 0.0];
    let mut b = a.clone();
    b.payoffs.terminal_utilities[1] = Some(0.3);
    let (first, ra) = a.start(initial_config(&profile), &profile)?;
    let (second, rb) = b.start(initial_config(&profile), &profile)?;
    let da = first.plan(first.snapshot())?;
    let db = second.plan(second.snapshot())?;
    assert_eq!(da, db);
    let plain = query(&profile, da)?;
    let unchanged = plain.clone().with_continuation(None)?;
    assert_eq!(plain.encoder_input_bytes(), unchanged.encoder_input_bytes());
    assert_eq!(
        plain.encoder_input_digest(),
        unchanged.encoder_input_digest()
    );
    assert_eq!(plain.continuation(), None);
    let qa = plain.clone().with_continuation(Some(ra))?;
    let qb = plain.with_continuation(Some(rb))?;
    assert_ne!(ra.admitted_model_digest(), rb.admitted_model_digest());
    assert_ne!(qa.encoder_input_digest(), qb.encoder_input_digest());
    assert_eq!(qa.continuation(), Some(ra));
    let value: serde_json::Value = serde_json::from_slice(qa.encoder_input_bytes())?;
    assert_eq!(
        value[0],
        json!("hepta.native-generation.cell-continuation-input.v1")
    );
    assert_eq!(
        value[2]["admitted_model_digest"],
        json!(ra.admitted_model_digest().to_string())
    );
    assert_eq!(
        value[2]["scope"]["physical_profile_digest"],
        json!(profile.digest().to_string())
    );
    assert!(qa.with_continuation(Some(ra)).is_err());
    Ok(())
}

#[test]
fn native_continuation_query_rejects_a_different_original_session() -> Result<()> {
    let profile = profile()?;
    let mut other = initial_config(&profile);
    other.session_id = 10;
    let (_, receipt) = continuation(&profile).start(other, &profile)?;
    let (control, _) = continuation(&profile).start(initial_config(&profile), &profile)?;
    let decision = control.plan(control.snapshot())?;
    assert!(
        query(&profile, decision)?
            .with_continuation(Some(receipt))
            .is_err()
    );
    Ok(())
}
