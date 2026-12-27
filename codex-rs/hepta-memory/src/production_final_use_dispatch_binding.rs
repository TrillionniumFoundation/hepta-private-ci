//! Compare the original final-use binding before any dispatch claim or effect.
//!
//! This policy does not verify a signature or grant authority. The unchanged
//! production caller owns live verification, claims, final-use consumption and
//! target entry. The three original digest decoders retain their original
//! positions, so an earlier mismatch still wins over a later malformed digest.

use super::*;
use codex_utils_hia_native::NativeAbiError;

#[path = "production_final_use_dispatch_codec.rs"]
mod codec;
use codec::Field;
use codec::Policy;

pub(super) fn verify(
    owner: &AgentId,
    destination_id: &str,
    scope_sha256: &Sha256Digest,
    request: &ProductionDispatchRequest,
    expected: &FinalUseBinding,
) -> Result<(), ProductionWriterError> {
    verify_with(
        owner,
        destination_id,
        scope_sha256,
        request,
        expected,
        &mut codex_utils_hia_native::production_final_use_dispatch_binding,
    )
}

fn verify_with(
    owner: &AgentId,
    destination_id: &str,
    scope_sha256: &Sha256Digest,
    request: &ProductionDispatchRequest,
    expected: &FinalUseBinding,
    call: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(), ProductionWriterError> {
    let mut policy = Policy { call };
    policy.bytes(
        Field::Subject,
        expected.subject_id.as_bytes(),
        owner.as_str().as_bytes(),
    )?;
    policy.bytes(
        Field::Destination,
        expected.destination_id.as_bytes(),
        destination_id.as_bytes(),
    )?;
    let scope = digest_bytes(scope_sha256)?;
    policy.bytes(Field::Scope, &expected.scope_sha256, &scope)?;
    let payload = digest_bytes(&request.payload_sha256)?;
    policy.bytes(Field::Payload, &expected.payload_sha256, &payload)?;
    let operation = digest_bytes(&request.operation_digest)?;
    policy.bytes(Field::Request, &expected.request_sha256, &operation)?;
    Ok(())
}

#[cfg(test)]
#[path = "production_final_use_dispatch_tests.rs"]
mod tests;
