use pretty_assertions::assert_eq;

use super::NduPlanEvaluationInputV1;
use super::OwnerReadinessV1;
use super::PlannerError;
use super::PlanningEvaluationDispositionV1;
use super::bind_ndu_plan_evaluation_v1;
use super::collect_snapshot;
use super::digest;
use super::evaluation;
use super::finalize_plan;
use super::id;
use super::must;
use super::planning_request;
use super::prepare_plan;
use super::request_execution_grants;
use super::snapshot_request;
use super::summary;

fn ndu_input() -> NduPlanEvaluationInputV1 {
    NduPlanEvaluationInputV1 {
        objective_digest: digest("objective"),
        body_generation: snapshot_request().body_generation,
        evaluation_policy_digest: digest("policy"),
        evaluation_digest: digest("evaluation"),
        evaluated_candidate_ids: vec![id("abstain"), id("work")],
        rejected_candidate_ids: Vec::new(),
        pareto_candidate_ids: vec![id("work")],
        advisory_candidate_id: Some(id("work")),
        uncertainty_digest: digest("uncertainty"),
        disposition: PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
    }
}

#[test]
fn oversized_ndu_projection_rejects_before_duplicate_normalization() {
    let input = ndu_input();
    for oversized in [
        NduPlanEvaluationInputV1 {
            evaluated_candidate_ids: vec![id("work"); 129],
            ..input.clone()
        },
        NduPlanEvaluationInputV1 {
            rejected_candidate_ids: vec![id("work"); 129],
            ..input.clone()
        },
        NduPlanEvaluationInputV1 {
            pareto_candidate_ids: vec![id("work"); 129],
            ..input
        },
    ] {
        assert_eq!(
            bind_ndu_plan_evaluation_v1(oversized),
            Err(PlannerError::LimitExceeded("NDU candidate projection"))
        );
    }
}

#[test]
fn evaluated_and_rejected_projections_share_one_capacity_bound() {
    let mut input = ndu_input();
    input.evaluated_candidate_ids = (0..64)
        .map(|index| id(&format!("evaluated-{index}")))
        .collect();
    input.rejected_candidate_ids = (0..64)
        .map(|index| id(&format!("rejected-{index}")))
        .collect();
    input.pareto_candidate_ids = vec![input.evaluated_candidate_ids[0].clone()];
    input.advisory_candidate_id = Some(input.evaluated_candidate_ids[0].clone());
    assert!(bind_ndu_plan_evaluation_v1(input.clone()).is_ok());
    input.rejected_candidate_ids.push(id("one-too-many"));
    assert_eq!(
        bind_ndu_plan_evaluation_v1(input),
        Err(PlannerError::LimitExceeded("NDU candidate projection"))
    );
}

#[test]
fn raw_candidate_bounds_precede_duplicate_normalization() {
    let snapshot = must(collect_snapshot(
        snapshot_request(),
        vec![summary(
            OwnerReadinessV1::Ready,
            /*observed*/ 950,
            /*expires*/ 1_800,
        )],
    ));
    let request = planning_request(/*work_resource*/ 1);
    let mut candidates = request.clone();
    candidates.candidates = vec![request.candidates[0].clone(); 129];
    let mut reservations = request.clone();
    reservations.resource_reservations = vec![request.resource_reservations[0].clone(); 33];
    let mut owners = request.clone();
    owners.candidates[1].required_owner_ids = vec![id("planner"); 33];
    let mut payloads = request.clone();
    payloads.candidates[1].final_payload_digests = vec![digest("payload"); 65];
    let mut axes = request.clone();
    axes.candidates[1].resource_costs = vec![request.candidates[1].resource_costs[0].clone(); 33];
    for (request, boundary) in [
        (candidates, "plan candidates"),
        (reservations, "resource reservations"),
        (owners, "candidate required owners"),
        (payloads, "candidate payloads"),
        (axes, "candidate resource axes"),
    ] {
        assert_eq!(
            prepare_plan(&snapshot, request),
            Err(PlannerError::LimitExceeded(boundary))
        );
    }
}

#[test]
fn abstention_cannot_hide_an_effect_payload() {
    let snapshot = must(collect_snapshot(
        snapshot_request(),
        vec![summary(
            OwnerReadinessV1::Ready,
            /*observed*/ 950,
            /*expires*/ 1_800,
        )],
    ));
    let mut request = planning_request(/*work_resource*/ 1);
    request.candidates[0]
        .final_payload_digests
        .push(digest("hidden-effect"));
    assert_eq!(
        prepare_plan(&snapshot, request),
        Err(PlannerError::AbstainUnavailable)
    );
}

#[test]
fn owner_age_is_rechecked_at_prepare_finalize_and_grant_boundaries() {
    let snapshot = must(collect_snapshot(
        snapshot_request(),
        vec![summary(
            OwnerReadinessV1::Ready,
            /*observed*/ 950,
            /*expires*/ 1_800,
        )],
    ));
    let mut request = planning_request(/*work_resource*/ 1);
    let prepared = must(prepare_plan(&snapshot, request.clone()));
    let ndu = evaluation(
        &prepared,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        vec![id("work")],
        Some(id("work")),
    );
    let receipt = must(finalize_plan(
        &snapshot, &prepared, &ndu, /*now_micros*/ 1_000,
    ));
    request.now_micros = 1_050;
    assert!(prepare_plan(&snapshot, request.clone()).is_ok());
    assert!(finalize_plan(&snapshot, &prepared, &ndu, /*now_micros*/ 1_050).is_ok());
    assert!(request_execution_grants(&snapshot, &prepared, &receipt, /*now_micros*/ 1_050).is_ok());
    request.now_micros = 1_051;
    assert_eq!(
        prepare_plan(&snapshot, request),
        Err(PlannerError::SnapshotExpired)
    );
    assert_eq!(
        finalize_plan(&snapshot, &prepared, &ndu, /*now_micros*/ 1_051),
        Err(PlannerError::SnapshotExpired)
    );
    assert_eq!(
        request_execution_grants(&snapshot, &prepared, &receipt, /*now_micros*/ 1_051),
        Err(PlannerError::SnapshotExpired)
    );
}

#[test]
fn clock_rollback_rejects_at_every_planning_boundary() {
    let snapshot = must(collect_snapshot(
        snapshot_request(),
        vec![summary(
            OwnerReadinessV1::Ready,
            /*observed*/ 950,
            /*expires*/ 1_800,
        )],
    ));
    let mut request = planning_request(/*work_resource*/ 1);
    let prepared = must(prepare_plan(&snapshot, request.clone()));
    let ndu = evaluation(
        &prepared,
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
        vec![id("work")],
        Some(id("work")),
    );
    let receipt = must(finalize_plan(
        &snapshot, &prepared, &ndu, /*now_micros*/ 1_000,
    ));
    request.now_micros = 999;
    let error = PlannerError::InvalidTime("snapshot clock rollback");
    assert_eq!(prepare_plan(&snapshot, request), Err(error.clone()));
    assert_eq!(
        finalize_plan(&snapshot, &prepared, &ndu, /*now_micros*/ 999),
        Err(error.clone())
    );
    assert_eq!(
        request_execution_grants(&snapshot, &prepared, &receipt, /*now_micros*/ 999),
        Err(error)
    );
}
