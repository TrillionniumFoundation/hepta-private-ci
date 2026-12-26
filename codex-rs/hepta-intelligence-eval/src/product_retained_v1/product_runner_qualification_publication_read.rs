//! Historical bytes and current-use verification remain distinct operations.

use super::*;

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Read the original whole qualification after actual source/authority checks.
    /// This invokes no qualification decision, provider, estimator, sink or append.
    pub fn read_retained_qualification_v1<
        A: HoldoutAnchorAuthorityV1,
        B: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        source: &mut ProductQualificationSourceV1<'_, A>,
        retained: &mut RetainedProductQualificationV1<B>,
    ) -> Result<Option<RetainedProductQualificationReceiptV1>, ProductInputRetentionErrorV1> {
        let source = self.qualification_source(source)?;
        let Some(capsule) = read_checked_capsule(&source, retained)? else {
            return Ok(None);
        };
        Ok(Some(RetainedProductQualificationReceiptV1 {
            capsule,
            source_digest: source.digest,
            delivery: ProductQualificationDeliveryV1::HistoricalReadback,
            anchor: retained.anchor(),
        }))
    }

    /// Apply the original current-use verifier to the exact retained evidence.
    /// Uses current host trust/time/duration policy, not the historical defaults.
    /// No receipt, publication, holdout use or effect authority is created here.
    pub fn revalidate_retained_qualification_v1<
        A: HoldoutAnchorAuthorityV1,
        B: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        source: &mut ProductQualificationSourceV1<'_, A>,
        retained: &mut RetainedProductQualificationV1<B>,
        current: ProductQualificationCurrentUseV1<'_>,
    ) -> Result<Option<SignedEvaluationDecisionV1>, ProductInputRetentionErrorV1> {
        if current.clock_profile != retained.policy.clock_profile {
            return Err(ProductInputRetentionErrorV1::Binding(
                "current qualification clock profile",
            ));
        }
        let source = self.qualification_source(source)?;
        let Some(capsule) = read_checked_capsule(&source, retained)? else {
            return Ok(None);
        };
        let timing = match (&capsule.request.timing, current.timing) {
            (
                StoredQualificationTimingV1::Qualification,
                ProductQualificationCurrentTimingV1::Qualification,
            ) => ProductTimingEvidenceV1::Qualification,
            (
                StoredQualificationTimingV1::SystemLongitudinal { timing, .. },
                ProductQualificationCurrentTimingV1::SystemLongitudinal {
                    minimum_window_micros,
                },
            ) => ProductTimingEvidenceV1::SystemLongitudinal {
                timing,
                minimum_window_micros,
            },
            _ => {
                return Err(ProductInputRetentionErrorV1::Binding(
                    "current qualification scope",
                ));
            }
        };
        let temporal = source.result.receipt();
        let bundle = self.qualification_bundle(temporal, &capsule.request.context)?;
        let decision = crate::product_retained_v1::revalidate_product_qualification_v1(
            &capsule.receipt,
            bundle,
            temporal.product_plan.metric_roles.clone(),
            &capsule.request.evidence,
            timing,
            current.verifier,
            current.now,
        )?;
        Ok(Some(decision))
    }
}

fn read_checked_capsule<A: HoldoutAnchorAuthorityV1>(
    source: &SourceSnapshot,
    retained: &mut RetainedProductQualificationV1<A>,
) -> Result<Option<StoredQualificationCapsuleV1>, ProductInputRetentionErrorV1> {
    check_binding(source, retained)?;
    retained.ensure_current()?;
    let Some(bytes) = retained.journal.publication_bytes() else {
        return Ok(None);
    };
    let limits = retained.policy.codec()?;
    let capsule = qualification_codec::decode_capsule(bytes, limits)?;
    let temporal = source.result.receipt();
    let frozen = &temporal.product_plan.frozen_plan;
    let receipt = &capsule.receipt;
    let decision = &receipt.decision.decision;
    if receipt.temporal_execution_digest != temporal.execution_digest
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
