//! Reconstruct the bundle with only the original retained holdout plan and use.
use super::codec::Claim;
use super::json::exact;
use super::json::invalid;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;

pub(super) fn read_bundle(
    value: &Value,
    retained: &FinalHoldoutJournalRecordV1,
) -> Result<IndependentEvaluationBundleV1, crate::AgentdError> {
    let f = exact(
        value,
        &[
            "evaluation_id",
            "candidate_id",
            "baseline_id",
            "claim_scope",
            "generator",
            "evaluator",
            "plan_digest",
            "objective_digest",
            "dataset_digest",
            "estimand_digest",
            "estimate_receipt_digest",
            "support_audit_digest",
            "confidence_receipt_digest",
            "retention_receipt_digests",
            "unlearning_receipt_digest",
            "snapshot_ids",
            "future_window_ids",
            "family_alpha_ppm",
            "simultaneous_comparisons",
            "metrics",
        ],
    )?;
    if f["claim_scope"] != "system-longitudinal"
        || Digest32::read(&f["plan_digest"])? != retained.plan.plan_digest
    {
        return Err(invalid("bundle is not the original retained holdout plan"));
    }
    Ok(IndependentEvaluationBundleV1 {
        evaluation_id: StableId::read(&f["evaluation_id"])?,
        candidate_id: StableId::read(&f["candidate_id"])?,
        baseline_id: StableId::read(&f["baseline_id"])?,
        claim_scope: EvaluationClaimScopeV1::SystemLongitudinal,
        generator: AuthenticatedPrincipalV1::read(&f["generator"])?,
        evaluator: AuthenticatedPrincipalV1::read(&f["evaluator"])?,
        frozen_plan: retained.plan.clone(),
        holdout_use: retained.use_receipt.clone(),
        objective_digest: Digest32::read(&f["objective_digest"])?,
        dataset_digest: Digest32::read(&f["dataset_digest"])?,
        estimand_digest: Digest32::read(&f["estimand_digest"])?,
        estimate_receipt_digest: Digest32::read(&f["estimate_receipt_digest"])?,
        support_audit_digest: Digest32::read(&f["support_audit_digest"])?,
        confidence_receipt_digest: Digest32::read(&f["confidence_receipt_digest"])?,
        retention_receipt_digests: Vec::<Digest32>::read(&f["retention_receipt_digests"])?,
        unlearning_receipt_digest: Digest32::read(&f["unlearning_receipt_digest"])?,
        snapshot_ids: Vec::<StableId>::read(&f["snapshot_ids"])?,
        future_window_ids: Vec::<StableId>::read(&f["future_window_ids"])?,
        family_alpha_ppm: u32::read(&f["family_alpha_ppm"])?,
        simultaneous_comparisons: u32::read(&f["simultaneous_comparisons"])?,
        metrics: Vec::<MetricGateV1>::read(&f["metrics"])?,
    })
}
