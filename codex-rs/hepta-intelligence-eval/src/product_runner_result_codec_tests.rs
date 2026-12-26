//! Result bytes from the original runner fixture, with no imported metric path.

use super::*;
use pretty_assertions::assert_eq;

use crate::HoldoutUseDispositionV1;
use crate::ope::read_cluster_estimate;
use crate::ope::write_cluster_estimate;
use crate::product_result_codec_io::MAX_RESULT_BYTES;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
use crate::product_result_codec_io::Writer;
use crate::product_runner::result_codec::decode;
use crate::product_runner::result_codec::encode;

const DOMAIN: &[u8] = b"hepta.intelligence-eval.product-temporal-result.current-cohort.v1\0";

fn limits() -> ResultCodecLimitsV1 {
    ResultCodecLimitsV1 {
        max_bytes: 1024 * 1024,
        metrics: 4,
        evaluation_rows: 128,
        snapshot_ids: 16,
        future_window_ids: 16,
    }
}

fn evaluated_fixture(mut source: Fixture) -> ProductTemporalEvaluationReceiptV1 {
    let frozen = match freeze_product_evaluation_plan_v1(
        source.cross_fold,
        source.roles,
        source.sources,
        &source.candidate_plan,
        &source.baseline_plan,
    ) {
        Ok(value) => value,
        Err(error) => panic!("freeze original fixture: {error}"),
    };
    let owner = match FencedFinalHoldoutOwnerV1::initialize(
        MemoryCas::default(),
        digest("result-codec-holdout-binding"),
        HoldoutWriterFenceV1 {
            owner_id: id("result-codec-owner"),
            generation: 1,
            lease_digest: digest("result-codec-lease"),
        },
    ) {
        Ok(value) => value,
        Err(error) => panic!("original fenced owner: {error}"),
    };
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let receipt = match runner.evaluate_temporal_comparison_strict_support_v3(
        &frozen,
        &source.candidate_plan,
        &source.baseline_plan,
        &mut source.provider,
    ) {
        Ok(value) => value,
        Err(error) => panic!("original fixture evaluation: {error}"),
    };
    assert_eq!(source.provider.release_count, 1);
    receipt
}

fn roundtrip(
    receipt: &ProductTemporalEvaluationReceiptV1,
    limits: ResultCodecLimitsV1,
) -> Result<Vec<u8>, ResultCodecErrorV1> {
    let bytes = encode(receipt, limits)?;
    assert!(bytes.starts_with(DOMAIN));
    let decoded = decode(&bytes, limits)?;
    // Eq includes all nested fields and each original private seal.
    assert_eq!(&decoded, receipt);
    assert_eq!(encode(&decoded, limits)?, bytes);
    Ok(bytes)
}

#[test]
fn complete_original_result_and_bytes_roundtrip() -> Result<(), ResultCodecErrorV1> {
    let receipt = evaluated_fixture(fixture());
    roundtrip(&receipt, limits())?;
    Ok(())
}

#[test]
fn original_freezer_supplies_all_metric_variants() -> Result<(), ResultCodecErrorV1> {
    let mut source = fixture();
    source.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    source.cross_fold.simultaneous_comparisons = 3;
    for plan in [&mut source.candidate_plan, &mut source.baseline_plan] {
        plan.confidence.simultaneous_comparisons = 3;
        plan.plan_digest = match plan.canonical_digest() {
            Ok(value) => value,
            Err(error) => panic!("modified fixture plan: {error}"),
        };
    }
    for (name, direction, safety_floor, role, metric_source) in [
        (
            "ips-guard",
            EvaluationDirectionV1::Minimize,
            None,
            MetricRoleV2::NonInferiority {
                maximum_regression: FixedQ32::ONE,
            },
            ProductMetricSourceV1::Ips,
        ),
        (
            "snips-floor",
            EvaluationDirectionV1::Maximize,
            Some(FixedQ32::ZERO),
            MetricRoleV2::AbsoluteConstraint,
            ProductMetricSourceV1::Snips,
        ),
    ] {
        let metric_id = id(name);
        source.cross_fold.metric_contracts.push(MetricContractV1 {
            metric_id: metric_id.clone(),
            direction,
            safety_floor,
        });
        source.roles.push(MetricRoleContractV2 {
            metric_id: metric_id.clone(),
            role,
        });
        source.sources.push(ProductMetricSourceContractV1 {
            metric_id,
            source: metric_source,
        });
    }
    // All seals still come from the original freezer and evaluator.
    let receipt = evaluated_fixture(source);
    assert_eq!(receipt.metrics.len(), 3);
    roundtrip(&receipt, limits())?;
    Ok(())
}

