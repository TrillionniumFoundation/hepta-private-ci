use super::fixture::*;
use super::*;
use pretty_assertions::assert_eq;

use std::fs;

#[test]
fn r01_fresh_actual_runner_chain() {
    let case = Case::new("r01-fresh");
    let mut session = Session::fresh(&case, Mode::Return);
    let receipt = session.evaluate().expect("fresh actual runner");
    let original = session
        .original
        .read_original()
        .expect("retained actual response");
    assert_eq!(receipt.original, original.identity);
    assert_eq!(
        receipt.disposition,
        crate::ProductOriginalResultDispositionV1::Recorded
    );
    assert_eq!(receipt.temporal.holdout.sequence, 1);
    assert_eq!(session.runner.holdout_anchor().record_count, 1);
    let risk = session
        .runner
        .holdout
        .store_mut()
        .risk_anchor()
        .expect("actual risk")
        .expect("record");
    assert_eq!(
        (risk.spent_alpha_ppm, risk.remaining_alpha_ppm),
        (50_000, 50_000)
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
    assert!(!receipt.authority.grants_any());
    assert!(!receipt.original.authority.grants_any());
    assert!(!receipt.temporal.authority.grants_any());
    write_retained(
        &case.file("actual-receipt.txt"),
        format!("{receipt:?}\n{risk:?}\n").as_bytes(),
    );
}

#[test]
fn r02_cold_original_after_later_journal_append() {
    let case = Case::new("r02-cold");
    let mut session = Session::fresh(&case, Mode::Return);
    let first = session.evaluate().expect("original evaluation");
    let minimum = session.original.anchor().expect("retain original anchor");
    let bytes = fs::read(case.file("original.bin")).expect("original bytes");
    let mut later = fixture();
    later.cross_fold.plan_id = id("later-independent-plan");
    later.cross_fold.final_holdout_window_id = id("later-window");
    later.cross_fold.folds[0].holdout_windows = vec![id("later-window")];
    later.cross_fold.final_holdout_digest = digest("later-manifest");
    let later = freeze(&later);
    session
        .runner
        .holdout
        .consume(&later.frozen_plan)
        .expect("actual unrelated second append");
    assert_eq!(session.runner.holdout_anchor().record_count, 2);
    drop(session);
    let mut cold = Session::recover(&case, Some(minimum), /*generation*/ 2);
    let recovered = cold.evaluate().expect("cold original comparison");
    assert_eq!(recovered.temporal, first.temporal);
    assert_eq!(recovered.original, first.original);
    assert_eq!(
        recovered.disposition,
        crate::ProductOriginalResultDispositionV1::Recovered
    );
    assert_eq!(
        fs::read(case.file("original.bin")).expect("same file bytes"),
        bytes
    );
    let risk = cold
        .runner
        .holdout
        .store_mut()
        .risk_anchor()
        .expect("risk")
        .expect("record");
    assert_eq!(
        (risk.holdout.record_count, risk.spent_alpha_ppm),
        (2, 100_000)
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
    write_retained(
        &case.file("cold-receipt.txt"),
        format!("{recovered:?}\n{risk:?}\n").as_bytes(),
    );
}

#[test]
fn r07_provider_error_never_reopens_claim() {
    for (name, error) in [
        ("rejected", ProductProviderErrorV1::Rejected),
        ("unavailable", ProductProviderErrorV1::Unavailable),
        ("indeterminate", ProductProviderErrorV1::Indeterminate),
    ] {
        let case = Case::new(&format!("r07-{name}"));
        let mut session = Session::fresh(&case, Mode::Error(error));
        let failure = session
            .evaluate()
            .expect_err("provider failure after claim");
        assert!(
            matches!(failure, crate::ProductRecoverableEvaluationErrorV1::Product(
            ProductEvaluationError::Provider(actual)) if actual == error)
        );
        write_retained(
            &case.file("provider-error.txt"),
            format!("{failure:?}\n").as_bytes(),
        );
        assert!(matches!(
            session.original.read_original(),
            Err(crate::ProductOriginalResultErrorV1::Pending)
        ));
        drop(session);
        let mut cold = Session::recover(&case, None, /*generation*/ 1);
        let pending = cold.evaluate().expect_err("no original result");
        assert!(matches!(
            pending,
            crate::ProductRecoverableEvaluationErrorV1::Original(
                crate::ProductOriginalResultErrorV1::Pending
            )
        ));
        assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
        write_retained(
            &case.file("pending-after-recovery.txt"),
            format!("{pending:?}\n").as_bytes(),
        );
    }
}

#[test]
fn r08_invalid_original_response_is_retained() {
    let case = Case::new("r08-invalid");
    let mut session = Session::fresh(&case, Mode::Return);
    let inputs = session.provider.inputs.as_mut().expect("fixture inputs");
    inputs.targets[0].principal_lineage = id("wrong-original-principal");
    let expected =
        crate::original_inputs_codec::encode(inputs).expect("representable invalid original");
    let failure = session.evaluate().expect_err("semantic cohort rejection");
    let raw = session
        .original
        .read_original()
        .expect("invalid original still retained");
    assert_eq!(
        crate::original_inputs_codec::encode(&raw.inputs).expect("same original codec"),
        expected
    );
    let failure_text = format!("{failure:?}");
    write_retained(&case.file("original-error.txt"), failure_text.as_bytes());
    let identity = raw.identity;
    drop(session);
    let mut cold = Session::recover(&case, None, /*generation*/ 1);
    let again = cold
        .evaluate()
        .expect_err("same invalid response, forbidden provider");
    assert_eq!(format!("{again:?}"), failure_text);
    assert_eq!(
        cold.original
            .read_original()
            .expect("same retained")
            .identity,
        identity
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
}

#[test]
fn r10_full_actual_binding_and_poison() {
    let case = Case::new("r10-binding");
    let mut session = Session::fresh(&case, Mode::Forbidden);
    let mut candidate = session.fixture.candidate_plan.clone();
    candidate.fold.training_watermark -= 1; // Copied digest cannot hide the changed object.
    assert!(
        session
            .runner
            .evaluate_temporal_comparison_recoverable_v1(
                &session.plan,
                &candidate,
                &session.fixture.baseline_plan,
                &session.policy,
                &mut session.original,
                &mut session.provider
            )
            .is_err()
    );
    let mut changed = session.plan.clone();
    changed.frozen_plan.candidate_id = id("copied-digest-other-candidate");
    assert!(
        session
            .runner
            .original_result_binding_v1(
                &changed,
                &session.fixture.candidate_plan,
                &session.fixture.baseline_plan,
                &session.policy
            )
            .is_err()
    );
    changed = session.plan.clone();
    changed.metric_sources[0].source = ProductMetricSourceV1::Ips;
    assert!(
        session
            .runner
            .original_result_binding_v1(
                &changed,
                &session.fixture.candidate_plan,
                &session.fixture.baseline_plan,
                &session.policy
            )
            .is_err()
    );
    changed = session.plan.clone();
    changed.metric_roles[0].role = MetricRoleV2::AbsoluteConstraint;
    assert!(
        session
            .runner
            .original_result_binding_v1(
                &changed,
                &session.fixture.candidate_plan,
                &session.fixture.baseline_plan,
                &session.policy
            )
            .is_err()
    );
    let wrong_policy = crate::ProductOriginalResultPolicyV1::new(
        id("different-provider"),
        digest("policy"),
        digest("adapter"),
    )
    .expect("different declaration");
    assert!(
        session
            .runner
            .evaluate_temporal_comparison_recoverable_v1(
                &session.plan,
                &session.fixture.candidate_plan,
                &session.fixture.baseline_plan,
                &wrong_policy,
                &mut session.original,
                &mut session.provider
            )
            .is_err()
    );
    let other_case = Case::new("r10-other-namespace");
    let mut other = Session::fresh(&other_case, Mode::Forbidden);
    assert!(
        other
            .runner
            .evaluate_temporal_comparison_recoverable_v1(
                &session.plan,
                &session.fixture.candidate_plan,
                &session.fixture.baseline_plan,
                &session.policy,
                &mut session.original,
                &mut other.provider
            )
            .is_err()
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (0, 0));
    assert_eq!(session.runner.holdout_anchor().record_count, 0);
    // Deliberately violate the cooperative file contract; the real length check
    // must poison this owner, not accept its old cached state.
    use std::io::Write;
    let mut file = std::fs::OpenOptions::new()
        .append(true)
        .open(case.file("holdout.bin"))
        .expect("mutant");
    file.write_all(b"X").expect("actual corruption");
    file.sync_all().expect("sync mutant");
    let first = session.evaluate().expect_err("physical-length uncertainty");
    let second = session.evaluate().expect_err("poisoned owner");
    assert!(session.runner.holdout.is_poisoned());
    write_retained(
        &case.file("poison-refusals.txt"),
        format!("{first:?}\n{second:?}\n").as_bytes(),
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (0, 0));
}

#[test]
fn r12_budgeted_noop_rejection_is_unchanged() {
    let case = Case::new("r12-risk");
    let mut session = Session::fresh(&case, Mode::Return);
    let first = session.evaluate().expect("initial result");
    let before = session
        .runner
        .holdout
        .store_mut()
        .risk_anchor()
        .expect("before");
    let rejected = session.runner.holdout.consume(&session.plan.frozen_plan);
    assert!(matches!(rejected, Err(FencedHoldoutError::Rejected)));
    session.provider.mode = Mode::Forbidden;
    let recovered = session.evaluate().expect("readonly consumed lookup");
    let after = session
        .runner
        .holdout
        .store_mut()
        .risk_anchor()
        .expect("after");
    assert_eq!(before, after);
    assert_eq!(recovered.temporal, first.temporal);
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
    write_retained(
        &case.file("risk-before-after.txt"),
        format!("{before:?}\n{after:?}\n{rejected:?}\n").as_bytes(),
    );
}
