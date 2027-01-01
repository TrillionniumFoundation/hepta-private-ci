use codex_protocol::openai_models::ModelInfo;
use serde::Deserialize;
use serde::Serialize;
use std::fmt;
use std::fs;
use std::fs::OpenOptions;
use std::future::Future;
use std::io;
use std::io::ErrorKind;
use std::path::PathBuf;
use std::pin::Pin;
use std::time::Duration;
use tracing::info;

/// Asynchronous storage for model catalog snapshots used by the models manager.
///
/// Implementations own cache freshness and lookup partitioning. [`ModelsCache::load`] must not
/// return stale entries or entries for a different client version. A shared backend must also keep
/// catalogs for different providers and tenants separate, typically through configuration captured
/// by the implementation.
///
/// Cache failures are non-fatal. The models manager logs them and falls back to the configured
/// models endpoint.
pub trait ModelsCache: fmt::Debug + Send + Sync {
    /// Loads a fresh entry for `client_version`.
    ///
    /// Returns `Ok(None)` for a normal miss, including an absent, stale, or version-mismatched
    /// entry. Returns `Err` when the backend could not complete the lookup; the models manager
    /// treats that error as a miss and fetches the catalog from the models endpoint.
    fn load<'a>(
        &'a self,
        client_version: &'a str,
    ) -> ModelsCacheFuture<'a, Result<Option<ModelsCacheEntry>, ModelsCacheError>>;

    /// Stores `entry`, replacing the snapshot for this cache implementation's lookup identity.
    ///
    /// The implementation derives that identity from its own configuration and the entry metadata.
    /// For example, a shared backend can capture provider and tenant identity when it is constructed.
    fn store<'a>(
        &'a self,
        entry: &'a ModelsCacheEntry,
    ) -> ModelsCacheFuture<'a, Result<(), ModelsCacheError>>;

    /// Extends the freshness of the entry for `client_version` without changing its catalog.
    ///
    /// This legacy operation does not identify which catalog was revalidated. Callers that observed
    /// a particular entry should use [`ModelsCache::refresh_ttl_if_matches`] instead. Implementations
    /// must preserve the models, ETag, and client version. This operation
    /// cannot be expressed in terms of [`ModelsCache::load`], because `load` intentionally omits
    /// expired entries. File-backed implementations can read and revalidate the stored entry
    /// directly, while backends with native TTL support can extend the entry in place.
    fn refresh_ttl<'a>(
        &'a self,
        client_version: &'a str,
    ) -> ModelsCacheFuture<'a, Result<(), ModelsCacheError>>;

    /// Extends freshness only while the stored catalog still matches `expected`.
    ///
    /// Compare the models, ETag, and client version in the same transaction as the TTL update;
    /// another owner may have replaced the entry after it was loaded. The fetch timestamp is not
    /// catalog identity, so another renewal of identical content may still match. Return `false`
    /// for an absent or replaced entry, or when conditional renewal is unsupported. The default
    /// deliberately does not call the unconditional legacy method.
    fn refresh_ttl_if_matches<'a>(
        &'a self,
        _expected: &'a ModelsCacheEntry,
    ) -> ModelsCacheFuture<'a, Result<bool, ModelsCacheError>> {
        Box::pin(async { Ok(false) })
    }
}

/// Boxed future returned by [`ModelsCache`] implementations.
pub type ModelsCacheFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

/// Serialized model catalog and validation metadata stored in a [`ModelsCache`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ModelsCacheEntry {
    /// Time when the catalog was fetched or last revalidated with the models endpoint.
    pub fetched_at: codex_utils_time::Timestamp,
    /// Endpoint ETag used to revalidate the catalog without downloading an unchanged payload.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub etag: Option<String>,
    /// Client version for which this catalog was returned.
    ///
    /// The models manager rejects entries whose value is absent or differs from its current version.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub client_version: Option<String>,
    /// Models returned by the catalog endpoint.
    #[serde(
        deserialize_with = "codex_protocol::openai_models::deserialize_model_infos_with_legacy_base"
    )]
    pub models: Vec<ModelInfo>,
}

