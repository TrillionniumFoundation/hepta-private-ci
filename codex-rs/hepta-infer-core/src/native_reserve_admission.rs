//! Bounded framing for the original NativeJournal Reserve predicate.
use super::Error;
use super::NativeRequest;

#[cfg(not(feature = "hia-native"))]
use super::validate_digest;
#[cfg(not(feature = "hia-native"))]
use super::validate_identity;

#[cfg(not(feature = "hia-native"))]
pub(super) fn validate(request: &NativeRequest, maximum_in_flight: usize) -> Result<(), Error> {
    validate_identity(&request.request_id, "native request")?;
    validate_identity(&request.principal_id, "native principal")?;
    validate_digest(&request.payload_digest, "native payload")?;
    if request.worker_generation == 0 || request.model.is_empty() || request.model.len() > 256 {
        return Err(Error::InvalidIdentity("native worker/model"));
    }
    if !(1..=256).contains(&maximum_in_flight) {
        return Err(Error::CapacityExceeded);
    }
    Ok(())
}

#[cfg(any(feature = "hia-native", test))]
const SOURCE_BYTES: usize = 384;
#[cfg(any(feature = "hia-native", test))]
const REPLY_BYTES: usize = 416;

#[cfg(feature = "hia-native")]
pub(super) fn validate(request: &NativeRequest, maximum_in_flight: usize) -> Result<(), Error> {
    let source = encode(request, maximum_in_flight);
    let mut reply = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::native_reserve_admission(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA native Reserve ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    decode(&source, written, &reply)
}

#[cfg(any(feature = "hia-native", test))]
fn encode(request: &NativeRequest, maximum_in_flight: usize) -> [u8; SOURCE_BYTES] {
    let mut source = [0; SOURCE_BYTES];
    let words = [
        1,
        request.request_id.len() as u64,
        request.principal_id.len() as u64,
        request.payload_digest.len() as u64,
        request.model.len() as u64,
        request.worker_generation,
        maximum_in_flight as u64,
        0,
    ];
    for (bytes, word) in source[..64].chunks_exact_mut(8).zip(words) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    for (value, start, capacity) in [
        (request.request_id.as_bytes(), 64, 128),
        (request.principal_id.as_bytes(), 192, 128),
        (request.payload_digest.as_bytes(), 320, 64),
    ] {
        let copied = value.len().min(capacity);
        source[start..start + copied].copy_from_slice(&value[..copied]);
    }
    source
}

#[cfg(any(feature = "hia-native", test))]
fn decode(
    source: &[u8; SOURCE_BYTES],
    written: u32,
    reply: &[u8; REPLY_BYTES],
) -> Result<(), Error> {
    assert!(
        written == REPLY_BYTES as u32
            && reply[..8] == 1_u64.to_le_bytes()
            && reply[16..400] == source[..]
            && reply[400..] == [0; 16],
        "HIA native Reserve reply framing differs"
    );
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&reply[8..16]);
    match u64::from_le_bytes(bytes) {
        0 => Ok(()),
        1 => Err(Error::InvalidIdentity("native request")),
        2 => Err(Error::InvalidIdentity("native principal")),
        3 => Err(Error::InvalidDigest("native payload")),
        4 => Err(Error::InvalidIdentity("native worker/model")),
        5 => Err(Error::CapacityExceeded),
        status => panic!("HIA native Reserve returned an unknown status: {status}"),
    }
}

#[cfg(test)]
#[path = "native_reserve_admission_tests.rs"]
mod tests;
