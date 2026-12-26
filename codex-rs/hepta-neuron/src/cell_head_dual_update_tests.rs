use super::*;
use crate::*;
use pretty_assertions::assert_eq;
#[path = "cell_head_dual_update_test_support.rs"]
mod support;
use support::*;

#[test]
fn dual_learner_real_65_1024_4096_owner_batches_keep_old_admission() -> TestResult {
    for (width, actions) in [(65, 2), (1024, 6), (4096, 16)] {
        let f = fixture(width, actions, /*rows*/ 2, Prior::Zero)?;
        let old_binding = CellActionHeadBindingV1::for_head(
            CellActionHeadSpecV1 {
                artifact_digest: f.binding.spec.artifact_digest,
                source_profile_digest: f.binding.spec.source_profile_digest,
                source_input_width: width,
                candidate_ids: f.binding.spec.candidate_ids.clone(),
            },
            f.parent.head(),
            f.parent.head().generation(),
        );
        if width > 256 {
            assert_eq!(old_binding, Err(CellActionHeadErrorV1::Binding));
        } else {
            assert_eq!(
                CellHeadUpdateLearnerV1::new_for_action_only(
                    &old_binding?,
                    &f.groups[0].supervision,
                    &f.parent,
                    &f.data,
                    &f.plan
                )
                .map(|_| ()),
                Err(E::InvalidInput)
            );
        }
        assert_eq!(
            fit_cell_head_action_only_ridge(f.parent.head(), &f.plan.ridge, &f.data.training)
                .map(|_| ()),
            Err(CellHeadRidgeError::Plan)
        );
        let mut learner = f.learner()?;
        let req = request(&learner)?;
        assert_eq!(
            learner.action_mask().scalar_count(),
            (actions * (width + 1)) as u32
        );
        let first = learner.propose(&req)?;
        let CellHeadDualUpdateOutcomeV1::Candidate(candidate) = &first else {
            return Err("no actual candidate".into());
        };
        if width >= 1024 {
            assert!(candidate.changed_scalar_indices.len() > 1024);
        }
        assert!(
            candidate
                .changed_scalar_indices
                .windows(2)
                .all(|p| p[0] < p[1])
        );
        assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(candidate.executed_steps, learner.steps_bound());
        let artifact = learner.candidate_artifact().ok_or("missing artifact")?;
        let bytes = artifact.to_bytes()?;
        assert_eq!(CellHeadArtifactV1::from_bytes(&bytes)?, *artifact);
        assert_eq!(
            Digest32::of_bytes(&bytes),
            candidate.candidate_artifact_digest
        );
        let freeze = width * actions;
        assert_eq!(
            &artifact.head().weights_q24()[freeze..],
            &f.parent.head().weights_q24()[freeze..]
        );
        assert_eq!(
            &artifact.head().bias_q24()[actions..],
            &f.parent.head().bias_q24()[actions..]
        );
        let receipt = learner
            .attempt_receipt()
            .ok_or("missing original attempt")?
            .clone();
        assert!(receipt.fit_attempted);
        assert_eq!(
            receipt
                .numerical
                .as_ref()
                .ok_or("missing fitter observation")?
                .training_rows,
            2
        );
        assert_eq!(
            (
                receipt.parent_retention_evaluations_attempted,
                receipt.candidate_retention_evaluations_attempted
            ),
            (2, 2)
        );
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(learner.propose(&req)?, first);
        assert_eq!(learner.attempt_receipt(), Some(&receipt));
        let mut other = req.clone();
        other.proposal_id = StableId::new("attempt:conflict")?;
        assert_eq!(learner.propose(&other), Err(E::CommitConflict));
        assert_eq!(learner.attempt_receipt(), Some(&receipt));
    }
    Ok(())
}

#[test]
fn dual_learner_budget_and_complete_request_reject_before_attempt() -> TestResult {
    let f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    let mut learner = f.learner()?;
    let req = request(&learner)?;
    let mut short = req.clone();
    short.budget.maximum_steps -= 1;
    assert_eq!(learner.propose(&short), Err(E::InvalidInput));
    let mut short = req.clone();
    short.budget.maximum_working_bytes -= 1;
    assert_eq!(learner.propose(&short), Err(E::InvalidInput));
    let mut wrong = req.clone();
    wrong.source_frontier = Digest32::of_bytes(b"another-frontier");
    assert_eq!(learner.propose(&wrong), Err(E::InvalidInput));
    let mut wrong = req.clone();
    wrong.action_mask =
        CellHeadDualActionMaskV1::from_shape(/*input*/ 1023, /*actions*/ 6)?;
    assert_eq!(learner.propose(&wrong), Err(E::InvalidInput));
    let mut wrong = req.clone();
    wrong.budget.maximum_elapsed_micros = 0;
    assert_eq!(learner.propose(&wrong), Err(E::InvalidInput));
    assert!(learner.attempt_receipt().is_none());
    assert!(learner.candidate_artifact().is_none());
    assert!(matches!(
        learner.propose(&req)?,
        CellHeadDualUpdateOutcomeV1::Candidate(_)
    ));
    Ok(())
}

