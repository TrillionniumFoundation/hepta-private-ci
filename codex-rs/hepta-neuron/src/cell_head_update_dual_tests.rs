use super::*;
use pretty_assertions::assert_eq;

struct DualFixture {
    f: Fixture,
    binding: CellActionHeadBindingV1,
    supervision: CellActionHeadTrainingSpecV1,
    plan: CellHeadDualUpdatePlanV1,
}

impl DualFixture {
    fn new() -> TestResult<Self> {
        let mut f = Fixture::new()?;
        // Preserve the original two coordinates and prior, but use a real
        // five-wide head and owner inputs admitted by the original binding.
        let old = f.parent.head();
        let weights: Vec<_> = old
            .weights_q24()
            .chunks_exact(2)
            .flat_map(|row| [row[0], row[1], 0, 0, 0])
            .collect();
        let bias = old.bias_q24().to_vec();
        let digest = canonical_cell_head_digest_v1(
            old.cell_id(),
            old.generation(),
            old.encoder_digest(),
            5,
            old.action_width(),
            &weights,
            &bias,
            old.abstain_threshold_q24(),
        );
        f.parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            old.cell_id().clone(),
            old.generation(),
            old.encoder_digest(),
            digest,
            5,
            old.action_width(),
            weights,
            bias,
            old.abstain_threshold_q24(),
        )?);
        f.definition.native.model_digest = digest;
        f.definition.runtime.head_digest = digest;
        f.definition.runtime.weights_digest = Digest32::of_bytes(&f.parent.to_bytes()?);
        f.definition.runtime.native_config_digest = f.definition.native.digest()?;
        f.data.training.truncate(1);
        let head = f.parent.head();
        f.data.training[0].features = features(head, head.generation(), vec![0; 5])?;
        f.data.training[0].targets_q24 = vec![Q];
        for row in &mut f.data.retention {
            let mut parent_values = row.parent_features.feature_vector_q24().to_vec();
            let mut candidate_values = row.candidate_features.feature_vector_q24().to_vec();
            parent_values.resize(5, 0);
            candidate_values.resize(5, 0);
            row.parent_features = features(head, row.parent_features.generation(), parent_values)?;
            row.candidate_features =
                features(head, row.candidate_features.generation(), candidate_values)?;
            row.targets_q24 = vec![Q];
        }
        let binding = CellActionHeadBindingV1::for_numerical_shared_features(
            CellActionHeadSpecV1 {
                artifact_digest: Digest32::of_bytes(&f.parent.to_bytes()?),
                source_profile_digest: d("dual-live-update-source"),
                source_input_width: 5,
                candidate_ids: vec![id("chosen-action")],
            },
            &f.parent,
        )?;
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope: f.data.scope.clone(),
            route_policy_digest: d("dual-test-route"),
            action_semantics_digest: d("dual-ordered-action"),
            target_recipe_digest: d("dual-explicit-onehot"),
        };
        let c = CellHeadActionOnlyDualCostV1::for_shape(1, 5, 1)?;
        let plan = CellHeadDualUpdatePlanV1 {
            numerical: CellHeadActionOnlyDualPlanV1 {
                ridge_q24: Q as u64,
                maximum_gap: CellHeadDualGapThresholdV1::from_canonical(0, 0)?,
                maximum_parameter_delta_q24: 8 * Q,
                budget: CellHeadActionOnlyDualBudgetV1 {
                    maximum_fp_proposal_products: c.fp_proposal_products,
                    maximum_statistics_products: c.statistics_products,
                    maximum_certificate_products: c.certificate_products,
                    maximum_bound_squares: c.bound_squares,
                    maximum_numerical_payload_bytes: c.numerical_payload_bytes,
                },
            },
            maximum_completion_verification_products: 96,
            maximum_retention_error_increase_q48: 0,
            maximum_retention_output_delta_q24: Q as u64,
        };
        Ok(Self {
            f,
            binding,
            supervision,
            plan,
        })
    }

    fn learner(&self) -> TestResult<CellHeadUpdateLearnerV1<'_>> {
        Ok(CellHeadUpdateLearnerV1::new_for_action_only_dual(
            &self.binding,
            &self.supervision,
            &self.f.parent,
            &self.f.data,
            &self.plan,
        )?)
    }

    fn request(&self, learner: &CellHeadUpdateLearnerV1<'_>) -> TestResult<CellUpdateRequestV1> {
        let mut r = self.f.request(learner)?;
        r.base_bundle_digest = learner.proposal_base_digest();
        Ok(r)
    }
}

