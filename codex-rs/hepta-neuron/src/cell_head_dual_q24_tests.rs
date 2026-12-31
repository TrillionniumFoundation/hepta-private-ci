use super::*;
use crate::cell_head_runtime_objective::tests::{native_batch, source_case};
use crate::{CellHeadError, CellHeadRuntimeObjectiveErrorV1, TrajectoryHeadBatchV1};
use pretty_assertions::assert_eq;

fn observed_case(
    source_weight: i64, source_bias: i64, features: &[i64], lambda_q24: i64,
) -> (Fixture, TrajectoryHeadBatchV1) {
    let (original, declaration) = source_case(source_weight, source_bias, lambda_q24);
    let dataset = native_batch(&original, "dual-fixture", features);
    let mut value = fixture(/*target_scale*/ 0);
    value.source = original.head;
    value.declaration = declaration;
    value.statistics = dataset.statistics().clone();
    value.binding.scope.cell_id = value.source.cell_id().clone();
    value.binding.dataset_digest = dataset.digest();
    // Numerical fixture allocation; the Native owner keeps original source bytes.
    value.binding.dataset_bytes = dataset.retained_rows_bytes();
    value.request.scope = value.binding.scope.clone();
    value.request.dataset_digest = dataset.digest();
    value.request.dataset_bytes = value.binding.dataset_bytes;
    value.request.budget.maximum_dataset_bytes = value.binding.dataset_bytes;
    (value, dataset)
}

fn dual<'a>(value: &'a Fixture, dataset: &'a TrajectoryHeadBatchV1, lambda_q24: i64)
    -> CellHeadRidgeUpdatePortV1<'a>
{
    must(CellHeadRidgeUpdatePortV1::new_dual_q24(
        &value.source, &value.declaration, dataset, value.binding.clone(),
        CellHeadUpdateSolverV1 { lambda_q24, maximum_delta_l2_q24: 8 * Q as u64 },
    ))
}

#[test]
fn legal_one_hot_native_rows_reject_runtime_nondecrease_after_original_decrease() {
    let (value, dataset) = observed_case(/*source_weight*/ 3, Q, &[Q / 4, -Q / 4, Q / 4, -Q / 4], Q);
    let mut original = must(CellHeadRidgeUpdatePortV1::new_strict_q24(
        &value.source, &value.declaration, dataset.statistics(), value.binding.clone(),
        CellHeadUpdateSolverV1 { lambda_q24: Q, maximum_delta_l2_q24: 8 * Q as u64 },
    ));
    let accepted = receipt(must(original.propose(&value.request)));
    let retained = original.retained_candidate(&accepted).expect("original candidate");
    assert_eq!(&retained.candidate().head().weights_q24()[..2], &[2, 0]);
    assert_eq!(&retained.candidate().head().bias_q24()[..2], &[Q, 0]);
    assert_eq!(retained.q24_objective_change().expect("original check").change_q96(),
        -i128::from(Q).pow(2) / 4);
    let mut port = dual(&value, &dataset, Q);
    assert_eq!(must(port.propose(&value.request)), CellUpdateOutcomeV1::NoUpdate);
    let cost = port.last_attempt_cost().expect("rejection cost");
    assert_eq!((cost.solver_invocations, cost.objective_checks), (1, 1));
    let runtime = cost.runtime_objective.as_ref().expect("actual runtime check");
    assert_eq!((runtime.checks(), runtime.rows_started(), runtime.rows_completed(), runtime.head_evaluations()),
        (1, 4, 4, 8));
    let change = must(runtime.result().as_ref());
    assert_eq!((change.source_data_loss_q48(), change.candidate_data_loss_q48(), change.change_q96()),
        (2, 2, i128::from(Q).pow(2)));
    assert_eq!(change.authority(), AuthorityPosture::DENY_ALL);
    assert!(cost.elapsed_micros >= runtime.elapsed_micros());
    assert!(runtime.elapsed_micros() > 0);
    assert_eq!(runtime.retained_rows_bytes(), dataset.retained_rows_bytes());
    assert!(port.prepared.is_none());
}

