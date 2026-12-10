use pretty_assertions::assert_eq;

use super::*;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use crate::*;
use codex_hepta_types::Generation;

const Q: i64 = 1 << 24;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

struct IdentityEncoder;
impl SharedEncoderDriver for IdentityEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn features(
    head: &CellHeadV1,
    generation: Generation,
    values: Vec<i64>,
) -> TestResult<SharedFeatureBatchV1> {
    let mut encoder =
        SharedEncoderOwnerV1::new(head.encoder_digest(), generation, IdentityEncoder)?;
    Ok(encoder.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("actual-encoder-request"),
            generation,
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}

struct Fixture {
    definition: CellDefinitionV1,
    parent: CellHeadArtifactV1,
    data: CellHeadUpdateDatasetV1,
    plan: CellHeadUpdatePlanV1,
}

impl Fixture {
    fn new() -> TestResult<Self> {
        let cell = id("cell");
        let generation = Generation::new(1)?;
        let weights = vec![0; 6];
        let bias = vec![0, 0, Q / 2];
        let digest = canonical_cell_head_digest_v1(
            &cell,
            generation,
            d("encoder"),
            /*input_width*/ 2,
            /*action_width*/ 1,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ Q,
        );
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell,
            generation,
            d("encoder"),
            digest,
            /*input_width*/ 2,
            /*action_width*/ 1,
            weights,
            bias,
            /*abstain_threshold_q24*/ Q,
        )?);
        let mut definition = definition();
        definition.native.model_digest = digest;
        definition.runtime.head_digest = digest;
        definition.runtime.weights_digest = Digest32::of_bytes(&parent.to_bytes()?);
        definition.runtime.native_config_digest = definition.native.digest()?;
        let head = parent.head();
        let mut training = Vec::new();
        for (index, (x, y)) in [(-Q, -Q), (-Q, Q), (Q, -Q), (Q, Q)].into_iter().enumerate() {
            training.push(CellHeadFitSampleV1 {
                row_id: d(&format!("training-{index}")),
                source_digest: d("training-source"),
                features: features(head, generation, vec![x, y])?,
                targets_q24: vec![y + Q / 4, x / 2],
            });
        }
        let mut retention = Vec::new();
        for (index, (x, y)) in [(0, -Q / 2), (Q / 4, 3 * Q / 4)].into_iter().enumerate() {
            retention.push(CellHeadRetentionSampleV1 {
                row_id: d(&format!("retention-{index}")),
                source_digest: d("retention-source"),
                parent_features: features(head, generation, vec![x, y])?,
                candidate_features: features(head, generation.next()?, vec![x, y])?,
                targets_q24: vec![y + Q / 4, x / 2],
            });
        }
        Ok(Self {
            definition,
            parent,
            data: CellHeadUpdateDatasetV1 {
                scope: scope("dense-run"),
                source_frontier: d("frontier"),
                source_receipt_digest: d("explicit-test-receipt"),
                credit_profile_digest: d("credit"),
                training,
                anchors: Vec::new(),
                retention,
            },
            plan: CellHeadUpdatePlanV1 {
                objective: CellHeadUpdateObjectiveV1::Ridge,
                ridge: CellHeadRidgePlanV1 {
                    ridge: 1e-6,
                    maximum_parameter_delta_q24: 8 * Q,
                    maximum_solver_payload_bytes: 1_048_576,
                    maximum_solver_multiply_adds: 100_000_000,
                },
                maximum_retention_error_increase_q48: 0,
                maximum_retention_output_delta_q24: 8 * Q as u64,
            },
        })
    }

    fn enable_anchors(&mut self, anchor_weight: f64) -> TestResult {
        let head = self.parent.head();
        self.data.anchors = [(-Q / 2, -Q / 4), (Q / 2, Q / 4), (Q / 3, -Q / 3)]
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
        self.plan.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight };
        Ok(())
    }

    fn learner(&self) -> TestResult<CellHeadUpdateLearnerV1<'_>> {
        Ok(CellHeadUpdateLearnerV1::new(
            &self.definition,
            &self.parent,
            &self.data,
            &self.plan,
        )?)
    }

    fn request(&self, learner: &CellHeadUpdateLearnerV1<'_>) -> TestResult<CellUpdateRequestV1> {
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in learner.trainable_parameters() {
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        Ok(CellUpdateRequestV1 {
            proposal_id: id("dense-proposal"),
            scope: self.data.scope.clone(),
            base_bundle_digest: self.definition.bundle_digest,
            source_frontier: self.data.source_frontier,
            dataset_digest: learner.dataset_digest(),
            dataset_bytes: learner.dataset_bytes(),
            credit_profile_digest: self.data.credit_profile_digest,
            trainable_mask_digest: Digest32::of_bytes(&mask),
            trainable_parameters: learner.trainable_parameters().to_vec(),
            from_generation: self.parent.head().generation(),
            candidate_generation: self.parent.head().generation().next()?,
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes: learner.dataset_bytes(),
                maximum_steps: learner.steps_bound(),
                maximum_elapsed_micros: 5_000_000,
                maximum_working_bytes: learner.working_bytes_bound(),
            },
        })
    }
}

