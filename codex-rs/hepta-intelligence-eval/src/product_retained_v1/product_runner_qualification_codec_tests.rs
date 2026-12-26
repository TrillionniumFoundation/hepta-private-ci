//! Capsule roundtrips from the original estimator and signed qualifier.

use super::*;
use pretty_assertions::assert_eq;

use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_retained_v1::qualification_codec::QualificationCodecLimitsV1;
use crate::product_retained_v1::qualification_codec::StoredQualificationCapsuleV1;
use crate::product_retained_v1::qualification_codec::StoredQualificationRequestV1;
use crate::product_retained_v1::qualification_codec::StoredQualificationTimingV1;
use crate::product_retained_v1::qualification_codec::decode_capsule;
use crate::product_retained_v1::qualification_codec::encode_capsule;
use crate::product_retained_v1::qualification_codec::encode_request;

#[path = "product_runner_qualification_codec_fixtures_tests.rs"]
mod fixtures;
use fixtures::assert_capsule_eq;
use fixtures::qualified_fixture;

#[path = "product_runner_qualification_codec_mutation_tests.rs"]
mod mutation_tests;

#[path = "product_runner_qualification_codec_wire_tests.rs"]
mod wire_tests;

const REQUEST_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-request.v1\0";
const CAPSULE_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-capsule.v1\0";

fn limits() -> QualificationCodecLimitsV1 {
    QualificationCodecLimitsV1 {
        max_bytes: 1024 * 1024,
        retention_digests: 4,
        snapshot_ids: 8,
    }
}

fn roundtrip(capsule: &StoredQualificationCapsuleV1) -> Result<Vec<u8>, ResultCodecErrorV1> {
    let bytes = encode_capsule(capsule, limits())?;
    assert!(bytes.starts_with(CAPSULE_DOMAIN));
    let decoded = decode_capsule(&bytes, limits())?;
    assert_capsule_eq(&decoded, capsule);
    assert_eq!(encode_capsule(&decoded, limits())?, bytes);
    assert_eq!(
        encode_request(&decoded.request, &decoded.receipt.decision, limits())?,
        encode_request(&capsule.request, &capsule.receipt.decision, limits())?
    );
    Ok(bytes)
}

#[test]
fn original_qualification_and_three_signature_capsules_roundtrip() -> Result<(), ResultCodecErrorV1>
{
    for scope in [
        EvaluationClaimScopeV1::Qualification,
        EvaluationClaimScopeV1::SystemLongitudinal,
    ] {
        let mut source = fixture();
        source.cross_fold.claim_scope = scope;
        let case = qualified_fixture(source);
        assert_eq!(case.capsule.receipt.claim_scope, scope);
        assert!(
            case.capsule.request.context.retention_receipt_digests[0]
                > case.capsule.request.context.retention_receipt_digests[1]
        );
        roundtrip(&case.capsule)?;
    }
    Ok(())
}

fn separated_ips_fixture() -> Fixture {
    let mut source = fixture();
    // Freeze this source before the original evaluator runs. With the original
    // 128 singleton clusters and weight ceiling 4, IPS centers 2 and 1/2 have
    // separated conservative intervals; the default DR intervals overlap.
    source.sources[0].source = ProductMetricSourceV1::Ips;
    let inputs = source.provider.inputs.as_mut().expect("original inputs");
    let quarter = ProbabilityQ32::from_raw(/*raw*/ 1 << 30).expect("one quarter");
    let three_quarters = ProbabilityQ32::from_raw(/*raw*/ 3 << 30).expect("three quarters");
    for (rows, probabilities) in [
        (
            &mut inputs.candidate_observations,
            [ProbabilityQ32::ONE, ProbabilityQ32::ZERO],
        ),
        (&mut inputs.baseline_observations, [quarter, three_quarters]),
    ] {
        for row in rows {
            assert_eq!(row.chosen_action, id("a"));
            assert_eq!(row.actions.len(), 2);
            assert_eq!(row.actions[0].action_id, id("a"));
            assert_eq!(row.actions[1].action_id, id("b"));
            for (action, probability) in row.actions.iter_mut().zip(probabilities) {
                action.evaluation_probability = probability;
            }
        }
    }
    source
}

