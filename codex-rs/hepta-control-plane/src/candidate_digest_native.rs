//! Complete candidate objects are transported in their original order to HIA.
//! Native stable sorting, canonical encoding and digesting share one invocation.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::PlanCandidateV1;

const HEADER_BYTES: usize = 32;
const CANDIDATE_HEADER_BYTES: usize = 328;
const ID_SLOT_BYTES: usize = 136;
const AXIS_SLOT_BYTES: usize = 144;
const REPLY_BYTES: usize = 64;
const WORKSPACE_HEADER_BYTES: usize = 640;
const MAX_CANONICAL_BYTES: u64 = (1_u64 << 61) - 1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ExpectedReply {
    candidates: u64,
    canonical_bytes: u64,
    workspace_bytes: usize,
}

struct Request {
    bytes: Vec<u8>,
    expected: ExpectedReply,
}

#[derive(Debug)]
enum RequestError {
    Extent,
    Allocation,
}

#[derive(Debug, Eq, PartialEq)]
enum AdmissionError {
    Frame,
    Metadata,
    Workspace,
    Digest,
}

pub(super) fn digest_candidates(candidates: &[PlanCandidateV1]) -> Digest32 {
    let request = match candidate_request(candidates) {
        Ok(request) => request,
        Err(error) => panic!("Control candidate digest native request failed: {error:?}"),
    };
    let mut workspace = match zeroed(request.expected.workspace_bytes) {
        Ok(workspace) => workspace,
        Err(error) => panic!("Control candidate digest native workspace failed: {error:?}"),
    };
    let mut reply = [0; REPLY_BYTES];
    let written = match codex_utils_hia_native::control_candidate_digest(
        &request.bytes,
        &mut reply,
        &mut workspace,
    ) {
        Ok(written) => written,
        Err(error) => panic!("Control candidate digest native ABI failed: {error:?}"),
    };
    match admit(&reply, &workspace, written, request.expected) {
        Ok(digest) => digest,
        Err(error) => panic!("Control candidate digest native reply rejected: {error:?}"),
    }
}

fn add_extent(total: usize, count: usize, width: usize) -> Result<usize, RequestError> {
    count
        .checked_mul(width)
        .and_then(|bytes| total.checked_add(bytes))
        .filter(|bytes| *bytes <= isize::MAX as usize)
        .ok_or(RequestError::Extent)
}

fn add_canonical(total: u64, bytes: u64) -> Result<u64, RequestError> {
    total
        .checked_add(bytes)
        .filter(|value| *value <= MAX_CANONICAL_BYTES)
        .ok_or(RequestError::Extent)
}

fn word_count(value: usize) -> Result<u64, RequestError> {
    u64::try_from(value).map_err(|_| RequestError::Extent)
}

fn zeroed(length: usize) -> Result<Vec<u8>, RequestError> {
    if length > isize::MAX as usize {
        return Err(RequestError::Extent);
    }
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(length)
        .map_err(|_| RequestError::Allocation)?;
    bytes.resize(length, /*value*/ 0);
    Ok(bytes)
}

