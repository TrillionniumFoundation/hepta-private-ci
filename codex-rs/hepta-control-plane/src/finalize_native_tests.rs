//! Native/default differential checks using the original complete planning factories.
use std::fmt::Debug;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::GlobalStateSnapshotV1;
use super::NduPlanEvaluationInputV1;
use super::NduPlanEvaluationV1;
use super::OwnerReadinessV1;
use super::OwnerSummaryV1;
use super::PlanCandidateV1;
use super::PlannerAxisValueV1;
use super::PlannerError;
use super::PlanningEvaluationDispositionV1;
use super::PlanningRequestV1;
use super::PreparedPlanInputV1;
use super::ResourceReservationV1;
use super::SnapshotRequestV1;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}
fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn q32(value: i64) -> FixedQ32 {
    FixedQ32::from_raw(value << 32)
}
fn summary(expires: u64) -> OwnerSummaryV1 {
    OwnerSummaryV1 {
        owner_id: id("planner"),
        revision: must(Revision::new(3)),
        objective_digest: digest("objective"),
        body_generation: must(Generation::new(7)),
        configuration_digest: digest("configuration"),
        observed_at_micros: 950,
        expires_at_micros: expires,
        readiness: OwnerReadinessV1::Ready,
        source_frontier_digest: digest("frontier"),
        support_digest: digest("support"),
    }
}
fn snapshot_request() -> SnapshotRequestV1 {
    SnapshotRequestV1 {
        objective_digest: digest("objective"),
        body_generation: must(Generation::new(7)),
        configuration_digest: digest("configuration"),
        revocation_frontier_digest: digest("revocations"),
        snapshot_policy_digest: digest("snapshot-policy"),
        collected_at_micros: 1_000,
        maximum_owner_age_micros: 100,
        expires_at_micros: 2_000,
        required_owner_ids: vec![id("planner")],
    }
}
fn candidate(name: &str, resource: i64) -> PlanCandidateV1 {
    PlanCandidateV1 {
        candidate_id: id(name),
        operation_id: id(&format!("operation-{name}")),
        plan_digest: digest(&format!("plan:{name}")),
        required_owner_ids: vec![id("planner")],
        final_payload_digests: (name != "abstain")
            .then(|| digest(&format!("payload:{name}")))
            .into_iter()
            .collect(),
        resource_costs: vec![PlannerAxisValueV1 {
            axis: id("compute"),
            value: q32(resource),
        }],
    }
}
fn fixture() -> (GlobalStateSnapshotV1, PreparedPlanInputV1) {
    let snapshot = must(crate::collect_snapshot(
        snapshot_request(),
        vec![summary(1_800)],
    ));
    let prepared = must(crate::prepare_plan(
        &snapshot,
        PlanningRequestV1 {
            plan_id: id("plan-run-1"),
            now_micros: 1_000,
            deadline_micros: 1_900,
            evaluation_policy_digest: digest("policy"),
            resource_profile_digest: digest("resource-profile"),
            candidates: vec![candidate("abstain", 0), candidate("work", 1)],
            resource_reservations: vec![ResourceReservationV1 {
                axis: id("compute"),
                endowment: q32(10),
                essential_floor: FixedQ32::ZERO,
            }],
        },
    ));
    (snapshot, prepared)
}
fn evaluation(
    prepared: &PreparedPlanInputV1,
    disposition: PlanningEvaluationDispositionV1,
    pareto: Vec<StableId>,
    advisory: Option<StableId>,
) -> NduPlanEvaluationV1 {
    must(crate::bind_ndu_plan_evaluation_v1(
        NduPlanEvaluationInputV1 {
            objective_digest: prepared.objective_digest,
            body_generation: prepared.body_generation,
            evaluation_policy_digest: prepared.evaluation_policy_digest,
            evaluation_digest: digest("ndu-evaluation"),
            evaluated_candidate_ids: prepared
                .feasible_candidates
                .iter()
                .map(|candidate| candidate.candidate_id.clone())
                .collect(),
            rejected_candidate_ids: Vec::new(),
            pareto_candidate_ids: pareto,
            advisory_candidate_id: advisory,
            uncertainty_digest: digest("uncertainty"),
            disposition,
        },
    ))
}

