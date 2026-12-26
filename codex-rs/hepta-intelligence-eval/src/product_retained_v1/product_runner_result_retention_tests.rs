//! V2 real-File lifecycle regressions using the original runner fixture.
//! This test authority survives handle drops only; it is not a production host.

use super::*;
use crate::product_evaluation_journal_v2::StoredInputOriginV2;
use crate::product_retained_v1::ProductEvaluationResultDeliveryV2;
use crate::product_retained_v1::ProductEvaluationRetentionPolicyV2;
use crate::product_retained_v1::RetainedProductEvaluationV2;
use crate::product_retained_v1::RetainedProductTemporalEvaluationV2;
use pretty_assertions::assert_eq;

#[path = "product_runner_result_retention_fixture.rs"]
mod support;
use support::*;

#[path = "product_runner_result_retention_validation_tests.rs"]
mod validation;

#[path = "product_runner_qualification_lifecycle_tests.rs"]
mod qualification_lifecycle;

#[test]
fn fresh_result_matches_original_and_historical_reads_change_no_files() -> TestResult {
    let mut case = Case::new()?;
    let expected = case.ordinary_result()?;
    let expected_raw = case.original_raw_digest()?;
    let mut runner = case.runner("fresh-v2")?;
    let mut retained = case.create_v2(&runner, "evaluation")?;
    let first = case.start_v2(&mut runner, &mut retained)?;
    assert_eq!(first.receipt(), &expected);
    assert_eq!(first.raw_inputs_digest(), expected_raw);
    assert_eq!(first.attempt_id(), 1);
    assert_eq!(
        first.input_origin(),
        ProductEvaluationInputOriginV1::FreshProvider
    );
    assert_eq!(
        first.delivery(),
        ProductEvaluationResultDeliveryV2::FreshComputation
    );
    assert_eq!(case.fixture.provider.release_count, 1);
    for _ in 0..2 {
        let before = case.read_snapshot(&retained)?;
        let reads = case.witness.anchor_reads.load(Ordering::SeqCst);
        let historical = present(case.read_v2(&mut runner, &mut retained)?);
        assert_historical(&historical, &first, &retained);
        assert_eq!(case.read_snapshot(&retained)?, before);
        assert!(case.witness.anchor_reads.load(Ordering::SeqCst) > reads);
    }
    let minimum = runner.holdout_anchor();
    drop(retained);
    drop(runner);
    let mut runner = case.reopen_runner("fresh-v2", minimum)?;
    let mut retained = case.recover_v2(&runner, "evaluation")?;
    // Fence acquisition above is a separate authorized owner transition.
    let before = case.read_snapshot(&retained)?;
    let historical = present(case.read_v2(&mut runner, &mut retained)?);
    assert_historical(&historical, &first, &retained);
    assert_eq!(case.read_snapshot(&retained)?, before);
    Ok(())
}

