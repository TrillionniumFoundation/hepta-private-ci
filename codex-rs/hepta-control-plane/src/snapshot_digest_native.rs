//! Raw snapshot and owner-summary fields are streamed to HIA in original order.
//! Each native reply is checked against local progress and a private workspace.

use super::GlobalStateSnapshotV1;
use super::OwnerSummaryV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

const REQUEST_HEADER_BYTES: usize = 32;
const REQUEST_BYTES: usize = 336;
const REPLY_BYTES: usize = 88;
const WORKSPACE_BYTES: usize = 640;
const CANONICAL_PREFIX_BYTES: u64 = 234;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Operation {
    Begin,
    OwnerSummary,
    NextVector,
    Identifier,
    Finish,
}

impl Operation {
    fn code(self) -> u64 {
        match self {
            Self::Begin => 0,
            Self::OwnerSummary => 1,
            Self::NextVector => 2,
            Self::Identifier => 3,
            Self::Finish => 4,
        }
    }

    fn state(self) -> u64 {
        match self {
            Self::Begin | Self::OwnerSummary | Self::NextVector | Self::Identifier => 1,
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
    vector_index: u64,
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

pub(super) fn digest_snapshot(snapshot: &GlobalStateSnapshotV1) -> Digest32 {
    let mut total = snapshot.owner_summaries.len() as u64;
    let mut workspace = [0; WORKSPACE_BYTES];
    let mut processed = 0_u64;
    let mut canonical_bytes = CANONICAL_PREFIX_BYTES;
    progress(exchange(
        &begin_request(total, snapshot),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Begin,
            total,
            processed,
            canonical_bytes,
            vector_index: 0,
        },
    ));
    for summary in &snapshot.owner_summaries {
        let input = owner_request(processed, summary);
        processed = match processed.checked_add(1) {
            Some(value) => value,
            None => panic!("Control snapshot digest native owner progress overflow"),
        };
        canonical_bytes =
            match canonical_bytes.checked_add(165 + summary.owner_id.as_str().len() as u64) {
                Some(value) => value,
                None => panic!("Control snapshot digest native owner byte count overflow"),
            };
        progress(exchange(
            &input,
            &mut workspace,
            ExpectedReply {
                operation: Operation::OwnerSummary,
                total,
                processed,
                canonical_bytes,
                vector_index: 0,
            },
        ));
    }

    let vectors = [
        &snapshot.missing_owner_ids,
        &snapshot.stale_owner_ids,
        &snapshot.unavailable_owner_ids,
    ];
    for (index, identifiers) in vectors.into_iter().enumerate() {
        let vector_index = index as u64 + 1;
        total = identifiers.len() as u64;
        processed = 0;
        canonical_bytes = match canonical_bytes.checked_add(4) {
            Some(value) => value,
            None => panic!("Control snapshot digest native vector byte count overflow"),
        };
        progress(exchange(
            &next_request(total, vector_index),
            &mut workspace,
            ExpectedReply {
                operation: Operation::NextVector,
                total,
                processed,
                canonical_bytes,
                vector_index,
            },
        ));
        for identifier in identifiers {
            let input = identifier_request(processed, identifier);
            processed = match processed.checked_add(1) {
                Some(value) => value,
                None => panic!("Control snapshot digest native ID progress overflow"),
            };
            canonical_bytes =
                match canonical_bytes.checked_add(4 + identifier.as_str().len() as u64) {
                    Some(value) => value,
                    None => panic!("Control snapshot digest native ID byte count overflow"),
                };
            progress(exchange(
                &input,
                &mut workspace,
                ExpectedReply {
                    operation: Operation::Identifier,
                    total,
                    processed,
                    canonical_bytes,
                    vector_index,
                },
            ));
        }
    }
    match exchange(
        &request(Operation::Finish, processed, &[]),
        &mut workspace,
        ExpectedReply {
            operation: Operation::Finish,
            total,
            processed,
            canonical_bytes,
            vector_index: 3,
        },
    ) {
        AdmittedReply::Finished(digest) => digest,
        AdmittedReply::Progress => panic!("Control snapshot digest native finish missing"),
    }
}

fn begin_request(total: u64, snapshot: &GlobalStateSnapshotV1) -> Request {
    let mut payload = [0; 192];
    for (index, value) in [
        snapshot.body_generation.get(),
        snapshot.maximum_owner_age_micros,
        snapshot.collected_at_micros,
        snapshot.expires_at_micros,
    ]
    .into_iter()
    .enumerate()
    {
        payload[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    }
    for (index, digest) in [
        snapshot.objective_digest,
        snapshot.configuration_digest,
        snapshot.revocation_frontier_digest,
        snapshot.snapshot_policy_digest,
        snapshot.required_owner_set_digest,
    ]
    .into_iter()
    .enumerate()
    {
        let offset = 32 + index * 32;
        payload[offset..offset + 32].copy_from_slice(digest.as_array());
    }
    request(Operation::Begin, total, &payload)
}

fn owner_request(processed: u64, summary: &OwnerSummaryV1) -> Request {
    let identifier = summary.owner_id.as_str().as_bytes();
    let mut payload = [0; 304];
    for (index, value) in [
        identifier.len() as u64,
        summary.revision.get(),
        summary.body_generation.get(),
        summary.observed_at_micros,
        summary.expires_at_micros,
        u64::from(summary.readiness.tag()),
    ]
    .into_iter()
    .enumerate()
    {
        payload[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    }
    payload[48..48 + identifier.len()].copy_from_slice(identifier);
    for (index, digest) in [
        summary.objective_digest,
        summary.configuration_digest,
        summary.source_frontier_digest,
        summary.support_digest,
    ]
    .into_iter()
    .enumerate()
    {
        let offset = 176 + index * 32;
        payload[offset..offset + 32].copy_from_slice(digest.as_array());
    }
    request(Operation::OwnerSummary, processed, &payload)
}

fn identifier_request(processed: u64, identifier: &StableId) -> Request {
    let value = identifier.as_str().as_bytes();
    let mut payload = [0; 136];
    payload[..8].copy_from_slice(&(value.len() as u64).to_le_bytes());
    payload[8..8 + value.len()].copy_from_slice(value);
    request(Operation::Identifier, processed, &payload)
}

fn next_request(total: u64, vector_index: u64) -> Request {
    request(Operation::NextVector, total, &vector_index.to_le_bytes())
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
            panic!("Control snapshot digest native stream finished early")
        }
    }
}

fn exchange(
    input: &Request,
    workspace: &mut [u8; WORKSPACE_BYTES],
    expected: ExpectedReply,
) -> AdmittedReply {
    let mut reply = [0; REPLY_BYTES];
    let written = match codex_utils_hia_native::control_snapshot_digest(
        &input.bytes[..input.length],
        &mut reply,
        workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("Control snapshot digest native boundary failed: {error:?}"),
    };
    match admit(&reply, workspace, written, expected) {
        Ok(value) => value,
        Err(error) => panic!("Control snapshot digest native reply rejected: {error:?}"),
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
        || word(reply, 80) != expected.vector_index
        || expected.vector_index > 3
        || expected.processed > expected.total
        || matches!(expected.operation, Operation::Begin)
            && (expected.processed != 0 || expected.vector_index != 0)
        || matches!(expected.operation, Operation::NextVector)
            && (expected.processed != 0 || expected.vector_index == 0)
        || matches!(expected.operation, Operation::Identifier)
            && (expected.processed == 0 || expected.vector_index == 0)
        || matches!(expected.operation, Operation::OwnerSummary)
            && (expected.processed == 0 || expected.vector_index != 0)
        || matches!(expected.operation, Operation::Finish)
            && (expected.processed != expected.total || expected.vector_index != 3)
    {
        return Err(AdmissionError::Metadata);
    }

    let buffered = match expected.operation {
        Operation::Begin
        | Operation::OwnerSummary
        | Operation::Identifier
        | Operation::NextVector => expected.canonical_bytes % 64,
        Operation::Finish => 0,
    };
    // The workspace is created by this function and never supplied by a caller.
    // These are consistency checks on the same synchronous native execution,
    // not authentication of an arbitrary external stream state.
    if word(workspace, 0) != 1
        || word(workspace, 8) != state
        || word(workspace, 16) != expected.canonical_bytes
        || word(workspace, 24) != buffered
        || word(workspace, 32) != 2
        || workspace[40..64].iter().any(|byte| *byte != 0)
        || workspace[128..320].iter().any(|byte| *byte != 0)
        || word(workspace, 608) != expected.total
        || word(workspace, 616) != expected.processed
        || word(workspace, 624) != 2
        || word(workspace, 632) != expected.vector_index
    {
        return Err(AdmissionError::Workspace);
    }

    match expected.operation {
        Operation::Begin
        | Operation::OwnerSummary
        | Operation::Identifier
        | Operation::NextVector => {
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
#[path = "snapshot_digest_native_tests.rs"]
mod tests;
