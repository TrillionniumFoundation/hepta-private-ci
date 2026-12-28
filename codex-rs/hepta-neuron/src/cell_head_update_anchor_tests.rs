//! Original parent-anchor controls on current feature-space and receipt contracts.
use pretty_assertions::assert_eq;

use super::*;

impl Fixture {
    fn enable_anchors(&mut self, anchor_weight: f64) -> TestResult {
        let head = self.parent.head();
        self.anchors = [(-Q / 2, -Q / 4), (Q / 2, Q / 4), (Q / 3, -Q / 3)]
            .into_iter()
            .enumerate()
            .map(|(index, (x, y))| {
                Ok(CellHeadRetentionAnchorV1 {
                    row_id: d(&format!("optimization-anchor-{index}")),
                    source_digest: d("optimization-anchor-source"),
                    features: features(head, head.generation(), vec![x, y])?,
                })
            })
            .collect::<TestResult<Vec<_>>>()?;
        self.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight };
        Ok(())
    }
}

#[test]
fn anchored_owner_uses_retained_fit_cold_bytes_and_exact_replay() -> TestResult {
    let mut f = Fixture::new()?;
    f.enable_anchors(/*anchor_weight*/ 4.0)?;
    let parent_bytes = f.parent.to_bytes()?;
    let expected = fit_cell_head_ridge_retained(
        f.parent.head(),
        &CellHeadRetentionPlanV1 {
            ridge: f.plan.ridge.clone(),
            anchor_weight: 4.0,
        },
        &f.data.training,
        &f.anchors,
    )?;
    let ordinary = fit_cell_head_ridge(f.parent.head(), &f.plan.ridge, &f.data.training)?;
    let mut learner = f.learner()?;
    let request = f.request(&learner)?;
    let mut owner = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 2,
    )?;
    owner.admit(
        f.data.scope.clone(),
        &f.definition,
        f.data.source_frontier,
        /*writer_epoch*/ 1,
    )?;
    let before = owner.snapshot(&f.data.scope)?;
    let outcome = propose_cell_update(&f.definition, &owner, &mut learner, &request)?;
    let CellUpdateOutcomeV1::Candidate(candidate) = &outcome else {
        panic!("expected a retained native candidate")
    };
    let bytes = learner
        .candidate_artifact()
        .ok_or("missing artifact")?
        .to_bytes()?;
    let loaded = CellHeadArtifactV1::from_bytes(&bytes)?;
    assert_eq!(bytes, expected.artifact().to_bytes()?);
    assert_ne!(bytes, ordinary.artifact().to_bytes()?);
    assert_eq!(
        candidate.candidate_artifact_digest,
        Digest32::of_bytes(&bytes)
    );
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    for row in &f.data.retention {
        let output = loaded.head().evaluate(&row.candidate_features)?;
        assert_eq!((output.uncertainty_q24, output.abstain), (Q / 2, false));
    }
    assert_eq!(CellUpdatePortV1::propose(&mut learner, &request)?, outcome);
    assert_eq!(f.parent.to_bytes()?, parent_bytes);
    assert_eq!(owner.snapshot(&f.data.scope)?, before);
    Ok(())
}

#[test]
fn anchor_identities_and_inputs_are_excluded_from_the_retention_holdout() -> TestResult {
    enum Attack {
        HoldoutId,
        HoldoutInput,
        TrainingId,
        TrainingInput,
        DuplicateAnchor,
        NextGeneration,
        WrongFeatureWidth,
        WrongTargetWidth,
    }
    for attack in [
        Attack::HoldoutId,
        Attack::HoldoutInput,
        Attack::TrainingId,
        Attack::TrainingInput,
        Attack::DuplicateAnchor,
        Attack::NextGeneration,
        Attack::WrongFeatureWidth,
        Attack::WrongTargetWidth,
    ] {
        let mut f = Fixture::new()?;
        f.enable_anchors(/*anchor_weight*/ 4.0)?;
        match attack {
            Attack::HoldoutId => f.anchors[0].row_id = f.data.retention[0].row_id,
            Attack::HoldoutInput => {
                f.anchors[0].features = f.data.retention[0].parent_features.clone();
            }
            Attack::TrainingId => f.anchors[0].row_id = f.data.training[0].row_id,
            Attack::TrainingInput => {
                f.anchors[0].features = f.data.training[0].features.clone();
            }
            Attack::DuplicateAnchor => f.anchors[1] = f.anchors[0].clone(),
            Attack::NextGeneration => {
                f.anchors[0].features = features(
                    f.parent.head(),
                    f.parent.head().generation().next()?,
                    vec![-Q / 2, -Q / 4],
                )?;
            }
            Attack::WrongFeatureWidth => {
                f.anchors[0].features =
                    features(f.parent.head(), f.parent.head().generation(), vec![Q / 7])?;
            }
            Attack::WrongTargetWidth => f.data.training[0].targets_q24.push(0),
        }
        assert!(matches!(
            CellHeadUpdateLearnerV1::new_with_objective(
                &f.definition,
                &f.parent,
                &f.data,
                &f.plan,
                f.objective,
                &f.anchors,
            ),
            Err(CellExecutionError::InvalidInput)
        ));
    }
    Ok(())
}

