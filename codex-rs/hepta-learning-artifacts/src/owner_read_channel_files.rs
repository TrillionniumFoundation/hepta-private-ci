//! Only the existing immutable registry/payload names may be exported.
//! Every descriptor is opened and checked through the current private-file guard.

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::os::fd::AsRawFd;
use std::os::unix::fs::MetadataExt;
use std::path::PathBuf;

use super::super::LearningArtifactOwnerHost;
use super::super::open_owner_file;
use super::super::verify_owner_file;
use super::ArtifactOwnerReadErrorV1 as Error;
use crate::DatasetWithdrawalRegistry;
use crate::VerifiedCurrentRegistryViewV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(crate) struct OwnerReadFile {
    file: File,
    path: PathBuf,
    identity: (u64, u64, u64, i64, i64, i64, i64),
}

impl OwnerReadFile {
    pub(crate) fn check(&self) -> Result<(), Error> {
        verify_owner_file(&self.file, &self.path)?;
        require_read_only(&self.file)?;
        let metadata = self.file.metadata()?;
        if self.identity
            != (
                metadata.dev(),
                metadata.ino(),
                metadata.len(),
                metadata.mtime(),
                metadata.mtime_nsec(),
                metadata.ctime(),
                metadata.ctime_nsec(),
            )
        {
            return Err(Error::Owner(
                super::super::ArtifactOwnerHostError::Indeterminate,
            ));
        }
        Ok(())
    }

    pub(crate) fn into_file(mut self) -> Result<File, Error> {
        self.check()?;
        self.file.rewind()?;
        Ok(self.file)
    }
}

impl LearningArtifactOwnerHost {
    /// The default Complete owner also has a private durable floor. A retained
    /// in-memory frontier must agree with that exact record before file export.
    pub(crate) fn require_read_channel_frontier(
        &self,
        registry: &DatasetWithdrawalRegistry,
        binding: Digest32,
    ) -> Result<(), Error> {
        if registry.scope_digest() != Some(self.verifier.trust.withdrawal_scope_digest) {
            return Err(Error::Owner(
                super::super::ArtifactOwnerHostError::WithdrawalFloorConflict,
            ));
        }
        crate::owner_service::DurableWithdrawalFloor::new(
            &self.root,
            &self.verifier.trust.registry_id,
            self.verifier.trust.withdrawal_scope_digest,
            binding,
        )
        .require_complete(registry)
        .map_err(|_| Error::Owner(super::super::ArtifactOwnerHostError::WithdrawalFloorConflict))?;
        Ok(())
    }

    /// Recheck the actual immutable writer lease at the host's latest observed
    /// time. This performs no file I/O and grants no new writer capability.
    pub(crate) fn require_read_channel_writer(&self, now: u64) -> Result<(), Error> {
        self.require_current_writer(now)?;
        Ok(())
    }

    pub(crate) fn open_read_channel_snapshot(
        &self,
        view: &VerifiedCurrentRegistryViewV1,
    ) -> Result<OwnerReadFile, Error> {
        let receipt = view.receipt();
        let path = crate::storage::resolve_beneath_trusted_root(
            &self.root,
            PathBuf::from("registries").join(format!(
                "{}-{}.snapshot",
                receipt.head_digest, receipt.file_digest,
            )),
        )
        .map_err(super::super::ArtifactOwnerHostError::from)?;
        let mut file = open_owner_file(&path)?;
        let registry = crate::read_registry_snapshot(file.try_clone()?, view.receipt())
            .map_err(super::super::ArtifactOwnerHostError::from)?;
        if registry.records() != view.registry().records() {
            return Err(Error::Owner(
                super::super::ArtifactOwnerHostError::CurrentHeadConflict,
            ));
        }
        file.rewind()?;
        let metadata = file.metadata()?;
        let value = OwnerReadFile {
            file,
            path,
            identity: (
                metadata.dev(),
                metadata.ino(),
                metadata.len(),
                metadata.mtime(),
                metadata.mtime_nsec(),
                metadata.ctime(),
                metadata.ctime_nsec(),
            ),
        };
        value.check()?;
        Ok(value)
    }

    pub(crate) fn open_read_channel_payload(
        &self,
        view: &VerifiedCurrentRegistryViewV1,
        artifact: &StableId,
    ) -> Result<OwnerReadFile, Error> {
        let manifest = view
            .eligible_manifest(artifact)
            .ok_or(super::super::ArtifactOwnerHostError::ProvenanceMismatch)?;
        let path = crate::storage::resolve_beneath_trusted_root(
            &self.root,
            PathBuf::from("payloads").join(format!("{}-{}.bin", artifact, manifest.content_digest)),
        )
        .map_err(super::super::ArtifactOwnerHostError::from)?;
        let mut file = open_owner_file(&path)?;
        crate::read_candidate_payload(file.try_clone()?, view.registry(), artifact)
            .map_err(super::super::ArtifactOwnerHostError::from)?;
        file.rewind()?;
        let metadata = file.metadata()?;
        let value = OwnerReadFile {
            file,
            path,
            identity: (
                metadata.dev(),
                metadata.ino(),
                metadata.len(),
                metadata.mtime(),
                metadata.mtime_nsec(),
                metadata.ctime(),
                metadata.ctime_nsec(),
            ),
        };
        value.check()?;
        Ok(value)
    }
}

pub(super) fn require_read_only(file: &File) -> Result<(), Error> {
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.uid() != 0
        || metadata.nlink() != 1
        || metadata.mode() & 0o077 != 0
    {
        return Err(Error::PeerDenied);
    }
    let mut info = String::new();
    File::open(format!("/proc/self/fdinfo/{}", file.as_raw_fd()))?
        .take(/*limit*/ 4097)
        .read_to_string(&mut info)?;
    if info.len() > 4096 {
        return Err(Error::Capacity);
    }
    let mut flags = info.lines().filter_map(|line| line.strip_prefix("flags:"));
    let value = flags.next().ok_or(Error::InvalidProtocol)?;
    if flags.next().is_some() {
        return Err(Error::InvalidProtocol);
    }
    let value =
        u64::from_str_radix(value.trim(), /*radix*/ 8).map_err(|_| Error::InvalidProtocol)?;
    // Linux fdinfo uses octal F_GETFL flags. O_PATH is not a readable file.
    const O_ACCMODE: u64 = 0o3;
    const O_PATH: u64 = 0o10000000;
    if value & (O_ACCMODE | O_PATH) != 0 {
        return Err(Error::PeerDenied);
    }
    Ok(())
}
