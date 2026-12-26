use super::*;
use pretty_assertions::assert_eq;

fn context() -> CognitiveRankEvaluationContextV1 {
    let item = |name: &str, content: &str| CognitiveContextItem {
        memory_id: name.to_owned(),
        revision: 1,
        content: content.to_owned(),
        content_sha256: Digest32::of_bytes(content.as_bytes()).to_string(),
    };
    CognitiveRankEvaluationContextV1 {
        decision_id: StableId::new("original-context-decision").expect("fixture id"),
        query: "kumquat".to_owned(),
        items: vec![
            item("memory-a", "first original memory"),
            item("memory-b", "second original memory"),
        ],
    }
}

#[test]
fn frozen_context_binds_query_decision_order_and_exact_memory_revision_content() {
    let original = context();
    let digest = cognitive_rank_context_digest_v1(std::slice::from_ref(&original))
        .expect("original context");
    assert_eq!(
        cognitive_rank_context_digest_v1(std::slice::from_ref(&original)).expect("same context"),
        digest
    );
    let mut variants = vec![original; 6];
    variants[0].query = "another original query".into();
    variants[1].decision_id = StableId::new("different-original-decision").expect("fixture id");
    variants[2].items.reverse();
    variants[3].items[0].memory_id = "another-memory-id".into();
    variants[4].items[0].revision += 1;
    variants[5].items[0].content = "corrected original content".into();
    variants[5].items[0].content_sha256 =
        Digest32::of_bytes(variants[5].items[0].content.as_bytes()).to_string();
    for changed in variants {
        assert_ne!(
            cognitive_rank_context_digest_v1(&[changed]).expect("valid changed context"),
            digest
        );
    }
}

#[test]
fn frozen_context_rejects_false_content_duplicate_actions_and_duplicate_decisions() {
    let original = context();
    let mut false_content = original.clone();
    false_content.items[0]
        .content
        .push_str(" uncommitted change");
    assert!(cognitive_rank_context_digest_v1(&[false_content]).is_err());
    let mut duplicate_action = original.clone();
    duplicate_action.items[1] = duplicate_action.items[0].clone();
    assert!(cognitive_rank_context_digest_v1(&[duplicate_action]).is_err());
    assert!(cognitive_rank_context_digest_v1(&[original.clone(), original]).is_err());
}

fn grammar_row(context: &CognitiveRankEvaluationContextV1) -> OpeRow {
    use codex_hepta_intelligence_eval::OpeAction;
    use codex_hepta_types::FixedQ32;
    let rank_actions = context
        .items
        .iter()
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()
        .expect("actual Memory action codec");
    let actions = complete_actions(&rank_actions).expect("complete grammar");
    let half = ProbabilityQ32::from_raw(1_u64 << 31).expect("half");
    let zero = ProbabilityQ32::from_raw(0).expect("zero");
    OpeRow {
        decision_id: context.decision_id.clone(),
        chosen_action: rank_actions[0].clone(),
        complete_candidates: true,
        actions: actions
            .into_iter()
            .map(|action_id| {
                let probability = if action_id.as_str() == "abstain" {
                    zero
                } else {
                    half
                };
                OpeAction {
                    action_id,
                    behavior_probability: probability,
                    evaluation_probability: probability,
                    predicted_outcome: FixedQ32::ZERO,
                }
            })
            .collect(),
        finalized_outcome: Some(FixedQ32::ONE),
        outcome_observed_at: 10,
        outcome_evidence: Digest32::of_bytes(b"original independent unit observation"),
        outcome_model_evidence: Digest32::of_bytes(b"original independent unit nuisance model"),
    }
}

fn grammar_inputs(
    context: &CognitiveRankEvaluationContextV1,
    row: OpeRow,
) -> TemporalComparisonInputsV1 {
    use codex_hepta_intelligence_eval::HeldOutTarget;
    TemporalComparisonInputsV1 {
        training: vec![],
        targets: vec![HeldOutTarget {
            decision_id: context.decision_id.clone(),
            principal_lineage: StableId::new("unit-independent-principal").expect("id"),
            episode_lineage: StableId::new("unit-independent-episode").expect("id"),
            window_id: StableId::new("unit-independent-window").expect("id"),
            decision_at: 10,
            actions: row
                .actions
                .iter()
                .map(|action| action.action_id.clone())
                .collect(),
        }],
        candidate_observations: vec![row.clone()],
        baseline_observations: vec![row],
        assignments: vec![],
        snapshot_ids: vec![],
        future_window_ids: vec![],
    }
}

