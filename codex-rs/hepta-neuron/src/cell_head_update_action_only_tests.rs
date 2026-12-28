use super::*;
use pretty_assertions::assert_eq;

#[path = "cell_head_update_statistics_tests.rs"]
mod statistics;

#[path = "cell_head_update_source_set_tests.rs"]
mod source_set;

fn replace_parent(f: &mut ActionFixture, weights: Vec<i64>, bias: Vec<i64>) -> TestResult {
    let old = f.data.parent.head();
    let digest = canonical_cell_head_digest_v1(
        old.cell_id(),
        old.generation(),
        old.encoder_digest(),
        /*input_width*/ 2,
        /*action_width*/ 2,
        &weights,
        &bias,
        old.abstain_threshold_q24(),
    );
    f.data.parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        old.cell_id().clone(),
        old.generation(),
        old.encoder_digest(),
        digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        weights,
        bias,
        old.abstain_threshold_q24(),
    )?);
    let bytes = f.data.parent.to_bytes()?;
    let mut spec = f.binding.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&bytes);
    spec.candidate_ids = vec![id("negative-y"), id("positive-y")];
    f.binding = FrozenCellActionHeadV1::from_bytes(
        &bytes,
        spec,
        SharedEncoderOwnerV1::new(
            f.data.parent.head().encoder_digest(),
            f.data.parent.head().generation(),
            Projection(f.calls.clone()),
        )?,
    )?
    .binding()
    .clone();
    Ok(())
}

fn fixture() -> TestResult<ActionFixture> {
    let mut f = ActionFixture::new()?;
    replace_parent(
        &mut f,
        vec![0, 0, 0, 0, Q / 3, -Q / 5, 1, 3],
        vec![0, 0, Q / 7, Q / 2],
    )?;
    f.data.plan.ridge.ridge = 4.0;
    f.supervision.target_recipe_digest = d("explicit-ordered-candidate-one-hot-no-value-v1");
    for row in &mut f.data.data.training {
        row.targets_q24 = if row.features.feature_vector_q24()[1] < 0 {
            vec![Q, 0]
        } else {
            vec![0, Q]
        };
    }
    for row in &mut f.data.data.retention {
        row.targets_q24 = if row.parent_features.feature_vector_q24()[1] < 0 {
            vec![Q, 0]
        } else {
            vec![0, Q]
        };
    }
    Ok(f)
}