#[test]
fn dense_update_uses_real_owner_trait_and_cold_candidate_without_changing_parent() -> TestResult {
    let f = Fixture::new()?;
    let original = f.parent.to_bytes()?;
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
        panic!("expected a fitted candidate")
    };
    let bytes = learner
        .candidate_artifact()
        .ok_or("missing artifact")?
        .to_bytes()?;
    let loaded = CellHeadArtifactV1::from_bytes(&bytes)?;
    assert_eq!(
        candidate.candidate_artifact_digest,
        Digest32::of_bytes(&bytes)
    );
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(candidate.candidate_generation, loaded.head().generation());
    assert_ne!(loaded.head().head_digest(), f.parent.head().head_digest());
    for row in &f.data.retention {
        let output = loaded.head().evaluate(&row.candidate_features)?;
        assert!(output.action_logits_q24[0].abs_diff(row.targets_q24[0]) <= 8);
        assert!(output.value_q24.abs_diff(row.targets_q24[1]) <= 8);
        assert_eq!((output.uncertainty_q24, output.abstain), (Q / 2, false));
    }
    assert_eq!(f.parent.to_bytes()?, original);
    assert_eq!(owner.snapshot(&f.data.scope)?, before);
    assert_eq!(CellUpdatePortV1::propose(&mut learner, &request)?, outcome);
    Ok(())
}

#[test]
fn retention_regression_refuses_and_replays_the_failure_without_a_candidate() -> TestResult {
    let mut f = Fixture::new()?;
    for row in &mut f.data.retention {
        row.targets_q24 = vec![0, 0];
    }
    let mut learner = f.learner()?;
    let mut request = f.request(&learner)?;
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.candidate_artifact().is_none());
    request.proposal_id = id("another-attempt");
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::CommitConflict)
    );
    Ok(())
}

