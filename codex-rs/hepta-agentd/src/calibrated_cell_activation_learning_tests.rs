//! Authored numeric integration of the real encoder, policy, SourceSet, strict
//! per-source retention and cold Q24 head. No signatures or production grants.
//! This verifies interfaces; it is not an external-agent learning experiment.

use super::*;
use codex_hepta_intuition::decide_calibrated_v2;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellActionHeadSpecV1;
use codex_hepta_neuron::CellActionHeadTrainingSpecV1;
use codex_hepta_neuron::CellHeadActionOnlySourceSetV1;
use codex_hepta_neuron::CellHeadActionOnlyStatisticsV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadFitSampleV1;
use codex_hepta_neuron::CellHeadRetentionSampleV1;
use codex_hepta_neuron::CellHeadRidgePlanV1;
use codex_hepta_neuron::CellHeadSourceRetentionGroupV1;
use codex_hepta_neuron::CellHeadUpdateDatasetV1;
use codex_hepta_neuron::CellHeadUpdateLearnerV1;
use codex_hepta_neuron::CellHeadUpdatePlanV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdatePortV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

type IntegrationResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn numerical_observation(
    profile: &CalibratedCellActivationProfileV1,
    name: &str,
    utility_eighths: i64,
) -> IntegrationResult<(CalibratedCellActivationV1, Vec<i64>)> {
    let mut input = request()?;
    input.decision_id = id(name)?;
    input.risk_class = RiskClass::Low;
    for candidate in &mut input.candidates {
        candidate.legal = true;
        candidate.hard_veto = false;
        candidate.calibrated_confidence = ProbabilityQ32::ONE;
        candidate.ood_score = ProbabilityQ32::ZERO;
    }
    input.candidates[0].utility = FixedQ32::from_raw(utility_eighths * (1_i64 << 29));
    input.candidates[1].utility = FixedQ32::from_raw(-utility_eighths * (1_i64 << 29));
    input.completeness.candidate_set_digest = canonical_candidate_set_digest_v1(&input.candidates)?;
    // Freeze encoder input before running this authored numerical teacher.
    let activation = profile.encode(&input)?;
    let teacher = decide_calibrated_v2(input)?;
    assert_eq!(teacher.authority, AuthorityPosture::DENY_ALL);
    let label = profile.teacher_label(&teacher.disposition)?.to_vec();
    Ok((activation, label))
}

