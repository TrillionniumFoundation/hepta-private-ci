//! Product attempt identities require fresh operating-system entropy.

use codex_hepta_types::Digest32;
use rand::TryRngCore;

use super::domain_digest32;
use crate::CognitiveStoreError;

pub(super) fn product_attempt_nonce_digest<R: TryRngCore>(
    rng: &mut R,
    query_digest: Digest32,
    capability_id: &str,
    logical_start_ms: u64,
) -> Result<Digest32, CognitiveStoreError> {
    let mut entropy = [0_u8; 32];
    rng.try_fill_bytes(&mut entropy).map_err(|_| {
        CognitiveStoreError::Unavailable(
            "memory federation OS randomness is unavailable".to_string(),
        )
    })?;
    Ok(domain_digest32(
        b"hepta.memory-federation.product-nonce.v2",
        &[
            &entropy,
            query_digest.as_array(),
            capability_id.as_bytes(),
            &logical_start_ms.to_be_bytes(),
        ],
    ))
}

#[cfg(test)]
#[path = "cognitive_runtime_nonce_tests.rs"]
mod tests;
