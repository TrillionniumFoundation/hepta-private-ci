//! Capsule roundtrips from the original estimator and signed qualifier.

use super::*;
use pretty_assertions::assert_eq;

use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_runner::qualification_codec::QualificationCodecLimitsV1;
use crate::product_runner::qualification_codec::StoredQualificationCapsuleV1;
use crate::product_runner::qualification_codec::StoredQualificationRequestV1;
use crate::product_runner::qualification_codec::StoredQualificationTimingV1;
use crate::product_runner::qualification_codec::decode_capsule;
use crate::product_runner::qualification_codec::encode_capsule;
use crate::product_runner::qualification_codec::encode_request;

#[path = "product_runner_qualification_codec_fixtures_tests.rs"]
mod fixtures;
use fixtures::assert_capsule_eq;
use fixtures::qualified_fixture;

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