#[test]
fn dual_learner_retains_original_fit_and_full_retention_without_a_second_attempt() -> TestResult {
    let f = DualFixture::new()?;
    let mut learner = f.learner()?;
    assert_eq!(learner.steps_bound(), 272);
    let request = f.request(&learner)?;
    let result = learner.propose(&request)?;
    let CellUpdateOutcomeV1::Candidate(candidate) = &result else {
        panic!("expected an actual changed numerical proposal");
    };
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    let fit = learner
        .dual_fit_observation()
        .ok_or("missing original dual fit")?
        .clone();
    assert_eq!(fit.artifact().head().bias_q24()[0], Q / 2);
    assert_eq!(fit.receipt().certificate.gap_upper_bound.mantissa(), 0);
    assert_eq!(learner.candidate_artifact(), Some(fit.artifact()));
    let attempt = learner
        .attempt_receipt()
        .ok_or("missing original attempt")?
        .clone();
    assert_eq!(
        (
            attempt.parent_retention_evaluations_attempted,
            attempt.candidate_retention_evaluations_attempted
        ),
        (2, 2)
    );
    assert_eq!(learner.propose(&request)?, result);
    assert_eq!(
        learner.dual_fit_observation().map(|v| v.receipt()),
        Some(fit.receipt())
    );
    assert_eq!(learner.attempt_receipt(), Some(&attempt));
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    let actual = cold
        .head()
        .evaluate(&f.f.data.retention[0].candidate_features)?;
    assert_eq!(
        (
            actual.action_logits_q24.as_ref(),
            actual.value_q24,
            actual.uncertainty_q24
        ),
        ([Q / 2].as_slice(), 0, Q / 2)
    );

    // The existing primal six-field plan is a distinct material and request.
    let legacy = CellHeadUpdateLearnerV1::new_for_action_only(
        &f.binding,
        &f.supervision,
        &f.f.parent,
        &f.f.data,
        &f.f.plan,
    )?;
    assert_ne!(legacy.dataset_digest(), learner.dataset_digest());
    let mut wrong = request.clone();
    wrong.dataset_digest = legacy.dataset_digest();
    assert_eq!(
        learner.propose(&wrong),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(learner.attempt_receipt(), Some(&attempt));
    Ok(())
}

#[test]
fn dual_update_budget_profile_and_failed_retention_keep_the_original_gates() -> TestResult {
    let mut f = DualFixture::new()?;
    f.plan.maximum_completion_verification_products -= 1;
    assert!(
        matches!(f.learner(), Err(e) if e.downcast_ref::<CellExecutionError>()
        == Some(&CellExecutionError::CapacityExceeded))
    );
    f.plan.maximum_completion_verification_products += 1;
    let mut learner = f.learner()?;
    let mut request = f.request(&learner)?;
    request.budget.maximum_steps = learner.steps_bound() - 1;
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.attempt_receipt().is_none());
    assert!(learner.dual_fit_observation().is_none());
    drop(learner);
    f.plan.maximum_retention_output_delta_q24 = 0;
    let mut learner = f.learner()?;
    let request = f.request(&learner)?;
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.candidate_artifact().is_none());
    let fit = learner
        .dual_fit_observation()
        .ok_or("the actual fit preceded retention")?
        .clone();
    let attempt = learner
        .attempt_receipt()
        .ok_or("missing failed original attempt")?
        .clone();
    assert!(attempt.fit_attempted);
    assert_eq!(
        (
            attempt.parent_retention_evaluations_attempted,
            attempt.candidate_retention_evaluations_attempted
        ),
        (1, 1)
    );
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        learner.dual_fit_observation().map(|v| v.receipt()),
        Some(fit.receipt())
    );
    assert_eq!(learner.attempt_receipt(), Some(&attempt));
    drop(learner);
    f.plan.maximum_retention_output_delta_q24 = Q as u64;
    f.binding = CellActionHeadBindingV1::for_head(
        f.binding.spec.clone(),
        f.f.parent.head(),
        f.f.parent.head().generation(),
    )?;
    assert!(f.learner().is_err());
    Ok(())
}

#[test]
fn dual_update_rejects_unrepresented_parent_anchor_inputs() -> TestResult {
    let mut f = DualFixture::new()?;
    assert!(f.f.data.anchors.is_empty());
    assert!(f.learner().is_ok());
    let head = f.f.parent.head();
    let anchor = crate::CellHeadRetentionAnchorV1 {
        row_id: d("dual-unrepresented-anchor"),
        source_digest: d("dual-unrepresented-anchor-source"),
        features: features(head, head.generation(), vec![Q / 4; 5])?,
    };
    f.f.data.anchors.push(anchor);
    assert!(
        matches!(f.learner(), Err(e) if e.downcast_ref::<CellExecutionError>()
        == Some(&CellExecutionError::InvalidInput))
    );
    Ok(())
}
