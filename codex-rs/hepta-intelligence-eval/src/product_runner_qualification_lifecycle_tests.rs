//! Actual E3 File source -> original signed qualifier -> local E4 publication.
//! All keys, windows and authorities are explicitly authored test fixtures.

use super::*;
use pretty_assertions::assert_eq;

use crate::product_runner::qualification_codec;
use crate::product_runner::qualification_codec::QualificationCodecLimitsV1;
use crate::product_runner::qualification_codec::StoredQualificationCapsuleV1;
use crate::product_runner::qualification_codec::StoredQualificationRequestV1;
use crate::product_runner::qualification_codec::StoredQualificationTimingV1;

#[path = "product_runner_qualification_lifecycle_fixture.rs"]
mod publication_support;
use publication_support::*;

#[path = "product_runner_qualification_lifecycle_signing.rs"]
mod signing;
use signing::*;

#[path = "product_runner_qualification_lifecycle_validation_tests.rs"]
mod validation;

#[path = "product_runner_qualification_lifecycle_history_tests.rs"]
mod history;



#[test]
fn real_file_publication_matches_whole_original_qualification_and_cold_history() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-fresh")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(
        publication_case
            .read(&case, &mut runner, &mut evaluation, &mut publication)?
            .is_none()
    );
    assert!(
        runner
            .revalidate_retained_qualification_v1(
                &mut source(&case, &mut evaluation),
                &mut publication,
                ProductQualificationCurrentUseV1 {
                    verifier: &request.verifier,
                    now: 50,
                    clock_profile: publication_case.policy.clock_profile,
                    timing: ProductQualificationCurrentTimingV1::Qualification,
                },
            )?
            .is_none()
    );
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);

    let first = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    assert_eq!(
        first.delivery(),
        ProductQualificationDeliveryV1::NewPublication
    );
    assert_eq!(first.anchor(), publication.anchor());
    let mut sink = OriginalSink {
        publication: first.receipt().publication_digest,
        observed: Vec::new(),
    };
    let original = runner.qualify_and_persist(
        temporal.receipt(),
        &request.context,
        &request.evidence,
        request.timing(),
        &request.verifier,
        /*now*/ 50,
        &mut sink,
    )?;
    assert_eq!(first.receipt(), &original);
    assert_eq!(
        sink.observed,
        vec![(temporal.receipt().execution_digest, original.decision)]
    );
    assert_eq!(
        publication_case
            .witness
            .inner
            .anchor_cas_calls
            .load(Ordering::SeqCst),
        2
    );
    assert_eq!(case.fixture.provider.release_count, 1);

    for _ in 0..2 {
        let before = publication_case.snapshot(&case, &evaluation)?;
        let reads = publication_case
            .witness
            .inner
            .anchor_reads
            .load(Ordering::SeqCst);
        let historical = published(publication_case.read(
            &case,
            &mut runner,
            &mut evaluation,
            &mut publication,
        )?);
        assert_history(&historical, &first);
        assert_eq!(
            runner.revalidate_retained_qualification_v1(
                &mut source(&case, &mut evaluation),
                &mut publication,
                ProductQualificationCurrentUseV1 {
                    verifier: &request.verifier,
                    now: 50,
                    clock_profile: publication_case.policy.clock_profile,
                    timing: ProductQualificationCurrentTimingV1::Qualification,
                },
            )?,
            Some(first.receipt().decision.clone())
        );
        assert!(
            publication_case
                .witness
                .inner
                .anchor_reads
                .load(Ordering::SeqCst)
                > reads
        );
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    }
    let minimum = runner.holdout_anchor();
    drop(publication);
    drop(evaluation);
    drop(runner);
    let mut runner = case.reopen_runner("qualification-fresh", minimum)?;
    let mut evaluation = case.recover_v2(&runner, "evaluation")?;
    let mut publication = publication_case.recover(&case, &mut runner, &mut evaluation)?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert_history(
        &published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?),
        &first,
    );
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    Ok(())
}