impl ModelsCacheEntry {
    pub(crate) fn has_same_catalog(&self, other: &Self) -> bool {
        self.models == other.models
            && self.etag == other.etag
            && self.client_version == other.client_version
    }

    /// Returns `true` when the cache entry has not exceeded the configured TTL.
    fn is_fresh(&self, ttl: Duration) -> bool {
        if ttl.is_zero() {
            return false;
        }
        let Some(ttl_duration) = codex_utils_time::duration_from_std(ttl) else {
            return false;
        };
        let age = codex_utils_time::Timestamp::now().signed_duration_since(self.fetched_at);
        age <= ttl_duration
    }
}

/// Error returned by a [`ModelsCache`] implementation.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ModelsCacheError {
    message: String,
}

impl ModelsCacheError {
    /// Create a cache error without exposing backend-specific error types.
    pub fn new(message: impl Into<String>) -> Self {
        Self {
            message: message.into(),
        }
    }
}

impl fmt::Display for ModelsCacheError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl std::error::Error for ModelsCacheError {}

/// Built-in file-backed model catalog cache.
#[derive(Debug)]
pub(crate) struct FileModelsCache {
    cache_path: PathBuf,
    cache_ttl: Duration,
}

impl FileModelsCache {
    /// Create a file-backed cache with the given path and TTL.
    pub(crate) fn new(cache_path: PathBuf, cache_ttl: Duration) -> Self {
        Self {
            cache_path,
            cache_ttl,
        }
    }
}

impl ModelsCache for FileModelsCache {
    fn load<'a>(
        &'a self,
        client_version: &'a str,
    ) -> ModelsCacheFuture<'a, Result<Option<ModelsCacheEntry>, ModelsCacheError>> {
        let cache_path = self.cache_path.clone();
        let cache_ttl = self.cache_ttl;
        let client_version = client_version.to_owned();
        Box::pin(async move {
            // A missing cache is a normal miss without creating its parent directory.
            if !tokio::fs::try_exists(&cache_path).await.map_err(cache_error)? {
                return Ok(None);
            }
            with_locked_file(cache_path, move |path| {
                load_fresh_file(path, cache_ttl, &client_version)
            })
            .await
        })
    }

    fn store<'a>(
        &'a self,
        entry: &'a ModelsCacheEntry,
    ) -> ModelsCacheFuture<'a, Result<(), ModelsCacheError>> {
        let entry = entry.clone();
        Box::pin(with_locked_file(self.cache_path.clone(), move |path| {
            save_file(path, &entry)
        }))
    }

    fn refresh_ttl<'a>(
        &'a self,
        client_version: &'a str,
    ) -> ModelsCacheFuture<'a, Result<(), ModelsCacheError>> {
        let client_version = client_version.to_owned();
        let cache_ttl = self.cache_ttl;
        Box::pin(with_locked_file(self.cache_path.clone(), move |path| {
            let mut entry = load_file(path)
                .map_err(cache_error)?
                .ok_or_else(|| ModelsCacheError::new("cache not found"))?;
            if entry.client_version.as_deref() != Some(client_version.as_str())
                || entry.is_fresh(cache_ttl / 2)
            {
                return Ok(());
            }
            entry.fetched_at = codex_utils_time::Timestamp::now();
            save_file(path, &entry)
        }))
    }

    fn refresh_ttl_if_matches<'a>(
        &'a self,
        expected: &'a ModelsCacheEntry,
    ) -> ModelsCacheFuture<'a, Result<bool, ModelsCacheError>> {
        let expected = expected.clone();
        let cache_ttl = self.cache_ttl;
        Box::pin(with_locked_file(self.cache_path.clone(), move |path| {
            let Some(mut entry) = load_file(path).map_err(cache_error)? else {
                return Ok(false);
            };
            if !entry.has_same_catalog(&expected) {
                return Ok(false);
            }
            if !entry.is_fresh(cache_ttl / 2) {
                entry.fetched_at = codex_utils_time::Timestamp::now();
                save_file(path, &entry)?;
            }
            Ok(true)
        }))
    }
}

