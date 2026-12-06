//! Canonical identity of the complete durable run-start record.

use super::RunStartRecordV1;
use super::RunStartStoreError;
use super::encode_record;
use super::validate_record;
use codex_hepta_types::Digest32;

impl RunStartRecordV1 {
    /// Digest of the validated canonical bytes used by the durable journal.
    /// This includes authentication, all snapshot fields and both objective
    /// encodings; it does not authenticate an arbitrary caller-created record.
    pub fn identity_digest(&self) -> Result<Digest32, RunStartStoreError> {
        validate_record(self)?;
        Ok(Digest32::of_bytes(&encode_record(self)))
    }
}
