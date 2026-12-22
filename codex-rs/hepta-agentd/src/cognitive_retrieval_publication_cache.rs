//! Parse cache only. Every cache hit still requires signature, current frontier
//! and monotonic lease verification by the publication provider.

use codex_hepta_agent_components::types::Digest32;
use std::sync::Mutex;

pub(super) struct PublicationCache<T> {
    value: Mutex<Option<(Digest32, T)>>,
}
impl<T: Clone> PublicationCache<T> {
    pub(super) fn new() -> Self {
        Self {
            value: Mutex::new(None),
        }
    }
    pub(super) fn decode<F>(&self, bytes: &[u8], maximum: usize, decode: F) -> Result<T, String>
    where
        F: FnOnce(&[u8]) -> Result<T, String>,
    {
        if bytes.is_empty() || bytes.len() > maximum {
            return Err("publication cache byte limit".to_string());
        }
        let digest = Digest32::of_bytes(bytes);
        let mut cached = self
            .value
            .lock()
            .map_err(|_| "publication parse cache poisoned".to_string())?;
        if let Some((expected, value)) = cached.as_ref()
            && *expected == digest
        {
            return Ok(value.clone());
        }
        let value = decode(bytes)?;
        *cached = Some((digest, value.clone()));
        Ok(value)
    }
}
#[cfg(test)]
#[path = "cognitive_retrieval_publication_cache_tests.rs"]
mod tests;
