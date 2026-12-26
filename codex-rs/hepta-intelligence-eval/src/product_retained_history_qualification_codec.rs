//! Private, lossless qualification history. Bytes do not authenticate a writer.
//!
//! The owner binds the complete capsule to its source, policy and actual anchor.
//! Historical decoding never substitutes an old timestamp for current-use trust.

use super::ProductQualificationContextV1;
use super::ProductQualificationReceiptV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::SignedEvaluationDecisionV1;
use crate::SignedEvaluationEvidenceV1;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::Writer;

#[path = "product_retained_history_qualification_codec_fields.rs"]
mod fields;

#[path = "product_retained_history_qualification_codec_payload.rs"]
mod payload;

const REQUEST_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-request.v1\0";
const CAPSULE_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-capsule.v1\0";
const MAX_QUALIFICATION_BYTES: usize = 1024 * 1024;
const MAX_LINEAGE_ENTRIES: usize = 4096;
const MAX_FAILED_METRICS: usize = 128;
const MAX_WINDOWS: usize = 32;

#[derive(Clone, Debug)]
pub(super) enum StoredQualificationTimingV1 {
    Qualification,
    SystemLongitudinal {
        timing: LongitudinalTimeEvidenceV1,
        minimum_window_micros: u64,
    },
}

#[derive(Clone, Debug)]
pub(super) struct StoredQualificationRequestV1 {
    pub(super) context: ProductQualificationContextV1,
    pub(super) evidence: SignedEvaluationEvidenceV1,
    pub(super) timing: StoredQualificationTimingV1,
    pub(super) qualified_at: u64,
}

#[derive(Clone, Debug)]
pub(super) struct StoredQualificationCapsuleV1 {
    pub(super) request: StoredQualificationRequestV1,
    pub(super) receipt: ProductQualificationReceiptV1,
}

/// Bounds encoded bytes and each vector independently, not process RSS.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct QualificationCodecLimitsV1 {
    pub(super) max_bytes: usize,
    pub(super) retention_digests: usize,
    pub(super) snapshot_ids: usize,
}

impl QualificationCodecLimitsV1 {
    fn validate(self) -> Result<(), ResultCodecErrorV1> {
        if !(1..=MAX_QUALIFICATION_BYTES).contains(&self.max_bytes)
            || self.retention_digests > MAX_LINEAGE_ENTRIES
            || self.snapshot_ids > MAX_LINEAGE_ENTRIES
        {
            return Err(ResultCodecErrorV1::InvalidLimits);
        }
        Ok(())
    }
}

/// Canonical request and decision bytes before publication; no receipt cycle.
pub(super) fn encode_request(
    request: &StoredQualificationRequestV1,
    decision: &SignedEvaluationDecisionV1,
    limits: QualificationCodecLimitsV1,
) -> Result<Vec<u8>, ResultCodecErrorV1> {
    limits.validate()?;
    let write = |writer: &mut Writer| {
        writer.put(REQUEST_DOMAIN)?;
        payload::write_request(writer, request, limits)?;
        fields::write_decision(writer, decision)
    };
    let mut measured = Writer::measure(limits.max_bytes);
    write(&mut measured)?;
    let mut writer = Writer::reserve(measured.len())?;
    write(&mut writer)?;
    writer.finish()
}

pub(super) fn encode_capsule(
    capsule: &StoredQualificationCapsuleV1,
    limits: QualificationCodecLimitsV1,
) -> Result<Vec<u8>, ResultCodecErrorV1> {
    limits.validate()?;
    let write = |writer: &mut Writer| {
        writer.put(CAPSULE_DOMAIN)?;
        payload::write_request(writer, &capsule.request, limits)?;
        payload::write_receipt(writer, &capsule.receipt, limits)
    };
    let mut measured = Writer::measure(limits.max_bytes);
    write(&mut measured)?;
    // The original validator allocates hashing buffers. Bound the whole object
    // first, before both those buffers and the encoded body are allocated.
    validate_capsule(capsule)?;
    let mut writer = Writer::reserve(measured.len())?;
    write(&mut writer)?;
    writer.finish()
}

pub(super) fn decode_capsule(
    bytes: &[u8],
    limits: QualificationCodecLimitsV1,
) -> Result<StoredQualificationCapsuleV1, ResultCodecErrorV1> {
    limits.validate()?;
    let mut reader = Reader::new(bytes, limits.max_bytes)?;
    if reader.slice(CAPSULE_DOMAIN.len())? != CAPSULE_DOMAIN {
        return Err(ResultCodecErrorV1::Encoding);
    }
    let capsule = StoredQualificationCapsuleV1 {
        request: payload::read_request(&mut reader, limits)?,
        receipt: payload::read_receipt(&mut reader, limits)?,
    };
    reader.finish()?;
    validate_capsule(&capsule)?;
    Ok(capsule)
}

fn validate_capsule(capsule: &StoredQualificationCapsuleV1) -> Result<(), ResultCodecErrorV1> {
    capsule
        .receipt
        .validate_integrity()
        .map_err(|_| ResultCodecErrorV1::Integrity("qualification receipt"))?;
    if capsule.request.context.generator != capsule.receipt.generator
        || capsule.request.context.evaluator != capsule.receipt.evaluator
    {
        return Err(ResultCodecErrorV1::Integrity("qualification principals"));
    }
    // Signatures, source binding and the policy/time choice are admitted by the
    // original owner. This historical codec neither verifies nor renews them.
    Ok(())
}