fn candidate_request(candidates: &[PlanCandidateV1]) -> Result<Request, RequestError> {
    let mut input_bytes = add_extent(HEADER_BYTES, candidates.len(), CANDIDATE_HEADER_BYTES)?;
    let mut canonical_bytes = 39_u64;
    let mut maximum = 0_usize;
    for candidate in candidates {
        maximum = maximum
            .max(candidate.required_owner_ids.len())
            .max(candidate.final_payload_digests.len())
            .max(candidate.resource_costs.len());
        input_bytes = add_extent(
            input_bytes,
            candidate.required_owner_ids.len(),
            ID_SLOT_BYTES,
        )?;
        input_bytes = add_extent(input_bytes, candidate.final_payload_digests.len(), 32)?;
        input_bytes = add_extent(input_bytes, candidate.resource_costs.len(), AXIS_SLOT_BYTES)?;
        canonical_bytes = add_canonical(canonical_bytes, 52)?;
        canonical_bytes = add_canonical(
            canonical_bytes,
            word_count(candidate.candidate_id.as_str().len())?,
        )?;
        canonical_bytes = add_canonical(
            canonical_bytes,
            word_count(candidate.operation_id.as_str().len())?,
        )?;
        for owner in &candidate.required_owner_ids {
            canonical_bytes =
                add_canonical(canonical_bytes, 4 + word_count(owner.as_str().len())?)?;
        }
        let payload_bytes = word_count(candidate.final_payload_digests.len())?
            .checked_mul(32)
            .ok_or(RequestError::Extent)?;
        canonical_bytes = add_canonical(canonical_bytes, payload_bytes)?;
        for axis in &candidate.resource_costs {
            canonical_bytes =
                add_canonical(canonical_bytes, 12 + word_count(axis.axis.as_str().len())?)?;
        }
    }
    let workspace_bytes = add_extent(
        add_extent(WORKSPACE_HEADER_BYTES, candidates.len(), 16)?,
        maximum,
        16,
    )?;
    let mut bytes = zeroed(input_bytes)?;
    put_word(&mut bytes, 0, 1);
    put_word(&mut bytes, 8, word_count(candidates.len())?);
    put_word(&mut bytes, 16, word_count(maximum)?);
    put_word(&mut bytes, 24, word_count(input_bytes - HEADER_BYTES)?);
    let mut cursor = HEADER_BYTES;
    for candidate in candidates {
        put_id(&mut bytes, cursor, &candidate.candidate_id);
        put_id(&mut bytes, cursor + 136, &candidate.operation_id);
        bytes[cursor + 272..cursor + 304].copy_from_slice(candidate.plan_digest.as_array());
        put_word(
            &mut bytes,
            cursor + 304,
            word_count(candidate.required_owner_ids.len())?,
        );
        put_word(
            &mut bytes,
            cursor + 312,
            word_count(candidate.final_payload_digests.len())?,
        );
        put_word(
            &mut bytes,
            cursor + 320,
            word_count(candidate.resource_costs.len())?,
        );
        cursor += CANDIDATE_HEADER_BYTES;
        for owner in &candidate.required_owner_ids {
            put_id(&mut bytes, cursor, owner);
            cursor += ID_SLOT_BYTES;
        }
        for payload in &candidate.final_payload_digests {
            bytes[cursor..cursor + 32].copy_from_slice(payload.as_array());
            cursor += 32;
        }
        for axis in &candidate.resource_costs {
            put_id(&mut bytes, cursor, &axis.axis);
            bytes[cursor + 136..cursor + 144].copy_from_slice(&axis.value.raw().to_le_bytes());
            cursor += AXIS_SLOT_BYTES;
        }
    }
    if cursor != bytes.len() {
        return Err(RequestError::Extent);
    }
    Ok(Request {
        bytes,
        expected: ExpectedReply {
            candidates: word_count(candidates.len())?,
            canonical_bytes,
            workspace_bytes,
        },
    })
}

fn put_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn put_id(bytes: &mut [u8], offset: usize, identifier: &StableId) {
    let value = identifier.as_str().as_bytes();
    put_word(bytes, offset, value.len() as u64);
    bytes[offset + 8..offset + 8 + value.len()].copy_from_slice(value);
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(raw)
}

fn admit(
    reply: &[u8],
    workspace: &[u8],
    written: u32,
    expected: ExpectedReply,
) -> Result<Digest32, AdmissionError> {
    if written as usize != REPLY_BYTES
        || reply.len() != REPLY_BYTES
        || workspace.len() != expected.workspace_bytes
        || expected.workspace_bytes < WORKSPACE_HEADER_BYTES
    {
        return Err(AdmissionError::Frame);
    }
    let table_bytes = expected.workspace_bytes - WORKSPACE_HEADER_BYTES;
    let minimum_canonical_bytes = match expected
        .candidates
        .checked_mul(54)
        .and_then(|bytes| bytes.checked_add(39))
    {
        Some(bytes) => bytes,
        None => return Err(AdmissionError::Metadata),
    };
    if table_bytes % 16 != 0
        || expected.candidates > (table_bytes / 16) as u64
        || expected.canonical_bytes < minimum_canonical_bytes
        || expected.candidates == 0
            && (expected.workspace_bytes != WORKSPACE_HEADER_BYTES
                || expected.canonical_bytes != 39)
        || word(reply, 0) != 1
        || word(reply, 8) != expected.candidates
        || word(reply, 16) != expected.canonical_bytes
        || word(reply, 24) != expected.workspace_bytes as u64
        || expected.canonical_bytes < 39
        || expected.canonical_bytes > MAX_CANONICAL_BYTES
    {
        return Err(AdmissionError::Metadata);
    }

    // Consistency of the workspace owned by this synchronous invocation.
    if word(workspace, 0) != 1
        || word(workspace, 8) != 2
        || word(workspace, 16) != expected.canonical_bytes
        || word(workspace, 24) != 0
        || word(workspace, 32) != 3
        || workspace[40..64].iter().any(|byte| *byte != 0)
        || workspace[128..320].iter().any(|byte| *byte != 0)
        || word(workspace, 608) != expected.candidates
        || word(workspace, 616) != expected.canonical_bytes
        || word(workspace, 624) != expected.workspace_bytes as u64
        || word(workspace, 632) != 3
    {
        return Err(AdmissionError::Workspace);
    }
    let mut native_digest = [0; 32];
    native_digest.copy_from_slice(&reply[32..64]);
    for (index, chunk) in native_digest.chunks_exact(8).enumerate() {
        if chunk != word(workspace, 320 + index * 8).to_be_bytes() {
            return Err(AdmissionError::Digest);
        }
    }
    Ok(Digest32::from_array(native_digest))
}

#[cfg(test)]
#[path = "candidate_digest_native_tests.rs"]
mod tests;
