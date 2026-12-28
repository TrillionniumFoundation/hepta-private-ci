//! Deterministic original-domain inputs shared by the full-result comparisons.
use super::super::super::*;
use std::fmt::Debug;

pub(super) fn must<T, E: Debug>(result: Result<T, E>) -> T {
    result.unwrap_or_else(|error| panic!("unexpected fixture error: {error:?}"))
}
pub(super) fn id(text: &str) -> StableId {
    must(StableId::new(text))
}
pub(super) fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
pub(super) fn snapshot(owner_count: usize) -> GlobalStateSnapshotV1 {
    let owner_ids: Vec<_> = (0..owner_count)
        .map(|index| id(&format!("owner-{index:02}")))
        .collect();
    let request = SnapshotRequestV1 {
        objective_digest: digest("objective"),
        body_generation: must(Generation::new(7)),
        configuration_digest: digest("configuration"),
        revocation_frontier_digest: digest("revocation"),
        snapshot_policy_digest: digest("snapshot-policy"),
        collected_at_micros: 100,
        maximum_owner_age_micros: 100,
        expires_at_micros: u64::MAX,
        required_owner_ids: owner_ids.clone(),
    };
    let owners = owner_ids
        .into_iter()
        .map(|owner_id| OwnerSummaryV1 {
            owner_id,
            revision: must(Revision::new(3)),
            objective_digest: request.objective_digest,
            body_generation: request.body_generation,
            configuration_digest: request.configuration_digest,
            observed_at_micros: 99,
            expires_at_micros: u64::MAX,
            readiness: OwnerReadinessV1::Ready,
            source_frontier_digest: digest("frontier"),
            support_digest: digest("support"),
        })
        .collect();
    must(collect_snapshot(request, owners))
}
pub(super) fn candidate(name: &str, axes: usize, owners: usize, cost: i64) -> PlanCandidateV1 {
    PlanCandidateV1 {
        candidate_id: id(name),
        operation_id: id(&format!("operation-{name}")),
        plan_digest: digest(name),
        required_owner_ids: (0..owners)
            .rev()
            .map(|index| id(&format!("owner-{index:02}")))
            .collect(),
        final_payload_digests: if name == "abstain" {
            Vec::new()
        } else {
            vec![digest(name)]
        },
        resource_costs: (0..axes)
            .rev()
            .map(|index| PlannerAxisValueV1 {
                axis: id(&format!("axis-{index:02}")),
                value: FixedQ32::from_raw(cost),
            })
            .collect(),
    }
}
pub(super) fn request(count: usize, axes: usize, owners: usize) -> PlanningRequestV1 {
    let candidates = (0..count)
        .rev()
        .map(|index| {
            if index == 0 {
                candidate("abstain", axes, owners, 0)
            } else {
                candidate(&format!("candidate-{index:03}"), axes, owners, index as i64)
            }
        })
        .collect();
    PlanningRequestV1 {
        plan_id: id("plan"),
        now_micros: 100,
        deadline_micros: u64::MAX,
        evaluation_policy_digest: digest("evaluation-policy"),
        resource_profile_digest: digest("resource-profile"),
        candidates,
        resource_reservations: (0..axes)
            .rev()
            .map(|index| ResourceReservationV1 {
                axis: id(&format!("axis-{index:02}")),
                endowment: FixedQ32::from_raw(i64::MAX),
                essential_floor: FixedQ32::ZERO,
            })
            .collect(),
    }
}