#[test]
fn action_only_proposal_keeps_full_readout_cost_and_exact_replay() -> TestResult {
    let f = fixture()?;
    assert!(
        CellHeadUpdateLearnerV1::new_for_action_head(
            &f.binding,
            &f.supervision,
            &f.data.parent,
            &f.data.data,
            &f.data.plan
        )
        .is_err()
    );
    let mut learner = CellHeadUpdateLearnerV1::new_for_action_only(
        &f.binding,
        &f.supervision,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
    )?;
    // This fixture has 145 solver terms and 32 full a+2 retention products.
    assert_eq!(
        (learner.trainable_parameters().len(), learner.steps_bound()),
        (6, 177)
    );
    assert!(learner.trainable_parameters().iter().all(|p| p.as_str().starts_with("head:row:0:") || p.as_str().starts_with("head:row:1:")));
    let mut request = f.data.request(&learner)?;
    request.base_bundle_digest = learner.proposal_base_digest();
    let encoder_calls = f.calls.load(Ordering::SeqCst);
    let result = learner.propose(&request)?;
    assert!(
        matches!(&result, CellUpdateOutcomeV1::Candidate(c) if c.authority == AuthorityPosture::DENY_ALL)
    );
    let receipt = learner.attempt_receipt().ok_or("missing receipt")?.clone();
    assert_eq!(
        (
            receipt.fit_attempted,
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (true, 2, 2)
    );
    assert_eq!(learner.propose(&request)?, result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    assert_eq!(f.calls.load(Ordering::SeqCst), encoder_calls);
    let artifact = learner.candidate_artifact().ok_or("missing candidate")?;
    assert_eq!(
        (
            &artifact.head().weights_q24()[4..],
            &artifact.head().bias_q24()[2..],
            artifact.head().abstain_threshold_q24()
        ),
        (
            &f.data.parent.head().weights_q24()[4..],
            &f.data.parent.head().bias_q24()[2..],
            f.data.parent.head().abstain_threshold_q24()
        )
    );
    let bytes = artifact.to_bytes()?;
    let mut spec = f.binding.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&bytes);
    let mut cold = FrozenCellActionHeadV1::from_bytes(
        &bytes,
        spec,
        SharedEncoderOwnerV1::new(
            artifact.head().encoder_digest(),
            artifact.head().generation(),
            Projection(f.calls.clone()),
        )?,
    )?;
    let input = vec![Q, Q / 2, 0, 0, 0];
    let output = cold
        .execute(&CellActionHeadRequestV1 {
            request_id: id("cold-action-only"),
            binding_digest: cold.binding().binding_digest,
            source_cell_id: f.supervision.source_scope.cell_id.clone(),
            source_evidence_digest: d("controlled-source"),
            source_profile_digest: f.binding.spec.source_profile_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_q24: input,
        })
        .outcome?;
    let before = f
        .data
        .parent
        .head()
        .evaluate(&f.data.data.retention[0].parent_features)?;
    assert_eq!(
        output.action_logits_q24.as_ref(),
        [3 * Q / 8, Q / 8].as_slice()
    );
    assert_eq!(
        (output.value_q24, output.uncertainty_q24, output.abstain),
        (before.value_q24, before.uncertainty_q24, before.abstain)
    );
    assert_eq!(f.calls.load(Ordering::SeqCst), encoder_calls + 1);
    Ok(())
}

#[test]
fn action_only_rejects_real_feature_drift_despite_frozen_parameters() -> TestResult {
    let mut f = fixture()?;
    let direct = fit_cell_head_action_only_ridge(
        f.data.parent.head(),
        &f.data.plan.ridge,
        &f.data.data.training,
    )?;
    f.data.data.retention[0].candidate_features = projected(
        f.data.parent.head(),
        f.binding.head_generation.next()?,
        &[Q / 4, -Q / 2],
        &f.calls,
    )?;
    let row = &f.data.data.retention[0];
    let before = f.data.parent.head().evaluate(&row.parent_features)?;
    let after = direct.artifact().head().evaluate(&row.candidate_features)?;
    assert_ne!(before.value_q24, after.value_q24);
    assert!(matches!(
        CellHeadUpdateLearnerV1::new_for_action_only(
            &f.binding,
            &f.supervision,
            &f.data.parent,
            &f.data.data,
            &f.data.plan
        ),
        Err(CellExecutionError::InvalidInput)
    ));
    Ok(())
}

#[test]
fn one_hot_retention_refuses_wrong_action_even_when_squared_error_improves() -> TestResult {
    let mut f = fixture()?;
    let weights = f.data.parent.head().weights_q24().to_vec();
    replace_parent(&mut f, weights, vec![2 * Q, Q, Q / 7, Q / 2])?;
    f.data.plan.ridge.ridge = 1.0;
    for row in &mut f.data.data.training {
        row.targets_q24 = vec![0, Q];
    }
    for row in &mut f.data.data.retention {
        row.targets_q24 = vec![Q, 0];
    }
    let direct = fit_cell_head_action_only_ridge(
        f.data.parent.head(),
        &f.data.plan.ridge,
        &f.data.data.training,
    )?;
    for row in &f.data.data.retention {
        let before = f.data.parent.head().evaluate(&row.parent_features)?;
        let after = direct.artifact().head().evaluate(&row.candidate_features)?;
        let error = |values: &[i64]| {
            values
                .iter()
                .zip(&row.targets_q24)
                .map(|(p, t)| u128::from(p.abs_diff(*t)).pow(2))
                .sum::<u128>()
        };
        assert!(error(&after.action_logits_q24) < error(&before.action_logits_q24));
        assert_eq!(
            (
                winning_action(&before.action_logits_q24),
                winning_action(&after.action_logits_q24)
            ),
            (0, 1)
        );
    }
    let mut learner = CellHeadUpdateLearnerV1::new_for_action_only(
        &f.binding,
        &f.supervision,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
    )?;
    let mut request = f.data.request(&learner)?;
    request.base_bundle_digest = learner.proposal_base_digest();
    let result = learner.propose(&request);
    assert_eq!(result, Err(CellExecutionError::InvalidInput));
    let receipt = learner
        .attempt_receipt()
        .ok_or("missing rejected-fit receipt")?
        .clone();
    assert_eq!(
        (
            receipt.fit_attempted,
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (true, 1, 1)
    );
    assert!(learner.candidate_artifact().is_none());
    assert_eq!(learner.propose(&request), result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    Ok(())
}

#[test]
fn action_only_and_statistics_reject_parent_anchor_objective_before_fit() -> TestResult {
    let mut f = fixture()?;
    let statistics = CellHeadActionOnlyStatisticsV1::from_samples(
        &f.binding,
        &f.supervision,
        &f.data.data.scope,
        &f.data.parent,
        &f.data.data.training,
    )?;
    assert!(
        CellHeadUpdateLearnerV1::new_for_action_only_with_objective(
            &f.binding,
            &f.supervision,
            &f.data.parent,
            &f.data.data,
            &f.data.plan,
            f.data.objective,
            &f.data.anchors,
        )
        .is_ok()
    );
    assert!(
        CellHeadUpdateLearnerV1::new_for_action_only_statistics_with_objective(
            &f.binding,
            &f.supervision,
            &f.data.parent,
            &f.data.data,
            &f.data.plan,
            &statistics,
            f.data.objective,
            &f.data.anchors,
        )
        .is_ok()
    );
    f.data.anchors = vec![CellHeadRetentionAnchorV1 {
        row_id: d("unsupported-action-only-anchor"),
        source_digest: d("unsupported-action-only-anchor-source"),
        features: features(
            f.data.parent.head(),
            f.data.parent.head().generation(),
            vec![Q / 7, Q / 5],
        )?,
    }];
    f.data.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 4.0 };
    assert!(matches!(
        CellHeadUpdateLearnerV1::new_for_action_only_with_objective(
            &f.binding,
            &f.supervision,
            &f.data.parent,
            &f.data.data,
            &f.data.plan,
            f.data.objective,
            &f.data.anchors,
        ),
        Err(CellExecutionError::InvalidInput)
    ));
    assert!(matches!(
        CellHeadUpdateLearnerV1::new_for_action_only_statistics_with_objective(
            &f.binding,
            &f.supervision,
            &f.data.parent,
            &f.data.data,
            &f.data.plan,
            &statistics,
            f.data.objective,
            &f.data.anchors,
        ),
        Err(CellExecutionError::InvalidInput)
    ));
    Ok(())
}

#[test]
fn action_only_explicit_objective_refuses_each_unsupported_component() -> TestResult {
    let f = fixture()?;
    let statistics = CellHeadActionOnlyStatisticsV1::from_samples(
        &f.binding,
        &f.supervision,
        &f.data.data.scope,
        &f.data.parent,
        &f.data.data.training,
    )?;
    let anchors = vec![CellHeadRetentionAnchorV1 {
        row_id: d("unsupported-action-only-anchor"),
        source_digest: d("unsupported-action-only-anchor-source"),
        features: features(
            f.data.parent.head(),
            f.data.parent.head().generation(),
            vec![Q / 7, Q / 5],
        )?,
    }];
    for (objective, has_anchors) in [
        (CellHeadUpdateObjectiveV1::Ridge, true),
        (
            CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 4.0 },
            false,
        ),
    ] {
        let selected = if has_anchors { &anchors[..] } else { &[] };
        assert!(matches!(
            CellHeadUpdateLearnerV1::new_for_action_only_with_objective(
                &f.binding,
                &f.supervision,
                &f.data.parent,
                &f.data.data,
                &f.data.plan,
                objective,
                selected,
            ),
            Err(CellExecutionError::InvalidInput)
        ));
        assert!(matches!(
            CellHeadUpdateLearnerV1::new_for_action_only_statistics_with_objective(
                &f.binding,
                &f.supervision,
                &f.data.parent,
                &f.data.data,
                &f.data.plan,
                &statistics,
                objective,
                selected,
            ),
            Err(CellExecutionError::InvalidInput)
        ));
    }
    Ok(())
}
