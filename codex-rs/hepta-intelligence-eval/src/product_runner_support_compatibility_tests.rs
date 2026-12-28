//! Actual SNIPS-Q64-v2 bytes and strict-support current entry points; no re-sealing.

use super::historical::HistoryCase;
use super::historical::HistoryEvaluation;
use super::historical::HistoryPublicationCase;
use super::historical::archive_codec;
use super::historical::published_history;
use super::*;
use crate::HistoricalProductNumericProfileV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[path = "product_runner_support_v2_fixture.rs"]
mod history_v2;

fn binding<T>(result: RetentionResult<T>, expected: &'static str) {
    match result {
        Err(ProductInputRetentionErrorV1::Binding(actual)) => assert_eq!(actual, expected),
        Err(other) => panic!("unexpected rejection: {other:?}"),
        Ok(_) => panic!("legacy work was accepted"),
    }
}

fn current_qualification_source_rejected<T>(result: RetentionResult<T>) {
    assert!(matches!(
        result,
        Err(ProductInputRetentionErrorV1::Binding(
            "missing result authority anchor"
        ))
    ));
}

#[test]
fn actual_snips_v2_e2_recovers_diagnostics_but_cannot_release_or_recompute() -> TestResult {
    let (case, mut runner) = history_v2::restore(&history_v2::E2)?;
    binding(
        case.recover(&runner, "inputs"),
        "missing input authority anchor",
    );
    binding(
        case.recover_history_inputs(&runner, HistoricalProductNumericProfileV1::LegacySnipsV1),
        "missing input authority anchor",
    );
    let retained =
        case.recover_history_inputs(&runner, HistoricalProductNumericProfileV1::SnipsQ64V2)?;
    assert_eq!(retained.recorded_compute_attempts(), 1);
    assert!(retained.raw_inputs_digest().is_some());
    let before = case.storage_snapshot()?;
    let mut provider = history_v2::UntouchedProvider::default();
    binding(
        case.current_input_start(&mut runner, &mut provider),
        "missing input authority anchor",
    );
    binding(
        case.current_input_recompute(&mut runner),
        "missing input authority anchor",
    );
    assert_eq!((provider.manifest_calls, provider.release_calls), (0, 0));
    assert_eq!(case.storage_snapshot()?, before);
    Ok(())
}

#[test]
fn actual_snips_v2_e3_returns_exact_old_result_without_new_work() -> TestResult {
    for (saved, has_result) in [
        (&history_v2::COMPLETE, true),
        (&history_v2::NO_RESULT, false),
    ] {
        let (case, mut runner) = history_v2::restore(saved)?;
        binding(
            case.recover_v2(&runner, "evaluation"),
            "missing result authority anchor",
        );
        binding(
            case.recover_history_v2(&runner, HistoricalProductNumericProfileV1::LegacySnipsV1),
            "missing result authority anchor",
        );
        let mut retained = history_v2::snips_q64_evaluation(&case, &runner)?;
        let before = case.read_snapshot(&retained)?;
        let historical = case.read_v2(&mut runner, &mut retained)?;
        if has_result {
            let historical = historical.expect("actual original complete result");
            let expected = archive_codec::decode_result(
                history_v2::RESULT,
                ResultCodecLimitsV1 {
                    max_bytes: RESULT_BYTES,
                    metrics: 128,
                    evaluation_rows: 128,
                    snapshot_ids: 16,
                    future_window_ids: 16,
                },
            )?;
            assert_eq!(historical.receipt(), &expected);
            assert_eq!(case.result_bytes(historical.receipt())?, history_v2::RESULT);
            assert_eq!(historical.original_bytes(), history_v2::RESULT);
            assert_eq!(
                historical.receipt().candidate.estimate.point.snips,
                FixedQ32::from_raw(1 << 31)
            );
            assert_eq!(
                historical
                    .receipt()
                    .candidate
                    .estimate
                    .point
                    .effective_sample_size,
                FixedQ32::from_raw(2_i64 << 32)
            );
            assert_eq!(
                historical.receipt().numeric_profile()?,
                HistoricalProductNumericProfileV1::SnipsQ64V2
            );
            assert_eq!(
                historical.delivery(),
                ProductEvaluationResultDeliveryV2::HistoricalReadback
            );
            let mut fields = history_v2::Bytes::domain(history_v2::METADATA, b"HPTRMD01");
            assert_eq!(historical.attempt_id(), u32::from_le_bytes(fields.take()));
            assert_eq!(fields.take::<1>(), [0]);
            assert_eq!(
                historical.input_origin(),
                ProductEvaluationInputOriginV1::FreshProvider
            );
            assert_eq!(historical.compute_ns(), u64::from_le_bytes(fields.take()));
            assert_eq!(
                historical.raw_inputs_digest(),
                Digest32::from_array(fields.take())
            );
            assert_eq!(
                historical.anchor().sequence,
                u64::from_le_bytes(fields.take())
            );
            assert_eq!(
                historical.anchor().head,
                Digest32::from_array(fields.take())
            );
            fields.end();
        } else {
            assert!(historical.is_none());
        }
        let mut provider = history_v2::UntouchedProvider::default();
        binding(
            case.current_result_start(&mut runner, &mut provider),
            "missing result authority anchor",
        );
        binding(
            case.current_result_recompute(&mut runner),
            "missing result authority anchor",
        );
        assert_eq!((provider.manifest_calls, provider.release_calls), (0, 0));
        assert_eq!(case.read_snapshot(&retained)?, before);
    }
    Ok(())
}

