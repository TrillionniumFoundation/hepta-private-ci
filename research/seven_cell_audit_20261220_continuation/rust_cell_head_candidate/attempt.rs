use std::time::Instant;

use codex_hepta_types::Digest32;

use crate::ActionWeightV1;
use crate::HeadAdapterError;
use crate::HeadConstructionV1;
use crate::construct_action_candidate_v1;

/// A host-side timing record, separate from immutable model identity.
/// The supplied pins are request claims; only a successful result validates them.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ConstructionAttemptV1 {
    pub requested_source_payload_pin: Digest32,
    pub requested_mask_digest: Digest32,
    pub construction_elapsed_ns: u128,
    pub result: Result<HeadConstructionV1, HeadAdapterError>,
}

/// Retain construction time for Candidate, NoUpdate, and rejected attempts alike.
/// No fitting, model evaluation, or native-kernel cost is included or implied.
pub fn measure_action_candidate_v1(
    source_payload: &[u8],
    expected_source_pin: Digest32,
    mask: &[ActionWeightV1],
    expected_mask_digest: Digest32,
    proposed_q24: &[i64],
) -> ConstructionAttemptV1 {
    let start = Instant::now();
    let result = construct_action_candidate_v1(
        source_payload,
        expected_source_pin,
        mask,
        expected_mask_digest,
        proposed_q24,
    );
    ConstructionAttemptV1 {
        requested_source_payload_pin: expected_source_pin,
        requested_mask_digest: expected_mask_digest,
        construction_elapsed_ns: start.elapsed().as_nanos(),
        result,
    }
}
