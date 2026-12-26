use super::*;
use pretty_assertions::assert_eq;

fn plan() -> CellSplitExecutionPlanV1 {
    CellSplitExecutionPlanV1 {
        split_id: "split-one".to_string(),
        scope_digest: "11".repeat(/*n*/ 32),
        parent_generation: 7,
        child_generation: 8,
        parent_artifact_digest: "22".repeat(/*n*/ 32),
        child_artifact_digest: "33".repeat(/*n*/ 32),
        ndu_snapshot_digest: "44".repeat(/*n*/ 32),
        route_fence_digest: "55".repeat(/*n*/ 32),
        owner_ids: [
            "artifact-owner".to_string(),
            "migration-owner".to_string(),
            "cns-owner".to_string(),
            "supervisor-owner".to_string(),
        ],
    }
}

struct CurrentScope {
    expected_scope: StableId,
    control_revision: u64,
    current_digest: Digest32,
    current_objective: Digest32,
    current_ndu_snapshot: Digest32,
    route_fence_digest: Digest32,
    unavailable: bool,
}

impl CellSplitScopeSelectionAdmissionV1 for CurrentScope {
    type Error = &'static str;

    fn current_control_snapshot(
        &self,
        scope: &StableId,
    ) -> Result<CellSplitCurrentControlSnapshotV1, Self::Error> {
        if self.unavailable || scope != &self.expected_scope {
            Err("independent Control snapshot missing")
        } else {
            Ok(CellSplitCurrentControlSnapshotV1 {
                control_revision: self.control_revision,
                scope_digest: self.current_digest,
                objective_digest: self.current_objective,
                ndu_snapshot_digest: self.current_ndu_snapshot,
            })
        }
    }

    fn current_selected_route_fence_digest(
        &self,
        scope: &StableId,
        split_id: &StableId,
        parent_generation: u64,
        child_generation: u64,
    ) -> Result<Digest32, Self::Error> {
        if self.unavailable
            || scope != &self.expected_scope
            || split_id.as_str() != "split-one"
            || parent_generation != 7
            || child_generation != 8
        {
            Err("independent CNS binding unavailable")
        } else {
            Ok(self.route_fence_digest)
        }
    }

    fn verify_current_selection(
        &self,
        _scope: &StableId,
        _split_id: &StableId,
        _selected: &VerifiedSelfEvolutionSelectionV1,
    ) -> Result<(), Self::Error> {
        Err("fixture never issues Selector approval")
    }
}

#[test]
fn scope_bound_admission_rejects_cross_scope_ndu_and_scope_frontier_drift() {
    let requested = StableId::new("scope-a").expect("scope");
    let other = StableId::new("scope-b").expect("other scope");
    let current = CurrentScope {
        expected_scope: requested.clone(),
        control_revision: 11,
        current_digest: Digest32::from_array([0x11; 32]),
        current_objective: Digest32::from_array([0x66; 32]),
        current_ndu_snapshot: Digest32::from_array([0x44; 32]),
        route_fence_digest: Digest32::from_array([0x55; 32]),
        unavailable: false,
    };
    let frozen = plan();
    let objective = Digest32::from_array([0x66; 32]);
    assert!(
        validate_current_control_binding(&frozen, &requested, &requested, objective, &current)
            .is_ok()
    );
    assert!(
        validate_current_control_binding(&frozen, &requested, &other, objective, &current).is_err(),
        "a signed NDU snapshot for another scope must not prepare an intent"
    );
    let changed = CurrentScope {
        current_digest: Digest32::from_array([0x77; 32]),
        ..current
    };
    assert!(
        validate_current_control_binding(&frozen, &requested, &requested, objective, &changed)
            .is_err(),
        "a previous Control scope digest is not a current binding"
    );
    let unavailable = CurrentScope {
        unavailable: true,
        ..changed
    };
    assert!(
        validate_current_control_binding(&frozen, &requested, &requested, objective, &unavailable,)
            .is_err(),
        "loss of live scope authority fails closed"
    );
}

