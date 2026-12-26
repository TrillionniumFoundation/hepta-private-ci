//! Bounded content binding through retained Windows recovery handles.
//! Metadata admission alone never supplies a missing content digest.

use super::Kind;
use super::RetainedObject;
use super::RetainedOptionalObject;
use super::SqliteRecoveryError;
use super::identity;
use sha2::Digest;
use sha2::Sha256;

pub(in crate::sqlite_recovery) const MAX_FILE_BYTES: u64 = 128 * 1024 * 1024;
const MAX_FINGERPRINT_BUNDLE_BYTES: u64 = 256 * 1024 * 1024;
pub(in crate::sqlite_recovery) const MAX_COPY_BUNDLE_BYTES: u64 = 256 * 1024 * 1024;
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
            let length = object.snapshot.length();
            if length > MAX_FILE_BYTES {
                return None;
            }
            total.checked_add(length)
        })
        .is_some_and(|total| total <= MAX_FINGERPRINT_BUNDLE_BYTES)
}

impl RetainedObject {
    pub(in crate::sqlite_recovery) fn bind_content(&mut self) -> Result<(), SqliteRecoveryError> {
        self.content_digest = Some(self.fingerprint()?);
        Ok(())
    }

    pub(in crate::sqlite_recovery) fn revalidate_content(&self) -> Result<(), SqliteRecoveryError> {
        let expected = self
            .content_digest
            .ok_or(SqliteRecoveryError::Unavailable)?;
        if self.fingerprint()? != expected {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    /// Validate the buffer that will be copied, not a later reread.
    pub(in crate::sqlite_recovery) fn verify_copied_bytes(
        &self,
        bytes: &[u8],
    ) -> Result<(), SqliteRecoveryError> {
        let expected = self
            .content_digest
            .ok_or(SqliteRecoveryError::Unavailable)?;
        if u64::try_from(bytes.len()).ok() != Some(self.snapshot.length()) {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let actual: [u8; 32] = Sha256::digest(bytes).into();
        if actual != expected {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    fn fingerprint(&self) -> Result<[u8; 32], SqliteRecoveryError> {
        if identity::snapshot(&self.descriptor, Kind::File)? != self.snapshot {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let length = self.snapshot.length();
        if length > MAX_FILE_BYTES {
            return Err(SqliteRecoveryError::Unavailable);
        }
        let mut digest = Sha256::new();
        let mut buffer = [0_u8; READ_CHUNK_BYTES];
        let mut offset = 0_u64;
        while offset < length {
            let count = (length - offset).min(READ_CHUNK_BYTES as u64) as usize;
            self.read_exact_at(&mut buffer[..count], offset)?;
            digest.update(&buffer[..count]);
            offset += count as u64;
        }
        if identity::snapshot(&self.descriptor, Kind::File)? != self.snapshot {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(digest.finalize().into())
    }
}
