//! Checked native eligibility and retry-budget boundary.
//!
//! The host retains transport payloads, random backoff and asynchronous effects.
use crate::RetryOn;
use codex_http_client::TransportError;

pub(crate) const SOURCE_BYTES: usize = 64;
pub(crate) const RESULT_BYTES: usize = 96;

pub(crate) fn encode(
    retry: &RetryOn,
    error: &TransportError,
    attempt: u64,
    maximum: u64,
) -> [u8; SOURCE_BYTES] {
    let flags = u64::from(retry.retry_429)
        | (u64::from(retry.retry_5xx) << 1)
        | (u64::from(retry.retry_transport) << 2);
    let (kind, status) = match error {
        TransportError::Http { status, .. } => (0, u64::from(status.as_u16())),
        TransportError::RetryLimit => (1, 0),
        TransportError::Timeout => (2, 0),
        TransportError::Connection(_) => (3, 0),
        TransportError::Network(_) => (4, 0),
        TransportError::Build(_) => (5, 0),
    };
    let mut source = [0_u8; SOURCE_BYTES];
    for (chunk, word) in source
        .chunks_exact_mut(8)
        .zip([1, flags, kind, status, attempt, maximum, 0, 0])
    {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    source
}

unsafe extern "C" {
    fn codex_hia_request_retry(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_capacity: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

pub(crate) fn next_attempt(
    retry: &RetryOn,
    error: &TransportError,
    attempt: u64,
    maximum: u64,
) -> Result<Option<u64>, TransportError> {
    let source = encode(retry, error, attempt, maximum);
    let mut output = [0_u8; RESULT_BYTES];
    let mut workspace = [];
    // SAFETY: the separate live arrays cover the complete advertised extents.
    // HIA reads the request, checks every field and output capacity before any
    // write, uses no workspace and retains no pointer after this call.
    let returned = unsafe {
        codex_hia_request_retry(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            workspace.as_mut_ptr(),
            workspace.len() as u64,
        )
    };
    decode(&source, returned, &output).map_err(|message| {
        TransportError::Build(format!("HIA request retry boundary rejected: {message}"))
    })
}

fn word(bytes: &[u8], at: usize) -> Result<u64, &'static str> {
    let octets = bytes
        .get(at..at + 8)
        .ok_or("native retry word is missing")?
        .try_into()
        .map_err(|_| "native retry word has an invalid extent")?;
    Ok(u64::from_le_bytes(octets))
}

pub(crate) fn decode(
    source: &[u8; SOURCE_BYTES],
    returned: u64,
    output: &[u8],
) -> Result<Option<u64>, &'static str> {
    if returned != RESULT_BYTES as u64 || output.len() != RESULT_BYTES {
        return Err("native retry return length or output extent is invalid");
    }
    if output.get(..SOURCE_BYTES) != Some(source.as_slice()) {
        return Err("native retry observation echo differs");
    }
    let version = word(source, /*at*/ 0)?;
    let flags = word(source, /*at*/ 8)?;
    let kind = word(source, /*at*/ 16)?;
    let status = word(source, /*at*/ 24)?;
    let attempt = word(source, /*at*/ 32)?;
    let maximum = word(source, /*at*/ 40)?;
    if version != 1
        || flags > 7
        || kind > 5
        || word(source, /*at*/ 48)? != 0
        || word(source, /*at*/ 56)? != 0
        || (kind == 0 && !(100..=999).contains(&status))
        || (kind != 0 && status != 0)
    {
        return Err("native retry observation is outside its canonical domain");
    }
    if word(output, /*at*/ 80)? != 0 || word(output, /*at*/ 88)? != 0 {
        return Err("native retry reserved reply fields are nonzero");
    }
    let action = word(output, /*at*/ 64)?;
    let next = word(output, /*at*/ 72)?;
    let eligible = attempt < maximum
        && match kind {
            0 => {
                (flags & 1 != 0 && status == 429)
                    || (flags & 2 != 0 && (500..=599).contains(&status))
            }
            2..=4 => flags & 4 != 0,
            1 | 5 => false,
            _ => return Err("native retry error kind is invalid"),
        };
    match (action, eligible) {
        (0, false) if next == 0 => Ok(None),
        (1, true) => {
            let expected = attempt
                .checked_add(1)
                .ok_or("native retry next attempt overflows")?;
            if next != expected || next > maximum {
                return Err("native retry next attempt contradicts its budget");
            }
            Ok(Some(next))
        }
        _ => Err("native retry command contradicts the error, flags or budget"),
    }
}
