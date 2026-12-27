//! Frozen original predicate and its two original decoders. Test-only.

use super::*;

pub(super) fn verify_final_use_dispatch_binding_original(
    owner: &AgentId,
    destination_id: &str,
    scope_sha256: &Sha256Digest,
    request: &ProductionDispatchRequest,
    expected: &FinalUseBinding,
) -> Result<(), ProductionWriterError> {
    if expected.subject_id != owner.as_str()
        || expected.destination_id != destination_id
        || expected.scope_sha256 != digest_bytes(scope_sha256)?
        || expected.payload_sha256 != digest_bytes(&request.payload_sha256)?
        || expected.request_sha256 != digest_bytes(&request.operation_digest)?
    {
        return Err(ProductionWriterError::FinalUse(
            FinalUseError::BindingMismatch,
        ));
    }
    Ok(())
}

fn digest_bytes(digest: &Sha256Digest) -> Result<[u8; 32], ProductionWriterError> {
    let source = digest.as_str().as_bytes();
    if source.len() != 64 {
        return Err(ProductionWriterError::Invalid(
            "internal SHA-256 digest length is invalid".to_string(),
        ));
    }
    let mut output = [0_u8; 32];
    for (index, byte) in output.iter_mut().enumerate() {
        let high = decode_hex(source[index * 2]).ok_or_else(|| {
            ProductionWriterError::Invalid("internal SHA-256 digest is invalid".to_string())
        })?;
        let low = decode_hex(source[index * 2 + 1]).ok_or_else(|| {
            ProductionWriterError::Invalid("internal SHA-256 digest is invalid".to_string())
        })?;
        *byte = (high << 4) | low;
    }
    Ok(output)
}

fn decode_hex(byte: u8) -> Option<u8> {
    match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        _ => None,
    }
}
