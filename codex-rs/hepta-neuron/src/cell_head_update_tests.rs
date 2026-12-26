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

#[path = "cell_head_update_action_tests.rs"]
mod action_head;

#[path = "cell_head_update_anchor_tests.rs"]
mod parent_anchors;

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
        let mut definition = definition();
        let feature_space = canonical_shared_encoder_space_digest_v1(&definition.runtime)?;
        let cell = id("cell");
        let generation = Generation::new(/*value*/ 1)?;
        let weights = vec![0; 6];
        let bias = vec![0, 0, Q / 2];
        let digest = canonical_cell_head_digest_v1(
            &cell,
            generation,
            feature_space,
            /*input_width*/ 2,
            /*action_width*/ 1,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ Q,
        );
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell,
            generation,
            feature_space,
            digest,
            /*input_width*/ 2,
            /*action_width*/ 1,
            weights,
            bias,
            /*abstain_threshold_q24*/ Q,
        )?);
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
fn dense_update_rejects_changed_feature_context_before_fit() -> TestResult {
    let mut f = Fixture::new()?;
    f.definition.runtime.preprocessor_digest = d("another-feature-coordinate-system");
    f.definition.semantic_digest()?;
    assert!(matches!(
        CellHeadUpdateLearnerV1::new(&f.definition, &f.parent, &f.data, &f.plan),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    Ok(())
}

#[test]
fn dense_update_rejects_other_context_in_training_and_retention() -> TestResult {
    let mut refused = Vec::new();
    for placement in ["training", "parent retention", "candidate retention"] {
        let mut f = Fixture::new()?;
        let mut runtime = f.definition.runtime.clone();
        runtime.preprocessor_digest = d("same-values-with-different-coordinate-contract");
        let source = match placement {
            "training" => &f.data.training[0].features,
            "parent retention" => &f.data.retention[0].parent_features,
            "candidate retention" => &f.data.retention[0].candidate_features,
            _ => unreachable!(),
        };
        runtime.generation = source.generation();
        // Match this fixture's explicit two-coordinate opaque feature profile.
        let mut owner = SharedEncoderOwnerV1::new(
            canonical_shared_encoder_space_digest_v1(&runtime)?,
            runtime.generation,
            IdentityEncoder,
        )?;
        let request = SharedEncoderRequestV1 {
            request_id: id("different-context-same-values"),
            generation: runtime.generation,
            encoder_digest: owner.encoder_digest(),
            input_digest: source.input_digest(),
            input_features_q24: source.feature_vector_q24().to_vec(),
        };
        let batch =
            owner.encode_for_cells(&request, std::slice::from_ref(f.parent.head().cell_id()))?;
        assert_eq!(batch.feature_vector_q24(), source.feature_vector_q24());
        assert_eq!(batch.feature_digest(), source.feature_digest());
        match placement {
            "training" => f.data.training[0].features = batch,
            "parent retention" => f.data.retention[0].parent_features = batch,
            "candidate retention" => f.data.retention[0].candidate_features = batch,
            _ => unreachable!(),
        }
        refused.push((
            placement,
            matches!(
                CellHeadUpdateLearnerV1::new(&f.definition, &f.parent, &f.data, &f.plan),
                Err(CellExecutionError::InvalidInput)
            ),
        ));
    }
    assert_eq!(
        refused,
        vec![
            ("training", true),
            ("parent retention", true),
            ("candidate retention", true)
        ]
    );
    Ok(())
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
        loaded.head().encoder_digest(),
        canonical_shared_encoder_space_digest_v1(&f.definition.runtime)?
    );
    assert_eq!(
        candidate.candidate_artifact_digest,
        Digest32::of_bytes(&bytes)
    );
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(candidate.candidate_generation, loaded.head().generation());
    assert_ne!(loaded.head().head_digest(), f.parent.head().head_digest());
    let mut restored_runtime = f.definition.runtime.clone();
    restored_runtime.generation = loaded.head().generation();
    // Reconstruct the same opaque profile used by features() in this fixture.
    let mut restored_encoder = SharedEncoderOwnerV1::new(
        canonical_shared_encoder_space_digest_v1(&restored_runtime)?,
        restored_runtime.generation,
        IdentityEncoder,
    )?;
    for row in &f.data.retention {
        let output = loaded.head().evaluate(&row.candidate_features)?;
        let restored_features = restored_encoder.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: id("cold-feature-context"),
                generation: restored_runtime.generation,
                encoder_digest: restored_encoder.encoder_digest(),
                input_digest: row.candidate_features.input_digest(),
                input_features_q24: row.candidate_features.feature_vector_q24().to_vec(),
            },
            std::slice::from_ref(loaded.head().cell_id()),
        )?;
        assert_eq!(loaded.head().evaluate(&restored_features)?, output);
        assert!(output.action_logits_q24[0].abs_diff(row.targets_q24[0]) <= 8);
        assert!(output.value_q24.abs_diff(row.targets_q24[1]) <= 8);
        assert_eq!((output.uncertainty_q24, output.abstain), (Q / 2, false));
    }
    assert_eq!(f.parent.to_bytes()?, original);
    assert_eq!(owner.snapshot(&f.data.scope)?, before);
    let retained = learner.attempt_receipt().ok_or("missing attempt")?.clone();
    assert_eq!(retained.result, Ok(outcome.clone()));
    assert!(retained.elapsed_nanos >= u128::from(candidate.elapsed_micros) * 1_000);
    assert_eq!(CellUpdatePortV1::propose(&mut learner, &request)?, outcome);
    assert_eq!(learner.attempt_receipt(), Some(&retained));
    Ok(())
}

