//! Typed transport for the original prompt request header validator.
//!
//! Protocol faults follow the existing HIA adapters' panic boundary. They are
//! not any of the five ordinary request errors. The existing Agentd blocking
//! worker observes an unwind as WorkerCrashed; no portfolio receipt is returned.

use super::Error;
use super::OptimizationRequest;

const SOURCE_BYTES: usize = 128;
const REPLY_BYTES: usize = 192;

#[cfg(feature = "hia-native")]
pub(super) fn validate(request: &OptimizationRequest) -> Result<(), Error> {
    let source = encode(request);
    let mut reply = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::prompt_request_admission(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA prompt request ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    decode(&source, written, &reply)
}

fn encode(request: &OptimizationRequest) -> [u8; SOURCE_BYTES] {
    let mut source = [0; SOURCE_BYTES];
    put(&mut source, /* index */ 0, /* value */ 1);
    put(&mut source, /* index */ 1, /* value */ 1);
    put(
        &mut source,
        /* index */ 2,
        u64::try_from(request.candidates.len())
            .unwrap_or_else(|error| panic!("usize fits the native u64 profile: {error:?}")),
    );
    put(
        &mut source,
        /* index */ 3,
        u64::try_from(request.maximum_selected)
            .unwrap_or_else(|error| panic!("usize fits the native u64 profile: {error:?}")),
    );
    put(&mut source, /* index */ 4, request.budget);
    source[48..80].copy_from_slice(request.objective_digest.as_array());
    source[80..112].copy_from_slice(request.registry_snapshot_digest.as_array());
    source
}

fn put(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(
        bytes[index * 8..index * 8 + 8]
            .try_into()
            .unwrap_or_else(|error| panic!("fixed HIA word: {error:?}")),
    )
}

fn decode(
    source: &[u8; SOURCE_BYTES],
    written: u32,
    reply: &[u8; REPLY_BYTES],
) -> Result<(), Error> {
    assert!(
        written == REPLY_BYTES as u32
            && word(reply, /* index */ 0) == 1
            && reply[8..16] == source[8..16]
            && reply[24..48] == [0; 24]
            && reply[48..176] == source[..]
            && reply[176..] == [0; 16],
        "HIA prompt request reply framing differs"
    );
    // Only protocol tags are decoded here. HIA owns every domain comparison.
    match word(reply, /* index */ 2) {
        0 => Ok(()),
        1 => Err(Error::CandidateLimitExceeded),
        2 => Err(Error::SelectionLimitExceeded),
        3 => Err(Error::BudgetLimitExceeded),
        4 => Err(Error::EmptyDigest("objective")),
        5 => Err(Error::EmptyDigest("registry snapshot")),
        status => panic!("unexpected HIA prompt request status: {status}"),
    }
}

#[cfg(test)]
#[path = "request_admission_tests.rs"]
mod tests;