// Keep the stable sidecar: removing it would let owners lock different inodes. All cooperative
// file-cache reads and writes use this lock. Contention is a non-fatal cache error, not an unbounded
// blocking-pool wait. The blocking closure owns the lock through the complete operation even when
// its awaiting future is dropped; it never carries a lock across an async suspension.
async fn with_locked_file<T: Send + 'static>(
    cache_path: PathBuf,
    operation: impl FnOnce(&PathBuf) -> Result<T, ModelsCacheError> + Send + 'static,
) -> Result<T, ModelsCacheError> {
    tokio::task::spawn_blocking(move || {
        if let Some(parent) = cache_path.parent() {
            fs::create_dir_all(parent).map_err(cache_error)?;
        }
        let mut lock_path = cache_path.as_os_str().to_os_string();
        lock_path.push(".lock");
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(lock_path)
            .map_err(cache_error)?;
        lock.try_lock().map_err(io::Error::from).map_err(cache_error)?;
        operation(&cache_path)
    })
    .await
    .map_err(cache_error)?
}

fn load_fresh_file(
    cache_path: &PathBuf,
    cache_ttl: Duration,
    expected_version: &str,
) -> Result<Option<ModelsCacheEntry>, ModelsCacheError> {
    info!(
        cache_path = %cache_path.display(),
        expected_version,
        "models cache: attempting load_fresh"
    );
    let Some(cache) = load_file(cache_path).map_err(cache_error)? else {
        return Ok(None);
    };
    info!(
        cache_path = %cache_path.display(),
        cached_version = ?cache.client_version,
        fetched_at = %cache.fetched_at,
        "models cache: loaded cache file"
    );
    if cache.client_version.as_deref() != Some(expected_version) {
        info!(
            cache_path = %cache_path.display(),
            expected_version,
            cached_version = ?cache.client_version,
            "models cache: cache version mismatch"
        );
        return Ok(None);
    }
    if !cache.is_fresh(cache_ttl) {
        info!(
            cache_path = %cache_path.display(),
            cache_ttl_secs = cache_ttl.as_secs(),
            fetched_at = %cache.fetched_at,
            "models cache: cache is stale"
        );
        return Ok(None);
    }
    info!(
        cache_path = %cache_path.display(),
        cache_ttl_secs = cache_ttl.as_secs(),
        "models cache: cache hit"
    );
    Ok(Some(cache))
}

fn load_file(cache_path: &PathBuf) -> io::Result<Option<ModelsCacheEntry>> {
    match fs::read(cache_path) {
        Ok(contents) => {
            let cache = serde_json::from_slice(&contents)
                .map_err(|err| io::Error::new(ErrorKind::InvalidData, err.to_string()))?;
            Ok(Some(cache))
        }
        Err(err) if err.kind() == ErrorKind::NotFound => Ok(None),
        Err(err) => Err(err),
    }
}

fn save_file(cache_path: &PathBuf, cache: &ModelsCacheEntry) -> Result<(), ModelsCacheError> {
    if let Some(parent) = cache_path.parent() {
        fs::create_dir_all(parent).map_err(cache_error)?;
    }
    let json = serde_json::to_vec_pretty(cache).map_err(cache_error)?;
    fs::write(cache_path, json).map_err(cache_error)
}

fn cache_error(error: impl fmt::Display) -> ModelsCacheError {
    ModelsCacheError::new(error.to_string())
}

#[cfg(test)]
#[path = "cache_tests.rs"]
mod tests;
