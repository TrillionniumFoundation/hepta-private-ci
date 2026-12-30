//! Reuse only strict signature success for identical complete inputs.
//!
//! Files, CURRENT, signer/time policy, chain validity and authorization are
//! never cached. Full, busy or poisoned storage falls back to strict checking.

use std::collections::BTreeSet;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;

use super::ArtifactOwnerHostError;
use super::MAX_HEAD_RECORDS;
use super::MAX_SMALL_RECORD_BYTES;

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct SignatureInput {
    verifying_key: [u8; 32],
    message: Vec<u8>,
    signature: [u8; 64],
}

#[derive(Clone, Default)]
pub(super) struct SignatureVerificationMemo {
    verified: Arc<Mutex<BTreeSet<SignatureInput>>>,
}

impl fmt::Debug for SignatureVerificationMemo {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("SignatureVerificationMemo")
            .field("entry_capacity", &MAX_HEAD_RECORDS)
            .field("input_byte_capacity", &MAX_SMALL_RECORD_BYTES)
            .finish_non_exhaustive()
    }
}

impl SignatureVerificationMemo {
    pub(super) fn verify(
        &self,
        verifying_key: &[u8; 32],
        message: Vec<u8>,
        signature: &[u8; 64],
    ) -> Result<(), ArtifactOwnerHostError> {
        self.verify_with(
            SignatureInput {
                verifying_key: *verifying_key,
                message,
                signature: *signature,
            },
            |input| super::verify_signature(&input.verifying_key, &input.message, &input.signature),
        )
    }

    fn verify_with(
        &self,
        input: SignatureInput,
        check: impl FnOnce(&SignatureInput) -> Result<(), ArtifactOwnerHostError>,
    ) -> Result<(), ArtifactOwnerHostError> {
        // The complete retained key includes 32 public-key and 64 signature
        // bytes. Oversized inputs still take the original strict path.
        if input.message.len() > MAX_SMALL_RECORD_BYTES - 96 {
            return check(&input);
        }
        if let Ok(verified) = self.verified.try_lock()
            && verified.contains(&input)
        {
            return Ok(());
        }
        // Do not hold the memo lock during signature verification. Concurrent
        // duplicate misses may repeat a check; they cannot insert on failure.
        check(&input)?;
        if let Ok(mut verified) = self.verified.try_lock()
            && verified.len() < MAX_HEAD_RECORDS
        {
            verified.insert(input);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "owner_signature_memo_tests.rs"]
mod tests;
