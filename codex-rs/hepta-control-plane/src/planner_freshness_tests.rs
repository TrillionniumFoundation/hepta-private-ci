use std::error::Error;

use pretty_assertions::assert_eq;

use super::tests::fixture;
use crate::GlobalStateSnapshotV1;
use crate::NduPlanEvaluationInputV1;
use crate::NduPlanEvaluationV1;
use crate::PlannerError;
use crate::PlanningEvaluationDispositionV1;
use crate::PreparedPlanInputV1;

fn prepared_fixture() -> Result<
    (
        GlobalStateSnapshotV1,
        PreparedPlanInputV1,
        NduPlanEvaluationV1,
    ),
    Box<dyn Error>,
> {
    let (snapshot, owner, request) = fixture()?;
    let snapshot = crate::collect_snapshot(snapshot, vec![owner])?;
    let chosen = request.candidates[1].candidate_id.clone();
    let prepared = crate::prepare_plan(&snapshot, request)?;
    let evaluation = crate::bind_ndu_plan_evaluation_v1(NduPlanEvaluationInputV1 {
        objective_digest: prepared.objective_digest(),
        body_generation: prepared.body_generation(),
        evaluation_policy_digest: prepared.evaluation_policy_digest(),
        evaluation_digest: codex_hepta_types::Digest32::of_bytes(b"freshness-evaluation"),
        evaluated_candidate_ids: prepared
            .feasible_candidates()
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect(),
        rejected_candidate_ids: Vec::new(),
        pareto_candidate_ids: vec![chosen.clone()],
        advisory_candidate_id: Some(chosen),
        uncertainty_digest: codex_hepta_types::Digest32::of_bytes(b"freshness-uncertainty"),
        disposition: PlanningEvaluationDispositionV1::UniqueParetoRecommendation,
    })?;
    Ok((snapshot, prepared, evaluation))
}

#[test]
fn owner_age_is_rechecked_before_preparing_a_plan() -> Result<(), Box<dyn Error>> {
    let (snapshot, owner, mut request) = fixture()?;
    let snapshot = crate::collect_snapshot(snapshot, vec![owner])?;
    request.now_micros = 110;
    assert!(crate::prepare_plan(&snapshot, request.clone()).is_ok());
    request.now_micros = 111;
    assert_eq!(
        crate::prepare_plan(&snapshot, request),
        Err(PlannerError::SnapshotExpired)
    );
    Ok(())
}

#[test]
fn owner_age_is_rechecked_before_finalizing_a_plan() -> Result<(), Box<dyn Error>> {
    let (snapshot, prepared, evaluation) = prepared_fixture()?;
    assert!(crate::finalize_plan(&snapshot, &prepared, &evaluation, /*now_micros*/ 110,).is_ok());
    assert_eq!(
        crate::finalize_plan(&snapshot, &prepared, &evaluation, /*now_micros*/ 111),
        Err(PlannerError::SnapshotExpired)
    );
    Ok(())
}

#[test]
fn owner_age_is_rechecked_before_requesting_execution_grants() -> Result<(), Box<dyn Error>> {
    let (snapshot, prepared, evaluation) = prepared_fixture()?;
    let receipt = crate::finalize_plan(&snapshot, &prepared, &evaluation, /*now_micros*/ 100)?;
    let current =
        crate::request_execution_grants(&snapshot, &prepared, &receipt, /*now_micros*/ 110)?;
    assert_eq!(current.requests().len(), 1);
    assert_eq!(
        crate::request_execution_grants(&snapshot, &prepared, &receipt, /*now_micros*/ 111),
        Err(PlannerError::SnapshotExpired)
    );
    Ok(())
}