#[test]
fn header_commit_then_error_recovers_only_the_acknowledged_empty_operation() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-header")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    publication_case
        .witness
        .inner
        .commit_then_error_on
        .store(/*val*/ 1, Ordering::SeqCst);
    assert!(matches!(
        publication_case.create(&case, &mut runner, &mut evaluation),
        Err(ProductInputRetentionErrorV1::Authority(
            DurableHoldoutError::Indeterminate
        ))
    ));
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(matches!(
        runner.create_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            ProductInputRetentionStorageV1 {
                file: case.files.open("publication")?,
                authority: publication_case.witness.clone()
            },
            publication_case.operation,
            publication_case.policy,
        ),
        Err(ProductInputRetentionErrorV1::AlreadyStarted)
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    let minimum = runner.holdout_anchor();
    drop(evaluation);
    drop(runner);
    let mut runner = case.reopen_runner("qualification-header", minimum)?;
    let mut evaluation = case.recover_v2(&runner, "evaluation")?;
    let mut publication = publication_case.recover(&case, &mut runner, &mut evaluation)?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(
        publication_case
            .read(&case, &mut runner, &mut evaluation, &mut publication)?
            .is_none()
    );
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    let first = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    assert_eq!(
        first.delivery(),
        ProductQualificationDeliveryV1::NewPublication
    );
    assert_eq!(first.qualified_at(), 50);
    assert_eq!(first.evidence(), &request.evidence);
    assert_eq!(case.fixture.provider.release_count, 1);
    assert_eq!(evaluation.recorded_compute_attempts(), 1);
    assert_eq!(
        publication_case
            .witness
            .inner
            .anchor_cas_calls
            .load(Ordering::SeqCst),
        2
    );
    Ok(())
}

#[test]
fn publication_commit_then_error_withholds_warm_success_but_cold_reads_full_receipt() -> TestResult
{
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-lost-ack")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    publication_case
        .witness
        .inner
        .commit_then_error_on
        .store(/*val*/ 2, Ordering::SeqCst);
    assert!(matches!(
        runner.publish_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            request.request(50),
        ),
        Err(ProductInputRetentionErrorV1::Authority(
            DurableHoldoutError::Indeterminate
        ))
    ));
    assert!(publication.is_indeterminate());
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(matches!(
        publication_case.read(&case, &mut runner, &mut evaluation, &mut publication),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert!(matches!(
        runner.publish_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            request.request(51),
        ),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert!(matches!(
        runner.revalidate_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            ProductQualificationCurrentUseV1 {
                verifier: &request.verifier,
                now: 50,
                clock_profile: publication_case.policy.clock_profile,
                timing: ProductQualificationCurrentTimingV1::Qualification,
            },
        ),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    let minimum = runner.holdout_anchor();
    let bytes = case.files.read("publication")?;
    drop(publication);
    drop(evaluation);
    drop(runner);
    let mut runner = case.reopen_runner("qualification-lost-ack", minimum)?;
    let mut evaluation = case.recover_v2(&runner, "evaluation")?;
    let mut publication = publication_case.recover(&case, &mut runner, &mut evaluation)?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    let historical =
        published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?);
    let mut sink = OriginalSink {
        publication: historical.receipt().publication_digest,
        observed: Vec::new(),
    };
    assert_eq!(
        historical.receipt(),
        &runner.qualify_and_persist(
            temporal.receipt(),
            &request.context,
            &request.evidence,
            request.timing(),
            &request.verifier,
            /*now*/ 50,
            &mut sink,
        )?
    );
    assert_eq!(
        historical.delivery(),
        ProductQualificationDeliveryV1::HistoricalReadback
    );
    assert_eq!(historical.evidence(), &request.evidence);
    assert_eq!(historical.qualified_at(), 50);
    assert_eq!(case.files.read("publication")?, bytes);
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    Ok(())
}

#[test]
fn definite_publication_cas_false_never_approves_or_truncates_valid_tail() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-rejected")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    publication_case
        .witness
        .reject_once
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        runner.publish_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            request.request(50),
        ),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(publication.is_indeterminate());
    assert!(matches!(
        publication_case.read(&case, &mut runner, &mut evaluation, &mut publication),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    let minimum = runner.holdout_anchor();
    let bytes = case.files.read("publication")?;
    drop(publication);
    drop(evaluation);
    drop(runner);
    let mut runner = case.reopen_runner("qualification-rejected", minimum)?;
    let mut evaluation = case.recover_v2(&runner, "evaluation")?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(matches!(
        publication_case.recover(&case, &mut runner, &mut evaluation),
        Err(ProductInputRetentionErrorV1::Rollback)
    ));
    assert_eq!(case.files.read("publication")?, bytes);
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    Ok(())
}

#[path = "product_runner_qualification_current_tests.rs"]
mod current_owner;

#[path = "product_runner_historical_fixture.rs"]
mod historical;
#[path = "product_runner_snips_compatibility_tests.rs"]
mod snips_compatibility;
#[path = "product_runner_support_compatibility_tests.rs"]
mod support_compatibility;
