//! Bounded reuse of an exact successful Ed25519 equation within one synchronous
//! read. No clock, CURRENT, withdrawal, witness, file, eligibility or authority
//! result is retained here.

use std::cell::RefCell;

use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;

const MAX_MEMO_ENTRIES: usize = 8;
const MAX_MEMO_BYTES: usize = 64 * 1024;
const FIXED_INPUT_BYTES: usize = 32 + 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum SignatureVerificationError {
    InvalidKey,
    InvalidSignature,
}

struct VerifiedEquation {
    // Own the exact key bytes: neither a key address nor its digest identifies
    // the equation, and reuse cannot depend on an old allocation remaining live.
    key: [u8; 32],
    message: Vec<u8>,
    signature: [u8; 64],
}

#[derive(Default)]
struct Scope {
    equations: Vec<VerifiedEquation>,
    bytes: usize,
}

thread_local! {
    static ACTIVE: RefCell<Option<Scope>> = const { RefCell::new(/*value*/ None) };
}

struct RestoreScope(Option<Scope>);

impl Drop for RestoreScope {
    fn drop(&mut self) {
        let previous = self.0.take();
        let _ = ACTIVE.try_with(|active| active.replace(previous));
    }
}

/// Reuse only exact successful signature equations during one synchronous read.
///
/// The caller must still perform every live authorization, clock, withdrawal,
/// CURRENT and physical-file check. This scope stores none of those results.
/// Nested scopes start empty and restore their parent even while unwinding.
/// A future returned by `read` is outside the scope when it is later polled.
pub fn with_artifact_signature_verification_scope<T>(read: impl FnOnce() -> T) -> T {
    let Ok(previous) = ACTIVE.try_with(|active| active.replace(Some(Scope::default()))) else {
        return read();
    };
    let restore = RestoreScope(previous);
    let result = read();
    drop(restore);
    result
}

pub(crate) fn verify_exact(
    key: &[u8; 32],
    message: &[u8],
    signature: &[u8; 64],
) -> Result<(), SignatureVerificationError> {
    let hit = ACTIVE
        .try_with(|active| {
            let Ok(active) = active.try_borrow() else {
                return false;
            };
            active.as_ref().is_some_and(|scope| {
                scope.equations.iter().any(|equation| {
                    equation.key == *key
                        && equation.message == message
                        && equation.signature == *signature
                })
            })
        })
        .unwrap_or(/*default*/ false);
    if hit {
        return Ok(());
    }

    #[cfg(test)]
    STRICT_VERIFICATIONS.with(|count| count.set(count.get() + 1));
    // Preserve the original parser, strict verification algorithm and error
    // distinction. An unsuccessful equation is never inserted into the scope.
    VerifyingKey::from_bytes(key)
        .map_err(|_| SignatureVerificationError::InvalidKey)?
        .verify_strict(message, &Signature::from_bytes(signature))
        .map_err(|_| SignatureVerificationError::InvalidSignature)?;

    let _ = ACTIVE.try_with(|active| {
        let Ok(mut active) = active.try_borrow_mut() else {
            return;
        };
        let Some(scope) = active.as_mut() else {
            return;
        };
        let Some(input_bytes) = message.len().checked_add(FIXED_INPUT_BYTES) else {
            return;
        };
        let Some(total_bytes) = scope.bytes.checked_add(input_bytes) else {
            return;
        };
        // Full or oversized inputs still receive the same strict verification;
        // these limits affect retention alone, never the verification result.
        if scope.equations.len() >= MAX_MEMO_ENTRIES || total_bytes > MAX_MEMO_BYTES {
            return;
        }
        scope.equations.push(VerifiedEquation {
            key: *key,
            message: message.to_vec(),
            signature: *signature,
        });
        scope.bytes = total_bytes;
    });
    Ok(())
}

#[cfg(test)]
thread_local! {
    static STRICT_VERIFICATIONS: std::cell::Cell<usize> =
        const { std::cell::Cell::new(/*value*/ 0) };
}

#[cfg(test)]
pub(crate) fn strict_verifications() -> usize {
    STRICT_VERIFICATIONS.with(std::cell::Cell::get)
}

#[cfg(test)]
#[path = "signature_verification_tests.rs"]
mod tests;
