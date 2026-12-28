use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_matrix_protocol::MatrixBindingV1;
use codex_hepta_paths::HeptaAgentLayout;

pub const MIN_SYNC_TIMELINE_LIMIT: u16 = 1;
pub const MAX_SYNC_TIMELINE_LIMIT: u16 = 256;
pub const MIN_SYNC_TIMEOUT: Duration = Duration::from_secs(1);
pub const MAX_SYNC_TIMEOUT: Duration = Duration::from_secs(30);

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MatrixSidecarConfig {
    pub binding: MatrixBindingV1,
    /// Stable authority generation for this per-Agent Matrix database.
    ///
    /// This is deliberately independent from the replaceable `agentd` spawn
    /// generation. A workspace Agent upgrade must not orphan a committed
    /// Matrix cursor, inbox admission, or stable outbox transaction.
    pub matrix_generation: u64,
    pub sync_timeline_limit: u16,
    pub sync_timeout: Duration,
}

impl MatrixSidecarConfig {
    pub fn validate(&self, layout: &HeptaAgentLayout) -> Result<(), MatrixSidecarConfigError> {
        self.binding
            .validate()
            .map_err(|_| MatrixSidecarConfigError::Invalid)?;
        if &self.binding.agent_id != layout.agent_id() {
            return Err(MatrixSidecarConfigError::WrongAgent);
        }
        if self.matrix_generation == 0
            || !(MIN_SYNC_TIMELINE_LIMIT..=MAX_SYNC_TIMELINE_LIMIT)
                .contains(&self.sync_timeline_limit)
            || !(MIN_SYNC_TIMEOUT..=MAX_SYNC_TIMEOUT).contains(&self.sync_timeout)
        {
            return Err(MatrixSidecarConfigError::Invalid);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MatrixSdkPaths {
    root: PathBuf,
    state: PathBuf,
    cache: PathBuf,
    session: PathBuf,
}

impl MatrixSdkPaths {
    pub fn prepare(
        layout: &HeptaAgentLayout,
        config: &MatrixSidecarConfig,
    ) -> Result<Self, MatrixSidecarConfigError> {
        let paths = Self::from_layout(layout, config)?;
        #[cfg(windows)]
        let _directories =
            crate::sdk_session_windows::RetainedSessionDirectories::prepare(paths.root())?;
        #[cfg(not(windows))]
        {
            create_private_directory(paths.root())?;
            create_private_directory(paths.state())?;
            create_private_directory(paths.cache())?;
        }
        paths.validate_store_files()?;
        Ok(paths)
    }

    #[cfg(windows)]
    pub(crate) fn prepare_retained(
        layout: &HeptaAgentLayout,
        config: &MatrixSidecarConfig,
    ) -> Result<(Self, crate::sdk_session_windows::RetainedSessionStore), MatrixSidecarConfigError>
    {
        let paths = Self::from_layout(layout, config)?;
        let owner = crate::sdk_session_windows::RetainedSessionStore::prepare(paths.root())?;
        paths.validate_store_files()?;
        Ok((paths, owner))
    }

    fn from_layout(
        layout: &HeptaAgentLayout,
        config: &MatrixSidecarConfig,
    ) -> Result<Self, MatrixSidecarConfigError> {
        config.validate(layout)?;
        // This is the existing on-disk identity, not a dependency-version selector.
        // Keep it stable so SDK upgrades reopen the same session and encryption keys.
        let root = layout.matrix_root().join("matrix-sdk-0.18");
        let state = root.join("state");
        let cache = root.join("cache");
        let session = root.join("session.json");
        Ok(Self {
            root,
            state,
            cache,
            session,
        })
    }

    fn validate_store_files(&self) -> Result<(), MatrixSidecarConfigError> {
        // SQLite follows existing database and journal links independently of
        // the enclosing directories. Keep every SDK-owned store in this Agent.
        for (directory, database) in [
            (&self.state, "matrix-sdk-state.sqlite3"),
            (&self.state, "matrix-sdk-crypto.sqlite3"),
            (&self.cache, "matrix-sdk-event-cache.sqlite3"),
            (&self.cache, "matrix-sdk-media.sqlite3"),
        ] {
            for suffix in ["", "-wal", "-shm", "-journal"] {
                validate_store_file(&directory.join(format!("{database}{suffix}")))?;
            }
        }
        Ok(())
    }

    pub fn root(&self) -> &Path {
        &self.root
    }

    pub fn state(&self) -> &Path {
        &self.state
    }

    pub fn cache(&self) -> &Path {
        &self.cache
    }

    /// The per-Agent authentication session, written with owner-only
    /// permissions and atomically replaced after a successful login.
    pub fn session(&self) -> &Path {
        &self.session
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, thiserror::Error)]
pub enum MatrixSidecarConfigError {
    #[error("invalid Matrix sidecar configuration")]
    Invalid,
    #[error("Matrix binding belongs to a different workspace agent")]
    WrongAgent,
    #[error("Matrix sidecar path is unavailable")]
    Unavailable,
}

#[cfg(not(windows))]
fn create_private_directory(path: &Path) -> Result<(), MatrixSidecarConfigError> {
    // Check each ancestor before creating a child: create_dir_all followed by
    // canonicalize would already have created children through an ancestor link.
    for directory in path.ancestors().collect::<Vec<_>>().into_iter().rev() {
        match fs::symlink_metadata(directory) {
            Ok(metadata) if metadata.file_type().is_dir() => {}
            Ok(_) => return Err(MatrixSidecarConfigError::Unavailable),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                fs::create_dir(directory).map_err(|_| MatrixSidecarConfigError::Unavailable)?;
            }
            Err(_) => return Err(MatrixSidecarConfigError::Unavailable),
        }
        #[cfg(windows)]
        codex_utils_path::canonical_existing_path_without_reparse(directory)
            .map_err(|_| MatrixSidecarConfigError::Unavailable)?;
    }
    #[cfg(not(windows))]
    if path
        .canonicalize()
        .map_err(|_| MatrixSidecarConfigError::Unavailable)?
        != path
    {
        return Err(MatrixSidecarConfigError::Unavailable);
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;

        fs::set_permissions(path, fs::Permissions::from_mode(0o700))
            .map_err(|_| MatrixSidecarConfigError::Unavailable)?;
    }
    Ok(())
}

fn validate_store_file(path: &Path) -> Result<(), MatrixSidecarConfigError> {
    let metadata = match fs::symlink_metadata(path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(_) => return Err(MatrixSidecarConfigError::Unavailable),
    };
    if !metadata.file_type().is_file() {
        return Err(MatrixSidecarConfigError::Unavailable);
    }
    #[cfg(windows)]
    codex_utils_path::canonical_existing_path_without_reparse(path)
        .map_err(|_| MatrixSidecarConfigError::Unavailable)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;

        if metadata.nlink() != 1 {
            return Err(MatrixSidecarConfigError::Unavailable);
        }
    }
    Ok(())
}