fn grammar_model(
    context: &CognitiveRankEvaluationContextV1,
    count: usize,
) -> LoadedTabularOperatorV1 {
    use codex_hepta_bellman_operator::TabularOperatorPlanV1;
    use codex_hepta_bellman_operator::TabularOperatorSampleV1;
    use codex_hepta_bellman_operator::encode_tabular_payload_v1;
    use codex_hepta_bellman_operator::fit_tabular_operator_strict_v2;
    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::Generation;
    let id = |s: &str| StableId::new(s).expect("unit id");
    let sensor = cognitive_sensor_id(&context.query).expect("actual query codec");
    let actions = context
        .items
        .iter()
        .take(count)
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()
        .expect("actual Memory action codec");
    let mut samples = Vec::new();
    for (index, action) in actions.iter().enumerate() {
        for replicate in 0..2 {
            samples.push(TabularOperatorSampleV1 {
                sample_id: id(&format!("unit-cell-{index}-{replicate}")),
                sensor_id: sensor.clone(),
                action_id: action.clone(),
                target: if index == 0 {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
                evidence_digest: Digest32::of_bytes(
                    format!("unit-label-{index}-{replicate}").as_bytes(),
                ),
            });
        }
    }
    let artifact = fit_tabular_operator_strict_v2(TabularOperatorPlanV1 {
        artifact_id: id("unit-actual-payload"),
        producer_id: id("unit-producer"),
        generation: Generation::new(1).expect("generation"),
        objective_digest: Digest32::of_bytes(b"unit-objective"),
        dataset_digest: Digest32::of_bytes(b"unit-dataset"),
        sensor_core_digest: Digest32::of_bytes(b"unit-sensor"),
        training_profile_digest: Digest32::of_bytes(b"unit-profile"),
        minimum_samples_per_cell: 2,
        sensor_ids: vec![sensor],
        action_ids: actions,
        samples,
    })
    .expect("actual strict table");
    let bytes = encode_tabular_payload_v1(&artifact).expect("actual payload");
    LoadedTabularOperatorV1::from_pinned_payload(
        &bytes,
        &TabularPayloadPinV1 {
            payload_digest: Digest32::of_bytes(&bytes),
            artifact_digest: artifact.artifact_digest,
            objective_digest: artifact.objective_digest,
            dataset_digest: artifact.dataset_digest,
            sensor_core_digest: artifact.sensor_core_digest,
            training_profile_digest: artifact.training_profile_digest,
            generation: artifact.generation,
        },
    )
    .expect("actual pinned model load")
}

#[test]
fn complete_holdout_grammar_requires_one_reserved_abstain_and_all_memory_actions() {
    let context = context();
    let row = grammar_row(&context);
    let inputs = grammar_inputs(&context, row);
    let contexts = vec![context];
    let checked = checked_contexts(&contexts, &inputs).expect("exact full grammar");
    assert_eq!(checked[&contexts[0].decision_id].actions.len(), 3);
    assert_eq!(checked[&contexts[0].decision_id].rank_actions.len(), 2);
    let mut omitted = inputs.clone();
    omitted.targets[0]
        .actions
        .retain(|action| action.as_str() != "abstain");
    assert!(checked_contexts(&contexts, &omitted).is_err());
    let mut duplicate = inputs.clone();
    duplicate.targets[0]
        .actions
        .push(StableId::new("abstain").expect("id"));
    assert!(checked_contexts(&contexts, &duplicate).is_err());
    let mut unknown = inputs;
    unknown.targets[0].actions[2] = StableId::new("unknown-reserved-action").expect("id");
    assert!(checked_contexts(&contexts, &unknown).is_err());
}

#[test]
fn exact_payload_ranks_memory_without_fabricating_an_abstain_cell_or_observation() {
    let context = context();
    let model = grammar_model(&context, 2);
    let row = grammar_row(&context);
    let inputs = grammar_inputs(&context, row.clone());
    let contexts = vec![context];
    let checked = checked_contexts(&contexts, &inputs).expect("full grammar");
    let mut rows = vec![row.clone()];
    fill_policy(&mut rows, &checked, &model).expect("actual payload execution");
    let mut restored = rows[0].clone();
    for (after, before) in restored.actions.iter_mut().zip(&row.actions) {
        if after.action_id.as_str() == "abstain" {
            assert_eq!(after.evaluation_probability.raw(), 0);
        }
        after.evaluation_probability = before.evaluation_probability;
    }
    assert_eq!(restored, row);
    assert_eq!(
        rows[0].actions[0].evaluation_probability,
        ProbabilityQ32::ONE
    );
    assert_eq!(rows[0].actions[1].evaluation_probability.raw(), 0);
    assert!(
        model
            .predict(
                &cognitive_sensor_id(&contexts[0].query).expect("sensor"),
                &StableId::new("abstain").expect("id")
            )
            .is_err()
    );
    let mut zero_behavior_choice = vec![row.clone()];
    zero_behavior_choice[0].chosen_action = StableId::new("abstain").expect("id");
    assert!(fill_policy(&mut zero_behavior_choice, &checked, &model).is_err());
    let mut missing_abstain = vec![row];
    missing_abstain[0].actions.pop();
    assert!(fill_policy(&mut missing_abstain, &checked, &model).is_err());
}

#[test]
fn a_missing_memory_cell_rejects_instead_of_turning_it_into_reserved_abstain() {
    let context = context();
    let model = grammar_model(&context, 1);
    let row = grammar_row(&context);
    let inputs = grammar_inputs(&context, row.clone());
    let contexts = vec![context];
    let checked = checked_contexts(&contexts, &inputs).expect("full grammar");
    let mut rows = vec![row.clone()];
    assert!(fill_policy(&mut rows, &checked, &model).is_err());
    assert_eq!(rows, vec![row]);
}
