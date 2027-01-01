//! Bounded content binding for retained recovery descriptors.
//!
//! Identity admission and content eligibility are separate: large files may
//! retain their metadata guard, but no absent digest is accepted as proof.

use super::ObjectKind;
use super::RetainedObject;
use super::RetainedOptionalObject;
use super::SqliteRecoveryError;
use sha2::Digest;
use sha2::Sha256;
use std::os::unix::fs::FileExt;

pub(super) const MAX_FILE_BYTES: u64 = 128 * 1024 * 1024;
// This includes database, WAL, SHM and journal. The image-copy aggregate below
// is intentionally separate because copying deliberately excludes SHM.
const MAX_FINGERPRINT_BUNDLE_BYTES: u64 = 256 * 1024 * 1024;
pub(super) const MAX_COPY_BUNDLE_BYTES: u64 = 256 * 1024 * 1024;
const READ_CHUNK_BYTES: usize = 64 * 1024;

pub(super) fn fingerprint_eligible(
    database: &RetainedObject,
    sidecars: &[RetainedOptionalObject; 3],
) -> bool {
    std::iter::once(database)
        .chain(sidecars.iter().filter_map(|sidecar| match sidecar {
            RetainedOptionalObject::Absent(_) => None,
            RetainedOptionalObject::Present(object) => Some(object),
        }))
        .try_fold(0_u64, |total, object| {
            if object.snapshot.length > MAX_FILE_BYTES {
                return None;
            }
            total.checked_add(object.snapshot.length)
        })
        .is_some_and(|total| total <= MAX_FINGERPRINT_BUNDLE_BYTES)
}

impl RetainedObject {
    pub(super) fn bind_content(&mut self) -> Result<(), SqliteRecoveryError> {
        self.content_digest = Some(self.fingerprint()?);
        Ok(())
    }

    pub(super) fn revalidate_content(&self) -> Result<(), SqliteRecoveryError> {
        let expected = self
            .content_digest
            .ok_or(SqliteRecoveryError::Unavailable)?;
        if self.fingerprint()? != expected {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    /// Check the actual copied buffer, not a later reread that could miss ABA.
    pub(super) fn verify_copied_bytes(&self, bytes: &[u8]) -> Result<(), SqliteRecoveryError> {
        let expected = self
            .content_digest
            .ok_or(SqliteRecoveryError::Unavailable)?;
        if u64::try_from(bytes.len()).ok() != Some(self.snapshot.length) {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let actual: [u8; 32] = Sha256::digest(bytes).into();
        if actual != expected {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    fn fingerprint(&self) -> Result<[u8; 32], SqliteRecoveryError> {
        self.revalidate()?;
        if self.kind != ObjectKind::PrivateFile || self.snapshot.length > MAX_FILE_BYTES {
            return Err(SqliteRecoveryError::Unavailable);
        }
        let mut digest = Sha256::new();
        let mut buffer = [0_u8; READ_CHUNK_BYTES];
        let mut offset = 0_u64;
        while offset < self.snapshot.length {
            let count = (self.snapshot.length - offset).min(READ_CHUNK_BYTES as u64) as usize;
            self.descriptor
                .read_exact_at(&mut buffer[..count], offset)
                .map_err(super::indeterminate)?;
            digest.update(&buffer[..count]);
            offset += count as u64;
        }
        self.revalidate()?;
        Ok(digest.finalize().into())
    }
}
