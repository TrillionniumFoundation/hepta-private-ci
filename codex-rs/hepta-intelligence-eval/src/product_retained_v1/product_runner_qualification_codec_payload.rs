//! Literal request, timing and original sealed receipt. Vector order is kept.

use super::MAX_WINDOWS;
use super::QualificationCodecLimitsV1;
use super::StoredQualificationRequestV1;
use super::StoredQualificationTimingV1;
use super::fields::read_decision;
use super::fields::read_evidence;
use super::fields::read_principal;
use super::fields::write_decision;
use super::fields::write_evidence;
use super::fields::write_principal;
use crate::EvaluationClaimScopeV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::ObservedFutureWindowV1;
use crate::SignedEvaluationEvidenceV1;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::Writer;
use crate::product_retained_v1::ProductQualificationContextV1;
use crate::product_retained_v1::ProductQualificationReceiptV1;

pub(super) fn write_request(
    writer: &mut Writer,
    request: &StoredQualificationRequestV1,
    limits: QualificationCodecLimitsV1,
) -> Result<(), ResultCodecErrorV1> {
    write_principal(writer, &request.context.generator)?;
    write_principal(writer, &request.context.evaluator)?;
    writer.rows(
        &request.context.retention_receipt_digests,
        limits.retention_digests,
        |writer, digest| writer.digest(*digest),
    )?;
    writer.digest(request.context.unlearning_receipt_digest)?;
    write_evidence(writer, &request.evidence.generator_plan)?;
    write_evidence(writer, &request.evidence.evaluator_bundle)?;
    match &request.timing {
        StoredQualificationTimingV1::Qualification => writer.byte(/*value*/ 0)?,
        StoredQualificationTimingV1::SystemLongitudinal {
            timing,
            minimum_window_micros,
        } => {
            writer.byte(/*value*/ 1)?;
            writer.u64(timing.frozen_unix_micros)?;
            writer.rows(&timing.windows, MAX_WINDOWS, write_window)?;
            write_evidence(writer, &timing.observer)?;
            writer.u64(*minimum_window_micros)?;
        }
    }
    writer.u64(request.qualified_at)
}

pub(super) fn read_request(
    reader: &mut Reader<'_>,
    limits: QualificationCodecLimitsV1,
) -> Result<StoredQualificationRequestV1, ResultCodecErrorV1> {
    let context = ProductQualificationContextV1 {
        generator: read_principal(reader)?,
        evaluator: read_principal(reader)?,
        retention_receipt_digests: reader.rows(
            limits.retention_digests,
            /*minimum_bytes*/ 32,
            Reader::digest,
        )?,
        unlearning_receipt_digest: reader.digest()?,
    };
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: read_evidence(reader)?,
        evaluator_bundle: read_evidence(reader)?,
    };
    let timing = match reader.byte()? {
        0 => StoredQualificationTimingV1::Qualification,
        1 => StoredQualificationTimingV1::SystemLongitudinal {
            timing: LongitudinalTimeEvidenceV1 {
                frozen_unix_micros: reader.u64()?,
                windows: reader.rows(MAX_WINDOWS, /*minimum_bytes*/ 62, read_window)?,
                observer: read_evidence(reader)?,
            },
            minimum_window_micros: reader.u64()?,
        },
        _ => return Err(ResultCodecErrorV1::Encoding),
    };
    Ok(StoredQualificationRequestV1 {
        context,
        evidence,
        timing,
        qualified_at: reader.u64()?,
    })
}

fn write_window(
    writer: &mut Writer,
    value: &ObservedFutureWindowV1,
) -> Result<(), ResultCodecErrorV1> {
    writer.id(&value.window_id)?;
    writer.id(&value.snapshot_id)?;
    writer.u64(value.starts_unix_micros)?;
    writer.u64(value.ends_unix_micros)?;
    writer.u64(value.observation_count)?;
    writer.digest(value.observed_source_cut)
}

fn read_window(reader: &mut Reader<'_>) -> Result<ObservedFutureWindowV1, ResultCodecErrorV1> {
    Ok(ObservedFutureWindowV1 {
        window_id: reader.id()?,
        snapshot_id: reader.id()?,
        starts_unix_micros: reader.u64()?,
        ends_unix_micros: reader.u64()?,
        observation_count: reader.u64()?,
        observed_source_cut: reader.digest()?,
    })
}

pub(super) fn write_receipt(
    writer: &mut Writer,
    value: &ProductQualificationReceiptV1,
    limits: QualificationCodecLimitsV1,
) -> Result<(), ResultCodecErrorV1> {
    writer.digest(value.temporal_execution_digest)?;
    writer.id(&value.candidate_id)?;
    write_principal(writer, &value.evaluator)?;
    write_principal(writer, &value.generator)?;
    writer.digest(value.objective_digest)?;
    writer.digest(value.dataset_digest)?;
    writer.rows(&value.snapshot_ids, limits.snapshot_ids, Writer::id)?;
    writer.byte(match value.claim_scope {
        EvaluationClaimScopeV1::Qualification => 0,
        EvaluationClaimScopeV1::SystemLongitudinal => 1,
    })?;
    write_decision(writer, &value.decision)?;
    writer.digest(value.publication_digest)?;
    writer.digest(value.evidence_digest)?;
    writer.authority(value.authority)?;
    writer.digest(value.receipt_seal)
}

pub(super) fn read_receipt(
    reader: &mut Reader<'_>,
    limits: QualificationCodecLimitsV1,
) -> Result<ProductQualificationReceiptV1, ResultCodecErrorV1> {
    Ok(ProductQualificationReceiptV1 {
        temporal_execution_digest: reader.digest()?,
        candidate_id: reader.id()?,
        evaluator: read_principal(reader)?,
        generator: read_principal(reader)?,
        objective_digest: reader.digest()?,
        dataset_digest: reader.digest()?,
        snapshot_ids: reader.rows(limits.snapshot_ids, /*minimum_bytes*/ 3, Reader::id)?,
        claim_scope: match reader.byte()? {
            0 => EvaluationClaimScopeV1::Qualification,
            1 => EvaluationClaimScopeV1::SystemLongitudinal,
            _ => return Err(ResultCodecErrorV1::Encoding),
        },
        decision: read_decision(reader)?,
        publication_digest: reader.digest()?,
        evidence_digest: reader.digest()?,
        authority: reader.authority()?,
        receipt_seal: reader.digest()?,
    })
}
