use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

fn id(s: &str) -> StableId {
    StableId::new(s).expect("test id")
}
fn p(raw: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(raw).expect("test probability")
}

fn fixture() -> (
    TemporalFoldPlan,
    Vec<OutcomeTrainingSample>,
    Vec<HeldOutTarget>,
    Vec<DoublyRobustPolicySourceV1>,
) {
    let plan = TemporalFoldPlan {
        plan_digest: Digest32::of_bytes(b"unit-test-only-plan"),
        fold_id: id("fold"),
        training_watermark: 10,
        evaluation_start: 20,
        minimum_per_action: 2,
    };
    let training = [
        ("left", 0),
        ("left", 1_i64 << 32),
        ("right", 1_i64 << 32),
        ("right", 1_i64 << 32),
    ]
    .into_iter()
    .enumerate()
    .map(|(n, (action, raw))| OutcomeTrainingSample {
        decision_id: id(&format!("train-{n}")),
        principal_lineage: id("train-principal"),
        episode_lineage: id("train-episode"),
        window_id: id("train-window"),
        action_id: id(action),
        outcome: FixedQ32::from_raw(raw),
        observed_at: 5,
        evidence_digest: Digest32::of_bytes(b"unit-test-label"),
    })
    .collect();
    let targets = vec![HeldOutTarget {
        decision_id: id("heldout"),
        principal_lineage: id("heldout-principal"),
        episode_lineage: id("heldout-episode"),
        window_id: id("heldout-window"),
        decision_at: 20,
        actions: vec![id("left"), id("right"), id("abstain")],
    }];
    let sources = vec![DoublyRobustPolicySourceV1 {
        decision_id: id("heldout"),
        original_source_digest: Digest32::of_bytes(b"unit-test-complete-source"),
        complete_candidates: true,
        actions: [
            ("left", 1_u64 << 31, 1_u64 << 32),
            ("right", 1_u64 << 31, 0),
            ("abstain", 0, 0),
        ]
        .into_iter()
        .map(|(name, mu, pi)| DoublyRobustActionMassV1 {
            action_id: id(name),
            behavior: p(mu),
            baseline: p(pi),
            candidate: p(pi),
        })
        .collect(),
    }];
    (plan, training, targets, sources)
}

#[test]
fn preserves_complete_candidates_and_actual_train_means() {
    let (plan, training, targets, sources) = fixture();
    let originals = (training.clone(), targets.clone(), sources.clone());
    assert_eq!(
        crate::fit_temporal_fold(&plan, &training, &targets),
        Err(TemporalFoldError::UnsupportedAction)
    );
    let frozen = DoublyRobustStructuralZeroV1::freeze(&sources).expect("complete source");
    let fitted = frozen
        .fit(&plan, &training, &targets, &sources)
        .expect("trained supported actions");
    assert_eq!(
        fitted.predictions,
        vec![crate::HeldOutPrediction {
            decision_id: id("heldout"),
            outcomes: vec![
                (id("abstain"), FixedQ32::ZERO),
                (id("left"), FixedQ32::from_raw(1_i64 << 31)),
                (id("right"), FixedQ32::ONE)
            ]
        }]
    );
    assert_eq!(fitted.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((training, targets, sources), originals);
}

#[test]
fn positive_behavior_action_without_real_train_remains_unsupported() {
    let (plan, mut training, targets, sources) = fixture();
    training.retain(|sample| sample.action_id == id("left"));
    let frozen = DoublyRobustStructuralZeroV1::freeze(&sources).expect("complete source");
    assert_eq!(
        frozen.fit(&plan, &training, &targets, &sources),
        Err(TemporalFoldError::UnsupportedAction)
    );
}

#[test]
fn either_policy_change_invalidates_the_frozen_source() {
    let (plan, training, targets, sources) = fixture();
    let frozen = DoublyRobustStructuralZeroV1::freeze(&sources).expect("complete source");
    for candidate in [false, true] {
        let mut changed = sources.clone();
        for (n, mass) in [1_u64 << 31, 1_u64 << 31, 0].into_iter().enumerate() {
            if candidate {
                changed[0].actions[n].candidate = p(mass);
            } else {
                changed[0].actions[n].baseline = p(mass);
            }
        }
        assert_eq!(
            frozen.fit(&plan, &training, &targets, &changed),
            Err(TemporalFoldError::StructuralZeroSource)
        );
        changed[0].actions[0].candidate = p(0);
        changed[0].actions[1].candidate = p(0);
        changed[0].actions[2].candidate = p(1_u64 << 32);
        assert_eq!(
            DoublyRobustStructuralZeroV1::freeze(&changed),
            Err(TemporalFoldError::StructuralZeroSource)
        );
    }
}

#[test]
fn dropping_original_abstain_or_marking_incomplete_is_rejected() {
    let (plan, training, mut targets, mut sources) = fixture();
    let frozen = DoublyRobustStructuralZeroV1::freeze(&sources).expect("complete source");
    targets[0].actions.pop();
    assert_eq!(
        frozen.fit(&plan, &training, &targets, &sources),
        Err(TemporalFoldError::StructuralZeroSource)
    );
    sources[0].complete_candidates = false;
    assert_eq!(
        DoublyRobustStructuralZeroV1::freeze(&sources),
        Err(TemporalFoldError::StructuralZeroSource)
    );
}

#[test]
fn source_lineage_and_train_support_are_not_weakened() {
    let (plan, mut training, mut targets, sources) = fixture();
    let frozen = DoublyRobustStructuralZeroV1::freeze(&sources).expect("complete source");
    let fitted = frozen
        .fit(&plan, &training, &targets, &sources)
        .expect("original fit");
    training[0].outcome = FixedQ32::ONE;
    let changed = frozen
        .fit(&plan, &training, &targets, &sources)
        .expect("changed real fit");
    assert_ne!(changed.model_digest, fitted.model_digest);
    assert_ne!(changed.predictions, fitted.predictions);
    targets[0].principal_lineage = training[0].principal_lineage.clone();
    assert_eq!(
        frozen.fit(&plan, &training, &targets, &sources),
        Err(TemporalFoldError::PrincipalLeakage)
    );
}

#[test]
fn changing_source_binding_and_nonzero_abstain_are_rejected() {
    let (plan, training, targets, sources) = fixture();
    let frozen = DoublyRobustStructuralZeroV1::freeze(&sources).expect("complete source");
    let mut changed = sources.clone();
    changed[0].original_source_digest = Digest32::of_bytes(b"substituted source");
    assert_eq!(
        frozen.fit(&plan, &training, &targets, &changed),
        Err(TemporalFoldError::StructuralZeroSource)
    );
    changed = sources;
    changed[0].actions[0].behavior = p(1_u64 << 30);
    changed[0].actions[2].behavior = p(1_u64 << 30);
    let nonzero =
        DoublyRobustStructuralZeroV1::freeze(&changed).expect("valid complete distribution");
    assert_eq!(
        nonzero.fit(&plan, &training, &targets, &changed),
        Err(TemporalFoldError::UnsupportedAction)
    );
}
