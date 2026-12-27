//! Original V1 threshold precedence for explicitly trusted compatibility.
//! No signed qualification, selection or effect authority is produced.
use super::*;

pub fn evaluate_legacy_failed_metrics_first_v1(
    mut request: EvaluationRequest,
) -> Result<EvaluationReceipt, Error> {
    if request.evaluator_id == request.candidate_producer_id {
        return Err(Error::SelfEvaluation);
    }
    if request.objective_digest.is_zero() {
        return Err(Error::EmptyDigest("objective"));
    }
    if request.comparisons.len() > MAX_METRICS {
        return Err(Error::MetricLimitExceeded);
    }

    request
        .comparisons
        .sort_by(|left, right| left.metric_id.cmp(&right.metric_id));
    let mut seen = BTreeSet::new();
    let mut failed_metrics = Vec::new();
    let mut insufficient = request.comparisons.is_empty();
    for metric in &request.comparisons {
        if !seen.insert(metric.metric_id.clone()) {
            return Err(Error::DuplicateMetric(metric.metric_id.to_string()));
        }
        if metric.support_digest.is_zero() {
            insufficient = true;
            continue;
        }
        let delta = match metric.direction {
            Direction::Maximize => subtract(metric.candidate, metric.baseline)?,
            Direction::Minimize => subtract(metric.baseline, metric.candidate)?,
        };
        if delta.raw() < metric.minimum_delta.raw() {
            failed_metrics.push(metric.metric_id.clone());
        }
    }

    let disposition = if !failed_metrics.is_empty() {
        Disposition::Ineligible
    } else if insufficient {
        Disposition::InsufficientEvidence
    } else {
        Disposition::EligibleForFurtherReview
    };
    let evidence_digest = digest(&request, disposition, &failed_metrics);
    Ok(EvaluationReceipt {
        evaluation_id: request.evaluation_id,
        candidate_id: request.candidate_id,
        baseline_id: request.baseline_id,
        disposition,
        failed_metrics,
        evidence_digest,
    })
}

#[cfg(test)]
use evaluate_legacy_failed_metrics_first_v1 as evaluate;
#[cfg(test)]
#[path = "legacy_threshold_original_tests.rs"]
mod original_tests;
#[cfg(test)]
#[path = "legacy_threshold_profile_tests.rs"]
mod profile_tests;
