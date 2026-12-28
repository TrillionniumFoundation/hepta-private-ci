use std::mem::size_of;

use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use pretty_assertions::assert_eq;

use super::tests::account;
use super::tests::fraction;
use super::tests::interval;
use super::tests::pair;
use super::*;

#[test]
fn maximum_signed_linear_coefficient_has_an_exact_boundary_optimum() {
    let input = interval(fraction(i128::MAX, 1), fraction(0, 1), 1);
    let mut attempt = EpisodeCompactQpV1::new(&account()).unwrap();
    let progress = attempt.solve(&input).unwrap();
    assert!(progress.complete());
    assert_eq!(
        progress.incumbent().unwrap().point().map(pair),
        [(1, 1), (0, 1), (0, 1), (0, 1)]
    );
    assert_eq!(pair(progress.upper().unwrap()), (i128::MAX, 1));
    assert_eq!(progress.incumbent().unwrap().subset_mask(), Some(2));
}

#[test]
fn minimum_signed_numerator_reduces_without_an_unchecked_signed_abs() {
    let input = interval(fraction(i128::MIN, 2), fraction(0, 1), 1);
    let mut attempt = EpisodeCompactQpV1::new(&account()).unwrap();
    let progress = attempt.solve(&input).unwrap();
    assert!(progress.complete());
    assert_eq!(pair(progress.incumbent().unwrap().value()), (0, 1));
    assert_eq!(pair(progress.coarse_upper().unwrap()), (1_i128 << 126, 1));
    assert_eq!(progress.metrics().maximum_observed_magnitude_bits, 128);
}

#[test]
fn unrepresentable_absolute_value_keeps_only_the_validated_lower() {
    let input = interval(fraction(i128::MIN, 1), fraction(0, 1), 1);
    let account = account();
    let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
    let error = attempt.solve(&input).unwrap_err();
    assert_eq!(error, CompactQpErrorV1::ArithmeticOverflow("negate"));
    let progress = attempt.progress();
    assert!(progress.compact_domain_verified());
    assert!(!progress.complete());
    assert!(!progress.in_flight());
    assert_eq!(pair(progress.incumbent().unwrap().value()), (0, 1));
    assert_eq!(progress.upper(), None);
    assert_eq!(progress.subsets().count(), 0);
    assert_eq!(
        account.snapshot().first_failure,
        Some(EpisodeWorkFailureV1::Arithmetic)
    );
    let retained = account.snapshot();
    assert_eq!(attempt.solve(&input).unwrap_err(), error);
    assert_eq!(account.snapshot(), retained);
}

#[test]
fn conservative_product_overflow_retains_completed_subset_prefix() {
    // d=2^126-1. The final upper-vertex solution is representable, but the
    // declared naive elimination first attempts d*(d-1), which is not i128.
    let d = (i128::MAX - 1) / 2;
    let input = interval(fraction(1, 1), fraction(1, d), 1);
    let account = account();
    let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
    assert_eq!(
        attempt.solve(&input).unwrap_err(),
        CompactQpErrorV1::ArithmeticOverflow("multiply")
    );
    let progress = attempt.progress();
    assert!(progress.compact_domain_verified());
    assert!(!progress.complete());
    assert_eq!(progress.current_subset(), Some(2));
    assert_eq!(progress.stage(), CompactQpStageV1::Kkt);
    assert_eq!(
        progress
            .subsets()
            .map(|r| (r.mask(), r.disposition()))
            .collect::<Vec<_>>(),
        vec![
            (0, CompactQpSubsetDispositionV1::InfeasiblePoint),
            (1, CompactQpSubsetDispositionV1::NegativeMultiplier)
        ]
    );
    assert_eq!(pair(progress.incumbent().unwrap().value()), (0, 1));
    assert_eq!(pair(progress.upper().unwrap()), (i128::MAX, i128::MAX - 1));
    assert_eq!(progress.metrics().maximum_preflight_magnitude_bits, 252);
    assert_eq!(progress.metrics().singular_returns, 0);
    assert_eq!(
        account.snapshot().spent_units,
        progress.metrics().charged_work_units
    );
}

#[test]
fn nonpositive_denominators_never_publish_domain_or_value_claims() {
    for denominator in [0, -1, i128::MIN] {
        let input = interval(fraction(1, denominator), fraction(0, 1), 1);
        let account = account();
        let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
        assert_eq!(
            attempt.solve(&input).unwrap_err(),
            CompactQpErrorV1::InvalidFraction
        );
        assert!(!attempt.progress().compact_domain_verified());
        assert_eq!(attempt.progress().incumbent(), None);
        assert_eq!(attempt.progress().upper(), None);
        assert!(account.snapshot().first_failure.is_some());
    }
}

#[test]
fn missing_and_false_box_evidence_are_distinct_and_do_not_imply_infeasibility() {
    let mut missing = interval(fraction(0, 1), fraction(0, 1), 1);
    missing.box_evidence = None;
    let mut attempt = EpisodeCompactQpV1::new(&account()).unwrap();
    assert_eq!(
        attempt.solve(&missing).unwrap_err(),
        CompactQpErrorV1::MissingBoxEvidence
    );
    assert_eq!(attempt.progress().incumbent(), None);

    let mut invalid = interval(fraction(0, 1), fraction(0, 1), 1);
    invalid.box_evidence.as_mut().unwrap().upper_combinations[0][1] = fraction(0, 1);
    let mut attempt = EpisodeCompactQpV1::new(&account()).unwrap();
    assert_eq!(
        attempt.solve(&invalid).unwrap_err(),
        CompactQpErrorV1::InvalidBoxEvidence
    );
    assert_eq!(attempt.progress().incumbent(), None);
    assert_eq!(attempt.progress().upper(), None);
}

