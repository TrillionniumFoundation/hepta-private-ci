//! One synchronous scope may reuse a successful signature equation for one
//! exact immutable issuer key, message and signature. No witness, clock,
//! journal, frontier, epoch window, nonce or authorization result is stored.

use std::cell::RefCell;
use std::sync::Arc;

use super::super::Inner;
use super::super::PinnedIssuerKey;
use super::FinalUseAuthority;

const MAX_MEMO_BYTES: usize = 64 * 1024;

struct SignatureInput {
    key_index: usize,
    message: Vec<u8>,
    signature: Vec<u8>,
}

struct Scope {
    // Retain this actual immutable authority while any key address is compared.
    owner: Arc<Inner>,
    verified: Option<SignatureInput>,
    #[cfg(test)]
    verifications: usize,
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

pub(super) fn with_scope<T>(authority: &FinalUseAuthority, read: impl FnOnce() -> T) -> T {
    let scope = Scope {
        owner: Arc::clone(&authority.0),
        verified: None,
        #[cfg(test)]
        verifications: 0,
    };
    let Ok(previous) = ACTIVE.try_with(|active| active.replace(Some(scope))) else {
        return read();
    };
    let restore = RestoreScope(previous);
    let result = read();
    drop(restore);
    result
}

fn key_index(scope: &Scope, key: &PinnedIssuerKey) -> Option<usize> {
    scope
        .owner
        .issuer_keys
        .iter()
        .position(|original| std::ptr::eq(original, key))
}

pub(super) fn verify(key: &PinnedIssuerKey, message: &[u8], signature: &[u8]) -> bool {
    let hit = ACTIVE
        .try_with(|active| {
            let Ok(active) = active.try_borrow() else {
                return false;
            };
            let Some(scope) = active.as_ref() else {
                return false;
            };
            let Some(index) = key_index(scope, key) else {
                return false;
            };
            scope.verified.as_ref().is_some_and(|verified| {
                verified.key_index == index
                    && verified.message == message
                    && verified.signature == signature
            })
        })
        .unwrap_or(/*default*/ false);
    if hit {
        return true;
    }
    // The exact original algorithm and signature parsing remain authoritative.
    let verified = key.key.verify(message, signature);
    let _ = ACTIVE.try_with(|active| {
        let Ok(mut active) = active.try_borrow_mut() else {
            return;
        };
        let Some(scope) = active.as_mut() else {
            return;
        };
        let Some(index) = key_index(scope, key) else {
            return;
        };
        #[cfg(test)]
        {
            scope.verifications += 1;
        }
        if verified && message.len().saturating_add(signature.len()) <= MAX_MEMO_BYTES {
            scope.verified = Some(SignatureInput {
                key_index: index,
                message: message.to_vec(),
                signature: signature.to_vec(),
            });
        }
    });
    verified
}

#[cfg(test)]
pub(super) fn verifications() -> Option<usize> {
    ACTIVE.with(|active| active.borrow().as_ref().map(|scope| scope.verifications))
}
