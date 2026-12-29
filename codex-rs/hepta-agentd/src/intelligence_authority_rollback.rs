//! Durable anti-rollback witness for the signed intelligence authority manifest.
//!
//! The witness is deliberately separate from the authority manifest. Product
//! embeddings must place it in an independently retained host-owned directory;
//! restoring an older Agent home must not restore this file. It stores only the
//! highest admitted authority epoch and the exact signed-manifest digest for
//! that epoch. It owns no authority, owner fact, or capability.

use std::error::Error as StdError;
use std::ffi::OsString;
use std::fmt;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;
use std::sync::Mutex;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

#[path = "intelligence_authority_rollback_io.rs"]
mod io;

#[path = "intelligence_authority_namespace.rs"]
mod namespace;
use io::io_error;
use io::open_lock;
use io::open_private_directory;
use io::persist_record;
use io::read_record;

const ROLLBACK_SCHEMA_VERSION: u32 = 1;
const MAX_ROLLBACK_RECORD_BYTES: usize = 4 * 1024;

#[derive(Clone, Copy)]
enum OpenMode {
    Provision,
    Existing,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct RollbackRecordV1 {
    schema_version: u32,
    authority_epoch: u64,
    manifest_digest: String,
}

impl RollbackRecordV1 {
    fn new(
        authority_epoch: u64,
        manifest_digest: Digest32,
    ) -> Result<Self, IntelligenceAuthorityRollbackErrorV1> {
        if authority_epoch == 0 || manifest_digest.is_zero() {
            return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
                "authority rollback identity",
            ));
        }
        Ok(Self {
            schema_version: ROLLBACK_SCHEMA_VERSION,
            authority_epoch,
            manifest_digest: manifest_digest.to_string(),
        })
    }

    fn digest(&self) -> Result<Digest32, IntelligenceAuthorityRollbackErrorV1> {
        if self.schema_version != ROLLBACK_SCHEMA_VERSION || self.authority_epoch == 0 {
            return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
                "authority rollback schema or epoch",
            ));
        }
        let digest = Digest32::from_str(&self.manifest_digest).map_err(|_| {
            IntelligenceAuthorityRollbackErrorV1::Invalid("authority rollback digest")
        })?;
        if digest.is_zero() {
            return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
                "authority rollback digest",
            ));
        }
        Ok(digest)
    }
}

#[derive(Debug)]
pub enum IntelligenceAuthorityRollbackErrorV1 {
    Invalid(&'static str),
    Io(String),
    Json(String),
    Locked,
    Rollback {
        observed_epoch: u64,
        required_epoch: u64,
    },
    SameEpochConflict {
        authority_epoch: u64,
    },
    Poisoned,
}

impl fmt::Display for IntelligenceAuthorityRollbackErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for IntelligenceAuthorityRollbackErrorV1 {}

/// Host-owned durable maximum for the signed authority manifest.
///
/// The lock file is retained for the lifetime of this object. A second process
/// cannot independently advance the same witness. The state update is
/// temp-file -> fsync -> rename -> parent-directory fsync before the in-memory
/// maximum changes.
pub struct IntelligenceAuthorityRollbackGuardV1 {
    path: PathBuf,
    _lock: File,
    directory: File,
    name: OsString,
    state: Mutex<RollbackRecordV1>,
    unavailable: std::sync::atomic::AtomicBool,
}

impl IntelligenceAuthorityRollbackGuardV1 {
    /// Provision one new host witness. Existing records or lock names are never
    /// adopted. This is an explicit host operation, separate from daemon startup.
    pub fn provision(
        path: &Path,
        initial_authority_epoch: u64,
        initial_manifest_digest: Digest32,
    ) -> Result<Self, IntelligenceAuthorityRollbackErrorV1> {
        Self::acquire(
            path,
            initial_authority_epoch,
            initial_manifest_digest,
            OpenMode::Provision,
        )
    }

    /// Open an already provisioned witness. Missing state is a failure, including
    /// after a restart; the supplied trusted minimum is never a bootstrap fallback.
    pub fn open(
        path: &Path,
        initial_authority_epoch: u64,
        initial_manifest_digest: Digest32,
    ) -> Result<Self, IntelligenceAuthorityRollbackErrorV1> {
        Self::acquire(
            path,
            initial_authority_epoch,
            initial_manifest_digest,
            OpenMode::Existing,
        )
    }

