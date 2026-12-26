//! Real owner gates around stored bytes; no fixture digest is a source attestation.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn complete_plan_temporal_binding_and_current_original_fence_are_required() -> TestResult {
    let mut case = Case::new()?;
    let binding = digest("binding-v2");
    let store = LockedFileFinalHoldoutCasStoreV1::create(
        case.files.create("binding-v2-holdout")?,
        binding,
    )?;
    let shared = SharedFileCas(Arc::new(Mutex::new(store)));
    let owner =
        FencedFinalHoldoutOwnerV1::initialize(shared.clone(), binding, fence(/*generation*/ 1))?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let mut retained = case.create_v2(&runner, "evaluation")?;
    let first = case.start_v2(&mut runner, &mut retained)?;
    for changed in 0..3 {
        let mut product = case.frozen.clone();
        let mut candidate = case.fixture.candidate_plan.clone();
        let mut baseline = case.fixture.baseline_plan.clone();
        match changed {
            0 => product.base_estimand_digest = digest("changed-complete-product"),
            1 => {
                candidate.evaluation_id = id("different-candidate-id");
                candidate.plan_digest = candidate.canonical_digest()?;
            }
            _ => {
                baseline.ope.outcome_watermark += 1;
                baseline.plan_digest = baseline.canonical_digest()?;
            }
        }
        let before = case.read_snapshot(&retained)?;
        assert!(
            runner
                .read_retained_temporal_comparison_v2(
                    &product,
                    &candidate,
                    &baseline,
                    &mut retained,
                )
                .is_err()
        );
        assert_eq!(case.read_snapshot(&retained)?, before);
        let valid = present(case.read_v2(&mut runner, &mut retained)?);
        assert_historical(&valid, &first, &retained);
        assert_eq!(case.read_snapshot(&retained)?, before);
    }
    // Shared access serializes operations on the genuine locked File backend;
    // no in-memory replacement of the holdout store is used for this case.
    let _new_owner = FencedFinalHoldoutOwnerV1::recover(shared, binding, fence(/*generation*/ 2))?;
    let before = case.read_snapshot(&retained)?;
    assert!(matches!(
        case.read_v2(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Evaluation(
            ProductEvaluationError::Holdout(FencedHoldoutError::StaleFence)
        ))
    ));
    assert_eq!(case.read_snapshot(&retained)?, before);
    Ok(())
}

#[test]
fn changed_raw_ack_with_the_same_execution_digest_fails_before_new_attempt() -> TestResult {
    for changed in 0..3 {
        let mut case = Case::new()?;
        let inputs = match &case.fixture.provider.inputs {
            Some(inputs) => product_input_codec::encode(inputs, case.codec_limits())?,
            None => panic!("original fixture inputs"),
        };
        let mut runner = case.runner("raw-ack-v2")?;
        let mut retained = case.create_v2(&runner, "original-evaluation")?;
        let first = case.start_v2(&mut runner, &mut retained)?;
        let original_bytes = case.result_bytes(first.receipt())?;
        drop(retained);
        let mut altered = first.receipt().clone();
        match changed {
            0 => altered.holdout.sequence += 1,
            1 => altered.holdout.head_digest = digest("altered-raw-ack-head"),
            _ => altered.holdout.disposition = crate::HoldoutUseDispositionV1::IdempotentReplay,
        }
        assert_eq!(altered.execution_digest, first.receipt().execution_digest);
        assert_ne!(case.result_bytes(&altered)?, original_bytes);
        // A deliberate fixture-authority negative case, built through real
        // journal append/ACK operations; no hand-built frame or minted seal.
        case.archive_validation_case("altered-evaluation", inputs, &first, &altered)?;
        let mut retained = case.recover_v2(&runner, "altered-evaluation")?;
        let before = case.read_snapshot(&retained)?;
        assert!(matches!(
            case.read_v2(&mut runner, &mut retained),
            Err(ProductInputRetentionErrorV1::Binding(
                "complete original holdout acknowledgment"
            ))
        ));
        assert_eq!(case.read_snapshot(&retained)?, before);
        assert!(matches!(
            case.recompute_v2(&mut runner, &mut retained),
            Err(ProductInputRetentionErrorV1::Binding(
                "complete original holdout acknowledgment"
            ))
        ));
        assert_eq!(retained.recorded_compute_attempts(), 1);
        assert_eq!(case.read_snapshot(&retained)?, before);
    }
    Ok(())
}

#[test]
fn v1_file_is_not_migrated_even_when_the_new_v2_authority_job_exists() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("legacy-v2")?;
    let mut legacy = case.create(&runner, "v1-inputs")?;
    // Establish a genuine V2 authority entry before the legacy consumption,
    // so rejection is not merely "missing result authority anchor".
    let prepared_v2 = case.create_v2(&runner, "v2-header")?;
    let first = case.start(&mut runner, &mut legacy)?;
    assert!(case.files.read("v1-inputs")?.starts_with(b"HEPTEI01"));
    assert!(case.files.read("v2-header")?.starts_with(b"HEPTEI02"));
    drop(legacy);
    drop(prepared_v2);
    let before = case.storage_snapshot()?;
    assert!(matches!(
        case.recover_v2(&runner, "v1-inputs"),
        Err(ProductInputRetentionErrorV1::Binding("input journal"))
    ));
    assert_eq!(case.storage_snapshot()?, before);
    let legacy = case.recover(&runner, "v1-inputs")?;
    assert_eq!(legacy.raw_inputs_digest(), Some(first.raw_inputs_digest()));
    assert_eq!(legacy.recorded_compute_attempts(), 1);
    assert_eq!(case.storage_snapshot()?, before);
    Ok(())
}

#[test]
fn result_capacity_preflight_rejects_before_consumption_or_authority_write() -> TestResult {
    // The declared single-metric fixture profile has a conservative maximum
    // Original bound: 3072 + 614 + 130*(16+16) = 7846 bytes.
    // The current profile also preserves both cohort fields and its mode tag.
    let current_maximum = 7846
        + crate::product_runner::result_codec::CURRENT_COHORT_ENCODING_EXTRA_BYTES;
    for max_result_bytes in [0, 7845, current_maximum - 1, 16 * 1024 * 1024 + 1] {
        let case = Case::new()?;
        let runner = case.runner("capacity-v2")?;
        let file = case.files.create("evaluation")?;
        let original_holdout = runner.holdout_anchor();
        let before = case.storage_snapshot()?;
        let result = runner.create_retained_evaluation_v2(
            ProductInputRetentionStorageV1 {
                file,
                authority: case.witness.clone(),
            },
            &case.frozen,
            &case.fixture.candidate_plan,
            &case.fixture.baseline_plan,
            ProductEvaluationRetentionPolicyV2 {
                input: case.policy,
                max_result_bytes,
            },
        );
        if max_result_bytes == 7845 || max_result_bytes == current_maximum - 1 {
            assert!(matches!(
                result,
                Err(ProductInputRetentionErrorV1::Capacity)
            ));
        } else {
            assert!(matches!(
                result,
                Err(ProductInputRetentionErrorV1::InvalidPolicy)
            ));
        }
        assert_eq!(runner.holdout_anchor(), original_holdout);
        assert_eq!(case.fixture.provider.release_count, 0);
        assert_eq!(case.files.read("evaluation")?, Vec::<u8>::new());
        assert_eq!(case.storage_snapshot()?, before);
    }
    Ok(())
}