#[test]
fn lower_logit_loss_cannot_hide_an_originally_correct_action_becoming_wrong() -> TestResult {
    let mut f = Fixture::new()?;
    let old = f.parent.head();
    let weights = vec![0; 8];
    let bias = vec![2 * Q, Q, 0, Q / 2];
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
    f.parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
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
    f.definition.native.model_digest = digest;
    f.definition.runtime.head_digest = digest;
    f.definition.runtime.weights_digest = Digest32::of_bytes(&f.parent.to_bytes()?);
    f.definition.runtime.native_config_digest = f.definition.native.digest()?;
    for row in &mut f.data.training {
        row.targets_q24 = vec![0, Q / 4, 0];
    }
    for row in &mut f.data.retention {
        row.targets_q24 = vec![Q, 0, 0];
    }
    // Exercise the actual fitter: candidate loss improves on every row, yet
    // its highest logit becomes action 1 while the original correct action is 0.
    let direct = fit_cell_head_ridge(f.parent.head(), &f.plan.ridge, &f.data.training)?;
    for row in &f.data.retention {
        let before = f.parent.head().evaluate(&row.parent_features)?;
        let after = direct.artifact().head().evaluate(&row.candidate_features)?;
        let error = |values: &[i64]| {
            values
                .iter()
                .zip(&row.targets_q24)
                .map(|(value, target)| u128::from(value.abs_diff(*target)).pow(2))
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
    let mut learner = f.learner()?;
    let request = f.request(&learner)?;
    assert_eq!(
        CellUpdatePortV1::propose(&mut learner, &request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.candidate_artifact().is_none());
    Ok(())
}

#[test]
fn expired_stage_never_returns_weights_and_timeout_replays() -> TestResult {
    let f = Fixture::new()?;
    let mut learner = f.learner()?;
    let mut request = f.request(&learner)?;
    let expired = Instant::now()
        .checked_sub(std::time::Duration::from_secs(6))
        .ok_or("clock")?;
    assert_eq!(
        learner.fit(&request, expired).map(|_| ()),
        Err(CellExecutionError::DeadlineExceeded)
    );
    request.budget.maximum_elapsed_micros = 1;
    let first = CellUpdatePortV1::propose(&mut learner, &request);
    assert_eq!(first, Err(CellExecutionError::DeadlineExceeded));
    assert_eq!(CellUpdatePortV1::propose(&mut learner, &request), first);
    assert!(learner.candidate_artifact().is_none());
    Ok(())
}

#[test]
fn direct_trait_refuses_wrong_identity_mask_generation_and_each_budget() -> TestResult {
    let f = Fixture::new()?;
    let edits: &[fn(&mut CellUpdateRequestV1)] = &[
        |r| r.scope.principal_digest = d("other-principal"),
        |r| r.source_frontier = d("other-source"),
        |r| r.base_bundle_digest = d("other-bundle"),
        |r| r.dataset_digest = d("other-dataset"),
        |r| r.dataset_bytes += 1,
        |r| r.credit_profile_digest = d("other-credit"),
        |r| r.trainable_mask_digest = d("other-mask"),
        |r| {
            r.trainable_parameters.pop();
        },
        |r| r.candidate_generation = r.from_generation,
        |r| r.budget.maximum_dataset_bytes -= 1,
        |r| r.budget.maximum_steps -= 1,
        |r| r.budget.maximum_working_bytes -= 1,
        |r| r.budget.maximum_elapsed_micros = 0,
    ];
    for edit in edits {
        let mut learner = f.learner()?;
        let mut request = f.request(&learner)?;
        edit(&mut request);
        assert_eq!(
            CellUpdatePortV1::propose(&mut learner, &request),
            Err(CellExecutionError::InvalidInput)
        );
        assert!(learner.candidate_artifact().is_none());
    }
    Ok(())
}

#[test]
fn constructor_binds_parent_plan_source_and_generation_without_relabeling_features() -> TestResult {
    let f = Fixture::new()?;
    let original = f.learner()?.dataset_digest();
    let mut changed = Fixture::new()?;
    changed.data.source_receipt_digest = d("another-receipt");
    assert_ne!(changed.learner()?.dataset_digest(), original);
    changed = Fixture::new()?;
    changed.plan.ridge.ridge *= 2.0;
    assert_ne!(changed.learner()?.dataset_digest(), original);
    changed = Fixture::new()?;
    changed.definition.runtime.weights_digest = d("another-parent");
    assert!(changed.learner().is_err());
    changed = Fixture::new()?;
    changed.plan.ridge.ridge = f64::NAN;
    assert!(changed.learner().is_err());
    changed = Fixture::new()?;
    changed.data.retention[0].candidate_features =
        changed.data.retention[0].parent_features.clone();
    assert!(changed.learner().is_err());
    changed = Fixture::new()?;
    changed.data.retention[0].targets_q24.pop();
    assert!(changed.learner().is_err());
    changed = Fixture::new()?;
    changed.data.retention[0].row_id = changed.data.training[0].row_id;
    assert!(changed.learner().is_err());
    Ok(())
}

#[test]
fn exact_replay_fingerprint_preserves_the_original_budget_and_proposal_identity() -> TestResult {
    let f = Fixture::new()?;
    let mut learner = f.learner()?;
    let request = f.request(&learner)?;
    let first = CellUpdatePortV1::propose(&mut learner, &request)?;
    for edit in [
        (|r: &mut CellUpdateRequestV1| r.proposal_id = id("changed"))
            as fn(&mut CellUpdateRequestV1),
        |r| r.budget.maximum_steps += 1,
        |r| r.budget.maximum_elapsed_micros += 1,
        |r| r.scope.run_id = id("changed"),
        |r| r.trainable_parameters.swap(0, 1),
    ] {
        let mut changed = request.clone();
        edit(&mut changed);
        assert_eq!(
            CellUpdatePortV1::propose(&mut learner, &changed),
            Err(CellExecutionError::CommitConflict)
        );
    }
    assert_eq!(CellUpdatePortV1::propose(&mut learner, &request)?, first);
    Ok(())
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
        &f.data.anchors,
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
            Attack::HoldoutId => f.data.anchors[0].row_id = f.data.retention[0].row_id,
            Attack::HoldoutInput => {
                f.data.anchors[0].features = f.data.retention[0].parent_features.clone();
            }
            Attack::TrainingId => f.data.anchors[0].row_id = f.data.training[0].row_id,
            Attack::TrainingInput => {
                f.data.anchors[0].features = f.data.training[0].features.clone();
            }
            Attack::DuplicateAnchor => f.data.anchors[1] = f.data.anchors[0].clone(),
            Attack::NextGeneration => {
                f.data.anchors[0].features = features(
                    f.parent.head(),
                    f.parent.head().generation().next()?,
                    vec![-Q / 2, -Q / 4],
                )?;
            }
            Attack::WrongFeatureWidth => {
                f.data.anchors[0].features =
                    features(f.parent.head(), f.parent.head().generation(), vec![Q / 7])?;
            }
            Attack::WrongTargetWidth => f.data.training[0].targets_q24.push(0),
        }
        assert!(matches!(
            CellHeadUpdateLearnerV1::new(&f.definition, &f.parent, &f.data, &f.plan),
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
    f.plan.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 5.0 };
    assert_ne!(f.learner()?.dataset_digest(), anchored_digest);
    f.plan.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 4.0 };
    f.data.anchors[0].source_digest = d("different-anchor-source");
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
        f.plan.objective = objective;
        assert!(matches!(
            CellHeadUpdateLearnerV1::new(&f.definition, &f.parent, &f.data, &f.plan),
            Err(CellExecutionError::InvalidInput)
        ));
    }
    f.plan.objective = CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight: 4.0 };
    f.data.anchors.clear();
    assert!(matches!(
        CellHeadUpdateLearnerV1::new(&f.definition, &f.parent, &f.data, &f.plan),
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
        &f.data.anchors,
    )?;
    let solver_terms = fitted.receipt().solver_multiply_adds;
    f.plan.ridge.maximum_solver_multiply_adds = solver_terms - 1;
    assert!(matches!(
        CellHeadUpdateLearnerV1::new(&f.definition, &f.parent, &f.data, &f.plan),
        Err(CellExecutionError::CapacityExceeded)
    ));
    f.plan.ridge.maximum_solver_multiply_adds = solver_terms;
    let mut learner = f.learner()?;
    let mut request = f.request(&learner)?;
    let anchor_terms = f.data.anchors.len() as u64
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
