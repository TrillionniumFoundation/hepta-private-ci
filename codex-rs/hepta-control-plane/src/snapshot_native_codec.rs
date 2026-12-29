//! Fixed full-object transport. Oversized collections carry their exact counts;
//! neither entry point observes their rows before its original limit decision.
use super::super::OwnerReadinessV1;
use super::super::OwnerSummaryV1;
use super::super::SnapshotRequestV1;
use codex_hepta_types::StableId;

pub(super) const SOURCE: usize = 14_272;
pub(super) const REPLY: usize = 15_104;
pub(super) const WORK: usize = 1_024;
pub(super) const BODY: usize = 14_336;
pub(super) const REQUIRED: usize = 192;
pub(super) const OWNERS: usize = 4_544;
pub(super) const REQUIRED_ORDER: usize = BODY;
pub(super) const OWNER_ORDER: usize = BODY + 128;
pub(super) const OWNER_REQUIRED: usize = BODY + 256;
pub(super) const REQUIRED_OWNER: usize = BODY + 384;
pub(super) const MISSING: usize = BODY + 512;
pub(super) const FLAGS: usize = BODY + 640;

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
pub(super) fn index(bytes: &[u8], at: usize) -> u32 {
    u32::from_le_bytes([bytes[at], bytes[at + 1], bytes[at + 2], bytes[at + 3]])
}
pub(super) fn put(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn id(bytes: &mut [u8], at: usize, value: &StableId) {
    let raw = value.as_str().as_bytes();
    put(bytes, at, raw.len() as u64);
    bytes[at + 8..at + 8 + raw.len()].copy_from_slice(raw);
}
pub(super) fn encode(
    request: &SnapshotRequestV1,
    owners: &[OwnerSummaryV1],
    public: bool,
) -> Vec<u8> {
    let mut bytes = vec![0; SOURCE];
    put(&mut bytes, 0, 1);
    put(&mut bytes, 8, u64::from(public));
    put(&mut bytes, 16, request.required_owner_ids.len() as u64);
    put(&mut bytes, 24, owners.len() as u64);
    bytes[32..64].copy_from_slice(request.objective_digest.as_array());
    put(&mut bytes, 64, request.body_generation.get());
    bytes[72..104].copy_from_slice(request.configuration_digest.as_array());
    bytes[104..136].copy_from_slice(request.revocation_frontier_digest.as_array());
    bytes[136..168].copy_from_slice(request.snapshot_policy_digest.as_array());
    put(&mut bytes, 168, request.collected_at_micros);
    put(&mut bytes, 176, request.maximum_owner_age_micros);
    put(&mut bytes, 184, request.expires_at_micros);
    if request.required_owner_ids.len() <= 32 && owners.len() <= 32 {
        for (rank, value) in request.required_owner_ids.iter().enumerate() {
            id(&mut bytes, REQUIRED + rank * 136, value);
        }
        for (rank, value) in owners.iter().enumerate() {
            let at = OWNERS + rank * 304;
            id(&mut bytes, at, &value.owner_id);
            put(&mut bytes, at + 136, value.revision.get());
            bytes[at + 144..at + 176].copy_from_slice(value.objective_digest.as_array());
            put(&mut bytes, at + 176, value.body_generation.get());
            bytes[at + 184..at + 216].copy_from_slice(value.configuration_digest.as_array());
            put(&mut bytes, at + 216, value.observed_at_micros);
            put(&mut bytes, at + 224, value.expires_at_micros);
            put(
                &mut bytes,
                at + 232,
                match value.readiness {
                    OwnerReadinessV1::Ready => 0,
                    OwnerReadinessV1::Degraded => 1,
                    OwnerReadinessV1::Unavailable => 2,
                },
            );
            bytes[at + 240..at + 272].copy_from_slice(value.source_frontier_digest.as_array());
            bytes[at + 272..at + 304].copy_from_slice(value.support_digest.as_array());
        }
    }
    bytes
}
