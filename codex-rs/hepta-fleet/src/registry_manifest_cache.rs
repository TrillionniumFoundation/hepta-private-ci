use std::collections::BTreeMap;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;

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
        if cacheable
            && let Ok(entries) = self.entries.try_lock()
            && let Some(manifest) = entries.get(&text)
        {
            return Ok(manifest.clone());
        }
        let manifest: AgentManifest = toml::from_str(&text).map_err(|error| {
            FleetRegistryError::Corrupt(format!("invalid agent manifest: {error}"))
        })?;
        if cacheable && let Ok(mut entries) = self.entries.try_lock() {
            let text = text.into_boxed_str().into_string();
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

const MAX_CACHED_MANIFESTS: usize = 256;
const MAX_CACHED_SOURCE_BYTES: usize = 64 * 1024;

struct Entry {
    source: String,
    manifest: AgentManifest,
}

#[derive(Default)]
pub(super) struct ManifestParseCache {
    entries: Mutex<BTreeMap<AgentId, Entry>>,
    decoder: ManifestDecodeCache,
}

impl fmt::Debug for ManifestParseCache {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ManifestParseCache")
            .finish_non_exhaustive()
    }
}

impl ManifestParseCache {
    /// Decode freshly read bytes, without retaining any validation or authority.
    ///
    /// Saturation, contention and poisoning only disable this optimization.
    /// The caller must still validate the manifest against the current filesystem
    /// and read the current lifecycle and release history on every invocation.
    pub(super) fn parse(
        &self,
        agent_id: &AgentId,
        source: String,
    ) -> Result<AgentManifest, FleetRegistryError> {
        if let Ok(entries) = self.entries.try_lock()
            && let Some(entry) = entries.get(agent_id)
            && entry.source == source
        {
            return Ok(entry.manifest.clone());
        }

        let manifest = self.decoder.decode(source.clone())?;
        if source.len() <= MAX_CACHED_SOURCE_BYTES
            && let Ok(mut entries) = self.entries.try_lock()
            && (entries.contains_key(agent_id) || entries.len() < MAX_CACHED_MANIFESTS)
        {
            entries.insert(
                agent_id.clone(),
                Entry {
                    source,
                    manifest: manifest.clone(),
                },
            );
        }
        Ok(manifest)
    }
}
