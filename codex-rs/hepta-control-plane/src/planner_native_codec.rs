//! Fixed, little-endian transport. This module does not sort or decide a plan.
use super::super::GlobalStateSnapshotV1;
use super::super::OwnerReadinessV1;
use super::super::PlanCandidateV1;
use super::super::PlanningRequestV1;
use super::super::ResourceReservationV1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

pub(super) const INPUT: [usize; 4] = [17_536, 15_984, 4_928, 612_928];
pub(super) const OUTPUT: [usize; 4] = [18_624, 17_072, 5_504, 647_808];
pub(super) const WORK: usize = 4_096;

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
fn put(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn id(bytes: &mut [u8], at: usize, value: &StableId) {
    let text = value.as_str().as_bytes();
    put(bytes, at, text.len() as u64);
    bytes[at + 8..at + 8 + text.len()].copy_from_slice(text);
}
fn frame(operation: usize) -> Vec<u8> {
    let mut bytes = vec![0; INPUT[operation]];
    put(&mut bytes, 0, 1);
    put(&mut bytes, 8, operation as u64);
    bytes
}
pub(super) fn prefix(snapshot: &GlobalStateSnapshotV1, request: &PlanningRequestV1) -> Vec<u8> {
    let mut bytes = frame(0);
    put(&mut bytes, 16, request.now_micros);
    put(&mut bytes, 24, request.deadline_micros);
    put(&mut bytes, 32, snapshot.expires_at_micros);
    put(&mut bytes, 40, request.candidates.len() as u64);
    put(&mut bytes, 48, request.resource_reservations.len() as u64);
    bytes[64..96].copy_from_slice(request.evaluation_policy_digest.as_array());
    bytes[96..128].copy_from_slice(request.resource_profile_digest.as_array());
    if request.candidates.len() <= 128 {
        for (index, candidate) in request.candidates.iter().enumerate() {
            id(&mut bytes, 128 + index * 136, &candidate.candidate_id);
        }
    }
    bytes
}
pub(super) fn candidate(
    snapshot: &GlobalStateSnapshotV1,
    value: &PlanCandidateV1,
    rank: usize,
    previous: Option<&StableId>,
) -> Vec<u8> {
    let mut bytes = frame(1);
    put(&mut bytes, 16, rank as u64);
    put(&mut bytes, 24, u64::from(previous.is_some()));
    put(&mut bytes, 32, value.required_owner_ids.len() as u64);
    put(&mut bytes, 40, value.final_payload_digests.len() as u64);
    put(&mut bytes, 48, value.resource_costs.len() as u64);
    put(&mut bytes, 56, snapshot.owner_summaries.len() as u64);
    id(&mut bytes, 64, &value.candidate_id);
    if let Some(previous) = previous {
        id(&mut bytes, 200, previous);
    }
    bytes[336..368].copy_from_slice(value.plan_digest.as_array());
    for (index, owner) in snapshot.owner_summaries.iter().enumerate() {
        let at = 368 + index * 144;
        id(&mut bytes, at, &owner.owner_id);
        let readiness = match owner.readiness {
            OwnerReadinessV1::Ready => 0,
            OwnerReadinessV1::Degraded => 1,
            OwnerReadinessV1::Unavailable => 2,
        };
        put(&mut bytes, at + 136, readiness);
    }
    if value.required_owner_ids.len() <= 32 {
        for (index, owner) in value.required_owner_ids.iter().enumerate() {
            id(&mut bytes, 4_976 + index * 136, owner);
        }
    }
    if value.final_payload_digests.len() <= 64 {
        for (index, digest) in value.final_payload_digests.iter().enumerate() {
            let at = 9_328 + index * 32;
            bytes[at..at + 32].copy_from_slice(digest.as_array());
        }
    }
    if value.resource_costs.len() <= 32 {
        for (index, cost) in value.resource_costs.iter().enumerate() {
            let at = 11_376 + index * 144;
            id(&mut bytes, at, &cost.axis);
            put(&mut bytes, at + 136, cost.value.raw() as u64);
        }
    }
    bytes
}
pub(super) fn reservations(values: &[ResourceReservationV1]) -> Vec<u8> {
    let mut bytes = frame(2);
    put(&mut bytes, 16, values.len() as u64);
    for (index, value) in values.iter().enumerate() {
        let at = 64 + index * 152;
        id(&mut bytes, at, &value.axis);
        put(&mut bytes, at + 136, value.endowment.raw() as u64);
        put(&mut bytes, at + 144, value.essential_floor.raw() as u64);
    }
    bytes
}
pub(super) fn feasibility(
    candidates: &[PlanCandidateV1],
    available: &[(StableId, FixedQ32)],
) -> Vec<u8> {
    let mut bytes = frame(3);
    put(&mut bytes, 16, candidates.len() as u64);
    put(&mut bytes, 24, available.len() as u64);
    for (index, (axis, amount)) in available.iter().enumerate() {
        let at = 64 + index * 144;
        id(&mut bytes, at, axis);
        put(&mut bytes, at + 136, amount.raw() as u64);
    }
    for (index, candidate) in candidates.iter().enumerate() {
        let at = 4_672 + index * 4_752;
        id(&mut bytes, at, &candidate.candidate_id);
        put(&mut bytes, at + 136, candidate.resource_costs.len() as u64);
        for (cost_index, cost) in candidate.resource_costs.iter().enumerate() {
            let cost_at = at + 144 + cost_index * 144;
            id(&mut bytes, cost_at, &cost.axis);
            put(&mut bytes, cost_at + 136, cost.value.raw() as u64);
        }
    }
    bytes
}
pub(super) fn invoke(source: &[u8]) -> Result<Vec<u8>, &'static str> {
    let operation = usize::try_from(word(source, 8)).map_err(|_| "operation conversion")?;
    let Some(&length) = OUTPUT.get(operation) else {
        return Err("operation range");
    };
    let mut output = vec![0xa5; length];
    let mut workspace = vec![0x5a; WORK];
    let written = codex_utils_hia_native::control_prepare_plan(source, &mut output, &mut workspace)
        .map_err(|_| "native invocation")?;
    if usize::try_from(written).ok() != Some(length) {
        return Err("native reply extent");
    }
    Ok(output)
}
