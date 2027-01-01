//! Full original snapshot collection through HIA, followed by strict reply
//! admission and original-object moves. Digest encoders and authentication stay
//! at their existing boundaries; this module cannot publish or grant authority.
use super::GlobalStateSnapshotV1;
use super::OwnerSummaryV1;
use super::PlannerError;
use super::SnapshotRequestV1;
use codex_hepta_types::Digest32;

#[path = "snapshot_native_admission.rs"]
mod admission;
#[path = "snapshot_native_codec.rs"]
mod codec;
#[path = "snapshot_native_relations.rs"]
mod relations;

fn boundary<T>(result: Result<T, &'static str>) -> T {
    result.unwrap_or_else(|error| panic!("HIA Control snapshot boundary rejected: {error}"))
}
pub(super) fn collect(
    mut request: SnapshotRequestV1,
    owners: Vec<OwnerSummaryV1>,
    public: bool,
) -> Result<GlobalStateSnapshotV1, PlannerError> {
    let source = codec::encode(&request, &owners, public);
    let mut output = vec![0; codec::REPLY];
    let mut workspace = vec![0; codec::WORK];
    let returned = boundary(
        codex_utils_hia_native::control_collect_snapshot(&source, &mut output, &mut workspace)
            .map_err(|_| "snapshot borrowed-buffer invocation"),
    );
    if returned as usize != codec::REPLY {
        panic!("HIA Control snapshot boundary rejected: unexpected native return");
    }
    let admitted = boundary(admission::decode(
        &request, &owners, public, &source, &output,
    ))?;
    request.required_owner_ids = boundary(relations::move_values(
        request.required_owner_ids,
        &admitted.required,
    ));
    let owner_summaries = boundary(relations::move_values(owners, &admitted.owners));
    let missing_owner_ids = request
        .required_owner_ids
        .iter()
        .zip(admitted.missing)
        .filter_map(|(owner, missing)| missing.then(|| owner.clone()))
        .collect();
    let mut stale_owner_ids = Vec::new();
    let mut unavailable_owner_ids = Vec::new();
    for (owner, flags) in owner_summaries.iter().zip(admitted.flags) {
        if flags & 1 != 0 {
            stale_owner_ids.push(owner.owner_id.clone());
        }
        if flags & 2 != 0 {
            unavailable_owner_ids.push(owner.owner_id.clone());
        }
    }
    let mut snapshot = GlobalStateSnapshotV1 {
        objective_digest: request.objective_digest,
        body_generation: request.body_generation,
        configuration_digest: request.configuration_digest,
        revocation_frontier_digest: request.revocation_frontier_digest,
        snapshot_policy_digest: request.snapshot_policy_digest,
        maximum_owner_age_micros: request.maximum_owner_age_micros,
        required_owner_set_digest: super::digest_owner_set(&request.required_owner_ids),
        collected_at_micros: request.collected_at_micros,
        expires_at_micros: admitted.expiry,
        owner_summaries,
        missing_owner_ids,
        stale_owner_ids,
        unavailable_owner_ids,
        snapshot_digest: Digest32::ZERO,
    };
    snapshot.snapshot_digest = super::digest_snapshot(&snapshot);
    Ok(snapshot)
}

#[cfg(test)]
#[path = "snapshot_native_tests.rs"]
mod tests;