#[test]
fn current_selected_route_fence_must_match_frozen_generation() {
    let scope = StableId::new("scope-a").expect("scope");
    let split_id = StableId::new("split-one").expect("split");
    let plan = plan();
    let current = CurrentScope {
        expected_scope: scope.clone(),
        control_revision: 11,
        current_digest: Digest32::from_array([0x11; 32]),
        current_objective: Digest32::from_array([0x66; 32]),
        current_ndu_snapshot: Digest32::from_array([0x44; 32]),
        route_fence_digest: Digest32::from_array([0x55; 32]),
        unavailable: false,
    };
    assert!(validate_selected_route_binding(&plan, &scope, &split_id, &current).is_ok());

    let another_split = StableId::new("different-split").expect("other split");
    assert!(validate_selected_route_binding(&plan, &scope, &another_split, &current).is_err());
    let another_generation = CellSplitExecutionPlanV1 {
        child_generation: 9,
        ..plan.clone()
    };
    assert!(
        validate_selected_route_binding(&another_generation, &scope, &split_id, &current).is_err()
    );
    let stale = CurrentScope {
        route_fence_digest: Digest32::from_array([0x66; 32]),
        ..current
    };
    assert!(validate_selected_route_binding(&plan, &scope, &split_id, &stale).is_err());
    let zero = CurrentScope {
        route_fence_digest: Digest32::ZERO,
        ..stale
    };
    assert!(validate_selected_route_binding(&plan, &scope, &split_id, &zero).is_err());
    let missing = CurrentScope {
        unavailable: true,
        ..zero
    };
    assert!(validate_selected_route_binding(&plan, &scope, &split_id, &missing).is_err());
}

#[test]
fn atomic_control_snapshot_fences_objective_ndu_and_aba_revision() {
    let scope = StableId::new("scope-a").expect("scope");
    let frozen = plan();
    let objective = Digest32::from_array([0x66; 32]);
    let original = CurrentScope {
        expected_scope: scope.clone(),
        control_revision: 11,
        current_digest: Digest32::from_array([0x11; 32]),
        current_objective: objective,
        current_ndu_snapshot: Digest32::from_array([0x44; 32]),
        route_fence_digest: Digest32::from_array([0x55; 32]),
        unavailable: false,
    };
    let observe = |owner: &CurrentScope| {
        validate_current_control_binding(&frozen, &scope, &scope, objective, owner)
    };
    let before = observe(&original).expect("current Control");
    assert!(ensure_control_frontier_unchanged(before, before).is_ok());
    assert_eq!(
        validate_current_control_binding(&frozen, &scope, &scope, Digest32::ZERO, &original),
        Err("frozen Selector objective is missing".to_string()),
        "a zero frozen objective is not a current independent selection"
    );

    let altered_objective = CurrentScope {
        current_objective: Digest32::from_array([0x77; 32]),
        ..original
    };
    assert!(observe(&altered_objective).is_err());
    let altered_ndu = CurrentScope {
        current_objective: objective,
        current_ndu_snapshot: Digest32::from_array([0x88; 32]),
        ..altered_objective
    };
    assert!(observe(&altered_ndu).is_err());

    // Digests may return to their old values after an authority change.
    // Do not treat a different Control revision as the same selection.
    let advanced_revision = CurrentScope {
        control_revision: 12,
        current_ndu_snapshot: Digest32::from_array([0x44; 32]),
        ..altered_ndu
    };
    let after = observe(&advanced_revision).expect("unchanged digest, newer revision");
    assert!(ensure_control_frontier_unchanged(before, after).is_err());

    let missing_revision = CurrentScope {
        control_revision: 0,
        ..advanced_revision
    };
    assert!(observe(&missing_revision).is_err());
}

#[test]
fn independently_selected_lineage_must_match_every_frozen_identity() {
    let selected = plan();
    let assert_selection = |plan: &CellSplitExecutionPlanV1| {
        validate_selected_plan_lineage(
            plan,
            "split-one",
            /*predecessor_generation*/ 7,
            /*successor_generation*/ 8,
            &"22".repeat(/*n*/ 32),
            &"33".repeat(/*n*/ 32),
            &"44".repeat(/*n*/ 32),
        )
    };
    assert!(assert_selection(&selected).is_ok());

    let mut changed = selected.clone();
    changed.split_id = "other-split".to_string();
    assert!(assert_selection(&changed).is_err());

    changed = selected.clone();
    changed.parent_generation = 6;
    assert!(assert_selection(&changed).is_err());

    changed = selected.clone();
    changed.child_generation = 9;
    assert!(assert_selection(&changed).is_err());

    changed = selected.clone();
    changed.parent_artifact_digest = "aa".repeat(/*n*/ 32);
    assert!(assert_selection(&changed).is_err());

    changed = selected.clone();
    changed.child_artifact_digest = "bb".repeat(/*n*/ 32);
    assert!(assert_selection(&changed).is_err());

    changed = selected;
    changed.ndu_snapshot_digest = "cc".repeat(/*n*/ 32);
    assert!(assert_selection(&changed).is_err());
}
