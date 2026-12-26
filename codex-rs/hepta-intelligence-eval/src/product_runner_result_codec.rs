//! Complete historical temporal-result bytes for the original retained owner.
//! Callers of this private codec must authenticate the full bytes with that
//! owner's independent authority and compare the complete original holdout ACK.
//! Local seals alone do not prove that an evaluator produced these metrics.

use super::*;
use codex_hepta_types::FixedQ32;

use crate::HoldoutUseDispositionV1;
use crate::closure::decode_holdout_plan;
use crate::closure::encode_holdout_plan;
use crate::closure::read_holdout_use_receipt;
use crate::closure::write_holdout_use_receipt;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
use crate::product_result_codec_io::Writer;
use crate::temporal_evaluation::read_temporal_receipt;
use crate::temporal_evaluation::write_temporal_receipt;

const DOMAIN: &[u8] = b"hepta.intelligence-eval.product-temporal-result.current-cohort.v1\0";
// The current plan contributes two complete cohort digests and one mode tag.
// The domain change also participates in the conservative capacity preflight.
pub(super) const CURRENT_COHORT_ENCODING_EXTRA_BYTES: usize =
    2 * 32 + 1 + DOMAIN.len() - b"hepta.intelligence-eval.product-temporal-result.v1\0".len();
// Existing holdout_codec: four u16 ID lengths, one tag, seven digests, three u32.
const FROZEN_FIXED_BYTES: usize = 4 * 2 + 1 + 7 * 32 + 3 * 4;
const MAX_FROZEN_PLAN_BYTES: usize = FROZEN_FIXED_BYTES + 4 * 128;

pub(super) fn encode(
    receipt: &ProductTemporalEvaluationReceiptV1,
    limits: ResultCodecLimitsV1,
) -> Result<Vec<u8>, ResultCodecErrorV1> {
    limits.validate()?;
    // Do not discard authenticated execution provenance, paired inputs, or
    // resource measurements into this shared-behavior current-result profile.
    if receipt.execution_evaluator.is_some()
        || receipt.paired_input_digest.is_some()
        || receipt.resource_metrics.is_some()
        || !matches!(
            receipt.product_plan.comparison_mode(),
            ProductComparisonModeV1::SharedBehavior
        )
        || resources::has_resource_sources(&receipt.product_plan)
    {
        return Err(ResultCodecErrorV1::Integrity("retained result profile"));
    }
    // Check every count and the entire output size before any output reserve or
    // allocating canonical validator. The first pass never invokes subcodecs
    // that allocate; it measures the bounded existing frozen-plan envelope.
    let mut measured = Writer::measure(limits.max_bytes);
    write_product(&mut measured, receipt, limits)?;
    receipt
        .validate_integrity()
        .map_err(|_| ResultCodecErrorV1::Integrity("product temporal receipt"))?;
    let mut writer = Writer::reserve(measured.len())?;
    write_product(&mut writer, receipt, limits)?;
    writer.finish()
}

pub(super) fn decode(
    bytes: &[u8],
    limits: ResultCodecLimitsV1,
) -> Result<ProductTemporalEvaluationReceiptV1, ResultCodecErrorV1> {
    limits.validate()?;
    let mut reader = Reader::new(bytes, limits.max_bytes)?;
    if reader.slice(DOMAIN.len())? != DOMAIN {
        return Err(ResultCodecErrorV1::Encoding);
    }
    let holdout = read_holdout(&mut reader)?;
    let product_plan = read_product_plan(&mut reader, limits)?;
    let candidate = read_temporal_receipt(&mut reader, limits)?;
    let baseline = read_temporal_receipt(&mut reader, limits)?;
    let metrics = reader.rows(limits.metrics, /*minimum_bytes*/ 69, |reader| {
        Ok(MetricGateV1 {
            metric_id: reader.id()?,
            direction: read_direction(reader)?,
            candidate: EvaluationIntervalV1 {
                lower: reader.fixed()?,
                upper: reader.fixed()?,
            },
            baseline: EvaluationIntervalV1 {
                lower: reader.fixed()?,
                upper: reader.fixed()?,
            },
            safety_floor: read_optional_fixed(reader)?,
            support_digest: reader.digest()?,
        })
    })?;
    let receipt = ProductTemporalEvaluationReceiptV1 {
        holdout,
        product_plan,
        candidate,
        baseline,
        metrics,
        estimate_receipt_digest: reader.digest()?,
        support_audit_digest: reader.digest()?,
        confidence_receipt_digest: reader.digest()?,
        snapshot_ids: reader.rows(limits.snapshot_ids, /*minimum_bytes*/ 3, Reader::id)?,
        future_window_ids: reader.rows(
            limits.future_window_ids,
            /*minimum_bytes*/ 3,
            Reader::id,
        )?,
        execution_digest: reader.digest()?,
        authority: reader.authority()?,
        receipt_seal: reader.digest()?,
        execution_evaluator: None,
        paired_input_digest: None,
        resource_metrics: None,
    };
    reader.finish()?;
    receipt
        .validate_integrity()
        .map_err(|_| ResultCodecErrorV1::Integrity("product temporal receipt"))?;
    Ok(receipt)
}

