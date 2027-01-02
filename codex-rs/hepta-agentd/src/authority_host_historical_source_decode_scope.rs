//! Exact-byte Source JSON decoding within one synchronous Initial frame.
//! This stores raw data only. Every call still constructs and validates its
//! configuration, identity binding, registry and semantic digests afterwards.

use std::cell::RefCell;

use super::SourceDeploymentData;

const MAX_RETAINED_BYTES: usize = 1_048_576;

struct DecodedSource {
    bytes: Vec<u8>,
    data: SourceDeploymentData,
}

#[derive(Default)]
struct DecodeScope {
    // One complete input only. Further distinct inputs use the original parser.
    entry: Option<DecodedSource>,
}

thread_local! {
    static ACTIVE: RefCell<Option<DecodeScope>> = const { RefCell::new(None) };
}

struct RestoreScope(Option<DecodeScope>);

impl Drop for RestoreScope {
    fn drop(&mut self) {
        ACTIVE.with(|active| *active.borrow_mut() = self.0.take());
    }
}

/// Nested scopes start empty and restore their parent, including on unwind.
/// A future returned by `read` is outside this scope when it is later polled.
pub(super) fn with_scope<T>(read: impl FnOnce() -> T) -> T {
    let previous = ACTIVE.with(|active| {
        let mut active = active.try_borrow_mut().ok()?;
        Some(active.replace(DecodeScope::default()))
    });
    let Some(previous) = previous else {
        return read();
    };
    let _restore = RestoreScope(previous);
    read()
}

pub(super) fn decode(bytes: &[u8]) -> Result<SourceDeploymentData, serde_json::Error> {
    let cached = ACTIVE.with(|active| {
        let active = active.try_borrow().ok()?;
        let entry = active.as_ref()?.entry.as_ref()?;
        (entry.bytes.as_slice() == bytes).then(|| entry.data.clone())
    });
    if let Some(data) = cached {
        return Ok(data);
    }

    #[cfg(test)]
    PARSE_CALLS.with(|calls| calls.set(calls.get() + 1));
    let data: SourceDeploymentData = serde_json::from_slice(bytes)?;
    if bytes.len() <= MAX_RETAINED_BYTES {
        ACTIVE.with(|active| {
            let Ok(mut active) = active.try_borrow_mut() else {
                return;
            };
            let Some(scope) = active.as_mut() else {
                return;
            };
            if scope.entry.is_none() {
                scope.entry = Some(DecodedSource {
                    bytes: bytes.to_vec(),
                    data: data.clone(),
                });
            }
        });
    }
    Ok(data)
}

#[cfg(test)]
thread_local! {
    static PARSE_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

#[cfg(test)]
#[path = "authority_host_historical_source_decode_scope_tests.rs"]
mod tests;
