//! Explicit read access to an already initialized source store. This is not a
//! writable recovery path and does not create or migrate missing history.

use super::*;
use crate::cognitive_path::canonical_path_without_redirection;

impl CognitiveStore {
    /// Open an existing current store with SQLite's read-only/no-create flags.
    ///
    /// The original shared lock fences cooperating generation recovery for the
    /// lifetime of the returned pool. As with the legacy opener, the directory
    /// namespace must remain under the owner's control: a path-based pool is
    /// not a descriptor-bound defense against hostile same-UID replacement, nor
    /// does it establish an independent current-cut witness. Hosts requiring
    /// witnessed rollback recovery must use `open_with_recovery` instead.
    pub async fn open_existing_read_only(
        layout: &HeptaAgentLayout,
    ) -> Result<Self, CognitiveStoreError> {
        let root = canonical_path_without_redirection(layout.cognitive_root())
            .map_err(unavailable)?
            .ok_or_else(|| {
                CognitiveStoreError::Invalid("existing cognitive directory required".into())
            })?;
        if !std::fs::symlink_metadata(&root)
            .map_err(unavailable)?
            .is_dir()
        {
            return Err(CognitiveStoreError::Invalid(
                "existing cognitive directory required".into(),
            ));
        }
        // Serialize active-database selection with the original recovery owner.
        let open_guard = CognitiveStoreOpenGuard::acquire_shared(&root)?;
        let path = resolve_active_database_path(&root)?;
        let metadata = std::fs::symlink_metadata(&path).map_err(unavailable)?;
        if !metadata.is_file()
            || metadata.len() == 0
            || canonical_path_without_redirection(&path)
                .map_err(unavailable)?
                .is_none()
        {
            return Err(CognitiveStoreError::Invalid(
                "existing cognitive database required".into(),
            ));
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            let directory = std::fs::metadata(&root).map_err(unavailable)?;
            if directory.mode() & 0o077 != 0
                || metadata.mode() & 0o7777 != 0o600
                || metadata.uid() != directory.uid()
                || metadata.nlink() != 1
            {
                return Err(CognitiveStoreError::Invalid(
                    "existing cognitive owner files must be private".into(),
                ));
            }
        }
        #[cfg(windows)]
        let _database_pin = {
            use codex_utils_path::PrivateFileAccess;
            use codex_utils_path::open_existing_private_state_directory;
            use codex_utils_path::open_private_state_child;

            let name = path
                .file_name()
                .and_then(|value| value.to_str())
                .filter(|_| path.parent() == Some(root.as_path()))
                .ok_or_else(|| {
                    CognitiveStoreError::Invalid(
                        "existing cognitive database must remain in its private root".into(),
                    )
                })?;
            let directory = open_existing_private_state_directory(&root).map_err(unavailable)?;
            let file = open_private_state_child(&directory, name, PrivateFileAccess::Read)
                .map_err(unavailable)?;
            (directory, file)
        };
        let sqlite_home = AbsolutePathBuf::try_from(root.to_path_buf())
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
        let pool = SqliteConfig::from_sqlite_home(sqlite_home)
            .open_read_only_pool(&path)
            .await
            .map_err(unavailable)?;
        if let Err(error) = verify_store(&pool, layout.agent_id()).await {
            pool.close().await;
            return Err(error);
        }
        let mut store = Self::from_read_only_pool(pool, layout.agent_id().clone(), path);
        store._open_guard = Some(open_guard);
        Ok(store)
    }
}

#[cfg(test)]
#[path = "cognitive_existing_tests.rs"]
mod tests;
