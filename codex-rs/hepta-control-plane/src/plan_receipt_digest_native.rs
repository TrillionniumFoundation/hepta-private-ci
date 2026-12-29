//! Raw plan-receipt fields are streamed to HIA in their original order. Replies and
//! the private synchronous workspace are checked before returning HIA's digest.

use super::FeasiblePlanReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

const REQUEST_HEADER_BYTES: usize = 32;
const REQUEST_BYTES: usize = 432;
const REPLY_BYTES: usize = 88;
const WORKSPACE_BYTES: usize = 640;
const CANONICAL_PREFIX_WITHOUT_ID_BYTES: u64 = 310;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Operation {
    Begin,
    RejectedId,
    Finish,
}

impl Operation {
    fn code(self) -> u64 {
        match self {
            Self::Begin => 0,
            Self::RejectedId => 1,
            Self::Finish => 2,
        }
    }

    fn state(self) -> u64 {
        match self {
            Self::Begin | Self::RejectedId => 1,
            Self::Finish => 2,
        }
    }
}

struct Request {
    bytes: [u8; REQUEST_BYTES],
    length: usize,
}

#[derive(Clone, Copy, Debug)]
struct ExpectedReply {
    operation: Operation,
    total: u64,
    processed: u64,
    canonical_bytes: u64,
}

#[derive(Debug, Eq, PartialEq)]
enum AdmittedReply {
    Progress,
    Finished(Digest32),
}

#[derive(Debug, Eq, PartialEq)]
enum AdmissionError {
    Frame,
    Metadata,
    Workspace,
    Digest,
}

pub(super) fn digest_plan_receipt(receipt: &FeasiblePlanReceiptV1) -> Digest32 {
    let total = receipt.resource_rejected_candidate_ids.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0_u64;
    let mut canonical_bytes =
        CANONICAL_PREFIX_WITHOUT_ID_BYTES + receipt.plan_id.as_str().len() as u64;
    let begin = begin_request(total, receipt);
    progress(exchange(
        &begin,
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
        },
    ));

    for identifier in &receipt.resource_rejected_candidate_ids {
        let input = identifier_request(processed, identifier);
        processed = match processed.checked_add(1) {
            Some(value) => value,
            None => panic!("Control plan-receipt digest native progress overflow"),
        };
        canonical_bytes = match canonical_bytes.checked_add(4 + identifier.as_str().len() as u64) {
            Some(value) => value,
            None => panic!("Control plan-receipt digest native byte count overflow"),
        };
        progress(exchange(
            &input,
            &mut workspace,
            ExpectedReply {
                operation: Operation::RejectedId,
                total,
                processed,
                canonical_bytes,
            },
        ));
    }

    let finish = finish_request(processed, receipt);
    canonical_bytes = match canonical_bytes.checked_add(finish_added_bytes(receipt)) {
        Some(value) => value,
        None => panic!("Control plan-receipt digest native final byte count overflow"),
    };
    match exchange(
        &finish,
        &mut workspace,
        ExpectedReply {
            operation: Operation::Finish,
            total,
            processed,
            canonical_bytes,
        },
    ) {
        AdmittedReply::Finished(digest) => digest,
        AdmittedReply::Progress => panic!("Control plan-receipt digest native finish missing"),
    }
}

fn begin_request(total: u64, receipt: &FeasiblePlanReceiptV1) -> Request {
    let identifier = receipt.plan_id.as_str().as_bytes();
    let mut payload = [0; 400];
    payload[..8].copy_from_slice(&(identifier.len() as u64).to_le_bytes());
    payload[8..16].copy_from_slice(&receipt.body_generation.get().to_le_bytes());
    payload[16..16 + identifier.len()].copy_from_slice(identifier);
    for (index, digest) in [
        receipt.objective_digest,
        receipt.configuration_digest,
        receipt.revocation_frontier_digest,
        receipt.snapshot_digest,
        receipt.source_candidate_set_digest,
        receipt.candidate_set_digest,
        receipt.prepared_digest,
        receipt.resource_profile_digest,
    ]
    .into_iter()
    .enumerate()
    {
        let offset = 144 + index * 32;
        payload[offset..offset + 32].copy_from_slice(digest.as_array());
    }
    request(Operation::Begin, total, &payload)
}

fn identifier_request(processed: u64, identifier: &StableId) -> Request {
    let value = identifier.as_str().as_bytes();
    let mut payload = [0; 136];
    payload[..8].copy_from_slice(&(value.len() as u64).to_le_bytes());
    payload[8..8 + value.len()].copy_from_slice(value);
    request(Operation::RejectedId, processed, &payload)
}