#[test]
fn anchor_objective_weight_and_source_are_bound_before_proposal() -> TestResult {
    let mut f = Fixture::new()?;
    let ordinary_digest = f.learner()?.dataset_digest();
    f.enable_anchors(/*anchor_weight*/ 4.0)?;
    let anchored_digest = f.learner()?.dataset_digest();
    assert_ne!(ordinary_digest, anchored_digest);
    f.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 5.0 };
    assert_ne!(f.learner()?.dataset_digest(), anchored_digest);
    f.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 4.0 };
    f.anchors[0].source_digest = d("different-anchor-source");
    assert_ne!(f.learner()?.dataset_digest(), anchored_digest);
    for objective in [
        CellHeadUpdateObjectiveV1::Ridge,
        CellHeadUpdateObjectiveV1::ParentOutputAnchors {
            anchor_weight: f64::NAN,
        },
        CellHeadUpdateObjectiveV1::ParentOutputAnchors {
            anchor_weight: f64::INFINITY,
        },
        CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 0.0 },
    ] {
        f.objective = objective;
        assert!(matches!(
            CellHeadUpdateLearnerV1::new_with_objective(
                &f.definition,
                &f.parent,
                &f.data,
                &f.plan,
                f.objective,
                &f.anchors,
            ),
            Err(CellExecutionError::InvalidInput)
        ));
    }
    f.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 4.0 };
    f.anchors.clear();
    assert!(matches!(
        CellHeadUpdateLearnerV1::new_with_objective(
            &f.definition,
            &f.parent,
            &f.data,
            &f.plan,
            f.objective,
            &f.anchors,
        ),
        Err(CellExecutionError::InvalidInput)
    ));
    Ok(())
}

#[test]
fn anchored_admission_charges_weighted_solver_parent_forward_and_owned_payload() -> TestResult {
    let mut f = Fixture::new()?;
    let ordinary_working_bytes = f.learner()?.working_bytes_bound();
    f.enable_anchors(/*anchor_weight*/ 4.0)?;
    let fitted = fit_cell_head_ridge_retained(
        f.parent.head(),
        &CellHeadRetentionPlanV1 {
            ridge: f.plan.ridge.clone(),
            anchor_weight: 4.0,
        },
        &f.data.training,
        &f.anchors,
    )?;
    let solver_terms = fitted.receipt().solver_multiply_adds;
    f.plan.ridge.maximum_solver_multiply_adds = solver_terms - 1;
    assert!(matches!(
        CellHeadUpdateLearnerV1::new_with_objective(
            &f.definition,
            &f.parent,
            &f.data,
            &f.plan,
            f.objective,
            &f.anchors,
        ),
        Err(CellExecutionError::CapacityExceeded)
    ));
    f.plan.ridge.maximum_solver_multiply_adds = solver_terms;
    let mut learner = f.learner()?;
    let mut request = f.request(&learner)?;
    let anchor_terms = f.anchors.len() as u64
        * (f.parent.head().action_width() as u64 + 2)
        * f.parent.head().input_width() as u64;
    request.budget.maximum_steps -= anchor_terms;
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.candidate_artifact().is_none());
    request.budget.maximum_steps = learner.steps_bound();
    request.budget.maximum_working_bytes = ordinary_working_bytes;
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.candidate_artifact().is_none());
    request.budget.maximum_working_bytes = learner.working_bytes_bound();
    assert!(matches!(
        CellUpdatePortV1::propose(&mut learner, &request)?,
        CellUpdateOutcomeV1::Candidate(_)
    ));
    Ok(())
}

#[test]
fn anchored_fit_still_refuses_retention_regression_and_replays_without_weights() -> TestResult {
    let mut f = Fixture::new()?;
    f.enable_anchors(/*anchor_weight*/ 4.0)?;
    for row in &mut f.data.retention {
        row.targets_q24 = vec![0, 0];
    }
    let mut learner = f.learner()?;
    let request = f.request(&learner)?;
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.candidate_artifact().is_none());
    Ok(())
}

#[test]
fn anchor_binding_preserves_full_width_retention_limit() -> TestResult {
    let mut f = Fixture::new()?;
    f.plan.maximum_retention_error_increase_q48 = u128::MAX;
    let ordinary = f.learner()?.admission_material;
    assert!(std::str::from_utf8(&ordinary)?.contains(&u128::MAX.to_string()));
    f.enable_anchors(/*anchor_weight*/ 4.0)?;
    let anchored = f.learner()?;
    let original_prefix = format!(
        "[\"hepta.cell.dense-head.update-parent-anchors.v1\",{},",
        std::str::from_utf8(&ordinary)?,
    );
    assert!(std::str::from_utf8(&anchored.admission_material)?.starts_with(&original_prefix));
    Ok(())
}