#[test]
fn dual_acceptance_and_exact_replay_preserve_payload_and_report_only_new_work() {
    for lambda in [Q, Q / 2] {
        let (value, dataset) = observed_case(/*source_weight*/ 0, /*source_bias*/ 0, &[0, 0, 0, 0], lambda);
        let mut original = must(CellHeadRidgeUpdatePortV1::new_strict_q24(
            &value.source, &value.declaration, dataset.statistics(), value.binding.clone(),
            CellHeadUpdateSolverV1 { lambda_q24: lambda, maximum_delta_l2_q24: 8 * Q as u64 },
        ));
        let original_receipt = receipt(must(original.propose(&value.request)));
        let mut port = dual(&value, &dataset, lambda);
        let accepted = receipt(must(port.propose(&value.request)));
        let prepared = port.retained_candidate(&accepted).expect("dual retained").clone();
        let old = original.retained_candidate(&original_receipt).expect("strict retained");
        assert_eq!(prepared.payload(), old.payload());
        std::assert_ne!(prepared.binding_digest(), old.binding_digest());
        assert_eq!(accepted.peak_working_bytes, original_receipt.peak_working_bytes + dataset.retained_rows_bytes());
        let runtime = prepared.runtime_objective_attempt().expect("dual result");
        let change = must(runtime.result().as_ref());
        assert!(change.is_strict_decrease());
        assert!(change.candidate_data_loss_q48() < change.source_data_loss_q48());
        assert_eq!(change.dataset_digest(), dataset.digest());
        assert_eq!(runtime.head_evaluations(), 8);
        let loaded = must(LoadedCellHeadPayloadV1::from_payload(prepared.payload(), accepted.candidate_artifact_digest));
        assert_eq!(loaded.head(), prepared.candidate().head());
        assert_eq!(receipt(must(port.propose(&value.request))), accepted);
        let retry = port.last_attempt_cost().expect("replay cost");
        assert_eq!((retry.solver_invocations, retry.objective_checks, retry.replayed_receipt), (0, 0, true));
        let reuse = retry.runtime_objective.as_ref().expect("old result with zero new work");
        assert_eq!((reuse.checks(), reuse.rows_started(), reuse.rows_completed(), reuse.head_evaluations(), reuse.elapsed_micros()),
            (0, 0, 0, 0, 0));
        assert_eq!(reuse.result(), runtime.result());
        assert_eq!(port.retained_candidate(&accepted), Some(&prepared));
        let mut conflict = value.request.clone();
        conflict.budget.maximum_steps += 1;
        assert_eq!(port.propose(&conflict), Err(CellExecutionError::OperationConflict));
        let cost = port.last_attempt_cost().expect("conflict cost");
        assert_eq!((cost.solver_invocations, cost.objective_checks), (0, 0));
        assert!(cost.runtime_objective.is_none());
    }
}

#[test]
fn pretruncation_no_update_does_not_claim_runtime_head_work() {
    let (value, dataset) = observed_case(/*source_weight*/ 0, Q, &[0], Q);
    let mut port = dual(&value, &dataset, Q);
    assert_eq!(must(port.propose(&value.request)), CellUpdateOutcomeV1::NoUpdate);
    let cost = port.last_attempt_cost().expect("no-update cost");
    assert_eq!((cost.solver_invocations, cost.objective_checks), (1, 1));
    assert_eq!(must(cost.objective_check.as_ref().expect("original check").as_ref()).change_q96(), 0);
    assert!(cost.runtime_objective.is_none());
    assert!(port.prepared.is_none());
}

#[test]
fn runtime_output_failure_preserves_work_already_performed() {
    let (value, dataset) = observed_case(8 * Q, 8 * Q, &[Q], Q);
    let mut port = dual(&value, &dataset, Q);
    assert_eq!(port.propose(&value.request), Err(CellExecutionError::InvalidInput));
    let cost = port.last_attempt_cost().expect("failed runtime cost");
    assert_eq!((cost.solver_invocations, cost.objective_checks), (1, 1));
    assert!(must(cost.objective_check.as_ref().expect("original check").as_ref()).is_strict_decrease());
    let runtime = cost.runtime_objective.as_ref().expect("source head actually attempted");
    assert_eq!((runtime.checks(), runtime.rows_started(), runtime.rows_completed(), runtime.head_evaluations()),
        (1, 1, 0, 1));
    assert_eq!(runtime.result(), &Err(CellHeadRuntimeObjectiveErrorV1::Head(CellHeadError::OutputRangeViolation)));
    assert!(cost.elapsed_micros >= runtime.elapsed_micros());
    assert!(runtime.elapsed_micros() > 0);
    assert!(port.prepared.is_none());
}

#[test]
fn dual_uses_original_dataset_identity_and_charges_retained_rows_before_work() {
    let (value, dataset) = observed_case(Q / 2, /*source_bias*/ 0, &[0, 0, 3, 3], Q);
    let (template, _) = source_case(Q / 2, /*source_bias*/ 0, Q);
    let replacement = native_batch(&template, "dual-fixture", &[0, 1, 1, 4]);
    assert_eq!(dataset.statistics(), replacement.statistics());
    std::assert_ne!(dataset.digest(), replacement.digest());
    assert!(matches!(CellHeadRidgeUpdatePortV1::new_dual_q24(
        &value.source, &value.declaration, &replacement, value.binding.clone(),
        CellHeadUpdateSolverV1 { lambda_q24: Q, maximum_delta_l2_q24: 8 * Q as u64 },
    ), Err(CellExecutionError::ModelBindingMismatch)));
    let baseline = value.port().working_bytes_upper_bound(&value.request);
    let mut port = dual(&value, &dataset, Q);
    assert_eq!(port.working_bytes_upper_bound(&value.request), baseline + dataset.retained_rows_bytes());
    let mut insufficient = value.request.clone();
    insufficient.budget.maximum_working_bytes = port.working_bytes_upper_bound(&insufficient) - 1;
    assert_eq!(port.propose(&insufficient), Err(CellExecutionError::CapacityExceeded));
    let cost = port.last_attempt_cost().expect("capacity preflight");
    assert_eq!((cost.solver_invocations, cost.objective_checks), (0, 0));
    assert!(cost.runtime_objective.is_none());
}