#[test]
fn one_attempt_finish_commit_then_error_cold_reads_the_complete_old_result() -> TestResult {
    let mut case = Case::new()?;
    case.policy.limits.max_recorded_compute_attempts = 1;
    let expected = case.ordinary_result()?;
    let expected_raw = case.original_raw_digest()?;
    let mut runner = case.runner("lost-finish-v2")?;
    let mut retained = case.create_v2(&runner, "evaluation")?;
    case.witness
        .commit_then_error_on
        .store(/*val*/ 5, Ordering::SeqCst);
    assert!(matches!(
        case.start_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Authority(
            DurableHoldoutError::Indeterminate
        ))
    ));
    assert!(retained.is_indeterminate());
    let before = case.read_snapshot(&retained)?;
    assert!(matches!(
        case.read_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert_eq!(case.read_snapshot(&retained)?, before);
    let minimum = runner.holdout_anchor();
    drop(retained);
    drop(runner);
    let archived = case.archived_result("evaluation")?;
    assert_eq!(archived.attempts.len(), 1);
    assert_eq!(archived.attempt_id, 1);
    assert_eq!(archived.execution_digest, expected.execution_digest);
    assert_eq!(archived.raw_inputs_digest, expected_raw);
    assert_eq!(archived.origin, StoredInputOriginV2::FreshProvider);
    assert_eq!(archived.bytes, case.result_bytes(&expected)?);

    let mut runner = case.reopen_runner("lost-finish-v2", minimum)?;
    let mut retained = case.recover_v2(&runner, "evaluation")?;
    let before = case.read_snapshot(&retained)?;
    let historical = present(case.read_v2(&mut runner, &mut retained)?);
    assert_eq!(historical.receipt(), &expected);
    assert_eq!(historical.attempt_id(), archived.attempt_id);
    assert_eq!(historical.compute_ns(), archived.measured_ns);
    assert_eq!(historical.raw_inputs_digest(), archived.raw_inputs_digest);
    assert_eq!(
        historical.input_origin(),
        ProductEvaluationInputOriginV1::FreshProvider
    );
    assert_eq!(
        historical.delivery(),
        ProductEvaluationResultDeliveryV2::HistoricalReadback
    );
    assert_eq!(historical.anchor(), retained.anchor());
    assert_eq!(retained.recorded_compute_attempts(), 1);
    assert_eq!(retained.unknown_compute_attempts(), 0);
    assert_eq!(case.fixture.provider.release_count, 1);
    assert_eq!(case.read_snapshot(&retained)?, before);
    // A hidden fallback through the ordinary recompute API cannot pass this
    // exhausted budget. Pure estimator absence also needs static call review.
    assert!(matches!(
        case.recompute_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Capacity)
    ));
    assert_eq!(case.read_snapshot(&retained)?, before);
    Ok(())
}

#[test]
fn rejected_finish_authority_never_approves_a_durable_result_tail() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("rejected-finish-v2")?;
    let mut retained = case.create_v2(&runner, "evaluation")?;
    case.witness
        .reject_finish_once
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        case.start_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    let before = case.read_snapshot(&retained)?;
    assert!(matches!(
        case.read_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert_eq!(case.read_snapshot(&retained)?, before);
    let minimum = runner.holdout_anchor();
    drop(retained);
    drop(runner);
    let runner = case.reopen_runner("rejected-finish-v2", minimum)?;
    let before = case.storage_snapshot()?;
    assert!(matches!(
        case.recover_v2(&runner, "evaluation"),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert_eq!(case.storage_snapshot()?, before);
    assert_eq!(case.fixture.provider.release_count, 1);
    Ok(())
}

#[test]
fn explicit_recomputation_is_new_work_and_keeps_the_first_result_metadata() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("recompute-v2")?;
    let mut retained = case.create_v2(&runner, "evaluation")?;
    let first = case.start_v2(&mut runner, &mut retained)?;
    let first_bytes = case.result_bytes(first.receipt())?;
    let minimum = runner.holdout_anchor();
    drop(retained);
    drop(runner);
    let mut runner = case.reopen_runner("recompute-v2", minimum)?;
    let mut retained = case.recover_v2(&runner, "evaluation")?;
    let second = case.recompute_v2(&mut runner, &mut retained)?;
    assert_eq!(
        second.delivery(),
        ProductEvaluationResultDeliveryV2::NewRecomputation
    );
    assert_eq!(
        second.input_origin(),
        ProductEvaluationInputOriginV1::RetainedInputs
    );
    assert_eq!(second.attempt_id(), 2);
    assert_eq!(second.receipt(), first.receipt());
    assert_eq!(case.result_bytes(second.receipt())?, first_bytes);
    assert_eq!(second.raw_inputs_digest(), first.raw_inputs_digest());
    assert_eq!(retained.recorded_compute_attempts(), 2);
    assert_eq!(case.fixture.provider.release_count, 1);
    drop(retained);
    let archived = case.archived_result("evaluation")?;
    assert_eq!(archived.attempts.len(), 2);
    assert_eq!(archived.attempt_id, first.attempt_id());
    assert_eq!(archived.measured_ns, first.compute_ns());
    assert_eq!(archived.origin, StoredInputOriginV2::FreshProvider);
    assert_eq!(archived.bytes, first_bytes);
    let mut retained = case.recover_v2(&runner, "evaluation")?;
    let before = case.read_snapshot(&retained)?;
    let historical = present(case.read_v2(&mut runner, &mut retained)?);
    assert_historical(&historical, &first, &retained);
    assert_eq!(case.read_snapshot(&retained)?, before);
    assert!(matches!(
        case.recompute_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Capacity)
    ));
    assert_eq!(case.read_snapshot(&retained)?, before);
    Ok(())
}

#[test]
fn later_acknowledged_unknown_attempt_keeps_old_result_as_historical_only() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("unknown-after-result-v2")?;
    let mut retained = case.create_v2(&runner, "evaluation")?;
    let first = case.start_v2(&mut runner, &mut retained)?;
    case.witness
        .commit_then_error_on
        .store(/*val*/ 6, Ordering::SeqCst);
    assert!(matches!(
        case.recompute_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Authority(
            DurableHoldoutError::Indeterminate
        ))
    ));
    let minimum = runner.holdout_anchor();
    drop(retained);
    drop(runner);
    let archived = case.archived_result("evaluation")?;
    assert_eq!(archived.attempts.len(), 2);
    assert_eq!(archived.attempts[1].finished, None);
    assert_eq!(archived.attempt_id, 1);
    let mut runner = case.reopen_runner("unknown-after-result-v2", minimum)?;
    let mut retained = case.recover_v2(&runner, "evaluation")?;
    let before = case.read_snapshot(&retained)?;
    let historical = present(case.read_v2(&mut runner, &mut retained)?);
    assert_historical(&historical, &first, &retained);
    assert_eq!(retained.recorded_compute_attempts(), 2);
    assert_eq!(retained.unknown_compute_attempts(), 1);
    assert!(retained.latest_compute_unfinished());
    assert_eq!(case.read_snapshot(&retained)?, before);
    Ok(())
}

