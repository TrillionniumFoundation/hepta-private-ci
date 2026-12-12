//! Immutable request evidence under the retained owner fence.
//! The host authenticates and serializes effects, and rechecks live authority.
//! A new prepared record grants no authority; an existing one requires recovery.

use std::fmt;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::OwnerDurableStoreV1;
use super::OwnerJournalBindingV1;
use super::OwnerJournalError;
use super::request_journal_codec::MAX_REQUEST_RECORD_BYTES;
use super::request_journal_codec::PreparedRecordV2;
use super::request_store::MAX_OWNER_RECORD_BYTES;
use crate::HostDurabilityError;

/// Exact request identity after the host's separate authentication decision.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnerRequestIdentityV1 {
    pub(super) request_id: StableId,
    pub(super) request_digest: Digest32,
    pub(super) client_id: StableId,
    pub(super) action: String,
}

impl OwnerRequestIdentityV1 {
    pub fn new(
        request_id: StableId,
        request_digest: Digest32,
        client_id: StableId,
        action: String,
    ) -> Result<Self, OwnerJournalError> {
        if action.is_empty()
            || action.len() > 256
            || action
                .chars()
                .any(|value| value.is_control() || matches!(value, '=' | '|'))
        {
            return Err(OwnerJournalError::InvalidRecord);
        }
        Ok(Self {
            request_id,
            request_digest,
            client_id,
            action,
        })
    }
}

/// Storage observations only; neither variant authorizes an effect.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum OwnerRequestDispositionV1 {
    /// This call created and synchronized the first prepared record.
    PreparedNew,
    /// Query the original effect owner; do not execute the request again.
    ReconciliationRequired,
}

pub struct OwnerRequestJournalV1 {
    store: Arc<dyn OwnerDurableStoreV1>,
    binding: OwnerJournalBindingV1,
}

impl fmt::Debug for OwnerRequestJournalV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("OwnerRequestJournalV1")
            .field("root", &self.store.root())
            .field("binding", &self.binding)
            .finish()
    }
}

impl OwnerRequestJournalV1 {
    /// The store must retain the actual owner fence for this journal's lifetime.
    #[must_use]
    pub fn new(store: Arc<dyn OwnerDurableStoreV1>) -> Self {
        let binding = store.binding();
        Self { store, binding }
    }

    /// Only a confirmed first create returns PreparedNew. Reopening or a
    /// concurrent create always requires original-effect reconciliation.
    /// Terminal/audit interpretation is a separate stage; existing evidence
    /// never authorizes execution or returns an unchecked historical response.
    pub fn prepare(
        &self,
        identity: &OwnerRequestIdentityV1,
    ) -> Result<OwnerRequestDispositionV1, OwnerJournalError> {
        if self.binding != self.store.binding() {
            return Err(OwnerJournalError::ReplayConflict);
        }
        let expected = PreparedRecordV2::new(self.binding, identity.clone());
        let path = record_path(identity, "requests", "prepared");
        if let Some(bytes) = self.store.read_optional(&path, MAX_REQUEST_RECORD_BYTES)? {
            verify_prepared(&bytes, &expected)?;
            return Ok(OwnerRequestDispositionV1::ReconciliationRequired);
        }
        if self
            .store
            .read_optional(
                &record_path(identity, "audit", "audit"),
                MAX_REQUEST_RECORD_BYTES,
            )?
            .is_some()
            || self
                .store
                .read_optional(
                    &record_path(identity, "results", "result"),
                    MAX_OWNER_RECORD_BYTES,
                )?
                .is_some()
        {
            return Err(OwnerJournalError::Corrupt);
        }
        match self.store.write_new(&path, &expected.encode()) {
            Ok(()) => Ok(OwnerRequestDispositionV1::PreparedNew),
            Err(OwnerJournalError::Durability(HostDurabilityError::ExistingTarget)) => {
                let existing = self
                    .store
                    .read_optional(&path, MAX_REQUEST_RECORD_BYTES)?
                    .ok_or(OwnerJournalError::Corrupt)?;
                verify_prepared(&existing, &expected)?;
                Ok(OwnerRequestDispositionV1::ReconciliationRequired)
            }
            Err(error) => Err(error),
        }
    }
}

fn verify_prepared(bytes: &[u8], expected: &PreparedRecordV2) -> Result<(), OwnerJournalError> {
    if PreparedRecordV2::decode(bytes)? != *expected {
        return Err(OwnerJournalError::ReplayConflict);
    }
    Ok(())
}

fn record_path(identity: &OwnerRequestIdentityV1, directory: &str, extension: &str) -> PathBuf {
    // StableId is at most 128 ASCII letters/digits/._-:; the fixed suffix keeps
    // even "." and ".." IDs inside one normal filename. Retain the original
    // filenames so unsupported V1 records are rejected, not silently bypassed.
    PathBuf::from("host")
        .join(directory)
        .join(format!("{}.{extension}", identity.request_id))
}
