//! HIA supplies final admission, original candidate position and disclosure.
//! Original hashing, receipt encoding and sealed authority remain unchanged.
use super::FeasiblePlanReceiptV1;
use super::GlobalStateSnapshotV1;
use super::NduPlanEvaluationV1;
use super::PlannerError;
use super::PreparedPlanInputV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "finalize_admission.rs"]
mod admission;
#[path = "finalize_codec.rs"]
mod codec;

fn boundary<T>(result: Result<T, &'static str>) -> T {
    result.unwrap_or_else(|error| panic!("HIA control finalize rejected: {error}"))
}
pub(super) fn finalize(
    snapshot: &GlobalStateSnapshotV1,
    prepared: &PreparedPlanInputV1,
    evaluation: &NduPlanEvaluationV1,
    now_micros: u64,
) -> Result<FeasiblePlanReceiptV1, PlannerError> {
    let source = codec::encode(snapshot, prepared, evaluation, now_micros);
    let output = boundary(codec::invoke(&source));
    let decision = boundary(admission::decode(
        snapshot, prepared, evaluation, now_micros, &source, &output,
    ))?;
    let chosen_candidate_id = evaluation.advisory_candidate_id.clone();
    let chosen_plan_digest = decision
        .chosen
        .map(|index| prepared.feasible_candidates[index].plan_digest);
    let search_disclosure = decision.disclosure;
    let mut receipt = FeasiblePlanReceiptV1 {
        plan_id: prepared.plan_id.clone(),
        objective_digest: prepared.objective_digest,
        body_generation: prepared.body_generation,
        configuration_digest: prepared.configuration_digest,
        revocation_frontier_digest: prepared.revocation_frontier_digest,
        snapshot_digest: prepared.snapshot_digest,
        source_candidate_set_digest: prepared.source_candidate_set_digest,
        candidate_set_digest: prepared.candidate_set_digest,
        prepared_digest: prepared.prepared_digest,
        resource_profile_digest: prepared.resource_profile_digest,
        resource_rejected_candidate_ids: prepared.resource_rejected_candidate_ids.clone(),
        evaluation_policy_digest: evaluation.evaluation_policy_digest,
        ndu_evaluation_digest: evaluation.evaluation_digest,
        ndu_binding_digest: evaluation.binding_digest,
        evaluation_disposition: evaluation.disposition,
        chosen_candidate_id,
        chosen_plan_digest,
        uncertainty_digest: evaluation.uncertainty_digest,
        expires_at_micros: prepared.expires_at_micros,
        search_disclosure,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = super::digest_plan_receipt(&receipt);
    Ok(receipt)
}