#[test]
fn calibrated_cell_source_set_fit_preserves_both_sources_and_cold_fresh_routing()
-> IntegrationResult {
    let profile = profile()?;
    let generation = Generation::new(/*value*/ 1)?;
    let mut encoder = profile.encoder_owner(generation)?;
    let mut next_encoder = profile.encoder_owner(generation.next()?)?;
    let cell = id("authored-router-head")?;
    let cells = std::slice::from_ref(&cell);
    let weights = vec![0; 4 * CALIBRATED_CELL_ACTIVATION_WIDTH_V1];
    let bias = vec![Q / 2, Q / 2, Q / 4, Q / 2];
    let head_digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder.encoder_digest(),
        /*input_width*/ 14,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q,
    );
    let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell.clone(),
        generation,
        encoder.encoder_digest(),
        head_digest,
        /*input_width*/ 14,
        /*action_width*/ 2,
        weights,
        bias,
        Q,
    )?);
    let parent_bytes = parent.to_bytes()?;
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &parent_bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&parent_bytes),
            source_profile_digest: profile.source_profile_digest(),
            source_input_width: 14,
            candidate_ids: spec()?.candidate_ids.to_vec(),
        },
    )?
    .binding()
    .clone();
    let mut training = Vec::new();
    for (index, utility) in [-8, -6, -4, -2, 2, 4, 6, 8].into_iter().enumerate() {
        let (observed, targets_q24) =
            numerical_observation(&profile, &format!("authored-train-{index}"), utility)?;
        training.push(CellHeadFitSampleV1 {
            row_id: digest(&format!("authored-training-row-{index}")),
            source_digest: observed.request_digest(),
            features: observed.encode_for_cells(&mut encoder, cells)?,
            targets_q24,
        });
    }
    let mut retention = Vec::new();
    for (index, utility) in [-5, -3, 3, 5].into_iter().enumerate() {
        let (observed, targets_q24) =
            numerical_observation(&profile, &format!("authored-retention-{index}"), utility)?;
        retention.push(CellHeadRetentionSampleV1 {
            row_id: digest(&format!("authored-retention-row-{index}")),
            source_digest: observed.request_digest(),
            parent_features: observed.encode_for_cells(&mut encoder, cells)?,
            candidate_features: observed.encode_for_cells(&mut next_encoder, cells)?,
            targets_q24,
        });
    }
    let data = CellHeadUpdateDatasetV1 {
        scope: CellScopeV1 {
            agent_id: id("authored-owner")?,
            cell_id: cell.clone(),
            run_id: id("authored-consumer-run")?,
            principal_digest: digest("authored-principal-assertion-not-authority"),
        },
        source_frontier: digest("authored-source-frontier"),
        source_receipt_digest: digest("authored-row-list"),
        credit_profile_digest: digest("action-imitation-no-value-labels"),
        training,
        retention,
    };
    let plan = CellHeadUpdatePlanV1 {
        ridge: CellHeadRidgePlanV1 {
            ridge: 0.01,
            maximum_parameter_delta_q24: 8 * Q,
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 1_000_000,
        },
        maximum_retention_error_increase_q48: 0,
        maximum_retention_output_delta_q24: Q as u64,
    };
    let mut contributions = Vec::new();
    let mut groups = Vec::new();
    for index in 0..2 {
        let mut scope = data.scope.clone();
        scope.cell_id = id(&format!("authored-observe-{index}"))?;
        scope.run_id = id(&format!("authored-source-run-{index}"))?;
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope: scope,
            route_policy_digest: spec()?.policy_digest,
            action_semantics_digest: spec()?.action_semantics_digest,
            target_recipe_digest: digest("observed-selected-id-to-ordered-q24-onehot-v1"),
        };
        let contribution = CellHeadActionOnlyStatisticsV1::from_samples(
            &binding,
            &supervision,
            &data.scope,
            &parent,
            &data.training[index * 4..index * 4 + 4],
        )?;
        groups.push(CellHeadSourceRetentionGroupV1::from_rows(
            &contribution,
            &data.retention[index * 2..index * 2 + 2],
        )?);
        contributions.push(contribution);
    }
    let sources = CellHeadActionOnlySourceSetV1::from_contributions(&contributions)?;
    let mut learner = CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
        &binding, &parent, &data, &plan, &sources, &groups,
    )?;
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in learner.trainable_parameters() {
        mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(parameter.as_str().as_bytes());
    }
    let update = CellUpdateRequestV1 {
        proposal_id: id("authored-one-numerical-attempt")?,
        scope: data.scope.clone(),
        base_bundle_digest: learner.proposal_base_digest(),
        source_frontier: data.source_frontier,
        dataset_digest: learner.dataset_digest(),
        dataset_bytes: learner.dataset_bytes(),
        credit_profile_digest: data.credit_profile_digest,
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: learner.trainable_parameters().to_vec(),
        from_generation: generation,
        candidate_generation: generation.next()?,
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: learner.dataset_bytes(),
            maximum_steps: learner.steps_bound(),
            maximum_elapsed_micros: 5_000_000,
            maximum_working_bytes: learner.working_bytes_bound(),
        },
    };
    let result = learner.propose(&update)?;
    assert!(matches!(result, CellUpdateOutcomeV1::Candidate(_)));
    let receipt = learner
        .attempt_receipt()
        .ok_or("missing numerical receipt")?
        .clone();
    assert!(receipt.fit_attempted);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        (
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (4, 4)
    );
    assert_eq!(learner.propose(&update)?, result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    let bytes = learner
        .candidate_artifact()
        .ok_or("missing candidate")?
        .to_bytes()?;
    let candidate = CellHeadArtifactV1::from_bytes(&bytes)?;
    assert_eq!(
        candidate.head().weights_q24()[28..],
        parent.head().weights_q24()[28..]
    );
    assert_eq!(
        candidate.head().bias_q24()[2..],
        parent.head().bias_q24()[2..]
    );
    assert_eq!(
        candidate.head().abstain_threshold_q24(),
        parent.head().abstain_threshold_q24()
    );
    let loss = |predicted: &[i64], targets: &[i64]| -> u128 {
        predicted
            .iter()
            .zip(targets)
            .map(|(p, t)| u128::from(p.abs_diff(*t)).pow(2))
            .sum()
    };
    for rows in data.retention.chunks_exact(2) {
        let mut before = 0;
        let mut after = 0;
        for row in rows {
            before += loss(
                &parent
                    .head()
                    .evaluate(&row.parent_features)?
                    .action_logits_q24,
                &row.targets_q24,
            );
            after += loss(
                &candidate
                    .head()
                    .evaluate(&row.candidate_features)?
                    .action_logits_q24,
                &row.targets_q24,
            );
        }
        assert!(
            after < before,
            "each original source must improve in this fixture"
        );
    }
    // Separate authored holdout inputs; no fitting or selection on these four.
    for (index, utility) in [-7, -1, 1, 7].into_iter().enumerate() {
        let (observed, target) =
            numerical_observation(&profile, &format!("authored-fresh-{index}"), utility)?;
        let features = observed.encode_for_cells(&mut next_encoder, cells)?;
        assert!(
            data.training
                .iter()
                .all(|row| row.features.input_digest() != features.input_digest())
        );
        assert!(
            data.retention
                .iter()
                .all(|row| row.parent_features.input_digest() != features.input_digest())
        );
        let output = candidate.head().evaluate(&features)?;
        let chosen = usize::from(output.action_logits_q24[1] > output.action_logits_q24[0]);
        assert_eq!(target[chosen], Q);
    }
    Ok(())
}
