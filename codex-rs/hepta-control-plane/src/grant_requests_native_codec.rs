//! Fixed transport for the original sealed 128-candidate / 64-payload domain.
//! The existing canonical digest functions are unchanged and remain host-side.
use super::super::FeasiblePlanReceiptV1;
use super::super::GlobalStateSnapshotV1;
use super::super::PreparedPlanInputV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(super) const SOURCE: usize = 303_104;
pub(super) const REPLY: usize = 331_328;
pub(super) const WORK: usize = 8;
pub(super) const CANDIDATES: usize = 1_024;
pub(super) const CANDIDATE_STRIDE: usize = 2_360;
pub(super) const REQUESTS: usize = 303_168;
pub(super) const REQUEST_STRIDE: usize = 440;

pub(super) fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes([
        bytes[at],
        bytes[at + 1],
        bytes[at + 2],
        bytes[at + 3],
        bytes[at + 4],
        bytes[at + 5],
        bytes[at + 6],
        bytes[at + 7],
    ])
}
pub(super) fn put(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn id(bytes: &mut [u8], at: usize, value: &StableId) {
    let raw = value.as_str().as_bytes();
    put(bytes, at, raw.len() as u64);
    bytes[at + 8..at + 8 + raw.len()].copy_from_slice(raw);
}
fn digest(bytes: &mut [u8], at: usize, value: Digest32) {
    bytes[at..at + 32].copy_from_slice(value.as_array());
}
pub(super) fn encode(
    snapshot: &GlobalStateSnapshotV1,
    prepared: &PreparedPlanInputV1,
    receipt: &FeasiblePlanReceiptV1,
    now_micros: u64,
) -> Result<Vec<u8>, &'static str> {
    if prepared.feasible_candidates.len() > 128
        || prepared
            .feasible_candidates
            .iter()
            .any(|candidate| candidate.final_payload_digests.len() > 64)
    {
        return Err("original sealed candidate/payload domain");
    }
    let mut bytes = vec![0; SOURCE];
    for (at, value) in [
        (0, 1),
        (8, prepared.feasible_candidates.len() as u64),
        (16, now_micros),
        (24, snapshot.collected_at_micros),
        (32, snapshot.expires_at_micros),
        (40, receipt.expires_at_micros),
        (48, snapshot.missing_owner_ids.len() as u64),
        (56, snapshot.stale_owner_ids.len() as u64),
        (64, snapshot.unavailable_owner_ids.len() as u64),
        (72, u64::from(receipt.authority.grants_any())),
        (80, u64::from(prepared.authority.grants_any())),
        (88, u64::from(receipt.chosen_candidate_id.is_some())),
        (96, u64::from(receipt.chosen_plan_digest.is_some())),
        (104, snapshot.body_generation.get()),
        (112, receipt.body_generation.get()),
    ] {
        put(&mut bytes, at, value);
    }
    for (at, value) in [
        (128, super::super::digest_snapshot(snapshot)),
        (160, snapshot.snapshot_digest),
        (192, super::super::digest_plan_receipt(receipt)),
        (224, receipt.receipt_digest),
        (256, super::super::digest_prepared_plan(prepared)),
        (288, prepared.prepared_digest),
        (
            320,
            super::super::digest_candidates(&prepared.feasible_candidates),
        ),
        (352, prepared.candidate_set_digest),
        (384, receipt.snapshot_digest),
        (416, prepared.snapshot_digest),
        (448, receipt.candidate_set_digest),
        (480, receipt.prepared_digest),
        (512, receipt.resource_profile_digest),
        (544, prepared.resource_profile_digest),
        (576, receipt.evaluation_policy_digest),
        (608, prepared.evaluation_policy_digest),
        (640, receipt.objective_digest),
        (672, snapshot.objective_digest),
        (704, receipt.configuration_digest),
        (736, snapshot.configuration_digest),
        (768, receipt.revocation_frontier_digest),
        (800, snapshot.revocation_frontier_digest),
    ] {
        digest(&mut bytes, at, value);
    }
    if let Some(chosen) = &receipt.chosen_candidate_id {
        id(&mut bytes, 832, chosen);
    }
    if let Some(chosen) = receipt.chosen_plan_digest {
        digest(&mut bytes, 968, chosen);
    }
    for (rank, candidate) in prepared.feasible_candidates.iter().enumerate() {
        let at = CANDIDATES + rank * CANDIDATE_STRIDE;
        id(&mut bytes, at, &candidate.candidate_id);
        id(&mut bytes, at + 136, &candidate.operation_id);
        digest(&mut bytes, at + 272, candidate.plan_digest);
        put(
            &mut bytes,
            at + 304,
            candidate.final_payload_digests.len() as u64,
        );
        for (payload, value) in candidate.final_payload_digests.iter().enumerate() {
            digest(&mut bytes, at + 312 + payload * 32, *value);
        }
    }
    Ok(bytes)
}
