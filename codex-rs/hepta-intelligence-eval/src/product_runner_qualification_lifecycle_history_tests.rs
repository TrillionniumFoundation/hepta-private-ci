//! Historical qualification is stable; current-use checks consume current policy.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn explicit_e3_recompute_keeps_publication_source_time_and_signatures_stable() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-recompute")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let first = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    let publication_bytes = case.files.read("publication")?;
    let second = case.recompute_v2(&mut runner, &mut evaluation)?;
    assert_eq!(
        second.delivery(),
        ProductEvaluationResultDeliveryV2::NewRecomputation
    );
    assert_eq!(second.receipt(), temporal.receipt());
    assert_eq!(second.attempt_id(), 2);
    assert_eq!(case.fixture.provider.release_count, 1);
    let before = publication_case.snapshot(&case, &evaluation)?;
    let historical =
        published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?);
    assert_history(&historical, &first);
    assert_eq!(historical.qualified_at(), 50);
    assert_eq!(historical.evidence(), &request.evidence);
    assert_eq!(case.files.read("publication")?, publication_bytes);
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    assert!(matches!(
        runner.publish_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            request.request(51),
        ),
        Err(ProductInputRetentionErrorV1::AlreadyStarted)
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);

    let minimum = runner.holdout_anchor();
    drop(publication);
    drop(evaluation);
    drop(runner);
    let mut runner = case.reopen_runner("qualification-recompute", minimum)?;
    let mut evaluation = case.recover_v2(&runner, "evaluation")?;
    let mut publication = publication_case.recover(&case, &mut runner, &mut evaluation)?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert_history(
        &published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?),
        &first,
    );
    assert_eq!(evaluation.recorded_compute_attempts(), 2);
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    Ok(())
}

#[test]
fn expired_signature_changed_trust_clock_and_scope_reject_current_use_but_preserve_history()
-> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-current")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let first = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    let changed_trust = request.changed_trust()?;
    assert_ne!(
        changed_trust.trust_digest(),
        request.verifier.trust_digest()
    );
    for current in [
        ProductQualificationCurrentUseV1 {
            verifier: &request.verifier,
            now: 91,
            clock_profile: publication_case.policy.clock_profile,
            timing: ProductQualificationCurrentTimingV1::Qualification,
        },
        ProductQualificationCurrentUseV1 {
            verifier: &changed_trust,
            now: 50,
            clock_profile: publication_case.policy.clock_profile,
            timing: ProductQualificationCurrentTimingV1::Qualification,
        },
        ProductQualificationCurrentUseV1 {
            verifier: &request.verifier,
            now: 50,
            clock_profile: digest("incompatible-clock"),
            timing: ProductQualificationCurrentTimingV1::Qualification,
        },
        ProductQualificationCurrentUseV1 {
            verifier: &request.verifier,
            now: 50,
            clock_profile: publication_case.policy.clock_profile,
            timing: ProductQualificationCurrentTimingV1::SystemLongitudinal {
                minimum_window_micros: 10,
            },
        },
    ] {
        let before = publication_case.snapshot(&case, &evaluation)?;
        assert!(
            runner
                .revalidate_retained_qualification_v1(
                    &mut source(&case, &mut evaluation),
                    &mut publication,
                    current,
                )
                .is_err()
        );
        assert!(!publication.is_indeterminate());
        let historical = published(publication_case.read(
            &case,
            &mut runner,
            &mut evaluation,
            &mut publication,
        )?);
        assert_history(&historical, &first);
        assert_eq!(historical.evidence(), &request.evidence);
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    }
    Ok(())
}

#[test]
fn longitudinal_revalidation_uses_the_current_minimum_not_the_stored_old_value() -> TestResult {
    let mut case = longitudinal_case()?;
    let mut runner = case.runner("qualification-longitudinal")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let first = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    assert_eq!(
        first.receipt().claim_scope,
        EvaluationClaimScopeV1::SystemLongitudinal
    );
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert_eq!(
        runner.revalidate_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            ProductQualificationCurrentUseV1 {
                verifier: &request.verifier,
                now: 50,
                clock_profile: publication_case.policy.clock_profile,
                timing: ProductQualificationCurrentTimingV1::SystemLongitudinal {
                    minimum_window_micros: 10
                },
            },
        )?,
        Some(first.receipt().decision.clone())
    );
    // Both windows exceed 11 units; the original signatures still bind 10.
    // Reusing the stored minimum instead of this current request would pass.
    assert!(
        runner
            .revalidate_retained_qualification_v1(
                &mut source(&case, &mut evaluation),
                &mut publication,
                ProductQualificationCurrentUseV1 {
                    verifier: &request.verifier,
                    now: 50,
                    clock_profile: publication_case.policy.clock_profile,
                    timing: ProductQualificationCurrentTimingV1::SystemLongitudinal {
                        minimum_window_micros: 11
                    },
                },
            )
            .is_err()
    );
    let historical =
        published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?);
    assert_history(&historical, &first);
    match historical.historical_timing() {
        ProductTimingEvidenceV1::SystemLongitudinal {
            timing,
            minimum_window_micros,
        } => {
            assert_eq!(minimum_window_micros, 10);
            let ProductTimingEvidenceV1::SystemLongitudinal {
                timing: original, ..
            } = request.timing()
            else {
                panic!("longitudinal fixture");
            };
            assert_eq!(timing, original);
        }
        ProductTimingEvidenceV1::Qualification => panic!("historical scope changed"),
    }
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    Ok(())
}
