//! Synthetic estimator wiring tests; supplied sources are not owner evidence.
use super::*;
use crate::DoublyRobustActionMassV1;
use crate::DoublyRobustPolicySourceV1;
use crate::DoublyRobustStructuralZeroV1;
use crate::EvaluationPolicySideV1;
use crate::TemporalNuisanceContractV1;
use pretty_assertions::assert_eq;

fn prepared() -> (Fixture, Vec<DoublyRobustPolicySourceV1>) {
    let mut f = fixture();
    for target in &mut f.targets {
        target.actions.push(id("abstain"));
    }
    for row in &mut f.rows {
        row.actions.push(OpeAction {
            action_id: id("abstain"),
            behavior_probability: ProbabilityQ32::ZERO,
            evaluation_probability: ProbabilityQ32::ZERO,
            predicted_outcome: FixedQ32::ONE,
        });
    }
    let sources: Vec<_> = f
        .rows
        .iter()
        .map(|r| DoublyRobustPolicySourceV1 {
            decision_id: r.decision_id.clone(),
            original_source_digest: Digest32::of_bytes(r.decision_id.as_str().as_bytes()),
            complete_candidates: true,
            actions: r
                .actions
                .iter()
                .map(|a| DoublyRobustActionMassV1 {
                    action_id: a.action_id.clone(),
                    behavior: a.behavior_probability,
                    baseline: a.evaluation_probability,
                    candidate: a.evaluation_probability,
                })
                .collect(),
        })
        .collect();
    f.plan.nuisance = TemporalNuisanceContractV1::DoublyRobustStructuralZeroV1 {
        source: must(DoublyRobustStructuralZeroV1::freeze(&sources)),
        side: EvaluationPolicySideV1::Candidate,
    };
    seal_plan(&mut f.plan);
    (f, sources)
}

fn evaluate(
    f: &Fixture,
    sources: &[DoublyRobustPolicySourceV1],
) -> Result<TemporalEvaluationReceipt, TemporalEvaluationError> {
    crate::evaluate_temporal_holdout_with_policy_sources(
        &f.plan,
        &f.training,
        &f.targets,
        &f.rows,
        &f.assignments,
        sources,
    )
}

#[test]
fn structural_route_binds_new_plan_and_uses_the_actual_fitted_model() {
    let (f, sources) = prepared();
    let before = sources.clone();
    let result = must(evaluate(&f, &sources));
    assert_eq!(
        result.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(sources, before);
    assert_eq!(
        run(&f),
        Err(TemporalEvaluationError::Fold(
            TemporalFoldError::StructuralZeroSource
        ))
    );
    let mut changed = f.plan.clone();
    changed.nuisance = TemporalNuisanceContractV1::TrainedDoublyRobustV1;
    assert_ne!(must(changed.canonical_digest()), f.plan.plan_digest);
    let mut trained = f;
    trained.training[0].outcome = FixedQ32::ONE;
    assert_ne!(
        must(evaluate(&trained, &sources)).model_digest,
        result.model_digest
    );
}

#[test]
fn source_policy_and_positive_mass_training_cannot_be_substituted() {
    let (mut f, mut sources) = prepared();
    sources[0].original_source_digest = Digest32::of_bytes(b"changed-current-cut");
    assert_eq!(
        evaluate(&f, &sources),
        Err(TemporalEvaluationError::Fold(
            TemporalFoldError::StructuralZeroSource
        ))
    );
    let (original, sources) = prepared();
    f.rows[0].actions[0].evaluation_probability = must(ProbabilityQ32::from_raw(3_u64 << 30));
    f.rows[0].actions[1].evaluation_probability = must(ProbabilityQ32::from_raw(1_u64 << 30));
    assert_eq!(
        evaluate(&f, &sources),
        Err(TemporalEvaluationError::Fold(
            TemporalFoldError::StructuralZeroSource
        ))
    );
    f = original;
    f.training.retain(|s| s.action_id == id("a"));
    assert_eq!(
        evaluate(&f, &sources),
        Err(TemporalEvaluationError::Fold(
            TemporalFoldError::UnsupportedAction
        ))
    );
}