#[test]
fn construction_budget_failure_is_absorbing_before_retention_initialization() {
    let (control, _) = WorkControlV1::new(10_000, 1).unwrap();
    let account = EpisodeWorkAccountV1::new(control);
    let error = EpisodeWorkFailureV1::Control(WorkControlError::OperationBudgetExceeded);
    assert_eq!(
        EpisodeCompactQpV1::new(&account).unwrap_err(),
        CompactQpErrorV1::Work(error)
    );
    let retained = account.snapshot();
    assert_eq!(retained.spent_units, 1);
    assert_eq!(retained.issued_counters, 1);
    assert_eq!(
        retained.first_rejected_units,
        Some(size_of::<EpisodeCompactQpV1>() as u64)
    );
    assert_eq!(
        EpisodeCompactQpV1::new(&account).unwrap_err(),
        CompactQpErrorV1::Work(error)
    );
    assert_eq!(account.snapshot(), retained);
}

#[test]
fn budget_and_cancellation_reject_before_input_copy() {
    let cap =
        u64::try_from(size_of::<EpisodeCompactQpV1>() + size_of::<CompactQpInputV1>()).unwrap();
    let (control, _) = WorkControlV1::new(10_000, cap).unwrap();
    let account = EpisodeWorkAccountV1::new(control);
    let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
    let before = account.snapshot().spent_units;
    let input = interval(fraction(0, 1), fraction(0, 1), 1);
    assert_eq!(
        attempt.solve(&input).unwrap_err(),
        CompactQpErrorV1::Work(EpisodeWorkFailureV1::Control(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    assert_eq!(attempt.progress().input(), None);
    assert_eq!(attempt.progress().incumbent(), None);
    assert_eq!(attempt.progress().upper(), None);
    assert_eq!(account.snapshot().spent_units, before);
    assert_eq!(attempt.progress().metrics().charged_work_units, before);

    let (control, cancel) = WorkControlV1::new(10_000, 200_000_000).unwrap();
    let account = EpisodeWorkAccountV1::new(control);
    let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
    let before = account.snapshot().spent_units;
    cancel.cancel();
    assert_eq!(
        attempt.solve(&input).unwrap_err(),
        CompactQpErrorV1::Work(EpisodeWorkFailureV1::Control(WorkControlError::Cancelled))
    );
    assert_eq!(attempt.progress().input(), None);
    assert_eq!(account.snapshot().spent_units, before);
    assert_eq!(attempt.progress().metrics().charged_work_units, before);
}

#[test]
fn independent_attempts_charge_the_same_episode_and_cannot_replay() {
    let input = interval(fraction(-1, 1), fraction(-2, 1), 1);
    let account = account();
    let mut first = EpisodeCompactQpV1::new(&account).unwrap();
    let mut second = EpisodeCompactQpV1::new(&account).unwrap();
    first.solve(&input).unwrap();
    second.solve(&input).unwrap();
    let total = first
        .progress()
        .metrics()
        .charged_work_units
        .checked_add(second.progress().metrics().charged_work_units)
        .unwrap();
    assert_eq!(account.snapshot().spent_units, total);
    assert_eq!(account.snapshot().issued_counters, 2);
    let before = account.snapshot();
    assert_eq!(
        first.solve(&input).unwrap_err(),
        CompactQpErrorV1::AlreadyUsed
    );
    assert_eq!(account.snapshot(), before);
    assert!(first.progress().complete());
    let mut detached = first.progress().metrics();
    detached.charged_work_units = 0;
    assert_eq!(detached.charged_work_units, 0);
    assert_eq!(account.snapshot(), before);
}

#[test]
fn private_engine_caught_unwind_retains_work_and_first_global_failure() {
    // This uses the production Engine::new and actual private charge/Drop path.
    // It is a private lifecycle injection, not a claimed public solver callback.
    for prior in [
        None,
        Some(EpisodeWorkFailureV1::Consumer("earlier_qp_scope")),
    ] {
        let account = account();
        let mut attempt = EpisodeCompactQpV1::new(&account).unwrap();
        let before = account.snapshot().spent_units;
        let unwind = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let mut engine = Engine::new(&mut attempt);
            engine.structure(11).unwrap();
            if let Some(failure) = prior {
                account.reject(failure);
            }
            panic!("fixed private compact QP lifecycle injection");
        }));
        assert!(unwind.is_err());
        let progress = attempt.progress();
        assert!(progress.started());
        assert!(!progress.in_flight());
        assert!(!progress.complete());
        assert_eq!(progress.first_error(), Some(CompactQpErrorV1::Unwound));
        assert_eq!(progress.input(), None);
        assert_eq!(progress.incumbent(), None);
        assert_eq!(progress.upper(), None);
        assert_eq!(progress.metrics().charged_work_units, before + 11);
        let retained = account.snapshot();
        assert_eq!(retained.spent_units, before + 11);
        assert_eq!(
            retained.first_failure,
            Some(prior.unwrap_or(EpisodeWorkFailureV1::Consumer("compact_qp_unwound")))
        );
        let input = interval(fraction(0, 1), fraction(0, 1), 1);
        assert_eq!(
            attempt.solve(&input).unwrap_err(),
            CompactQpErrorV1::Unwound
        );
        assert_eq!(account.snapshot(), retained);
    }
}