#[test]
fn all_decision_dispositions_come_from_the_original_qualifier() -> Result<(), ResultCodecErrorV1> {
    let eligible = separated_ips_fixture();
    let mut ineligible = separated_ips_fixture();
    ineligible.roles[0].role = MetricRoleV2::PrimarySuperiority {
        minimum_improvement: FixedQ32::ONE,
    };
    let mut insufficient = separated_ips_fixture();
    insufficient
        .provider
        .inputs
        .as_mut()
        .expect("original inputs")
        .future_window_ids
        .clear();
    for (source, expected) in [
        (
            eligible,
            IndependentEvaluationDispositionV1::EligibleForIndependentSelection,
        ),
        (ineligible, IndependentEvaluationDispositionV1::Ineligible),
        (
            insufficient,
            IndependentEvaluationDispositionV1::InsufficientEvidence,
        ),
    ] {
        let case = qualified_fixture(source);
        let metric = &case.bundle.metrics[0];
        assert!(metric.candidate.lower >= FixedQ32::ZERO);
        assert!(metric.candidate.lower > metric.baseline.upper);
        assert!(
            i128::from(metric.candidate.lower.raw()) - i128::from(metric.baseline.upper.raw())
                < i128::from(FixedQ32::ONE.raw())
        );
        assert_eq!(case.capsule.receipt.decision.decision.disposition, expected);
        if expected == IndependentEvaluationDispositionV1::Ineligible {
            assert_eq!(
                case.capsule.receipt.decision.decision.failed_metrics,
                vec![id("task-success")]
            );
        } else {
            assert!(
                case.capsule
                    .receipt
                    .decision
                    .decision
                    .failed_metrics
                    .is_empty()
            );
        }
        roundtrip(&case.capsule)?;
    }
    Ok(())
}

#[test]
fn historical_decode_does_not_renew_expired_signatures() -> Result<(), ResultCodecErrorV1> {
    let case = qualified_fixture(fixture());
    let bytes = roundtrip(&case.capsule)?;
    let decoded = decode_capsule(&bytes, limits())?;
    assert_eq!(
        revalidate_product_qualification_v1(
            &decoded.receipt,
            case.bundle.clone(),
            case.roles.clone(),
            &decoded.request.evidence,
            ProductTimingEvidenceV1::Qualification,
            &case.verifier,
            /*now*/ 50,
        )
        .expect("original current-use verification"),
        decoded.receipt.decision
    );
    assert!(
        revalidate_product_qualification_v1(
            &decoded.receipt,
            case.bundle,
            case.roles,
            &decoded.request.evidence,
            ProductTimingEvidenceV1::Qualification,
            &case.verifier,
            /*now*/ 91,
        )
        .is_err()
    );
    assert_eq!(decoded.request.qualified_at, 50);
    assert!(!decoded.receipt.authority.grants_any());
    Ok(())
}

#[test]
fn request_domain_has_no_publication_cycle_and_cannot_decode_as_capsule()
-> Result<(), ResultCodecErrorV1> {
    let case = qualified_fixture(fixture());
    let request = encode_request(
        &case.capsule.request,
        &case.capsule.receipt.decision,
        limits(),
    )?;
    assert!(request.starts_with(REQUEST_DOMAIN));
    assert!(matches!(
        decode_capsule(&request, limits()),
        Err(ResultCodecErrorV1::Encoding)
    ));
    let mut changed = case.capsule;
    changed.receipt.publication_digest = digest("different-publication");
    assert_eq!(
        encode_request(&changed.request, &changed.receipt.decision, limits())?,
        request
    );
    assert!(matches!(
        encode_capsule(&changed, limits()),
        Err(ResultCodecErrorV1::Integrity("qualification receipt"))
    ));
    Ok(())
}