#[test]
fn original_runner_can_preserve_empty_evidence_id_lists() -> Result<(), ResultCodecErrorV1> {
    let mut source = fixture();
    let inputs = match &mut source.provider.inputs {
        Some(inputs) => inputs,
        None => panic!("original fixture inputs"),
    };
    inputs.snapshot_ids.clear();
    inputs.future_window_ids.clear();
    let receipt = evaluated_fixture(source);
    // This is a temporal result. Qualification has separate evidence gates.
    let limits = ResultCodecLimitsV1 {
        snapshot_ids: 0,
        future_window_ids: 0,
        ..limits()
    };
    roundtrip(&receipt, limits)?;
    Ok(())
}

#[test]
fn domain_tags_authority_trailing_and_truncated_bytes_fail() -> Result<(), ResultCodecErrorV1> {
    let bytes = roundtrip(&evaluated_fixture(fixture()), limits())?;
    for end in [
        0,
        DOMAIN.len() - 1,
        DOMAIN.len(),
        bytes.len() / 2,
        bytes.len() - 1,
    ] {
        assert!(decode(&bytes[..end], limits()).is_err(), "prefix {end}");
    }
    for (offset, value) in [
        (DOMAIN.len() - 2, b'2'),
        (DOMAIN.len(), 2),
        (bytes.len() - 33, 1),
    ] {
        let mut invalid = bytes.clone();
        invalid[offset] = value;
        assert_eq!(
            decode(&invalid, limits()),
            Err(ResultCodecErrorV1::Encoding)
        );
    }
    let mut trailing = bytes;
    trailing.push(/*value*/ 0);
    assert_eq!(
        decode(&trailing, limits()),
        Err(ResultCodecErrorV1::Encoding)
    );
    Ok(())
}

#[test]
fn original_seals_and_metric_consistency_are_checked() -> Result<(), ResultCodecErrorV1> {
    let mut receipt = evaluated_fixture(fixture());
    let mut bytes = encode(&receipt, limits())?;
    let last = bytes.len() - 1;
    bytes[last] ^= 1;
    assert!(matches!(
        decode(&bytes, limits()),
        Err(ResultCodecErrorV1::Integrity("product temporal receipt"))
    ));

    let estimate = &receipt.candidate.estimate;
    let mut measured = Writer::measure(limits().max_bytes);
    write_cluster_estimate(&mut measured, estimate, limits())?;
    let mut writer = Writer::reserve(measured.len())?;
    write_cluster_estimate(&mut writer, estimate, limits())?;
    let mut bytes = writer.finish()?;
    // The first raw point estimate follows its eight-byte row count.
    bytes[8] ^= 1;
    let mut reader = Reader::new(&bytes, bytes.len())?;
    assert!(matches!(
        read_cluster_estimate(&mut reader, limits()),
        Err(ResultCodecErrorV1::Integrity("cluster estimate"))
    ));

    let lower = &mut receipt.metrics[0].candidate.lower;
    *lower = FixedQ32::from_raw(lower.raw() ^ 1);
    assert!(matches!(
        encode(&receipt, limits()),
        Err(ResultCodecErrorV1::Integrity("product temporal receipt"))
    ));
    Ok(())
}