#[test]
fn retained_attempt_accounts_for_no_update_and_real_failure_prefixes() -> TestResult {
    for (mode, retention_calls, expected) in [
        ("no-update", (2, 2), Ok(CellUpdateOutcomeV1::NoUpdate)),
        (
            "fitter-refusal",
            (0, 0),
            Err(CellExecutionError::InvalidInput),
        ),
        (
            "first-retention-refusal",
            (1, 1),
            Err(CellExecutionError::InvalidInput),
        ),
    ] {
        let mut f = Fixture::new()?;
        match mode {
            "no-update" => {
                for row in &mut f.data.training {
                    row.targets_q24.fill(0);
                }
                for row in &mut f.data.retention {
                    row.targets_q24.fill(0);
                }
            }
            "fitter-refusal" => f.plan.ridge.maximum_parameter_delta_q24 = 0,
            "first-retention-refusal" => f.plan.maximum_retention_output_delta_q24 = 0,
            _ => unreachable!(),
        }
        let mut learner = f.learner()?;
        let request = f.request(&learner)?;
        let mut refused = request.clone();
        refused.budget.maximum_steps = 0;
        assert_eq!(
            learner.propose(&refused),
            Err(CellExecutionError::InvalidInput)
        );
        assert!(learner.attempt_receipt().is_none());
        let result = learner.propose(&request);
        assert_eq!(result, expected);
        let receipt = learner.attempt_receipt().ok_or("missing attempt")?.clone();
        assert_eq!(
            (
                receipt.dataset_digest,
                receipt.parent_head_digest,
                receipt.fit_attempted,
                receipt.parent_retention_evaluations_attempted,
                receipt.candidate_retention_evaluations_attempted,
                receipt.authority
            ),
            (
                request.dataset_digest,
                f.parent.head().head_digest(),
                true,
                retention_calls.0,
                retention_calls.1,
                AuthorityPosture::DENY_ALL
            )
        );
        assert_eq!(receipt.result, result);
        assert!(learner.candidate_artifact().is_none());
        assert_eq!(learner.propose(&request), result);
        assert_eq!(learner.attempt_receipt(), Some(&receipt));
        let mut conflicting = request.clone();
        conflicting.proposal_id = id("cannot-erase-original-cost");
        assert_eq!(
            learner.propose(&conflicting),
            Err(CellExecutionError::CommitConflict)
        );
        assert_eq!(learner.attempt_receipt(), Some(&receipt));
    }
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
    let mut calls = AttemptCalls::default();
    assert_eq!(
        learner.fit(&request, expired, &mut calls).map(|_| ()),
        Err(CellExecutionError::DeadlineExceeded)
    );
    assert_eq!(calls, AttemptCalls::default());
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
        assert!(learner.attempt_receipt().is_none());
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

#[path = "cell_head_update_dual_tests.rs"]
mod dual;
