//! The original short observation fence, independent of the lifetime writer.
//! Only the already fenced writer creates its immutable inode. Readers retain
//! that inode and acquire a separate handle for each bounded observation.

use super::*;
use std::time::Duration;
use std::time::Instant;

const LOCK_MAGIC: &[u8] = b"HEPTA-ARTIFACT-CURRENT-OBSERVATION-V1\n";

#[derive(Debug)]
pub(crate) struct CurrentObservationFenceV1 {
    root: PathBuf,
    pinned: File,
}

/// This private handle is constructed only after the actual OS lock succeeds.
/// It is neither cloneable nor a replacement for the original writer lease.
pub(crate) struct CurrentObservationGuardV1 {
    root: PathBuf,
    file: File,
}

impl CurrentObservationFenceV1 {
    pub(super) fn create_for_writer(root: &Path) -> Result<Self, ArtifactOwnerHostError> {
        write_create_only_or_exact(&path(root), LOCK_MAGIC)?;
        Self::open_existing(root)
    }

    pub(crate) fn open_existing(root: &Path) -> Result<Self, ArtifactOwnerHostError> {
        Ok(Self {
            root: root.to_owned(),
            pinned: open_lock(root)?,
        })
    }

    pub(crate) fn acquire(&self) -> Result<CurrentObservationGuardV1, ArtifactOwnerHostError> {
        validate_pinned(&self.root, &self.pinned)?;
        let file = open_lock(&self.root)?;
        require_same_file(&self.pinned, &file)?;
        match file.try_lock() {
            Ok(()) => {}
            Err(TryLockError::WouldBlock) => {
                return Err(ArtifactOwnerHostError::CurrentObservationBusy);
            }
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }
        let guard = CurrentObservationGuardV1 {
            root: self.root.clone(),
            file,
        };
        guard.validate()?;
        Ok(guard)
    }

    pub(crate) fn acquire_bounded(
        &self,
    ) -> Result<CurrentObservationGuardV1, ArtifactOwnerHostError> {
        let deadline = Instant::now() + Duration::from_millis(/*millis*/ 250);
        loop {
            match self.acquire() {
                Ok(guard) => return Ok(guard),
                Err(ArtifactOwnerHostError::CurrentObservationBusy)
                    if Instant::now() < deadline =>
                {
                    std::thread::sleep(Duration::from_millis(/*millis*/ 2));
                }
                Err(error) => return Err(error),
            }
        }
    }
}

impl CurrentObservationGuardV1 {
    pub(super) fn require_owner_root(&self, root: &Path) -> Result<(), ArtifactOwnerHostError> {
        if self.root != root {
            return Err(ArtifactOwnerHostError::CurrentObservationFence);
        }
        self.validate()
    }

    pub(crate) fn validate(&self) -> Result<(), ArtifactOwnerHostError> {
        validate_pinned(&self.root, &self.file)
    }

    /// Synchronize existing ACK evidence only after validating every original
    /// phase. A terminal disposition or readable CURRENT never fabricates ACK.
    pub(super) fn require_acknowledged(
        &self,
        store: &ArtifactOwnerStoreReader<'_>,
    ) -> Result<(), ArtifactOwnerHostError> {
        if self.root != store.root {
            return Err(ArtifactOwnerHostError::CurrentObservationFence);
        }
        self.validate()?;
        for operation in acknowledgement::checkpoint_operations(&self.root)? {
            let recovered = store
                .recover_publication(&operation)?
                .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
            if recovered.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
                return Err(ArtifactOwnerHostError::CurrentObservationUnsettled);
            }
            acknowledgement::sync_acknowledgement(&self.root, &recovered.checkpoint)?;
        }
        for checkpoint in revocation_records::latest(&self.root)? {
            if checkpoint.phase != revocation_records::Phase::Acknowledged {
                return Err(ArtifactOwnerHostError::CurrentObservationUnsettled);
            }
            revocation_records::validate_durable_binding(store, &checkpoint)?;
            revocation_records::sync_acknowledgement(&self.root, &checkpoint)?;
        }
        self.validate()
    }
}

fn path(root: &Path) -> PathBuf {
    root.join("writer/current-observation.lock")
}

fn open_lock(root: &Path) -> Result<File, ArtifactOwnerHostError> {
    let path = path(root);
    let mut file = open_regular_existing(&path, LOCK_MAGIC.len())?;
    let mut bytes = Vec::new();
    (&mut file)
        .take(LOCK_MAGIC.len() as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes != LOCK_MAGIC {
        return Err(ArtifactOwnerHostError::CurrentObservationFence);
    }
    Ok(file)
}

fn open_regular_existing(path: &Path, maximum: usize) -> Result<File, ArtifactOwnerHostError> {
    let before =
        owner_file_metadata(path).map_err(|_| ArtifactOwnerHostError::CurrentObservationFence)?;
    if before.len() > maximum as u64 || path.canonicalize()? != path {
        return Err(ArtifactOwnerHostError::CurrentObservationFence);
    }
    // Ordinary files keep the current private, single-link, no-follow contract.
    // O_NONBLOCK also rejects a racing FIFO without waiting for a peer.
    let file =
        open_owner_file(path).map_err(|_| ArtifactOwnerHostError::CurrentObservationFence)?;
    if file.metadata()?.len() > maximum as u64 || path.canonicalize()? != path {
        return Err(ArtifactOwnerHostError::CurrentObservationFence);
    }
    Ok(file)
}

fn validate_pinned(root: &Path, pinned: &File) -> Result<(), ArtifactOwnerHostError> {
    let path = path(root);
    if path.canonicalize()? != path {
        return Err(ArtifactOwnerHostError::CurrentObservationFence);
    }
    verify_owner_file(pinned, &path)
        .map_err(|_| ArtifactOwnerHostError::CurrentObservationFence)?;
    #[cfg(windows)]
    {
        // Metadata alone does not identify a Windows file. Do not read bytes
        // through this second handle while the original range lock is held.
        let named = open_owner_file(&path)?;
        require_same_file(pinned, &named)?;
    }
    Ok(())
}

fn require_same_file(left: &File, right: &File) -> Result<(), ArtifactOwnerHostError> {
    #[cfg(unix)]
    {
        let left = left.metadata()?;
        let right = right.metadata()?;
        if (left.dev(), left.ino()) != (right.dev(), right.ino()) {
            return Err(ArtifactOwnerHostError::CurrentObservationFence);
        }
    }
    #[cfg(windows)]
    if !codex_utils_path::same_file_handles(left, right)? {
        return Err(ArtifactOwnerHostError::CurrentObservationFence);
    }
    #[cfg(not(any(unix, windows)))]
    let _ = (left, right);
    Ok(())
}

impl LearningArtifactOwnerHost {
    pub(crate) fn acquire_current_observation_exclusive(
        &self,
    ) -> Result<CurrentObservationGuardV1, ArtifactOwnerHostError> {
        self.observation_fence.acquire()
    }
}