fn finish_request(processed: u64, receipt: &FeasiblePlanReceiptV1) -> Request {
    let mut payload = [0; 336];
    for (offset, value) in [
        (0, receipt.expires_at_micros),
        (8, u64::from(receipt.evaluation_disposition.tag())),
        (16, u64::from(receipt.search_disclosure.tag())),
    ] {
        payload[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    if let Some(identifier) = &receipt.chosen_candidate_id {
        let value = identifier.as_str().as_bytes();
        payload[24..32].copy_from_slice(&1_u64.to_le_bytes());
        payload[32..40].copy_from_slice(&(value.len() as u64).to_le_bytes());
        payload[48..48 + value.len()].copy_from_slice(value);
    }
    if let Some(digest) = receipt.chosen_plan_digest {
        payload[40..48].copy_from_slice(&1_u64.to_le_bytes());
        payload[176..208].copy_from_slice(digest.as_array());
    }
    for (index, digest) in [
        receipt.evaluation_policy_digest,
        receipt.ndu_evaluation_digest,
        receipt.ndu_binding_digest,
        receipt.uncertainty_digest,
    ]
    .into_iter()
    .enumerate()
    {
        let offset = 208 + index * 32;
        payload[offset..offset + 32].copy_from_slice(digest.as_array());
    }
    request(Operation::Finish, processed, &payload)
}

fn finish_added_bytes(receipt: &FeasiblePlanReceiptV1) -> u64 {
    140 + receipt
        .chosen_candidate_id
        .as_ref()
        .map_or(0, |identifier| 4 + identifier.as_str().len() as u64)
        + receipt.chosen_plan_digest.map_or(0, |_| 32)
}

fn request(operation: Operation, count: u64, payload: &[u8]) -> Request {
    let mut bytes = [0; REQUEST_BYTES];
    for (offset, value) in [
        (0, 1),
        (8, operation.code()),
        (16, count),
        (24, payload.len() as u64),
    ] {
        bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    let length = REQUEST_HEADER_BYTES + payload.len();
    bytes[REQUEST_HEADER_BYTES..length].copy_from_slice(payload);
    Request { bytes, length }
}

fn progress(reply: AdmittedReply) {
    match reply {
        AdmittedReply::Progress => {}
        AdmittedReply::Finished(_) => {
            panic!("Control plan-receipt digest native stream finished early")
        }
    }
}

fn exchange(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> AdmittedReply {
    let mut reply = [0; REPLY_BYTES];
    let written = match codex_utils_hia_native::control_plan_receipt_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("Control plan-receipt digest native boundary failed: {error:?}"),
    };
    match admit(&reply, workspace, written, expected) {
        Ok(value) => value,
        Err(error) => panic!("Control plan-receipt digest native reply rejected: {error:?}"),
    }
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

fn admit(
    reply: &[u8],
    workspace: &[u8],
    written: u32,
    expected: ExpectedReply,
) -> Result<AdmittedReply, AdmissionError> {
    if written as usize != REPLY_BYTES
        || reply.len() != REPLY_BYTES
        || workspace.len() != WORKSPACE_BYTES
    {
        return Err(AdmissionError::Frame);
    }
    let state = expected.operation.state();
    if word(reply, 0) != 1
        || word(reply, 8) != expected.operation.code()
        || word(reply, 16) != expected.total
        || word(reply, 24) != expected.processed
        || word(reply, 32) != expected.canonical_bytes
        || word(reply, 40) != state
        || reply[80..88].iter().any(|byte| *byte != 0)
        || expected.processed > expected.total
        || matches!(expected.operation, Operation::Begin) && expected.processed != 0
        || matches!(expected.operation, Operation::RejectedId) && expected.processed == 0
        || matches!(expected.operation, Operation::Finish) && expected.processed != expected.total
    {
        return Err(AdmissionError::Metadata);
    }

    let buffered = match expected.operation {
        Operation::Begin | Operation::RejectedId => expected.canonical_bytes % 64,
        Operation::Finish => 0,
    };
    // The workspace is created by this function and never supplied by a caller.
    // These are consistency checks on the same synchronous native execution,
    // not authentication of an arbitrary external stream state.
    if word(workspace, 0) != 1
        || word(workspace, 8) != state
        || word(workspace, 16) != expected.canonical_bytes
        || word(workspace, 24) != buffered
        || word(workspace, 32) != 6
        || workspace[40..64].iter().any(|byte| *byte != 0)
        || workspace[128..320].iter().any(|byte| *byte != 0)
        || word(workspace, 608) != expected.total
        || word(workspace, 616) != expected.processed
        || word(workspace, 624) != 6
        || word(workspace, 632) != 0
    {
        return Err(AdmissionError::Workspace);
    }

    match expected.operation {
        Operation::Begin | Operation::RejectedId => {
            if reply[48..80].iter().any(|byte| *byte != 0) {
                return Err(AdmissionError::Digest);
            }
            Ok(AdmittedReply::Progress)
        }
        Operation::Finish => {
            let mut native_digest = [0; 32];
            native_digest.copy_from_slice(&reply[48..80]);
            for (index, chunk) in native_digest.chunks_exact(8).enumerate() {
                if chunk != word(workspace, 320 + index * 8).to_be_bytes() {
                    return Err(AdmissionError::Digest);
                }
            }
            Ok(AdmittedReply::Finished(Digest32::from_array(native_digest)))
        }
    }
}

#[cfg(test)]
#[path = "plan_receipt_digest_native_tests.rs"]
mod tests;
