//! Reuse only inert owner-record decoding inside one synchronous read.
//! Physical reads and every live, signature and durable-state check stay at
//! their original callers. Revocation checkpoints are never retained here.

use std::cell::RefCell;

use super::ArtifactOwnerHostError;
use super::ArtifactOwnerPublicationCheckpointV1;
use super::SignedCurrentArtifactHeadV1;

const MAX_RECORDS: usize = 16;
const MAX_INPUT_BYTES: usize = 64 * 1024;

struct DecodedRecord<T> {
    bytes: Vec<u8>,
    value: T,
}

#[derive(Default)]
struct Scope {
    checkpoints: Vec<DecodedRecord<ArtifactOwnerPublicationCheckpointV1>>,
    heads: Vec<DecodedRecord<SignedCurrentArtifactHeadV1>>,
    input_bytes: usize,
}

impl Scope {
    fn reserve(&mut self, bytes: &[u8]) -> bool {
        let Some(total) = self.input_bytes.checked_add(bytes.len()) else {
            return false;
        };
        if self.checkpoints.len() + self.heads.len() >= MAX_RECORDS || total > MAX_INPUT_BYTES {
            return false;
        }
        self.input_bytes = total;
        true
    }
}

thread_local! {
    static ACTIVE: RefCell<Option<Scope>> = const { RefCell::new(None) };
}

struct RestoreScope(Option<Scope>);

impl Drop for RestoreScope {
    fn drop(&mut self) {
        let previous = self.0.take();
        let _ = ACTIVE.try_with(|active| active.replace(previous));
    }
}

/// Reuse exact ordinary checkpoint and signed-head bytes during one
/// synchronous read. A decoded head remains unverified data.
///
/// Callers still read the actual files and perform every signature, authority,
/// revocation, clock, CURRENT, floor, durability and ownership check. No such
/// result is retained. Revocation checkpoint parsing and validation run every
/// time. Errors and records beyond either retention limit are never cached.
///
/// Nested scopes start empty and restore their parent on return or unwind.
/// A future returned by the closure is outside this scope when later polled.
pub fn with_artifact_record_decode_scope<T>(read: impl FnOnce() -> T) -> T {
    let Ok(previous) = ACTIVE.try_with(|active| active.replace(Some(Scope::default()))) else {
        return read();
    };
    let restore = RestoreScope(previous);
    let result = read();
    drop(restore);
    result
}

fn checkpoint_hit(bytes: &[u8]) -> Option<ArtifactOwnerPublicationCheckpointV1> {
    ACTIVE
        .try_with(|active| {
            let active = active.try_borrow().ok()?;
            let scope = active.as_ref()?;
            scope
                .checkpoints
                .iter()
                .find(|record| record.bytes == bytes)
                .map(|record| record.value.clone())
        })
        .ok()
        .flatten()
}

fn head_hit(bytes: &[u8]) -> Option<SignedCurrentArtifactHeadV1> {
    ACTIVE
        .try_with(|active| {
            let active = active.try_borrow().ok()?;
            let scope = active.as_ref()?;
            scope
                .heads
                .iter()
                .find(|record| record.bytes == bytes)
                .map(|record| record.value.clone())
        })
        .ok()
        .flatten()
}

fn retain_checkpoint(bytes: &[u8], value: &ArtifactOwnerPublicationCheckpointV1) {
    // V2 parsing includes revocation checkpoint validation. Keep that complete
    // original path on every invocation rather than retaining its conclusion.
    if value.revocation.is_some() {
        return;
    }
    let _ = ACTIVE.try_with(|active| {
        let Ok(mut active) = active.try_borrow_mut() else {
            return;
        };
        let Some(scope) = active.as_mut() else {
            return;
        };
        if scope.reserve(bytes) {
            scope.checkpoints.push(DecodedRecord {
                bytes: bytes.to_vec(),
                value: value.clone(),
            });
        }
    });
}

fn retain_head(bytes: &[u8], value: &SignedCurrentArtifactHeadV1) {
    let _ = ACTIVE.try_with(|active| {
        let Ok(mut active) = active.try_borrow_mut() else {
            return;
        };
        let Some(scope) = active.as_mut() else {
            return;
        };
        if scope.reserve(bytes) {
            scope.heads.push(DecodedRecord {
                bytes: bytes.to_vec(),
                value: value.clone(),
            });
        }
    });
}

pub(super) fn decode_checkpoint(
    bytes: &[u8],
    parse: impl FnOnce() -> Result<ArtifactOwnerPublicationCheckpointV1, ArtifactOwnerHostError>,
) -> Result<ArtifactOwnerPublicationCheckpointV1, ArtifactOwnerHostError> {
    if let Some(value) = checkpoint_hit(bytes) {
        return Ok(value);
    }
    // No scope borrow is held while the original parser executes.
    let value = parse()?;
    retain_checkpoint(bytes, &value);
    Ok(value)
}

pub(super) fn decode_head(
    bytes: &[u8],
    parse: impl FnOnce() -> Result<SignedCurrentArtifactHeadV1, ArtifactOwnerHostError>,
) -> Result<SignedCurrentArtifactHeadV1, ArtifactOwnerHostError> {
    if let Some(value) = head_hit(bytes) {
        return Ok(value);
    }
    let value = parse()?;
    retain_head(bytes, &value);
    Ok(value)
}

#[cfg(test)]
#[path = "owner_record_decode_scope_tests.rs"]
mod tests;