fn write_product(
    writer: &mut Writer,
    receipt: &ProductTemporalEvaluationReceiptV1,
    limits: ResultCodecLimitsV1,
) -> Result<(), ResultCodecErrorV1> {
    writer.put(DOMAIN)?;
    write_holdout(writer, &receipt.holdout)?;
    write_product_plan(writer, &receipt.product_plan, limits)?;
    write_temporal_receipt(writer, &receipt.candidate, limits)?;
    write_temporal_receipt(writer, &receipt.baseline, limits)?;
    writer.rows(&receipt.metrics, limits.metrics, |writer, metric| {
        writer.id(&metric.metric_id)?;
        write_direction(writer, metric.direction)?;
        for interval in [metric.candidate, metric.baseline] {
            writer.fixed(interval.lower)?;
            writer.fixed(interval.upper)?;
        }
        write_optional_fixed(writer, metric.safety_floor)?;
        writer.digest(metric.support_digest)
    })?;
    writer.digest(receipt.estimate_receipt_digest)?;
    writer.digest(receipt.support_audit_digest)?;
    writer.digest(receipt.confidence_receipt_digest)?;
    writer.rows(&receipt.snapshot_ids, limits.snapshot_ids, Writer::id)?;
    writer.rows(
        &receipt.future_window_ids,
        limits.future_window_ids,
        Writer::id,
    )?;
    writer.digest(receipt.execution_digest)?;
    writer.authority(receipt.authority)?;
    writer.digest(receipt.receipt_seal)
}

fn write_holdout(
    writer: &mut Writer,
    receipt: &FinalHoldoutJournalReceiptV1,
) -> Result<(), ResultCodecErrorV1> {
    let tag = match receipt.disposition {
        HoldoutUseDispositionV1::Recorded => 0,
        HoldoutUseDispositionV1::IdempotentReplay => 1,
    };
    writer.byte(tag)?;
    writer.u64(receipt.sequence)?;
    writer.digest(receipt.record_digest)?;
    writer.digest(receipt.head_digest)?;
    write_holdout_use_receipt(writer, &receipt.use_receipt)?;
    writer.authority(receipt.authority)
}

fn read_holdout(
    reader: &mut Reader<'_>,
) -> Result<FinalHoldoutJournalReceiptV1, ResultCodecErrorV1> {
    let disposition = match reader.byte()? {
        0 => HoldoutUseDispositionV1::Recorded,
        1 => HoldoutUseDispositionV1::IdempotentReplay,
        _ => return Err(ResultCodecErrorV1::Encoding),
    };
    Ok(FinalHoldoutJournalReceiptV1 {
        disposition,
        sequence: reader.u64()?,
        record_digest: reader.digest()?,
        head_digest: reader.digest()?,
        use_receipt: read_holdout_use_receipt(reader)?,
        authority: reader.authority()?,
    })
}

fn write_product_plan(
    writer: &mut Writer,
    plan: &ProductFrozenEvaluationPlanV1,
    limits: ResultCodecLimitsV1,
) -> Result<(), ResultCodecErrorV1> {
    let frozen = &plan.frozen_plan;
    let length = [
        &frozen.plan_id,
        &frozen.candidate_id,
        &frozen.baseline_id,
        &frozen.final_holdout_window_id,
    ]
    .into_iter()
    .try_fold(FROZEN_FIXED_BYTES, |length, id| {
        length
            .checked_add(id.as_str().len())
            .ok_or(ResultCodecErrorV1::Capacity)
    })?;
    writer.usize(length, MAX_FROZEN_PLAN_BYTES)?;
    if writer.is_measuring() {
        writer.measure_opaque(length)?;
    } else {
        let bytes = encode_holdout_plan(frozen)
            .map_err(|_| ResultCodecErrorV1::Integrity("frozen plan"))?;
        if bytes.len() != length {
            return Err(ResultCodecErrorV1::Encoding);
        }
        writer.put(&bytes)?;
    }
    writer.rows(&plan.metric_roles, limits.metrics, |writer, contract| {
        writer.id(&contract.metric_id)?;
        match contract.role {
            MetricRoleV2::PrimarySuperiority {
                minimum_improvement,
            } => {
                writer.byte(/*value*/ 0)?;
                writer.fixed(minimum_improvement)
            }
            MetricRoleV2::NonInferiority { maximum_regression } => {
                writer.byte(/*value*/ 1)?;
                writer.fixed(maximum_regression)
            }
            MetricRoleV2::AbsoluteConstraint => writer.byte(/*value*/ 2),
        }
    })?;
    writer.rows(
        &plan.metric_contracts,
        limits.metrics,
        |writer, contract| {
            writer.id(&contract.metric_id)?;
            write_direction(writer, contract.direction)?;
            write_optional_fixed(writer, contract.safety_floor)
        },
    )?;
    writer.rows(&plan.metric_sources, limits.metrics, |writer, source| {
        writer.id(&source.metric_id)?;
        writer.byte(source.source.tag())
    })?;
    writer.digest(plan.base_estimand_digest)?;
    writer.digest(plan.candidate_temporal_plan_digest)?;
    writer.digest(plan.baseline_temporal_plan_digest)?;
    writer.digest(plan.final_cohort_digest)?;
    writer.digest(plan.cohort_receipt_seal)?;
    writer.byte(0)?;
    writer.digest(plan.receipt_seal)
}