    fn acquire(
        path: &Path,
        initial_authority_epoch: u64,
        initial_manifest_digest: Digest32,
        mode: OpenMode,
    ) -> Result<Self, IntelligenceAuthorityRollbackErrorV1> {
        let initial = RollbackRecordV1::new(initial_authority_epoch, initial_manifest_digest)?;
        if !path.is_absolute() {
            return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
                "authority rollback path must be absolute",
            ));
        }
        let parent = path
            .parent()
            .ok_or(IntelligenceAuthorityRollbackErrorV1::Invalid(
                "authority rollback parent",
            ))?;
        // Provisioning the independently retained private host directory is
        // explicit; never create/chmod through attacker-replaceable ancestors.
        let directory = open_private_directory(parent)?;
        let name = path
            .file_name()
            .ok_or(IntelligenceAuthorityRollbackErrorV1::Invalid("record name"))?
            .to_os_string();
        let mut lock_name = name.clone();
        lock_name.push(".lock");
        let lock = open_lock(&directory, &lock_name, mode)?;
        lock.try_lock()
            .map_err(|_| IntelligenceAuthorityRollbackErrorV1::Locked)?;
        directory.sync_all().map_err(io_error)?;

        let state = match read_record(&directory, &name)? {
            Some(current) => {
                if matches!(mode, OpenMode::Provision) {
                    return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
                        "authority floor already exists",
                    ));
                }
                let current_digest = current.digest()?;
                if current.authority_epoch < initial.authority_epoch {
                    persist_record(&directory, &name, &initial)?;
                    initial
                } else if current.authority_epoch == initial.authority_epoch
                    && current_digest != initial_manifest_digest
                {
                    return Err(IntelligenceAuthorityRollbackErrorV1::SameEpochConflict {
                        authority_epoch: current.authority_epoch,
                    });
                } else {
                    current
                }
            }
            None => {
                if matches!(mode, OpenMode::Existing) {
                    return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
                        "authority floor is missing",
                    ));
                }
                persist_record(&directory, &name, &initial)?;
                initial
            }
        };

        Ok(Self {
            path: path.to_path_buf(),
            _lock: lock,
            directory,
            name,
            state: Mutex::new(state),
            unavailable: std::sync::atomic::AtomicBool::new(/*v*/ false),
        })
    }

    /// Admit one already signature-verified manifest and durably advance the
    /// monotonic witness when its authority epoch is newer.
    pub(crate) fn admit(
        &self,
        authority_epoch: u64,
        manifest_digest: Digest32,
    ) -> Result<(), IntelligenceAuthorityRollbackErrorV1> {
        let candidate = RollbackRecordV1::new(authority_epoch, manifest_digest)?;
        let mut current = self
            .state
            .lock()
            .map_err(|_| IntelligenceAuthorityRollbackErrorV1::Poisoned)?;
        if self.unavailable.load(std::sync::atomic::Ordering::Acquire) {
            return Err(IntelligenceAuthorityRollbackErrorV1::Poisoned);
        }
        let current_digest = current.digest()?;
        if authority_epoch < current.authority_epoch {
            return Err(IntelligenceAuthorityRollbackErrorV1::Rollback {
                observed_epoch: authority_epoch,
                required_epoch: current.authority_epoch,
            });
        }
        if authority_epoch == current.authority_epoch {
            if manifest_digest != current_digest {
                return Err(IntelligenceAuthorityRollbackErrorV1::SameEpochConflict {
                    authority_epoch,
                });
            }
            return Ok(());
        }
        if let Err(error) = persist_record(&self.directory, &self.name, &candidate) {
            // Rename may have happened before directory fsync failed. No later
            // call may accept the old in-memory epoch until authoritative reopen.
            self.unavailable
                .store(/*val*/ true, std::sync::atomic::Ordering::Release);
            return Err(error);
        }
        *current = candidate;
        Ok(())
    }

    #[must_use]
    pub(crate) fn path(&self) -> &Path {
        &self.path
    }

    pub(crate) fn current(&self) -> Result<(u64, Digest32), IntelligenceAuthorityRollbackErrorV1> {
        let current = self
            .state
            .lock()
            .map_err(|_| IntelligenceAuthorityRollbackErrorV1::Poisoned)?;
        if self.unavailable.load(std::sync::atomic::Ordering::Acquire) {
            return Err(IntelligenceAuthorityRollbackErrorV1::Poisoned);
        }
        Ok((current.authority_epoch, current.digest()?))
    }
}

#[cfg(test)]
#[path = "intelligence_authority_rollback_tests.rs"]
mod tests;
