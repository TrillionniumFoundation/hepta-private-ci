//! Source, operation, file and signature gates through actual public runner APIs.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn time_signature_and_policy_changes_do_not_rename_an_existing_operation() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-repeat")?;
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
    let before = publication_case.snapshot(&case, &evaluation)?;
    let mut changed = request.evidence.clone();
    changed.generator_plan.signature[0] ^= 1;
    for next in [
        request.request(51),
        ProductQualificationPublicationRequestV1 {
            evidence: &changed,
            ..request.request(91)
        },
    ] {
        assert!(matches!(
            runner.publish_retained_qualification_v1(
                &mut source(&case, &mut evaluation),
                &mut publication,
                next,
            ),
            Err(ProductInputRetentionErrorV1::AlreadyStarted)
        ));
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    }
    for policy in [
        ProductQualificationPublicationPolicyV1 {
            max_record_bytes: 1024 * 1024 - 1,
            ..publication_case.policy
        },
        ProductQualificationPublicationPolicyV1 {
            clock_profile: digest("different-clock"),
            ..publication_case.policy
        },
        ProductQualificationPublicationPolicyV1 {
            retention_receipt_digests: 3,
            ..publication_case.policy
        },
        ProductQualificationPublicationPolicyV1 {
            snapshot_ids: 15,
            ..publication_case.policy
        },
    ] {
        assert!(matches!(
            runner.create_retained_qualification_v1(
                &mut source(&case, &mut evaluation),
                ProductInputRetentionStorageV1 {
                    file: case.files.open("publication")?,
                    authority: publication_case.witness.clone()
                },
                publication_case.operation,
                policy,
            ),
            Err(ProductInputRetentionErrorV1::AlreadyStarted)
        ));
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    }
    assert_history(
        &published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?),
        &first,
    );
    drop(publication);
    let mut wrong_policy = publication_case.clone();
    wrong_policy.policy.max_record_bytes -= 1;
    assert!(matches!(
        wrong_policy.recover(&case, &mut runner, &mut evaluation),
        Err(ProductInputRetentionErrorV1::Binding("input journal"))
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    let mut publication = publication_case.recover(&case, &mut runner, &mut evaluation)?;
    assert_history(
        &published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?),
        &first,
    );
    Ok(())
}

#[test]
fn full_product_and_temporal_plan_changes_refuse_before_publication_mutation() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-plans")?;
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
    for changed in 0..3 {
        let mut product = case.frozen.clone();
        let mut candidate = case.fixture.candidate_plan.clone();
        let mut baseline = case.fixture.baseline_plan.clone();
        match changed {
            0 => product.base_estimand_digest = digest("different-complete-plan"),
            1 => {
                candidate.evaluation_id = id("different-candidate");
                candidate.plan_digest = candidate.canonical_digest()?;
            }
            _ => {
                baseline.ope.outcome_watermark += 1;
                baseline.plan_digest = baseline.canonical_digest()?;
            }
        }
        let before = publication_case.snapshot(&case, &evaluation)?;
        assert!(
            runner
                .read_retained_qualification_v1(
                    &mut ProductQualificationSourceV1 {
                        product_plan: &product,
                        candidate_plan: &candidate,
                        baseline_plan: &baseline,
                        retained_evaluation: &mut evaluation,
                    },
                    &mut publication,
                )
                .is_err()
        );
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
        assert_history(
            &published(publication_case.read(
                &case,
                &mut runner,
                &mut evaluation,
                &mut publication,
            )?),
            &first,
        );
        assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    }
    let mut other_namespace = case.runner("different-qualification-source-namespace")?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(matches!(
        publication_case.read(
            &case,
            &mut other_namespace,
            &mut evaluation,
            &mut publication
        ),
        Err(ProductInputRetentionErrorV1::Binding(_))
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    assert_history(
        &published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?),
        &first,
    );
    Ok(())
}

#[test]
fn genuine_e3_sources_with_equal_execution_but_different_raw_bytes_do_not_substitute() -> TestResult
{
    let mut original = Case::new()?;
    let mut changed = Case::new()?;
    let inputs = changed
        .fixture
        .provider
        .inputs
        .as_mut()
        .expect("original fixture inputs");
    inputs.candidate_observations[0].actions[0].predicted_outcome = FixedQ32::from_raw(i64::MIN);
    inputs.baseline_observations[0].outcome_model_evidence = digest("different-unused-model");
    // Two isolated File fixtures deliberately share this authored namespace so
    // this control reaches the complete source-byte check, not merely key mismatch.
    let mut a = original.runner("qualification-source")?;
    let mut b = changed.runner("qualification-source")?;
    let mut ea = original.create_v2(&a, "evaluation")?;
    let mut eb = changed.create_v2(&b, "evaluation")?;
    let ta = original.start_v2(&mut a, &mut ea)?;
    let tb = changed.start_v2(&mut b, &mut eb)?;
    assert_eq!(ta.receipt(), tb.receipt());
    assert_ne!(ta.raw_inputs_digest(), tb.raw_inputs_digest());
    let request = RequestCase::new(&original, &a, ta.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&original, &mut a, &mut ea)?;
    let first = a.publish_retained_qualification_v1(
        &mut source(&original, &mut ea),
        &mut publication,
        request.request(50),
    )?;
    let before_a = publication_case.snapshot(&original, &ea)?;
    let before_b = changed.read_snapshot(&eb)?;
    assert!(matches!(
        b.read_retained_qualification_v1(&mut source(&changed, &mut eb), &mut publication,),
        Err(ProductInputRetentionErrorV1::Binding(
            "qualification source and contract"
        ))
    ));
    assert_eq!(publication_case.snapshot(&original, &ea)?, before_a);
    assert_eq!(changed.read_snapshot(&eb)?, before_b);
    assert_history(
        &published(publication_case.read(&original, &mut a, &mut ea, &mut publication)?),
        &first,
    );
    assert_eq!(publication_case.snapshot(&original, &ea)?, before_a);
    Ok(())
}

