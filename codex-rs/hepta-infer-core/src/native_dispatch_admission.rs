//! Bounded framing for the original NativeJournal Dispatch predicate.
use super::Error;
use super::NativeDispatch;

#[cfg(not(feature = "hia-native"))]
use super::validate_digest;
#[cfg(not(feature = "hia-native"))]
use super::validate_identity;

#[cfg(not(feature = "hia-native"))]
pub(super) fn validate(dispatch: &NativeDispatch) -> Result<(), Error> {
    validate_identity(&dispatch.thread_id, "native thread")?;
    validate_identity(&dispatch.model_provider, "native provider")?;
    validate_digest(&dispatch.context_digest, "native context")?;
    if let Some(owner_context_digest) = &dispatch.owner_context_digest {
        validate_digest(owner_context_digest, "native owner context")?;
    }
    let codex_fields = [
        dispatch.codex_payload_digest.is_some(),
        dispatch.codex_request_digest.is_some(),
        dispatch.app_server_version.is_some(),
        dispatch.protocol_id.is_some(),
    ];
    if codex_fields.iter().any(|present| *present) && !codex_fields.iter().all(|present| *present) {
        return Err(Error::InvalidIdentity("native codex dispatch binding"));
    }
    let extended_codex_fields = [
        dispatch.codex_source_admission_digest.is_some(),
        dispatch.codex_home_digest.is_some(),
        dispatch.codex_connection_id.is_some(),
        dispatch.codex_session_id.is_some(),
        dispatch.codex_deadline_ms.is_some(),
        dispatch.codex_authority_witness_sha256.is_some(),
    ];
    if extended_codex_fields.iter().any(|present| *present)
        && (!codex_fields.iter().all(|present| *present)
            || !extended_codex_fields.iter().all(|present| *present))
    {
        return Err(Error::InvalidIdentity(
            "native codex extended dispatch binding",
        ));
    }
    let frontier_fields = [
        dispatch.codex_authority_epoch.is_some(),
        dispatch.codex_revocation_revision.is_some(),
        dispatch.codex_revocation_head_sha256.is_some(),
    ];
    if frontier_fields.iter().any(|present| *present)
        && (!extended_codex_fields.iter().all(|present| *present)
            || !frontier_fields.iter().all(|present| *present))
    {
        return Err(Error::InvalidIdentity(
            "native codex authority frontier binding",
        ));
    }
    if let Some(digest) = &dispatch.codex_payload_digest {
        validate_digest(digest, "native codex payload")?;
    }
    if let Some(digest) = &dispatch.codex_request_digest {
        validate_digest(digest, "native codex request")?;
    }
    if let Some(version) = &dispatch.app_server_version
        && (version.is_empty()
            || version.len() > 128
            || version.bytes().any(|byte| byte.is_ascii_control()))
    {
        return Err(Error::InvalidIdentity("native app server version"));
    }
    if let Some(protocol_id) = &dispatch.protocol_id {
        validate_identity(protocol_id, "native app server protocol")?;
    }
    if let Some(digest) = &dispatch.codex_source_admission_digest {
        validate_digest(digest, "native codex source admission")?;
    }
    if let Some(digest) = &dispatch.codex_home_digest {
        validate_digest(digest, "native codex home")?;
    }
    if dispatch.codex_connection_id == Some(0) {
        return Err(Error::InvalidIdentity("native codex connection"));
    }
    if let Some(session_id) = &dispatch.codex_session_id {
        validate_identity(session_id, "native codex session")?;
    }
    if dispatch.codex_deadline_ms == Some(0) {
        return Err(Error::InvalidIdentity("native codex deadline"));
    }
    if dispatch.codex_authority_epoch == Some(0) {
        return Err(Error::InvalidIdentity("native codex authority epoch"));
    }
    if dispatch.codex_revocation_revision == Some(0) {
        return Err(Error::InvalidIdentity("native codex revocation revision"));
    }
    if let Some(digest) = &dispatch.codex_revocation_head_sha256 {
        validate_digest(digest, "native codex revocation head")?;
    }
    if let Some(digest) = &dispatch.codex_authority_witness_sha256 {
        validate_digest(digest, "native codex authority witness")?;
    }
    Ok(())
}

