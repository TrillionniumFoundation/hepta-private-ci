use super::*;
use crate::CellPartitionOwnerV1;
use crate::CellStateOwnerV1;
use crate::CellUpdateBudgetV1;
use crate::HeadLearningContractV1;
use crate::HeadTrainingRowV1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use crate::propose_cell_update;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn head(
    definition: &CellDefinitionV1,
    generation: Generation,
    weights: Vec<i64>,
    bias: Vec<i64>,
) -> CellHeadV1 {
    let digest = canonical_cell_head_digest_v1(
        &definition.cell_id,
        generation,
        definition.runtime.encoder_digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q / 2,
    );
    checked(CellHeadV1::new(
        definition.cell_id.clone(),
        generation,
        definition.runtime.encoder_digest,
        digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q / 2,
    ))
}

fn fixture() -> (CellDefinitionV1, CellHeadV1, HeadLearningContractV1) {
    let mut definition = definition();
    let prior = head(
        &definition,
        definition.runtime.generation,
        vec![0, 0, 0, 0, Q / 4, Q / 8, 0, 0],
        vec![0, 0, Q / 3, Q / 8],
    );
    let digest = prior.head_digest();
    definition.runtime.head_digest = digest;
    definition.native.model_digest = digest;
    definition.runtime.native_config_digest = checked(definition.native.digest());
    let contract = HeadLearningContractV1 {
        encoder_digest: prior.encoder_digest(),
        feature_schema_digest: d("two features"),
        normalization_digest: definition.runtime.normalization_digest,
        target_units_digest: d("action target units"),
        objective_digest: checked(ridge_objective_digest_v1(Q as u64)),
        prior_digest: checked(ridge_prior_digest_v1(&prior, &[id("a"), id("b")])),
        generation: prior.generation(),
        feature_width: 2,
        action_ids: vec![id("a"), id("b")],
    };
    (definition, prior, contract)
}

fn rows() -> Vec<HeadTrainingRowV1> {
    [[-Q, 0], [0, Q], [Q, 0], [0, -Q]]
        .into_iter()
        .enumerate()
        .map(|(index, features)| HeadTrainingRowV1 {
            sample_id: d(&format!("sample:{index}")),
            features_q24: features.to_vec(),
            targets_q24: vec![Q + features[0], -features[0] / 2],
        })
        .collect()
}

fn request(learner: &CellHeadRidgeLearnerV1<'_>) -> CellUpdateRequestV1 {
    let binding = learner.input_binding();
    CellUpdateRequestV1 {
        proposal_id: id("ridge-proposal"),
        scope: scope("ridge-run"),
        base_bundle_digest: d("bundle"),
        source_frontier: d("frontier"),
        dataset_digest: binding.dataset_digest,
        dataset_bytes: binding.dataset_bytes,
        credit_profile_digest: binding.credit_profile_digest,
        trainable_mask_digest: binding.trainable_mask_digest,
        trainable_parameters: binding.trainable_parameters.clone(),
        from_generation: learner.prior.generation(),
        candidate_generation: checked(learner.prior.generation().next()),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: binding.dataset_bytes,
            maximum_steps: 1,
            maximum_elapsed_micros: 1_000_000,
            maximum_working_bytes: binding.reserved_working_bytes,
        },
    }
}

#[test]
fn actual_owner_path_fits_known_head_and_reconciles_exact_retry() {
    let (definition, prior, contract) = fixture();
    let statistics = checked(HeadStatisticsV1::from_rows(contract, &rows()));
    let mut learner = checked(CellHeadRidgeLearnerV1::new(
        &definition,
        &prior,
        &statistics,
        Q as u64,
    ));
    let request = request(&learner);
    let mut owner = checked(CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    ));
    checked(owner.admit(
        request.scope.clone(),
        &definition,
        request.source_frontier,
        /*writer_epoch*/ 1,
    ));
    let before = checked(owner.snapshot(&request.scope));
    assert!(checked(learner.readback(&request)).is_none());
    let outcome = checked(propose_cell_update(
        &definition,
        &owner,
        &mut learner,
        &request,
    ));
    let CellUpdateOutcomeV1::Candidate(candidate) = &outcome else {
        panic!("nonzero fitted action rows must produce a candidate");
    };
    let expected_head = head(
        &definition,
        request.candidate_generation,
        vec![11_184_811, 0, -5_592_405, 0, Q / 4, Q / 8, 0, 0],
        vec![13_421_773, 0, Q / 3, Q / 8],
    );
    let expected_digest = expected_head.head_digest();
    let Some(fit) = checked(learner.readback(&request)) else {
        panic!("candidate readback missing");
    };
    checked(statistics.contract().require_head(&fit.training_fit.head));
    assert_eq!(fit.head, expected_head);
    assert_eq!(candidate.candidate_artifact_digest, expected_digest);
    assert_eq!(candidate.changed_parameters, request.trainable_parameters);
    assert!(!candidate.authority.grants_any());
    assert_eq!(checked(owner.snapshot(&request.scope)), before);
    assert_eq!(
        checked(propose_cell_update(
            &definition,
            &owner,
            &mut learner,
            &request
        )),
        outcome
    );
    let mut conflict = request.clone();
    conflict.budget.maximum_steps += 1;
    assert_eq!(
        learner.propose(&conflict),
        Err(CellExecutionError::OperationConflict)
    );
    assert!(matches!(
        learner.readback(&conflict),
        Err(CellExecutionError::OperationConflict)
    ));
    checked(owner.reset_at_frontier(&request.scope, d("new frontier"), /*writer_epoch*/ 2));
    assert_eq!(
        propose_cell_update(&definition, &owner, &mut learner, &request),
        Err(CellExecutionError::StaleSource)
    );
}

