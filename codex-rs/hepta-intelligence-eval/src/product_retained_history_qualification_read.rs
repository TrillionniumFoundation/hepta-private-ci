//! Raw history is never a current-use decision.

use super::*;

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Return the original capsule only after exact source and authority checks.
    pub fn read_historical_retained_qualification_v1<
        A: HoldoutAnchorAuthorityV1,
        B: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        source: &mut HistoricalProductQualificationSourceV1<'_, A>,
        retained: &mut HistoricalProductQualificationV1<B>,
    ) -> Result<Option<HistoricalRetainedProductQualificationV1>, ProductInputRetentionErrorV1>
    {
        let source = self.historical_qualification_source(source)?;
        let Some(capsule) = read_checked_capsule(&source, retained)? else {
            return Ok(None);
        };
        let original_bytes = retained
            .journal
            .publication_bytes()
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "missing original capsule",
            ))?
            .to_vec();
        Ok(Some(HistoricalRetainedProductQualificationV1 {
            original_bytes,
            capsule,
            source_digest: source.digest,
            delivery: ProductQualificationDeliveryV1::HistoricalReadback,
            anchor: retained.anchor(),
        }))
    }
}

fn read_checked_capsule<A: HoldoutAnchorAuthorityV1>(
    source: &SourceSnapshot,
    retained: &mut HistoricalProductQualificationV1<A>,
) -> Result<Option<StoredQualificationCapsuleV1>, ProductInputRetentionErrorV1> {
    check_binding(source, retained)?;
    retained.ensure_current()?;
    let Some(bytes) = retained.journal.publication_bytes() else {
        return Ok(None);
    };
    let limits = qualification_limits(retained.policy)?;
    let capsule = qualification_codec::decode_capsule(bytes, limits)?;
    if qualification_codec::encode_capsule(&capsule, limits)?.as_slice() != bytes {
        return Err(ProductInputRetentionErrorV1::Binding(
            "noncanonical historical capsule",
        ));
    }
    let temporal = source.result.receipt();
    let frozen = &temporal.product_plan.frozen_plan;
    let receipt = &capsule.receipt;
    let decision = &receipt.decision.decision;
    if receipt.numeric_profile()? != temporal.numeric_profile()?
        || receipt.temporal_execution_digest != temporal.execution_digest
        || receipt.candidate_id != frozen.candidate_id
        || receipt.objective_digest != frozen.objective_digest
        || receipt.dataset_digest != frozen.dataset_digest
        || receipt.claim_scope != frozen.claim_scope
        || receipt.snapshot_ids != temporal.snapshot_ids
        || decision.evaluation_id != frozen.plan_id
        || decision.candidate_id != frozen.candidate_id
        || decision.baseline_id != frozen.baseline_id
    {
        return Err(ProductInputRetentionErrorV1::Binding(
            "complete qualification temporal source",
        ));
    }
    match (&capsule.request.timing, receipt.claim_scope) {
        (StoredQualificationTimingV1::Qualification, EvaluationClaimScopeV1::Qualification)
        | (
            StoredQualificationTimingV1::SystemLongitudinal { .. },
            EvaluationClaimScopeV1::SystemLongitudinal,
        ) => {}
        _ => {
            return Err(ProductInputRetentionErrorV1::Binding(
                "historical qualification scope",
            ));
        }
    }
    let publication = publication_digest(
        retained.job,
        retained.contract,
        &capsule.request,
        &receipt.decision,
        limits,
    )?;
    if publication != receipt.publication_digest {
        return Err(ProductInputRetentionErrorV1::Binding(
            "complete qualification publication",
        ));
    }
    Ok(Some(capsule))
}
