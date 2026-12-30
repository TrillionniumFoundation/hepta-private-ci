//! Reuse only pure TOML decoding; callers still perform every live validation.

use std::collections::BTreeMap;
use std::fmt;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;

use crate::AgentManifest;
use crate::FleetRegistryError;

const MAX_CACHED_MANIFESTS: usize = 256;
const MAX_CACHED_SOURCE_BYTES: usize = 64 * 1024;

struct Entry {
    source: String,
    manifest: AgentManifest,
}

#[derive(Default)]
pub(super) struct ManifestParseCache {
    entries: Mutex<BTreeMap<AgentId, Entry>>,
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

        let manifest: AgentManifest = toml::from_str(&source).map_err(|error| {
            FleetRegistryError::Corrupt(format!("invalid agent manifest: {error}"))
        })?;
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