#[test]
fn numeric_snapshot_pins_samples_moments_and_contract_independent_of_shards() {
    let (_, _, contract) = fixture();
    let mut rows = rows();
    let pooled = checked(HeadStatisticsV1::from_rows(contract.clone(), &rows));
    // Independent canonical big-endian fixture: Gram/Q48 = diag(2,2,4),
    // RHS/Q48 = [2,0,4,-1,0,0], four sorted sample identities.
    assert_eq!(
        checked(pooled.snapshot_binding()),
        (
            checked(
                "a48dfca084c48c2c02ef6ec4b6e1cc149191d9da4acc147d1d57f2fdd8af8d16"
                    .parse::<Digest32>()
            ),
            453,
        )
    );
    let left = checked(HeadStatisticsV1::from_rows(contract.clone(), &rows[..2]));
    let right = checked(HeadStatisticsV1::from_rows(contract.clone(), &rows[2..]));
    assert_eq!(
        checked(
            left.merge_exact(&right)
                .and_then(|value| value.snapshot_binding())
        ),
        checked(pooled.snapshot_binding())
    );
    rows.reverse();
    assert_eq!(
        checked(
            HeadStatisticsV1::from_rows(contract.clone(), &rows)
                .and_then(|value| value.snapshot_binding())
        ),
        checked(pooled.snapshot_binding())
    );
    rows[0].sample_id = d("different source row");
    assert_ne!(
        checked(
            HeadStatisticsV1::from_rows(contract.clone(), &rows)
                .and_then(|value| value.snapshot_binding())
        ),
        checked(pooled.snapshot_binding())
    );
    rows[0].targets_q24[0] += Q;
    let changed = checked(HeadStatisticsV1::from_rows(contract.clone(), &rows));
    assert_ne!(
        checked(changed.snapshot_binding()),
        checked(pooled.snapshot_binding())
    );
    let mut other_contract = contract;
    other_contract.target_units_digest = d("different units");
    let changed_contract = checked(HeadStatisticsV1::from_rows(other_contract, &rows));
    assert_ne!(
        checked(changed.snapshot_binding()),
        checked(changed_contract.snapshot_binding())
    );
}

#[test]
fn frozen_inputs_and_resource_reservations_reject_before_candidate_readback() {
    let (definition, prior, contract) = fixture();
    let statistics = checked(HeadStatisticsV1::from_rows(contract, &rows()));
    let mut learner = checked(CellHeadRidgeLearnerV1::new(
        &definition,
        &prior,
        &statistics,
        Q as u64,
    ));
    let request = request(&learner);
    for field in 0..9 {
        let mut wrong = request.clone();
        let expected = match field {
            0 => {
                wrong.dataset_digest = d("different dataset");
                CellExecutionError::InvalidInput
            }
            1 => {
                wrong.dataset_bytes += 1;
                CellExecutionError::InvalidInput
            }
            2 => {
                wrong.credit_profile_digest = d("different profile");
                CellExecutionError::InvalidInput
            }
            3 => {
                wrong.trainable_mask_digest = d("different mask");
                CellExecutionError::InvalidInput
            }
            4 => {
                wrong.trainable_parameters.reverse();
                CellExecutionError::InvalidInput
            }
            5 => {
                wrong.candidate_generation = checked(wrong.candidate_generation.next());
                CellExecutionError::IncompatibleBundle
            }
            6 => {
                wrong.budget.maximum_working_bytes -= 1;
                CellExecutionError::CapacityExceeded
            }
            7 => {
                wrong.budget.maximum_steps = 0;
                CellExecutionError::CapacityExceeded
            }
            8 => {
                wrong.budget.maximum_elapsed_micros = 0;
                CellExecutionError::DeadlineExceeded
            }
            _ => unreachable!(),
        };
        assert_eq!(learner.propose(&wrong), Err(expected));
        assert!(checked(learner.readback(&request)).is_none());
    }
    let mut wrong_definition = definition.clone();
    wrong_definition.runtime.head_digest = d("other parent head");
    assert!(CellHeadRidgeLearnerV1::new(&wrong_definition, &prior, &statistics, Q as u64).is_err());
    assert!(CellHeadRidgeLearnerV1::new(&definition, &prior, &statistics, 2 * Q as u64).is_err());
    for changed_contract in [
        HeadLearningContractV1 {
            normalization_digest: d("other normalization"),
            ..statistics.contract().clone()
        },
        HeadLearningContractV1 {
            action_ids: vec![id("b"), id("a")],
            ..statistics.contract().clone()
        },
    ] {
        let changed = checked(HeadStatisticsV1::from_rows(changed_contract, &rows()));
        assert!(matches!(
            CellHeadRidgeLearnerV1::new(&definition, &prior, &changed, Q as u64),
            Err(CellExecutionError::IncompatibleBundle)
        ));
    }
    let mut different_actions = definition.clone();
    different_actions.candidates[0].candidate_id = id("b");
    different_actions.candidates[1].candidate_id = id("a");
    let mut different_normalization = definition;
    different_normalization.runtime.normalization_digest = d("changed normalization");
    different_normalization.native.normalization_digest = d("changed normalization");
    different_normalization.runtime.native_config_digest =
        checked(different_normalization.native.digest());
    for other in [different_actions, different_normalization] {
        let mut owner = checked(CellPartitionOwnerV1::new(
            /*max_partitions*/ 1, /*max_receipts_per_partition*/ 1,
        ));
        checked(owner.admit(
            request.scope.clone(),
            &other,
            request.source_frontier,
            /*writer_epoch*/ 1,
        ));
        assert_eq!(
            propose_cell_update(&other, &owner, &mut learner, &request),
            Err(CellExecutionError::IncompatibleBundle)
        );
        assert!(checked(learner.readback(&request)).is_none());
    }
}

