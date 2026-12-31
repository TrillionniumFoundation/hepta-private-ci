//! Raw grant fields are streamed to HIA in their original order. Replies and
//! the private synchronous workspace are checked before returning HIA's digest.

use super::GrantRequestV1;
use codex_hepta_types::Digest32;

const REQUEST_HEADER_BYTES: usize = 32;
const REQUEST_BYTES: usize = 472;
const REPLY_BYTES: usize = 88;
const WORKSPACE_BYTES: usize = 640;
const INITIAL_CANONICAL_BYTES: u64 = 70;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Operation {
    Begin,
    Grant,
    Finish,
}

impl Operation {
    fn code(self) -> u64 {
        match self {
            Self::Begin => 0,
            Self::Grant => 1,
            Self::Finish => 2,
        }
    }

    fn state(self) -> u64 {
        match self {
            Self::Begin | Self::Grant => 1,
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

pub(super) fn digest_grant_requests(
    plan_receipt_digest: Digest32,
    requests: &[GrantRequestV1],
) -> Digest32 {
    let total = requests.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0_u64;
    let mut canonical_bytes = INITIAL_CANONICAL_BYTES;
    let begin = request(Operation::Begin, total, plan_receipt_digest.as_array());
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

    for grant in requests {
        let input = grant_request(processed, grant);
        processed = match processed.checked_add(1) {
            Some(value) => value,
            None => panic!("Control grant-request digest native progress overflow"),
        };
        canonical_bytes = match canonical_bytes.checked_add(
            176 + grant.operation_id.as_str().len() as u64
                + grant.candidate_id.as_str().len() as u64,
        ) {
            Some(value) => value,
            None => panic!("Control grant-request digest native byte count overflow"),
        };
        progress(exchange(
            &input,
            &mut workspace,
            ExpectedReply {
                operation: Operation::Grant,
                total,
                processed,
                canonical_bytes,
            },
        ));
    }

    let finish = request(Operation::Finish, processed, &[]);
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
        AdmittedReply::Progress => panic!("Control grant-request digest native finish missing"),
    }
}

fn grant_request(processed: u64, grant: &GrantRequestV1) -> Request {
    let operation = grant.operation_id.as_str().as_bytes();
    let candidate = grant.candidate_id.as_str().as_bytes();
    let mut payload = [0; 440];
    for (offset, value) in [
        (0, operation.len() as u64),
        (8, candidate.len() as u64),
        (16, grant.expires_at_micros),
    ] {
        payload[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    payload[24..24 + operation.len()].copy_from_slice(operation);
    payload[152..152 + candidate.len()].copy_from_slice(candidate);
    for (index, digest) in [
        grant.plan_digest,
        grant.final_payload_digest,
        grant.objective_digest,
        grant.snapshot_digest,
        grant.revocation_frontier_digest,
    ]
    .into_iter()
    .enumerate()
    {
        let offset = 280 + index * 32;
        payload[offset..offset + 32].copy_from_slice(digest.as_array());
    }
    request(Operation::Grant, processed, &payload)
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
            panic!("Control grant-request digest native stream finished early")
        }
    }
}

fn exchange(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> AdmittedReply {
    let mut reply = [0; REPLY_BYTES];
    let written = match codex_utils_hia_native::control_grant_request_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("Control grant-request digest native boundary failed: {error:?}"),
    };
    match admit(&reply, workspace, written, expected) {
        Ok(value) => value,
        Err(error) => panic!("Control grant-request digest native reply rejected: {error:?}"),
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
        || matches!(expected.operation, Operation::Finish) && expected.processed != expected.total
    {
        return Err(AdmissionError::Metadata);
    }

    let buffered = match expected.operation {
        Operation::Begin | Operation::Grant => expected.canonical_bytes % 64,
        Operation::Finish => 0,
    };
    // The workspace is created by this function and never supplied by a caller.
    // These are consistency checks on the same synchronous native execution,
    // not authentication of an arbitrary external stream state.
    if word(workspace, 0) != 1
        || word(workspace, 8) != state
        || word(workspace, 16) != expected.canonical_bytes
        || word(workspace, 24) != buffered
        || word(workspace, 32) != 7
        || workspace[40..64].iter().any(|byte| *byte != 0)
        || workspace[128..320].iter().any(|byte| *byte != 0)
        || word(workspace, 608) != expected.total
        || word(workspace, 616) != expected.processed
        || word(workspace, 624) != 7
        || word(workspace, 632) != 0
    {
        return Err(AdmissionError::Workspace);
    }

    match expected.operation {
        Operation::Begin | Operation::Grant => {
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
#[path = "grant_request_digest_native_tests.rs"]
mod tests;