#[test]
fn snips_v2_qualification_is_readonly_and_strict_support_current_completes() -> TestResult {
    let (case, mut runner) = history_v2::restore(&history_v2::COMPLETE)?;
    let mut evaluation = history_v2::snips_q64_evaluation(&case, &runner)?;
    let temporal = case
        .read_v2(&mut runner, &mut evaluation)?
        .expect("old result");
    assert_eq!(temporal.original_bytes(), history_v2::RESULT);
    let publication_case = history_v2::publication_case();
    let mut publication = publication_case.recover(&case, &mut runner, &mut evaluation)?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    let historical = published_history(publication_case.read(
        &case,
        &mut runner,
        &mut evaluation,
        &mut publication,
    )?);
    let expected = archive_codec::decode_capsule(
        history_v2::CAPSULE,
        /*max_bytes*/ RESULT_BYTES,
        /*retention_digests*/ 4,
        /*snapshot_ids*/ 16,
    )?;
    assert_eq!(historical.receipt(), &expected.receipt);
    assert_eq!(historical.original_bytes(), history_v2::CAPSULE);
    assert_eq!(historical.evidence(), &expected.request.evidence);
    assert_eq!(historical.qualified_at(), expected.request.qualified_at);
    assert_eq!(
        historical.context().generator,
        expected.request.context.generator
    );
    assert_eq!(
        historical.context().evaluator,
        expected.request.context.evaluator
    );
    assert_eq!(
        historical.context().retention_receipt_digests,
        expected.request.context.retention_receipt_digests
    );
    assert_eq!(
        historical.context().unlearning_receipt_digest,
        expected.request.context.unlearning_receipt_digest
    );
    assert_eq!(
        historical.delivery(),
        ProductQualificationDeliveryV1::HistoricalReadback
    );
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);

    let mut fresh = history_v2::tiny_current_case()?;
    let mut current_runner = fresh.runner("snips-current")?;
    let mut current_evaluation = fresh.create_v2(&current_runner, "evaluation")?;
    let current = fresh.start_v2(&mut current_runner, &mut current_evaluation)?;
    assert_eq!(
        current.receipt().candidate.estimate.point.snips,
        FixedQ32::from_raw(1 << 31)
    );
    // The current strict owner now binds the complete cohort plan; it does
    // not expose the old receipt-only numeric-profile discriminator.
    assert_eq!(current.receipt().product_plan, fresh.frozen);
    assert_ne!(
        current.receipt().product_plan.cohort_receipt_seal,
        Digest32::ZERO
    );
    let request = RequestCase::new(&fresh, &current_runner, current.receipt())?;
    let fresh_publication = PublicationCase::new("current-publication");
    let mut current_publication =
        fresh_publication.create(&fresh, &mut current_runner, &mut current_evaluation)?;
    let qualified = current_runner.publish_retained_qualification_v1(
        &mut source(&fresh, &mut current_evaluation),
        &mut current_publication,
        request.request(50),
    )?;
    assert_eq!(
        current_runner.revalidate_retained_qualification_v1(
            &mut source(&fresh, &mut current_evaluation),
            &mut current_publication,
            ProductQualificationCurrentUseV1 {
                verifier: &request.verifier,
                now: 50,
                clock_profile: fresh_publication.policy.clock_profile,
                timing: ProductQualificationCurrentTimingV1::Qualification,
            },
        )?,
        Some(qualified.receipt().decision.clone())
    );
    assert_eq!(
        fresh
            .recompute_v2(&mut current_runner, &mut current_evaluation)?
            .receipt(),
        current.receipt()
    );
    assert_eq!(fresh.fixture.provider.release_count, 1);

    binding(
        case.current_bundle(&mut runner, &historical),
        "missing result authority anchor",
    );
    let mut sink = Sink::default();
    binding(
        case.current_qualify(&mut runner, &historical, &request, &mut sink),
        "missing result authority anchor",
    );
    assert!(sink.persisted.is_empty());
    // Historical qualification receipts have a separate public type. The
    // compile-fail API regression covers their rejection by the current
    // revalidation entry; no conversion or replacement seal is provided.
    current_qualification_source_rejected(publication_case.current_revalidate(
        &case,
        &mut runner,
        &request,
    ));
    current_qualification_source_rejected(publication_case.current_publish(
        &case,
        &mut runner,
        &request,
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);

    let file = case.files.create("new-publication-must-stay-empty")?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    let new_witness = PublicationWitness::default();
    current_qualification_source_rejected(publication_case.current_create(
        &case,
        &mut runner,
        ProductInputRetentionStorageV1 {
            file,
            authority: new_witness.clone(),
        },
    ));
    assert_eq!(new_witness.inner.anchor_cas_calls.load(Ordering::SeqCst), 0);
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    Ok(())
}

#[test]
fn fresh_strict_support_refuses_the_captured_v2_quantization_false_support() -> TestResult {
    let mut case = history_v2::quantized_support_case()?;
    let mut runner = case.runner("strict-support-rejects-actual-v2-data")?;
    let mut retained = case.create_v2(&runner, "evaluation")?;
    assert!(matches!(
        case.start_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Evaluation(
            ProductEvaluationError::Temporal(TemporalEvaluationError::Confidence(
                crate::ClusterConfidenceError::Ope(crate::OpeError::InsufficientSupport)
            ))
        ))
    ));
    assert_eq!(case.fixture.provider.release_count, 1);
    assert_eq!(retained.recorded_compute_attempts(), 1);
    assert_eq!(retained.unknown_compute_attempts(), 0);
    assert!(retained.raw_inputs_digest().is_some());
    let before = case.read_snapshot(&retained)?;
    assert!(case.read_v2(&mut runner, &mut retained)?.is_none());
    assert_eq!(case.read_snapshot(&retained)?, before);
    Ok(())
}