#[test]
fn no_numerical_change_preserves_no_update_and_bias_only_reports_exact_group() {
    let (definition, prior, contract) = fixture();
    let mut rows = rows();
    for row in &mut rows {
        row.targets_q24.fill(0);
        row.features_q24.fill(0);
    }
    let statistics = checked(HeadStatisticsV1::from_rows(contract.clone(), &rows));
    let mut learner = checked(CellHeadRidgeLearnerV1::new(
        &definition,
        &prior,
        &statistics,
        Q as u64,
    ));
    let request = request(&learner);
    assert_eq!(
        checked(learner.propose(&request)),
        CellUpdateOutcomeV1::NoUpdate
    );
    assert_eq!(
        checked(learner.propose(&request)),
        CellUpdateOutcomeV1::NoUpdate
    );
    assert!(checked(learner.readback(&request)).is_none());
    for row in &mut rows {
        row.targets_q24[0] = Q;
    }
    let statistics = checked(HeadStatisticsV1::from_rows(contract, &rows));
    let mut learner = checked(CellHeadRidgeLearnerV1::new(
        &definition,
        &prior,
        &statistics,
        Q as u64,
    ));
    let request = self::request(&learner);
    let CellUpdateOutcomeV1::Candidate(candidate) = checked(learner.propose(&request)) else {
        panic!("nonzero constant targets must change the bias");
    };
    assert_eq!(candidate.changed_parameters, vec![id("head.action.bias")]);
}

#[test]
fn late_completion_discards_candidate_and_exact_retry_keeps_terminal_error() {
    let (definition, prior, contract) = fixture();
    let statistics = checked(HeadStatisticsV1::from_rows(contract, &rows()));
    let mut learner = checked(CellHeadRidgeLearnerV1::new(
        &definition,
        &prior,
        &statistics,
        Q as u64,
    ));
    let request = request(&learner);
    assert_eq!(
        learner.propose_measured(&request, |_| {
            Duration::from_micros(request.budget.maximum_elapsed_micros) + Duration::from_nanos(1)
        }),
        Err(CellExecutionError::DeadlineExceeded)
    );
    assert!(matches!(
        learner.readback(&request),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(
        learner.propose_measured(&request, |_| panic!(
            "failed attempt must not execute again"
        )),
        Err(CellExecutionError::DeadlineExceeded)
    );
}

#[test]
fn fitted_parameter_range_error_consumes_the_immutable_attempt() {
    let (definition, prior, mut contract) = fixture();
    let regularization_q24 = 1;
    contract.objective_digest = checked(ridge_objective_digest_v1(regularization_q24));
    let rows = [-Q / 4, Q / 4]
        .into_iter()
        .enumerate()
        .map(|(index, x)| HeadTrainingRowV1 {
            sample_id: d(&format!("steep:{index}")),
            features_q24: vec![x, 0],
            targets_q24: vec![32 * x, 0],
        })
        .collect::<Vec<_>>();
    let statistics = checked(HeadStatisticsV1::from_rows(contract, &rows));
    assert!(matches!(
        fit_cell_head_ridge_v1(&statistics, &prior, regularization_q24),
        Err(crate::HeadRidgeErrorV1::ParameterRange)
    ));
    let mut learner = checked(CellHeadRidgeLearnerV1::new(
        &definition,
        &prior,
        &statistics,
        regularization_q24,
    ));
    let request = request(&learner);
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(matches!(
        learner.readback(&request),
        Err(CellExecutionError::InvalidInput)
    ));
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    let mut different = request;
    different.proposal_id = id("another-attempt");
    assert_eq!(
        learner.propose(&different),
        Err(CellExecutionError::OperationConflict)
    );
}
