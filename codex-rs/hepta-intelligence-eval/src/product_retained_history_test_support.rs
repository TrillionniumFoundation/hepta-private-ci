//! Test-only access to literal archive codecs; no new receipt or seal is issued.

use super::*;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;

pub(crate) fn decode_result(
    bytes: &[u8],
    limits: ResultCodecLimitsV1,
) -> Result<HistoricalProductTemporalReceiptV1, ResultCodecErrorV1> {
    result_codec::decode(bytes, limits)
}

pub(crate) fn encode_result(
    receipt: &HistoricalProductTemporalReceiptV1,
    limits: ResultCodecLimitsV1,
) -> Result<Vec<u8>, ResultCodecErrorV1> {
    result_codec::encode(receipt, limits)
}

pub(crate) struct ExpectedRequest {
    pub(crate) context: ProductQualificationContextV1,
    pub(crate) evidence: SignedEvaluationEvidenceV1,
    pub(crate) qualified_at: u64,
}

pub(crate) struct ExpectedCapsule {
    pub(crate) receipt: HistoricalProductQualificationReceiptV1,
    pub(crate) request: ExpectedRequest,
}

pub(crate) fn decode_capsule(
    bytes: &[u8],
    max_bytes: usize,
    retention_digests: usize,
    snapshot_ids: usize,
) -> Result<ExpectedCapsule, ResultCodecErrorV1> {
    let capsule = qualification_codec::decode_capsule(
        bytes,
        qualification_codec::QualificationCodecLimitsV1 {
            max_bytes,
            retention_digests,
            snapshot_ids,
        },
    )?;
    Ok(ExpectedCapsule {
        receipt: capsule.receipt,
        request: ExpectedRequest {
            context: capsule.request.context,
            evidence: capsule.request.evidence,
            qualified_at: capsule.request.qualified_at,
        },
    })
}