#[test]
fn encoded_size_and_independent_id_and_row_caps_are_enforced() -> Result<(), ResultCodecErrorV1> {
    let receipt = evaluated_fixture(fixture());
    let bytes = encode(&receipt, limits())?;
    let exact = ResultCodecLimitsV1 {
        max_bytes: bytes.len(),
        ..limits()
    };
    assert_eq!(roundtrip(&receipt, exact)?, bytes);
    for smaller in [
        ResultCodecLimitsV1 {
            max_bytes: bytes.len() - 1,
            ..limits()
        },
        ResultCodecLimitsV1 {
            evaluation_rows: 127,
            ..limits()
        },
        ResultCodecLimitsV1 {
            snapshot_ids: 0,
            ..limits()
        },
        ResultCodecLimitsV1 {
            future_window_ids: 0,
            ..limits()
        },
    ] {
        assert_eq!(encode(&receipt, smaller), Err(ResultCodecErrorV1::Capacity));
        assert_eq!(decode(&bytes, smaller), Err(ResultCodecErrorV1::Capacity));
    }
    Ok(())
}

#[test]
fn every_metric_vector_is_capped_before_integrity_validation() {
    let receipt = evaluated_fixture(fixture());
    let limits = ResultCodecLimitsV1 {
        metrics: 1,
        ..limits()
    };
    for index in 0..4 {
        let mut oversized = receipt.clone();
        let plan = &mut oversized.product_plan;
        match index {
            0 => plan.metric_roles.push(plan.metric_roles[0].clone()),
            1 => plan.metric_contracts.push(plan.metric_contracts[0].clone()),
            2 => plan.metric_sources.push(plan.metric_sources[0].clone()),
            _ => oversized.metrics.push(oversized.metrics[0].clone()),
        }
        // Deliberately inconsistent objects test bounds, not evaluator output.
        assert_eq!(
            encode(&oversized, limits),
            Err(ResultCodecErrorV1::Capacity)
        );
    }
}

#[test]
fn every_point_and_cluster_count_uses_the_row_cap() {
    let receipt = evaluated_fixture(fixture());
    for baseline in [false, true] {
        for index in 0..3 {
            let mut oversized = receipt.clone();
            let estimate = if baseline {
                &mut oversized.baseline.estimate
            } else {
                &mut oversized.candidate.estimate
            };
            match index {
                0 => estimate.point.rows = 129,
                1 => estimate.cluster_count = 129,
                _ => estimate.largest_cluster_rows = 129,
            }
            assert_eq!(
                encode(&oversized, limits()),
                Err(ResultCodecErrorV1::Capacity)
            );
        }
    }
}

#[test]
fn invalid_policies_cannot_raise_the_hard_limit() -> Result<(), ResultCodecErrorV1> {
    let receipt = evaluated_fixture(fixture());
    let bytes = encode(&receipt, limits())?;
    for invalid in [
        ResultCodecLimitsV1 {
            max_bytes: 0,
            ..limits()
        },
        ResultCodecLimitsV1 {
            max_bytes: MAX_RESULT_BYTES + 1,
            ..limits()
        },
        ResultCodecLimitsV1 {
            metrics: 0,
            ..limits()
        },
        ResultCodecLimitsV1 {
            metrics: 129,
            ..limits()
        },
        ResultCodecLimitsV1 {
            evaluation_rows: 0,
            ..limits()
        },
        ResultCodecLimitsV1 {
            evaluation_rows: 16_385,
            ..limits()
        },
    ] {
        assert_eq!(
            encode(&receipt, invalid),
            Err(ResultCodecErrorV1::InvalidLimits)
        );
        assert_eq!(
            decode(&bytes, invalid),
            Err(ResultCodecErrorV1::InvalidLimits)
        );
    }
    Ok(())
}

#[test]
fn full_ack_metadata_is_preserved_but_needs_owner_confirmation() -> Result<(), ResultCodecErrorV1> {
    let original = evaluated_fixture(fixture());
    let mut unconfirmed = original.clone();
    // Existing local seals do not authenticate these outer ACK fields. Keep
    // them literal so the retained owner can compare the FULL original ACK.
    unconfirmed.holdout.sequence = u64::MAX;
    unconfirmed.holdout.head_digest = digest("unconfirmed-test-head");
    unconfirmed.holdout.disposition = HoldoutUseDispositionV1::IdempotentReplay;
    let bytes = roundtrip(&unconfirmed, limits())?;
    let decoded = decode(&bytes, limits())?;
    assert_ne!(decoded.holdout, original.holdout);
    // No claim that this intentionally altered result is admissible evidence.
    Ok(())
}

#[path = "product_runner_result_current_tests.rs"]
mod current_profile;