#[test]
fn policy_and_independent_counts_are_checked_before_validation() -> Result<(), ResultCodecErrorV1> {
    let case = qualified_fixture(fixture());
    let capsule = &case.capsule;
    let bytes = encode_capsule(capsule, limits())?;
    for policy in [
        QualificationCodecLimitsV1 {
            max_bytes: 0,
            ..limits()
        },
        QualificationCodecLimitsV1 {
            max_bytes: 1024 * 1024 + 1,
            ..limits()
        },
        QualificationCodecLimitsV1 {
            retention_digests: 4097,
            ..limits()
        },
        QualificationCodecLimitsV1 {
            snapshot_ids: 4097,
            ..limits()
        },
    ] {
        assert_eq!(
            encode_capsule(capsule, policy),
            Err(ResultCodecErrorV1::InvalidLimits)
        );
        assert_eq!(
            encode_request(&capsule.request, &capsule.receipt.decision, policy),
            Err(ResultCodecErrorV1::InvalidLimits)
        );
        assert!(matches!(
            decode_capsule(&bytes, policy),
            Err(ResultCodecErrorV1::InvalidLimits)
        ));
    }
    for policy in [
        QualificationCodecLimitsV1 {
            max_bytes: bytes.len() - 1,
            ..limits()
        },
        QualificationCodecLimitsV1 {
            retention_digests: 1,
            ..limits()
        },
        QualificationCodecLimitsV1 {
            snapshot_ids: 0,
            ..limits()
        },
    ] {
        assert_eq!(
            encode_capsule(capsule, policy),
            Err(ResultCodecErrorV1::Capacity)
        );
        assert!(matches!(
            decode_capsule(&bytes, policy),
            Err(ResultCodecErrorV1::Capacity)
        ));
    }
    let exact = QualificationCodecLimitsV1 {
        max_bytes: bytes.len(),
        ..limits()
    };
    assert_eq!(encode_capsule(capsule, exact)?, bytes);
    assert_capsule_eq(&decode_capsule(&bytes, exact)?, capsule);

    let mut invalid = capsule.clone();
    invalid.receipt.receipt_seal = Digest32::ZERO;
    invalid.receipt.decision.decision.failed_metrics = vec![id("failed"); 129];
    assert_eq!(
        encode_capsule(&invalid, limits()),
        Err(ResultCodecErrorV1::Capacity)
    );
    invalid.receipt.decision.decision.failed_metrics.clear();
    assert!(matches!(
        encode_capsule(&invalid, limits()),
        Err(ResultCodecErrorV1::Integrity("qualification receipt"))
    ));
    let mut source = fixture();
    source.cross_fold.claim_scope = EvaluationClaimScopeV1::SystemLongitudinal;
    let mut longitudinal = qualified_fixture(source).capsule;
    if let StoredQualificationTimingV1::SystemLongitudinal { timing, .. } =
        &mut longitudinal.request.timing
    {
        timing.windows.resize(33, timing.windows[0].clone());
    }
    assert_eq!(
        encode_capsule(&longitudinal, limits()),
        Err(ResultCodecErrorV1::Capacity)
    );
    Ok(())
}

#[test]
fn zero_and_maximum_retention_count_policies_preserve_raw_history() -> Result<(), ResultCodecErrorV1>
{
    let mut capsule = qualified_fixture(fixture()).capsule;
    // Format coverage only: a changed request is never freshly authenticated.
    for count in [0, 4096] {
        capsule.request.context.retention_receipt_digests = vec![digest("raw-retention"); count];
        let policy = QualificationCodecLimitsV1 {
            retention_digests: count,
            ..limits()
        };
        let bytes = encode_capsule(&capsule, policy)?;
        let decoded = decode_capsule(&bytes, policy)?;
        assert_capsule_eq(&decoded, &capsule);
        assert_eq!(encode_capsule(&decoded, policy)?, bytes);
    }
    Ok(())
}
