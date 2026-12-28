//! Native planning transport and whole-object reconstruction.
//!
//! Snapshot authentication and the original digest encoders stay at their
//! existing Rust boundary. HIA supplies every permutation and resource decision.
use super::GlobalStateSnapshotV1;
use super::PlannerError;
use super::PlanningRequestV1;
use super::PreparedPlanInputV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "planner_native_candidate.rs"]
mod candidate;
#[path = "planner_native_codec.rs"]
mod codec;
#[path = "planner_native_prefix.rs"]
mod prefix;
#[path = "planner_native_reply.rs"]
mod reply;
#[path = "planner_native_reservations.rs"]
mod reservations;
#[path = "planner_native_resources.rs"]
mod resources;

type PlanResult<T> = Result<Result<T, PlannerError>, &'static str>;

fn boundary<T>(result: Result<T, &'static str>) -> T {
    result.unwrap_or_else(|error| panic!("HIA control prepare-plan boundary rejected: {error}"))
}

pub(super) fn prepare(
    snapshot: &GlobalStateSnapshotV1,
    mut request: PlanningRequestV1,
) -> Result<PreparedPlanInputV1, PlannerError> {
    let (candidate_order, expires_at_micros) = boundary(prefix::run(snapshot, &request))?;
    request.candidates = boundary(reply::move_values(request.candidates, &candidate_order));
    let mut previous = None;
    for (rank, value) in request.candidates.iter_mut().enumerate() {
        let order = boundary(candidate::run(snapshot, value, rank, previous.as_ref()))?;
        value.required_owner_ids = boundary(reply::move_values(
            std::mem::take(&mut value.required_owner_ids),
            &order.owners,
        ));
        value.final_payload_digests = boundary(reply::move_values(
            std::mem::take(&mut value.final_payload_digests),
            &order.payloads,
        ));
        value.resource_costs = boundary(reply::move_values(
            std::mem::take(&mut value.resource_costs),
            &order.costs,
        ));
        previous = Some(value.candidate_id.clone());
    }
    let available = boundary(reservations::run(&request.resource_reservations))?;
    let source_candidate_set_digest = super::digest_candidates(&request.candidates);
    let selected = boundary(resources::run(&request.candidates, &available))?;
    let mut feasible_candidates = Vec::new();
    let mut resource_rejected_candidate_ids = Vec::new();
    for (candidate, retained) in request.candidates.into_iter().zip(selected) {
        if retained {
            feasible_candidates.push(candidate);
        } else {
            resource_rejected_candidate_ids.push(candidate.candidate_id);
        }
    }
    let candidate_set_digest = super::digest_candidates(&feasible_candidates);
    let mut prepared = PreparedPlanInputV1 {
        plan_id: request.plan_id,
        objective_digest: snapshot.objective_digest,
        body_generation: snapshot.body_generation,
        configuration_digest: snapshot.configuration_digest,
        revocation_frontier_digest: snapshot.revocation_frontier_digest,
        snapshot_digest: snapshot.snapshot_digest,
        evaluation_policy_digest: request.evaluation_policy_digest,
        resource_profile_digest: request.resource_profile_digest,
        source_candidate_set_digest,
        candidate_set_digest,
        feasible_candidates,
        resource_rejected_candidate_ids,
        expires_at_micros,
        prepared_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    prepared.prepared_digest = super::digest_prepared_plan(&prepared);
    Ok(prepared)
}

#[cfg(test)]
#[path = "planner_native_tests.rs"]
mod tests;
