//! New computations and private receipt checks for the V2 retained owner.

use super::*;
use std::time::Instant;

pub(super) fn input_origin(origin: StoredInputOriginV2) -> ProductEvaluationInputOriginV1 {
    match origin {
        StoredInputOriginV2::FreshProvider => ProductEvaluationInputOriginV1::FreshProvider,
        StoredInputOriginV2::RetainedInputs => ProductEvaluationInputOriginV1::RetainedInputs,
    }
}

/// Decode only the original owner's independently acknowledged bytes. The
/// original top-level local seal alone does not bind every raw ACK field.
pub(super) fn verified_stored_result<A: HoldoutAnchorAuthorityV1>(
    product: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &RetainedProductEvaluationV2<A>,
    consumed: &FinalHoldoutJournalReceiptV1,
) -> Result<Option<ProductTemporalEvaluationReceiptV1>, ProductInputRetentionErrorV1> {
    let Some(stored) = retained.journal.result() else {
        return Ok(None);
    };
    let receipt = result_codec::decode(stored.bytes, retained.policy.result_codec(product)?)?;
    if &receipt.holdout != consumed {
        return Err(ProductInputRetentionErrorV1::Binding(
            "complete original holdout acknowledgment",
        ));
    }
    if &receipt.product_plan != product
        || receipt.candidate.evaluation_id != candidate.evaluation_id
        || receipt.baseline.evaluation_id != baseline.evaluation_id
        || receipt.candidate.plan_digest != candidate.plan_digest
        || receipt.baseline.plan_digest != baseline.plan_digest
        || receipt.execution_digest != stored.execution_digest
        || Some(stored.raw_inputs_digest) != retained.journal.raw_inputs_digest()
    {
        return Err(ProductInputRetentionErrorV1::Binding(
            "complete retained result",
        ));
    }
    Ok(Some(receipt))
}

pub(super) fn compute<A: HoldoutAnchorAuthorityV1>(
    product: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationPlan,
    baseline: &TemporalEvaluationPlan,
    retained: &mut RetainedProductEvaluationV2<A>,
    consumed: ConfirmedHoldoutConsumptionV1,
    origin: StoredInputOriginV2,
) -> Result<RetainedProductTemporalEvaluationV2, ProductInputRetentionErrorV1> {
    // A pre-existing complete result must match the actual original ACK, not
    // merely have a locally valid seal or the same execution digest.
    if let Some(previous) =
        verified_stored_result(product, candidate, baseline, retained, consumed.receipt())?
    {
        previous.validate_current_numeric_profile()?;
    }
    let bytes = retained
        .journal
        .input_bytes()
        .ok_or(ProductInputRetentionErrorV1::Binding(
            "missing retained inputs",
        ))?;
    let raw_inputs_digest = Digest32::of_bytes(bytes);
    let inputs = product_input_codec::decode(bytes, retained.policy.input_codec())?;
    let attempt_id = retained.journal.begin_compute()?;
    retained.acknowledge_append()?;
    let start = Instant::now();
    let computed =
        execution::compute_from_owner_inputs(product, candidate, baseline, consumed, inputs);
    let compute_ns = u64::try_from(start.elapsed().as_nanos()).unwrap_or(u64::MAX);
    let result = computed
        .map_err(ProductInputRetentionErrorV1::from)
        .and_then(|receipt| {
            let encoded = result_codec::encode(&receipt, retained.policy.result_codec(product)?)?;
            if retained
                .journal
                .result()
                .is_some_and(|previous| previous.bytes != encoded.as_slice())
            {
                return Err(ProductInputRetentionErrorV1::Binding(
                    "retained result changed",
                ));
            }
            Ok((receipt, encoded))
        });
    let (receipt, encoded) = match result {
        Ok(value) => value,
        Err(error) => {
            // Logical computation/encoding failures still finish this attempt.
            // An I/O uncertainty from this append is returned immediately: no
            // second frame is attempted to turn an unknown write into failure.
            let mut bytes = b"hepta.intelligence-eval.retained-result-error.v2\0".to_vec();
            bytes.extend_from_slice(format!("{error:?}").as_bytes());
            retained.journal.finish_compute(
                attempt_id,
                ProductComputeOutcomeV1::Failure(Digest32::of_bytes(&bytes)),
                compute_ns,
            )?;
            retained.acknowledge_append()?;
            return Err(error);
        }
    };
    if retained.journal.result().is_some() {
        retained.journal.finish_compute(
            attempt_id,
            ProductComputeOutcomeV1::Success(receipt.execution_digest),
            compute_ns,
        )?;
    } else {
        retained.journal.finish_with_result(
            attempt_id,
            receipt.execution_digest,
            compute_ns,
            origin,
            raw_inputs_digest,
            encoded,
        )?;
    }
    retained.acknowledge_append()?;
    let delivery = match origin {
        StoredInputOriginV2::FreshProvider => ProductEvaluationResultDeliveryV2::FreshComputation,
        StoredInputOriginV2::RetainedInputs => ProductEvaluationResultDeliveryV2::NewRecomputation,
    };
    Ok(RetainedProductTemporalEvaluationV2 {
        receipt,
        raw_inputs_digest,
        attempt_id,
        input_origin: input_origin(origin),
        compute_ns,
        delivery,
        anchor: retained.anchor(),
    })
}