#[test]
fn missing_publication_authority_and_stale_actual_file_fence_refuse() -> TestResult {
    let mut case = Case::new()?;
    let binding = digest("qualification-fence");
    let store = LockedFileFinalHoldoutCasStoreV1::create(case.files.create("holdout")?, binding)?;
    let shared = SharedFileCas(Arc::new(Mutex::new(store)));
    let owner =
        FencedFinalHoldoutOwnerV1::initialize(shared.clone(), binding, fence(/*generation*/ 1))?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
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
    drop(publication);
    let before = publication_case.snapshot(&case, &evaluation)?;
    let mut absent = publication_case.clone();
    absent.witness = PublicationWitness::default();
    assert!(matches!(
        absent.recover(&case, &mut runner, &mut evaluation),
        Err(ProductInputRetentionErrorV1::Binding(
            "qualification authority anchor"
        ))
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    let mut publication = publication_case.recover(&case, &mut runner, &mut evaluation)?;
    assert_history(
        &published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?),
        &first,
    );

    // The takeover is an original fenced-owner transition on the same File,
    // observed after it commits; it is not a synthetic admission or seal.
    let _next = FencedFinalHoldoutOwnerV1::recover(shared, binding, fence(/*generation*/ 2))?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(matches!(
        publication_case.read(&case, &mut runner, &mut evaluation, &mut publication),
        Err(ProductInputRetentionErrorV1::Evaluation(
            ProductEvaluationError::Holdout(FencedHoldoutError::StaleFence)
        ))
    ));
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    Ok(())
}

#[test]
fn invalid_signature_fails_before_append_and_original_request_can_still_publish() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-signature")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let mut changed = request.evidence.clone();
    changed.generator_plan.signature[0] ^= 1;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(matches!(
        runner.publish_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            ProductQualificationPublicationRequestV1 {
                evidence: &changed,
                ..request.request(50)
            },
        ),
        Err(ProductInputRetentionErrorV1::Evaluation(_))
    ));
    assert!(!publication.is_indeterminate());
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    let first = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    assert_eq!(first.evidence(), &request.evidence);
    Ok(())
}

#[test]
fn request_fits_but_complete_capsule_capacity_fails_before_publication_append() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("qualification-capsule-limit")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let reference_case = PublicationCase::new("reference-publication");
    let mut reference = reference_case.create(&case, &mut runner, &mut evaluation)?;
    let actual = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut reference,
        request.request(50),
    )?;
    let limits = QualificationCodecLimitsV1 {
        max_bytes: 1024 * 1024,
        retention_digests: 4,
        snapshot_ids: 16,
    };
    let original_request = request.owned_request(50);
    let request_bytes =
        qualification_codec::encode_request(&original_request, &actual.receipt().decision, limits)?;
    // Copy the actual sealed receipt; no seal field is authored or recomputed here.
    let capsule = StoredQualificationCapsuleV1 {
        request: original_request,
        receipt: actual.receipt().clone(),
    };
    let full_bytes = qualification_codec::encode_capsule(&capsule, limits)?;
    assert!(full_bytes.len() > request_bytes.len());
    let tight = QualificationCodecLimitsV1 {
        max_bytes: request_bytes.len(),
        ..limits
    };
    assert_eq!(
        qualification_codec::encode_request(&capsule.request, &capsule.receipt.decision, tight)?,
        request_bytes
    );
    assert!(matches!(
        qualification_codec::encode_capsule(&capsule, tight),
        Err(crate::product_result_codec_io::ResultCodecErrorV1::Capacity)
    ));

    let mut publication_case = PublicationCase::new("limited-publication");
    publication_case.policy.max_record_bytes = request_bytes.len();
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let before = publication_case.snapshot(&case, &evaluation)?;
    assert!(matches!(
        runner.publish_retained_qualification_v1(
            &mut source(&case, &mut evaluation),
            &mut publication,
            request.request(50),
        ),
        Err(ProductInputRetentionErrorV1::Capacity)
    ));
    assert!(!publication.is_indeterminate());
    assert!(
        publication_case
            .read(&case, &mut runner, &mut evaluation, &mut publication)?
            .is_none()
    );
    assert_eq!(publication_case.snapshot(&case, &evaluation)?, before);
    assert_eq!(case.fixture.provider.release_count, 1);
    assert_eq!(evaluation.recorded_compute_attempts(), 1);
    Ok(())
}