#[test]
fn native_finalize_matches_complete_original_results_for_all_dispositions() {
    use PlanningEvaluationDispositionV1 as D;

    let (snapshot, prepared) = fixture();
    for (disposition, pareto, advisory) in [
        (
            D::InfeasibleExplicitAbstain,
            vec![id("abstain")],
            Some(id("abstain")),
        ),
        (
            D::UniqueParetoRecommendation,
            vec![id("work")],
            Some(id("work")),
        ),
        (
            D::ParetoSetRequiresSlowPath,
            vec![id("abstain"), id("work")],
            None,
        ),
        (
            D::ScalarizedRecommendation,
            vec![id("abstain"), id("work")],
            Some(id("work")),
        ),
        (
            D::ScalarizationTieRequiresSlowPath,
            vec![id("abstain"), id("work")],
            None,
        ),
    ] {
        let evaluation = evaluation(&prepared, disposition, pareto, advisory);
        let original = super::finalize_plan_rust(&snapshot, &prepared, &evaluation, 1_100);
        let native = super::finalize_plan(&snapshot, &prepared, &evaluation, 1_100);
        assert_eq!(native, original);
        assert_eq!(
            crate::finalize_plan(&snapshot, &prepared, &evaluation, 1_100),
            original,
        );
        assert!(!must(native).authority.grants_any());
    }
}

#[test]
fn native_public_clock_error_keeps_priority_over_snapshot_integrity() {
    let (mut snapshot, prepared) = fixture();
    let evaluation = evaluation(
        &prepared,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        vec![id("work")],
        Some(id("work")),
    );
    snapshot.snapshot_digest = Digest32::ZERO;
    let original = super::finalize_plan_rust(&snapshot, &prepared, &evaluation, 999);
    assert_eq!(original, Err(PlannerError::PreparedPlanMismatch));
    assert_eq!(
        super::finalize_plan(&snapshot, &prepared, &evaluation, 999),
        original,
    );
    assert_eq!(
        crate::finalize_plan(&snapshot, &prepared, &evaluation, 999),
        Err(PlannerError::InvalidTime(
            "clock precedes snapshot collection"
        )),
    );
}

#[test]
fn native_last_duplicate_choice_preserves_some_zero_digest() {
    let (snapshot, mut prepared) = fixture();
    let evaluation = evaluation(
        &prepared,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        vec![id("work")],
        Some(id("work")),
    );
    // A same-module adversarial extension of a real prepared object. The original
    // finalizer treats candidate IDs as a set and then selects the last object.
    let mut later = candidate("work", 1);
    later.plan_digest = Digest32::ZERO;
    later.operation_id = id("later-operation");
    later.final_payload_digests = vec![digest("later-payload")];
    prepared.feasible_candidates.push(later);
    prepared.candidate_set_digest = super::digest_candidates(&prepared.feasible_candidates);
    prepared.prepared_digest = super::digest_prepared_plan(&prepared);

    let original = super::finalize_plan_rust(&snapshot, &prepared, &evaluation, 1_100);
    let native = super::finalize_plan(&snapshot, &prepared, &evaluation, 1_100);
    assert_eq!(native, original);
    let receipt = must(native);
    assert_eq!(receipt.chosen_candidate_id, Some(id("work")));
    assert_eq!(receipt.chosen_plan_digest, Some(Digest32::ZERO));
}

#[test]
fn native_actual_expired_owner_snapshot_keeps_original_error_order() {
    let (_, prepared) = fixture();
    let evaluation = evaluation(
        &prepared,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        vec![id("work")],
        Some(id("work")),
    );
    for expiry in [0, 1_000] {
        let snapshot = must(crate::collect_snapshot(
            snapshot_request(),
            vec![summary(expiry)],
        ));
        assert_eq!(snapshot.expires_at_micros, expiry);
        assert!(!snapshot.stale_owner_ids.is_empty());
        let original = super::finalize_plan_rust(&snapshot, &prepared, &evaluation, 1_100);
        assert_eq!(original, Err(PlannerError::SnapshotExpired));
        assert_eq!(
            super::finalize_plan(&snapshot, &prepared, &evaluation, 1_100),
            original,
        );
        assert_eq!(
            crate::finalize_plan(&snapshot, &prepared, &evaluation, 1_100),
            original,
        );
    }
}
