//! Explicit strict-support estimator using the complete Current temporal pipeline.
//! The default temporal entry remains unchanged, including its numeric profile.

use super::*;
use crate::estimate_cluster_intervals_strict_support;

pub fn evaluate_temporal_holdout_strict_support(
    plan: &TemporalEvaluationPlan,
    training: &[OutcomeTrainingSample],
    targets: &[HeldOutTarget],
    observations: &[OpeRow],
    assignments: &[ClusterAssignment],
) -> Result<TemporalEvaluationReceipt, TemporalEvaluationError> {
    if plan.objective_digest.is_zero() {
        return Err(TemporalEvaluationError::MissingObjective);
    }
    if plan.plan_digest.is_zero() || plan.plan_digest != plan.canonical_digest()? {
        return Err(TemporalEvaluationError::PlanDigestMismatch);
    }
    if plan.ope.outcome_watermark < plan.fold.evaluation_start {
        return Err(TemporalEvaluationError::InvalidTimeline);
    }
    if targets.len() > MAX_EVALUATION_ROWS {
        return Err(TemporalEvaluationError::ResourceLimit);
    }
    if targets.len() != observations.len() || targets.len() != assignments.len() {
        return Err(TemporalEvaluationError::CohortMismatch);
    }
    let mut cells = 0_usize;
    for target in targets {
        cells = cells
            .checked_add(target.actions.len())
            .filter(|count| *count <= MAX_ACTION_CELLS)
            .ok_or(TemporalEvaluationError::ResourceLimit)?;
    }
    let fitted = fit_temporal_fold(&plan.fold, training, targets)?;
    let targets_by_id: BTreeMap<_, _> = targets
        .iter()
        .map(|target| (&target.decision_id, target))
        .collect();
    let predictions: BTreeMap<_, _> = fitted
        .predictions
        .iter()
        .map(|prediction| (&prediction.decision_id, &prediction.outcomes))
        .collect();
    let mut clusters = BTreeMap::new();
    for assignment in assignments {
        if clusters
            .insert(&assignment.decision_id, &assignment.cluster_id)
            .is_some()
        {
            return Err(TemporalEvaluationError::CohortMismatch);
        }
    }
    let mut principal_clusters = BTreeMap::new();
    let mut episode_clusters = BTreeMap::new();
    let mut seen = BTreeSet::new();
    let mut bound_rows = Vec::with_capacity(observations.len());
    for observation in observations {
        if !seen.insert(&observation.decision_id) {
            return Err(TemporalEvaluationError::CohortMismatch);
        }
        let target = targets_by_id
            .get(&observation.decision_id)
            .ok_or(TemporalEvaluationError::CohortMismatch)?;
        let cluster = clusters
            .get(&observation.decision_id)
            .ok_or(TemporalEvaluationError::CohortMismatch)?;
        bind_cluster(&mut principal_clusters, &target.principal_lineage, cluster)?;
        bind_cluster(&mut episode_clusters, &target.episode_lineage, cluster)?;
        // A temporal holdout must observe an outcome strictly after the
        // decision.  Equality is an immediate/coincident observation and
        // cannot establish a future window, even when it is otherwise
        // finalized and below the OPE watermark.
        if observation.outcome_observed_at <= target.decision_at {
            return Err(TemporalEvaluationError::OutcomeBeforeDecision);
        }
        let outputs = predictions
            .get(&observation.decision_id)
            .ok_or(TemporalEvaluationError::CohortMismatch)?;
        if observation.actions.len() != outputs.len() {
            return Err(TemporalEvaluationError::ActionMismatch);
        }
        let prediction_map: BTreeMap<_, _> = outputs.iter().cloned().collect();
        let mut action_ids = BTreeSet::new();
        for action in &observation.actions {
            if !action_ids.insert(&action.action_id)
                || !prediction_map.contains_key(&action.action_id)
            {
                return Err(TemporalEvaluationError::ActionMismatch);
            }
        }
        let mut row = observation.clone();
        row.outcome_model_evidence = fitted.model_digest;
        for action in &mut row.actions {
            action.predicted_outcome = *prediction_map
                .get(&action.action_id)
                .ok_or(TemporalEvaluationError::ActionMismatch)?;
        }
        bound_rows.push(row);
    }
    let estimate = estimate_cluster_intervals_strict_support(
        &plan.ope,
        &plan.confidence,
        &bound_rows,
        assignments,
    )?;
    let mut bytes = b"hepta.ope.temporal-holdout-pipeline.v2".to_vec();
    push_id(&mut bytes, &plan.evaluation_id);
    bytes.extend_from_slice(plan.plan_digest.as_array());
    bytes.extend_from_slice(plan.objective_digest.as_array());
    bytes.extend_from_slice(fitted.model_digest.as_array());
    bytes.extend_from_slice(fitted.predictions_digest.as_array());
    bytes.extend_from_slice(estimate.evidence_digest.as_array());
    let mut receipt = TemporalEvaluationReceipt {
        evaluation_id: plan.evaluation_id.clone(),
        plan_digest: plan.plan_digest,
        model_digest: fitted.model_digest,
        predictions_digest: fitted.predictions_digest,
        estimate,
        evidence_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
        receipt_seal: Digest32::ZERO,
    };
    receipt.receipt_seal = temporal_receipt_seal(&receipt)?;
    Ok(receipt)
}