fn read_product_plan(
    reader: &mut Reader<'_>,
    limits: ResultCodecLimitsV1,
) -> Result<ProductFrozenEvaluationPlanV1, ResultCodecErrorV1> {
    let length = reader.usize(MAX_FROZEN_PLAN_BYTES)?;
    let frozen_plan = decode_holdout_plan(reader.slice(length)?)
        .map_err(|_| ResultCodecErrorV1::Integrity("frozen plan"))?;
    let metric_roles = reader.rows(limits.metrics, /*minimum_bytes*/ 4, |reader| {
        let metric_id = reader.id()?;
        let role = match reader.byte()? {
            0 => MetricRoleV2::PrimarySuperiority {
                minimum_improvement: reader.fixed()?,
            },
            1 => MetricRoleV2::NonInferiority {
                maximum_regression: reader.fixed()?,
            },
            2 => MetricRoleV2::AbsoluteConstraint,
            _ => return Err(ResultCodecErrorV1::Encoding),
        };
        Ok(MetricRoleContractV2 { metric_id, role })
    })?;
    let metric_contracts = reader.rows(limits.metrics, /*minimum_bytes*/ 5, |reader| {
        Ok(MetricContractV1 {
            metric_id: reader.id()?,
            direction: read_direction(reader)?,
            safety_floor: read_optional_fixed(reader)?,
        })
    })?;
    let metric_sources = reader.rows(limits.metrics, /*minimum_bytes*/ 4, |reader| {
        let metric_id = reader.id()?;
        let source = match reader.byte()? {
            0 => ProductMetricSourceV1::Ips,
            1 => ProductMetricSourceV1::Snips,
            2 => ProductMetricSourceV1::DoublyRobust,
            _ => return Err(ResultCodecErrorV1::Encoding),
        };
        Ok(ProductMetricSourceContractV1 { metric_id, source })
    })?;
    let plan = ProductFrozenEvaluationPlanV1 {
        frozen_plan,
        metric_roles,
        metric_contracts,
        metric_sources,
        base_estimand_digest: reader.digest()?,
        candidate_temporal_plan_digest: reader.digest()?,
        baseline_temporal_plan_digest: reader.digest()?,
        final_cohort_digest: reader.digest()?,
        cohort_receipt_seal: reader.digest()?,
        comparison: match reader.byte()? {
            0 => ProductComparisonModeV1::SharedBehavior,
            _ => return Err(ResultCodecErrorV1::Encoding),
        },
        receipt_seal: reader.digest()?,
    };
    plan.validate_integrity()
        .map_err(|_| ResultCodecErrorV1::Integrity("product plan"))?;
    Ok(plan)
}

fn write_direction(
    writer: &mut Writer,
    direction: EvaluationDirectionV1,
) -> Result<(), ResultCodecErrorV1> {
    let tag = match direction {
        EvaluationDirectionV1::Maximize => 0,
        EvaluationDirectionV1::Minimize => 1,
    };
    writer.byte(tag)
}

fn read_direction(reader: &mut Reader<'_>) -> Result<EvaluationDirectionV1, ResultCodecErrorV1> {
    match reader.byte()? {
        0 => Ok(EvaluationDirectionV1::Maximize),
        1 => Ok(EvaluationDirectionV1::Minimize),
        _ => Err(ResultCodecErrorV1::Encoding),
    }
}

fn write_optional_fixed(
    writer: &mut Writer,
    value: Option<FixedQ32>,
) -> Result<(), ResultCodecErrorV1> {
    match value {
        Some(value) => {
            writer.byte(/*value*/ 1)?;
            writer.fixed(value)
        }
        None => writer.byte(/*value*/ 0),
    }
}

fn read_optional_fixed(reader: &mut Reader<'_>) -> Result<Option<FixedQ32>, ResultCodecErrorV1> {
    match reader.byte()? {
        0 => Ok(None),
        1 => Ok(Some(reader.fixed()?)),
        _ => Err(ResultCodecErrorV1::Encoding),
    }
}
