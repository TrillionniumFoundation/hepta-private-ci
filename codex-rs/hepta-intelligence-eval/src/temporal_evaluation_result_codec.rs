//! Historical temporal receipt bytes, not a new fitted model or estimate.

use super::TemporalEvaluationReceipt;
use crate::ope::read_cluster_estimate;
use crate::ope::write_cluster_estimate;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
use crate::product_result_codec_io::Writer;

pub(crate) fn write_temporal_receipt(
    writer: &mut Writer,
    receipt: &TemporalEvaluationReceipt,
    limits: ResultCodecLimitsV1,
) -> Result<(), ResultCodecErrorV1> {
    if !writer.is_measuring() {
        receipt
            .validate_integrity()
            .map_err(|_| ResultCodecErrorV1::Integrity("temporal receipt"))?;
    }
    writer.id(&receipt.evaluation_id)?;
    writer.digest(receipt.plan_digest)?;
    writer.digest(receipt.model_digest)?;
    writer.digest(receipt.predictions_digest)?;
    write_cluster_estimate(writer, &receipt.estimate, limits)?;
    writer.digest(receipt.evidence_digest)?;
    writer.authority(receipt.authority)?;
    writer.digest(receipt.receipt_seal)
}

pub(crate) fn read_temporal_receipt(
    reader: &mut Reader<'_>,
    limits: ResultCodecLimitsV1,
) -> Result<TemporalEvaluationReceipt, ResultCodecErrorV1> {
    let receipt = TemporalEvaluationReceipt {
        evaluation_id: reader.id()?,
        plan_digest: reader.digest()?,
        model_digest: reader.digest()?,
        predictions_digest: reader.digest()?,
        estimate: read_cluster_estimate(reader, limits)?,
        evidence_digest: reader.digest()?,
        authority: reader.authority()?,
        receipt_seal: reader.digest()?,
    };
    receipt
        .validate_integrity()
        .map_err(|_| ResultCodecErrorV1::Integrity("temporal receipt"))?;
    Ok(receipt)
}
