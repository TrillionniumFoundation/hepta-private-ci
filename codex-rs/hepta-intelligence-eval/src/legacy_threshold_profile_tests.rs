//! Both diagnostics remain non-authorizing and retain distinct original digests.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn historical_failed_metric_precedence_and_current_incomplete_precedence_remain_explicit() {
    let id = |value: &str| StableId::new(value).expect("fixture id");
    let request = EvaluationRequest {
        evaluation_id: id("classification-profile"),
        evaluator_id: id("evaluator"),
        candidate_id: id("candidate"),
        candidate_producer_id: id("producer"),
        baseline_id: id("baseline"),
        objective_digest: Digest32::of_bytes(b"objective"),
        comparisons: vec![
            MetricComparison {
                metric_id: id("known-regression"),
                direction: Direction::Minimize,
                candidate: FixedQ32::ONE,
                baseline: FixedQ32::ZERO,
                minimum_delta: FixedQ32::ZERO,
                hard: true,
                support_digest: Digest32::of_bytes(b"known-support"),
            },
            MetricComparison {
                metric_id: id("unknown-support"),
                direction: Direction::Maximize,
                candidate: FixedQ32::ONE,
                baseline: FixedQ32::ZERO,
                minimum_delta: FixedQ32::ZERO,
                hard: false,
                support_digest: Digest32::ZERO,
            },
        ],
    };
    let historical = evaluate_legacy_failed_metrics_first_v1(request.clone()).unwrap();
    let current = crate::evaluate(request.clone()).unwrap();
    assert_eq!(historical.disposition, Disposition::Ineligible);
    assert_eq!(current.disposition, Disposition::InsufficientEvidence);
    assert_eq!(historical.failed_metrics, vec![id("known-regression")]);
    assert_eq!(historical.failed_metrics, current.failed_metrics);
    assert_ne!(historical.evidence_digest, current.evidence_digest);
    let mut reversed = request.clone();
    reversed.comparisons.reverse();
    assert_eq!(
        evaluate_legacy_failed_metrics_first_v1(reversed.clone()).unwrap(),
        historical
    );
    assert_eq!(crate::evaluate(reversed).unwrap(), current);
    let mut complete = request;
    complete.comparisons[1].support_digest = Digest32::of_bytes(b"complete-support");
    assert_eq!(
        evaluate_legacy_failed_metrics_first_v1(complete.clone()).unwrap(),
        crate::evaluate(complete).unwrap()
    );
}