#[cfg(any(feature = "hia-native", test))]
const SOURCE_BYTES: usize = 1952;
#[cfg(any(feature = "hia-native", test))]
const REPLY_BYTES: usize = 1984;

#[cfg(feature = "hia-native")]
pub(super) fn validate(dispatch: &NativeDispatch) -> Result<(), Error> {
    let source = encode(dispatch);
    let mut reply = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::native_dispatch_admission(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA native Dispatch ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    decode(&source, written, &reply)
}

#[cfg(any(feature = "hia-native", test))]
fn encode(dispatch: &NativeDispatch) -> [u8; SOURCE_BYTES] {
    let mut source = [0; SOURCE_BYTES];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    let strings = [
        Some(dispatch.thread_id.as_str()),
        Some(dispatch.model_provider.as_str()),
        Some(dispatch.context_digest.as_str()),
        dispatch.owner_context_digest.as_deref(),
        dispatch.codex_payload_digest.as_deref(),
        dispatch.codex_request_digest.as_deref(),
        dispatch.app_server_version.as_deref(),
        dispatch.protocol_id.as_deref(),
        dispatch.codex_source_admission_digest.as_deref(),
        dispatch.codex_home_digest.as_deref(),
        dispatch.codex_session_id.as_deref(),
        dispatch.codex_revocation_head_sha256.as_deref(),
        dispatch.codex_authority_witness_sha256.as_deref(),
    ];
    for (record, value) in source[16..1888].chunks_exact_mut(144).zip(strings) {
        if let Some(value) = value {
            record[..8].copy_from_slice(&1_u64.to_le_bytes());
            record[8..16].copy_from_slice(&(value.len() as u64).to_le_bytes());
            let copied = value.len().min(128);
            record[16..16 + copied].copy_from_slice(&value.as_bytes()[..copied]);
        }
    }
    let numbers = [
        dispatch.codex_connection_id,
        dispatch.codex_deadline_ms,
        dispatch.codex_authority_epoch,
        dispatch.codex_revocation_revision,
    ];
    for (record, value) in source[1888..].chunks_exact_mut(16).zip(numbers) {
        if let Some(value) = value {
            record[..8].copy_from_slice(&1_u64.to_le_bytes());
            record[8..16].copy_from_slice(&value.to_le_bytes());
        }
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
            && reply[16..1968] == source[..]
            && reply[1968..] == [0; 16],
        "HIA native Dispatch reply framing differs"
    );
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&reply[8..16]);
    match u64::from_le_bytes(bytes) {
        0 => Ok(()),
        1 => Err(Error::InvalidIdentity("native thread")),
        2 => Err(Error::InvalidIdentity("native provider")),
        3 => Err(Error::InvalidDigest("native context")),
        4 => Err(Error::InvalidDigest("native owner context")),
        5 => Err(Error::InvalidIdentity("native codex dispatch binding")),
        6 => Err(Error::InvalidIdentity(
            "native codex extended dispatch binding",
        )),
        7 => Err(Error::InvalidIdentity(
            "native codex authority frontier binding",
        )),
        8 => Err(Error::InvalidDigest("native codex payload")),
        9 => Err(Error::InvalidDigest("native codex request")),
        10 => Err(Error::InvalidIdentity("native app server version")),
        11 => Err(Error::InvalidIdentity("native app server protocol")),
        12 => Err(Error::InvalidDigest("native codex source admission")),
        13 => Err(Error::InvalidDigest("native codex home")),
        14 => Err(Error::InvalidIdentity("native codex connection")),
        15 => Err(Error::InvalidIdentity("native codex session")),
        16 => Err(Error::InvalidIdentity("native codex deadline")),
        17 => Err(Error::InvalidIdentity("native codex authority epoch")),
        18 => Err(Error::InvalidIdentity("native codex revocation revision")),
        19 => Err(Error::InvalidDigest("native codex revocation head")),
        20 => Err(Error::InvalidDigest("native codex authority witness")),
        status => panic!("HIA native Dispatch returned an unknown status: {status}"),
    }
}

#[cfg(test)]
#[path = "native_dispatch_admission_tests.rs"]
mod tests;
