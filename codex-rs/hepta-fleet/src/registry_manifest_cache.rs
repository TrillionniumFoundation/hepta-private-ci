use std::collections::BTreeMap;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;

use crate::AgentManifest;
use crate::FleetRegistryError;

const MAX_ENTRIES: usize = 512;
const MAX_TEXT_BYTES: usize = 8_192;

/// Reuses only pure decoding of the complete bytes read by the current caller.
/// Filesystem, identity, resource and lifecycle validation remain uncached.
#[derive(Clone, Default)]
pub(crate) struct ManifestDecodeCache {
    entries: Arc<Mutex<BTreeMap<String, AgentManifest>>>,
}

impl fmt::Debug for ManifestDecodeCache {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ManifestDecodeCache")
            .field("capacity", &MAX_ENTRIES)
            .finish_non_exhaustive()
    }
}

impl ManifestDecodeCache {
    pub(crate) fn decode(&self, text: String) -> Result<AgentManifest, FleetRegistryError> {
        let cacheable = text.len() <= MAX_TEXT_BYTES;
        if cacheable {
            let entries = self
                .entries
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            if let Some(manifest) = entries.get(&text) {
                return Ok(manifest.clone());
            }
        }
        let manifest: AgentManifest = toml::from_str(&text).map_err(|error| {
            FleetRegistryError::Corrupt(format!("invalid agent manifest: {error}"))
        })?;
        if cacheable {
            let text = text.into_boxed_str().into_string();
            let mut entries = self
                .entries
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            if entries.len() >= MAX_ENTRIES && !entries.contains_key(&text) {
                entries.pop_first();
            }
            entries.insert(text, manifest.clone());
        }
        Ok(manifest)
    }
}

#[cfg(test)]
#[path = "registry_manifest_cache_tests.rs"]
mod tests;
