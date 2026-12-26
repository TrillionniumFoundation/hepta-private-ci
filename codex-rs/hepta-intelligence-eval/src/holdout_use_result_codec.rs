//! Full original holdout-use receipt, including its original private seal.

use super::EvaluationClaimScopeV1;
use super::HoldoutUseDispositionV1;
use super::HoldoutUseReceiptV1;
use super::validate_holdout_use_receipt_integrity;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::Writer;

pub(crate) fn write_holdout_use_receipt(
    writer: &mut Writer,
    receipt: &HoldoutUseReceiptV1,
) -> Result<(), ResultCodecErrorV1> {
    if !writer.is_measuring() {
        validate_holdout_use_receipt_integrity(receipt)
            .map_err(|_| ResultCodecErrorV1::Integrity("holdout use receipt"))?;
    }
    writer.byte(receipt.disposition.tag())?;
    writer.digest(receipt.holdout_digest)?;
    writer.id(&receipt.plan_id)?;
    writer.byte(receipt.claim_scope.tag())?;
    writer.digest(receipt.plan_digest)?;
    writer.id(&receipt.candidate_id)?;
    writer.id(&receipt.baseline_id)?;
    for value in [
        receipt.objective_digest,
        receipt.dataset_digest,
        receipt.estimand_digest,
        receipt.metric_contract_digest,
    ] {
        writer.digest(value)?;
    }
    writer.id(&receipt.final_holdout_window_id)?;
    writer.digest(receipt.registry_digest)?;
    writer.digest(receipt.use_digest)?;
    writer.authority(receipt.authority)?;
    writer.digest(receipt.receipt_seal)
}

pub(crate) fn read_holdout_use_receipt(
    reader: &mut Reader<'_>,
) -> Result<HoldoutUseReceiptV1, ResultCodecErrorV1> {
    let disposition = match reader.byte()? {
        0 => HoldoutUseDispositionV1::Recorded,
        1 => HoldoutUseDispositionV1::IdempotentReplay,
        _ => return Err(ResultCodecErrorV1::Encoding),
    };
    let holdout_digest = reader.digest()?;
    let plan_id = reader.id()?;
    let claim_scope = match reader.byte()? {
        0 => EvaluationClaimScopeV1::Qualification,
        1 => EvaluationClaimScopeV1::SystemLongitudinal,
        _ => return Err(ResultCodecErrorV1::Encoding),
    };
    let receipt = HoldoutUseReceiptV1 {
        disposition,
        holdout_digest,
        plan_id,
        claim_scope,
        plan_digest: reader.digest()?,
        candidate_id: reader.id()?,
        baseline_id: reader.id()?,
        objective_digest: reader.digest()?,
        dataset_digest: reader.digest()?,
        estimand_digest: reader.digest()?,
        metric_contract_digest: reader.digest()?,
        final_holdout_window_id: reader.id()?,
        registry_digest: reader.digest()?,
        use_digest: reader.digest()?,
        authority: reader.authority()?,
        receipt_seal: reader.digest()?,
    };
    validate_holdout_use_receipt_integrity(&receipt)
        .map_err(|_| ResultCodecErrorV1::Integrity("holdout use receipt"))?;
    Ok(receipt)
}
