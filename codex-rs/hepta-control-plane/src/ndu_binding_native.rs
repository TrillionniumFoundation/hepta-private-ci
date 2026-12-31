//! HIA supplies NDU projection permutations and admission decisions.
//! The original digest encoder and deny-all authority boundary remain in Rust.
use super::NduPlanEvaluationInputV1;
use super::NduPlanEvaluationV1;
use super::PlannerError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "ndu_binding_admission.rs"]
mod admission;
#[path = "ndu_binding_codec.rs"]
mod codec;

fn boundary<T>(result: Result<T, &'static str>) -> T {
    result.unwrap_or_else(|error| panic!("HIA control NDU binding rejected: {error}"))
}
fn move_values<T>(values: Vec<T>, order: &[usize]) -> Result<Vec<T>, &'static str> {
    let mut values: Vec<_> = values.into_iter().map(Some).collect();
    order
        .iter()
        .map(|index| {
            values
                .get_mut(*index)
                .and_then(Option::take)
                .ok_or("original object permutation")
        })
        .collect()
}
pub(super) fn bind(
    mut input: NduPlanEvaluationInputV1,
) -> Result<NduPlanEvaluationV1, PlannerError> {
    let source = codec::encode(&input);
    let output = boundary(codec::invoke(&source));
    let order = boundary(admission::decode(&input, &source, &output))?;
    input.evaluated_candidate_ids = boundary(move_values(input.evaluated_candidate_ids, &order[0]));
    input.rejected_candidate_ids = boundary(move_values(input.rejected_candidate_ids, &order[1]));
    input.pareto_candidate_ids = boundary(move_values(input.pareto_candidate_ids, &order[2]));
    let mut evaluation = NduPlanEvaluationV1 {
        objective_digest: input.objective_digest,
        body_generation: input.body_generation,
        evaluation_policy_digest: input.evaluation_policy_digest,
        evaluation_digest: input.evaluation_digest,
        evaluated_candidate_ids: input.evaluated_candidate_ids,
        rejected_candidate_ids: input.rejected_candidate_ids,
        pareto_candidate_ids: input.pareto_candidate_ids,
        advisory_candidate_id: input.advisory_candidate_id,
        uncertainty_digest: input.uncertainty_digest,
        disposition: input.disposition,
        binding_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    evaluation.binding_digest = super::digest_ndu_evaluation(&evaluation);
    Ok(evaluation)
}

#[cfg(test)]
#[path = "ndu_binding_tests.rs"]
mod tests;