#[test]
fn phases_without_a_complete_result_read_none_without_new_work() -> TestResult {
    #[derive(Clone, Copy)]
    enum Phase {
        Prepared,
        Inputs,
        Begin,
        Failure,
    }
    for phase in [Phase::Prepared, Phase::Inputs, Phase::Begin, Phase::Failure] {
        let mut case = Case::new()?;
        case.policy.limits.max_recorded_compute_attempts = 1;
        if matches!(phase, Phase::Failure) {
            match &mut case.fixture.provider.inputs {
                Some(inputs) => inputs.training.clear(),
                None => panic!("original fixture inputs"),
            }
        }
        let mut runner = case.runner("no-result-v2")?;
        let mut retained = case.create_v2(&runner, "evaluation")?;
        match phase {
            Phase::Prepared => {}
            Phase::Inputs | Phase::Begin => {
                let sequence = if matches!(phase, Phase::Inputs) { 3 } else { 4 };
                case.witness
                    .commit_then_error_on
                    .store(sequence, Ordering::SeqCst);
                assert!(matches!(
                    case.start_v2(&mut runner, &mut retained),
                    Err(ProductInputRetentionErrorV1::Authority(
                        DurableHoldoutError::Indeterminate
                    ))
                ));
            }
            Phase::Failure => assert!(matches!(
                case.start_v2(&mut runner, &mut retained),
                Err(ProductInputRetentionErrorV1::Evaluation(_))
            )),
        }
        let minimum = runner.holdout_anchor();
        drop(retained);
        drop(runner);
        let mut runner = case.reopen_runner("no-result-v2", minimum)?;
        let mut retained = case.recover_v2(&runner, "evaluation")?;
        let before = case.read_snapshot(&retained)?;
        assert_eq!(case.read_v2(&mut runner, &mut retained)?, None);
        assert_eq!(
            retained.recorded_compute_attempts(),
            u32::from(matches!(phase, Phase::Begin | Phase::Failure))
        );
        assert_eq!(
            retained.unknown_compute_attempts(),
            usize::from(matches!(phase, Phase::Begin))
        );
        assert_eq!(case.read_snapshot(&retained)?, before);
    }
    Ok(())
}
