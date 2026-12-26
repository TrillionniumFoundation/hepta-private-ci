//! Bounded reuse of exact successful Ed25519 equations owned by one request.
//! Equations are active only during its synchronous phases and future polls.
//! No clock, CURRENT, withdrawal, witness, file, eligibility or authority result
//! is retained here.

use std::cell::RefCell;
use std::future::Future;

use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;

const MAX_MEMO_ENTRIES: usize = 8;
const MAX_MEMO_BYTES: usize = 64 * 1024;
const FIXED_INPUT_BYTES: usize = 32 + 64;

use crate::signed_evidence::SignedEvidenceError;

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

/// Positive signature equations owned by one original request.
///
/// This is not an authorization, observation, currentness or evidence cache.
/// It is intentionally non-Clone. Each asynchronous wrapper exclusively borrows
/// this context, installing its equations only for the synchronous poll itself.
#[derive(Default)]
pub struct LearningEvidenceSignatureContextV1 {
    memo: Option<Scope>,
}

impl LearningEvidenceSignatureContextV1 {
    pub fn new() -> Self {
        Self::default()
    }

    /// Run one synchronous phase, restoring the prior thread-local context on
    /// every return and unwind. A panic also clears this request's equations.
    /// Do not drive an executor or call block_on inside this synchronous phase;
    /// use run_future so suspended tasks never leave this slot installed.
    pub fn run<T>(&mut self, read: impl FnOnce() -> T) -> T {
        let equations = self.memo.take().unwrap_or_default();
        let Ok(previous) = ACTIVE.try_with(|active| active.replace(Some(equations))) else {
            return read();
        };
        let mut restore = RestoreScope {
            previous,
            retained: &mut self.memo,
            completed: false,
        };
        let result = read();
        restore.completed = true;
        drop(restore);
        result
    }

    /// Exclusively borrow this request's equations for a future. Each poll is
    /// synchronous: the previous TLS slot is restored before Pending or Ready.
    /// Equations belong to this request across suspension, never to the thread.
    /// Dropping the wrapper before its first poll or after Pending clears them.
    /// A completed future retains only positive equations for the same request's
    /// final synchronous checks; no returned evidence or live state is retained.
    pub fn run_future<'a, F>(&'a mut self, future: F) -> impl Future<Output = F::Output> + 'a
    where
        F: Future + 'a,
    {
        // Construct cancellation ownership now, not lazily on the first poll.
        let mut pending = PendingContext {
            context: self,
            completed: false,
        };
        async move {
            let mut future = std::pin::pin!(future);
            let result =
                std::future::poll_fn(|task| pending.context.run(|| future.as_mut().poll(task)))
                    .await;
            pending.completed = true;
            result
        }
    }
}

struct RestoreScope<'a> {
    previous: Option<Scope>,
    retained: &'a mut Option<Scope>,
    completed: bool,
}

impl Drop for RestoreScope<'_> {
    fn drop(&mut self) {
        let previous = self.previous.take();
        let current = ACTIVE
            .try_with(|active| active.replace(previous))
            .ok()
            .flatten();
        *self.retained = if self.completed { current } else { None };
    }
}

struct PendingContext<'a> {
    context: &'a mut LearningEvidenceSignatureContextV1,
    completed: bool,
}

impl Drop for PendingContext<'_> {
    fn drop(&mut self) {
        if !self.completed {
            self.context.memo = None;
        }
    }
}

/// Reuse exact successful learning-evidence equations within a synchronous phase.
///
/// Every live authorization, clock, withdrawal, CURRENT and physical-file check
/// remains required. Nested scopes start empty and restore their parent, even
/// during unwinding. A future merely returned by `read` is outside this ephemeral
/// scope when it is later polled. It cannot retain this local context.
pub fn with_learning_evidence_signature_verification_scope<T>(read: impl FnOnce() -> T) -> T {
    LearningEvidenceSignatureContextV1::new().run(read)
}

pub(crate) fn verify_exact(
    key: &[u8; 32],
    message: &[u8],
    signature: &[u8; 64],
) -> Result<(), SignedEvidenceError> {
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
        .map_err(|_| SignedEvidenceError::InvalidKey)?
        .verify_strict(message, &Signature::from_bytes(signature))
        .map_err(|_| SignedEvidenceError::InvalidSignature)?;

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

#[cfg(test)]
#[path = "signature_context_tests.rs"]
mod context_tests;
