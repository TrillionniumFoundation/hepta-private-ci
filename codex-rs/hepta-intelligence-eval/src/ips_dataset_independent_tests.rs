//! Point-estimator boundary fixtures; no scientific independence or adoption.
use super::*;
use crate::DoublyRobustActionMassV1;
use crate::OpeAction;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn id(s: &str) -> StableId {
    StableId::new(s).expect("fixture id")
}
fn digest(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn fixture() -> (OpePlan, Vec<OpeRow>, Vec<DoublyRobustPolicySourceV1>) {
    let half = ProbabilityQ32::from_raw(1_u64 << 31).expect("half");
    let actions: Vec<_> = ["left", "right", "abstain"]
        .into_iter()
        .enumerate()
        .map(|(i, s)| OpeAction {
            action_id: id(s),
            behavior_probability: if i < 2 { half } else { ProbabilityQ32::ZERO },
            evaluation_probability: if i == 0 {
                ProbabilityQ32::ONE
            } else {
                ProbabilityQ32::ZERO
            },
            predicted_outcome: FixedQ32::ONE,
        })
        .collect();
    let source = DoublyRobustPolicySourceV1 {
        decision_id: id("actual-decision"),
        original_source_digest: digest("original source"),
        complete_candidates: true,
        actions: actions
            .iter()
            .map(|a| DoublyRobustActionMassV1 {
                action_id: a.action_id.clone(),
                behavior: a.behavior_probability,
                baseline: a.evaluation_probability,
                candidate: a.evaluation_probability,
            })
            .collect(),
    };
    let row = OpeRow {
        decision_id: source.decision_id.clone(),
        chosen_action: id("left"),
        complete_candidates: true,
        actions,
        finalized_outcome: Some(FixedQ32::ZERO),
        outcome_observed_at: 30,
        outcome_evidence: digest("original outcome"),
        outcome_model_evidence: digest("untrusted asserted prediction"),
    };
    (
        OpePlan {
            plan_digest: digest("point-estimand"),
            outcome_watermark: 30,
            minimum_rows: 1,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(2_i64 << 32),
        },
        vec![row],
        vec![source],
    )
}
fn evaluate(
    plan: &OpePlan,
    rows: &[OpeRow],
    source: &[DoublyRobustPolicySourceV1],
) -> DatasetIndependentIpsReceiptV1 {
    IpsOnlyDatasetIndependentV1::freeze(source)
        .expect("complete source")
        .evaluate(EvaluationPolicySideV1::Candidate, plan, rows, source)
        .expect("supported IPS")
}

#[test]
fn positive_behavior_actions_need_no_outcome_training_and_identical_policies_have_zero_difference()
{
    let (plan, rows, source) = fixture();
    let ips = IpsOnlyDatasetIndependentV1::freeze(&source).expect("IPS source");
    let a = ips
        .evaluate(EvaluationPolicySideV1::Baseline, &plan, &rows, &source)
        .expect("baseline");
    let b = ips
        .evaluate(EvaluationPolicySideV1::Candidate, &plan, &rows, &source)
        .expect("candidate");
    assert_eq!(a.ips(), FixedQ32::ZERO);
    assert_eq!(a.ips(), b.ips());
    assert_eq!(a.rows(), 1);
    assert_eq!(a.effective_sample_size(), FixedQ32::ONE);
    assert_eq!(a.maximum_observed_weight(), FixedQ32::from_raw(2_i64 << 32));
    assert_eq!(
        a.schema(),
        IpsEstimatorSchemaV1::IpsOnlyDatasetIndependentConstantZeroV1
    );
    assert_eq!(a.authority(), AuthorityPosture::DENY_ALL);
    assert_ne!(
        ips.source_digest(),
        DoublyRobustStructuralZeroV1::freeze(&source)
            .expect("DR source")
            .source_digest()
    );
    assert_ne!(a.evidence_digest(), b.evidence_digest());
    assert_eq!(rows[0].actions.len(), 3);
}

#[test]
fn nuisance_is_fixed_before_labels_and_caller_predictions_cannot_change_ips() {
    let (plan, mut rows, source) = fixture();
    let original = rows.clone();
    let zero = evaluate(&plan, &rows, &source);
    assert_eq!(rows, original);
    for action in &mut rows[0].actions {
        action.predicted_outcome = FixedQ32::ZERO;
    }
    rows[0].outcome_model_evidence = Digest32::ZERO;
    assert_eq!(evaluate(&plan, &rows, &source), zero);
    rows[0].finalized_outcome = Some(FixedQ32::ONE);
    let one = evaluate(&plan, &rows, &source);
    assert_eq!(one.ips(), FixedQ32::from_raw(2_i64 << 32));
    assert_eq!(one.snips(), FixedQ32::ONE);
    assert_eq!(one.nuisance_digest(), zero.nuisance_digest());
    assert_ne!(one.evidence_digest(), zero.evidence_digest());
}

#[test]
fn complete_abstain_current_source_and_frozen_policy_cannot_be_substituted() {
    let (plan, rows, source) = fixture();
    let ips = IpsOnlyDatasetIndependentV1::freeze(&source).expect("freeze");
    let mut current = source.clone();
    current[0].original_source_digest = digest("changed source");
    assert!(
        ips.evaluate(EvaluationPolicySideV1::Candidate, &plan, &rows, &current)
            .is_err()
    );
    let mut changed = rows.clone();
    changed[0].actions.pop();
    assert!(
        ips.evaluate(EvaluationPolicySideV1::Candidate, &plan, &changed, &source)
            .is_err()
    );
    let mut unsupported = source.clone();
    unsupported[0].actions[0].candidate = ProbabilityQ32::ZERO;
    unsupported[0].actions[2].candidate = ProbabilityQ32::ONE;
    assert!(IpsOnlyDatasetIndependentV1::freeze(&unsupported).is_err());
    let mut changed = rows;
    changed[0].actions[0].evaluation_probability = ProbabilityQ32::ZERO;
    changed[0].actions[1].evaluation_probability = ProbabilityQ32::ONE;
    assert!(
        ips.evaluate(EvaluationPolicySideV1::Candidate, &plan, &changed, &source)
            .is_err()
    );
}

#[test]
fn unknown_outcomes_evidence_weight_and_support_gates_are_preserved() {
    let (plan, rows, source) = fixture();
    let ips = IpsOnlyDatasetIndependentV1::freeze(&source).expect("freeze");
    let mut pending = rows.clone();
    pending[0].finalized_outcome = None;
    assert_eq!(
        ips.evaluate(EvaluationPolicySideV1::Candidate, &plan, &pending, &source),
        Err(DatasetIndependentIpsErrorV1::Estimate(
            OpeError::PendingOutcome
        ))
    );
    let mut missing = rows.clone();
    missing[0].outcome_evidence = Digest32::ZERO;
    assert_eq!(
        ips.evaluate(EvaluationPolicySideV1::Candidate, &plan, &missing, &source),
        Err(DatasetIndependentIpsErrorV1::Estimate(
            OpeError::MissingEvidence
        ))
    );
    let mut narrow = plan.clone();
    narrow.maximum_weight = FixedQ32::ONE;
    assert_eq!(
        ips.evaluate(EvaluationPolicySideV1::Candidate, &narrow, &rows, &source),
        Err(DatasetIndependentIpsErrorV1::Estimate(
            OpeError::WeightLimit
        ))
    );
    let mut unsupported = rows;
    unsupported[0].chosen_action = id("right");
    assert_eq!(
        ips.evaluate(
            EvaluationPolicySideV1::Candidate,
            &plan,
            &unsupported,
            &source
        ),
        Err(DatasetIndependentIpsErrorV1::Estimate(
            OpeError::InsufficientSupport
        ))
    );
}