#[test]
fn dual_learner_full_rows_contexts_and_plan_change_request_identity() -> TestResult {
    let f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    let learner = f.learner()?;
    let req = request(&learner)?;
    let mut changed = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    changed.plan.ridge.ridge = 3.0;
    let mut other = changed.learner()?;
    assert_ne!(learner.dataset_digest(), other.dataset_digest());
    assert_eq!(other.propose(&req), Err(E::InvalidInput));
    let mut reordered = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    reordered.data.training.reverse();
    let mut reordered_learner = reordered.learner()?;
    assert_ne!(learner.dataset_digest(), reordered_learner.dataset_digest());
    assert_eq!(reordered_learner.propose(&req), Err(E::InvalidInput));
    let mut cold = learner.material.clone();
    cold.rows[0].values_q24[0] += 1;
    assert!(material::validate(&cold, &f.parent, &f.binding).is_err());
    let mut cold = learner.material.clone();
    cold.groups[0].training_rows.clear();
    assert!(material::validate(&cold, &f.parent, &f.binding).is_err());
    let mut cold = learner.material.clone();
    cold.objective = CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1.into();
    assert!(material::validate(&cold, &f.parent, &f.binding).is_err());
    let mut cold = learner.material;
    cold.generations[1] += 1;
    assert!(material::validate(&cold, &f.parent, &f.binding).is_err());
    assert!(other.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn dual_learner_rejects_missing_duplicate_and_incompatible_source_groups() -> TestResult {
    let mut f = fixture(
        /*width*/ 65,
        /*actions*/ 2,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    f.groups[0].training_rows.clear();
    assert!(f.learner().is_err());
    let mut f = fixture(
        /*width*/ 65,
        /*actions*/ 2,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    let duplicated = f.groups[0].training_rows[0];
    f.groups[1].training_rows.push(duplicated);
    assert!(f.learner().is_err());
    let mut f = fixture(
        /*width*/ 65,
        /*actions*/ 2,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    f.groups[1].supervision.target_recipe_digest =
        Digest32::of_bytes(b"incompatible-target-semantics");
    assert!(f.learner().is_err());
    let mut f = fixture(
        /*width*/ 65,
        /*actions*/ 2,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    f.groups[1].supervision = f.groups[0].supervision.clone();
    assert!(f.learner().is_err());
    Ok(())
}

#[test]
fn dual_learner_requires_actual_adjacent_retention_and_fresh_inputs() -> TestResult {
    let mut f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    f.data.retention[0].candidate_features = f.data.retention[0].parent_features.clone();
    assert!(f.learner().is_err());
    let mut f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    f.data.retention[0].parent_features = f.data.training[0].features.clone();
    f.data.retention[0].candidate_features = batch(
        f.parent.head(),
        f.parent.head().generation().next()?,
        "renamed-training",
        f.data.training[0].features.feature_vector_q24().to_vec(),
    )?;
    assert!(f.learner().is_err());
    let mut f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    f.data.retention[0].targets_q24 = vec![Q / 2; 6];
    assert!(f.learner().is_err());
    Ok(())
}

#[test]
fn dual_learner_per_source_retention_refuses_aggregate_improvement() -> TestResult {
    let mut f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    // Source A's declared target was never correctly predicted by the zero
    // parent, so this reaches the source-loss check rather than action retention.
    let values = vec![Q / 16; 1024];
    f.data.retention[0].parent_features = batch(
        f.parent.head(),
        f.parent.head().generation(),
        "bad-group-before",
        values.clone(),
    )?;
    f.data.retention[0].candidate_features = batch(
        f.parent.head(),
        f.parent.head().generation().next()?,
        "bad-group-after",
        values,
    )?;
    f.data.retention[0].targets_q24 = vec![0, 0, Q, 0, 0, 0];
    let numeric =
        fit_cell_head_action_only_dual_ridge(f.parent.head(), &f.plan.ridge, &f.data.training)?;
    let mut total_before = 0;
    let mut total_after = 0;
    for (index, row) in f.data.retention.iter().enumerate() {
        let before = f.parent.head().evaluate(&row.parent_features)?;
        let after = numeric
            .artifact()
            .head()
            .evaluate(&row.candidate_features)?;
        let a = loss(&before.action_logits_q24, &row.targets_q24);
        let b = loss(&after.action_logits_q24, &row.targets_q24);
        if index == 0 {
            assert!(b > a);
        }
        total_before += a;
        total_after += b;
    }
    assert!(
        total_after < total_before,
        "negative control must actually improve aggregate loss"
    );
    let mut learner = f.learner()?;
    let req = request(&learner)?;
    assert_eq!(learner.propose(&req), Err(E::InvalidInput));
    let receipt = learner
        .attempt_receipt()
        .ok_or("no retained failed attempt")?;
    assert!(receipt.fit_attempted && receipt.numerical.is_some());
    assert_eq!(
        (
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (2, 2)
    );
    assert!(learner.candidate_artifact().is_none());
    Ok(())
}

#[test]
fn dual_learner_failed_fitter_keeps_original_cost_and_no_candidate() -> TestResult {
    let mut f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    f.plan.ridge.maximum_parameter_delta_q24 = 0;
    let mut learner = f.learner()?;
    let req = request(&learner)?;
    assert_eq!(learner.propose(&req), Err(E::InvalidInput));
    let receipt = learner
        .attempt_receipt()
        .ok_or("missing failed fitter attempt")?
        .clone();
    assert!(receipt.fit_attempted && receipt.fitter_call_elapsed_nanos > 0);
    assert!(receipt.numerical.is_none());
    assert!(learner.candidate_artifact().is_none());
    assert_eq!(learner.propose(&req), Err(E::InvalidInput));
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    Ok(())
}

#[test]
fn dual_learner_exact_prior_no_update_still_records_one_numerical_attempt() -> TestResult {
    let f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Correct,
    )?;
    let mut learner = f.learner()?;
    let req = request(&learner)?;
    assert_eq!(
        learner.propose(&req)?,
        CellHeadDualUpdateOutcomeV1::NoUpdate
    );
    let receipt = learner
        .attempt_receipt()
        .ok_or("missing no-update attempt")?;
    assert!(receipt.fit_attempted && receipt.numerical.is_some());
    assert_eq!(
        receipt
            .numerical
            .as_ref()
            .ok_or("missing numerical record")?
            .maximum_parameter_delta_q24,
        0
    );
    assert!(learner.candidate_artifact().is_none());
    Ok(())
}

#[test]
fn dual_learner_row_transport_is_independent_of_numerical_dimension_limit() -> TestResult {
    let f = fixture(
        /*width*/ 4096,
        /*actions*/ 6,
        /*rows*/ 40,
        Prior::Zero,
    )?;
    assert_eq!(f.learner().map(|_| ()), Err(E::CapacityExceeded));
    let f = fixture(
        /*width*/ 4096,
        /*actions*/ 16,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    let learner = f.learner()?;
    assert_eq!(learner.action_mask().scalar_count(), 65_552);
    assert!(learner.dataset_bytes() <= 1_048_576);
    Ok(())
}

#[test]
fn dual_learner_identity_feature_binding_rejects_a_real_nonidentity_batch() -> TestResult {
    struct Shift;
    impl SharedEncoderDriver for Shift {
        fn encode(
            &mut self,
            r: &SharedEncoderRequestV1,
        ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
            let values: Vec<_> = r.input_features_q24.iter().map(|v| v + Q / 64).collect();
            Ok(SharedEncoderOutputV1 {
                request_id: r.request_id.clone(),
                generation: r.generation,
                encoder_digest: r.encoder_digest,
                input_digest: r.input_digest,
                feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
                feature_vector_q24: values,
            })
        }
    }
    let mut f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    let original_values = f.data.training[0].features.feature_vector_q24().to_vec();
    let inputs: Vec<_> = original_values.iter().map(|v| v - Q / 64).collect();
    let mut original_owner = SharedEncoderOwnerV1::new(
        f.parent.head().encoder_digest(),
        f.parent.head().generation(),
        Shift,
    )?;
    let actual = original_owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new("actual-nonidentity-encoder")?,
            generation: f.parent.head().generation(),
            encoder_digest: f.parent.head().encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&inputs),
            input_features_q24: inputs,
        },
        std::slice::from_ref(f.parent.head().cell_id()),
    )?;
    assert_eq!(actual.feature_vector_q24(), original_values.as_slice());
    assert_ne!(
        actual.input_digest(),
        canonical_shared_encoder_input_digest_v1(&original_values)
    );
    f.data.training[0].features = actual;
    assert_eq!(f.learner().map(|_| ()), Err(E::InvalidInput));
    let f = fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        Prior::Zero,
    )?;
    let mut wrong = f.binding.clone();
    wrong.spec.feature_input_width = 14;
    assert_eq!(wrong.validate_parent(&f.parent), Err(E::IncompatibleBundle));
    Ok(())
}
