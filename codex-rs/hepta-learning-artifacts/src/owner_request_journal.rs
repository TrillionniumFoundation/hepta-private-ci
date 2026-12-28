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
use super::request_journal_codec::AuditRecordV2;
use super::request_journal_codec::MAX_REQUEST_RECORD_BYTES;
use super::request_journal_codec::PreparedRecordV2;
use super::request_journal_codec::ResultRecordV2;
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

/// Storage observations only. None of these variants authorizes an effect.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum OwnerRequestDispositionV1 {
    /// This call created and synchronized the first prepared record.
    PreparedNew,
    /// Query the original effect owner; do not execute the request again.
    ReconciliationRequired,
    /// Exact response bound to the original prepared record and durable audit.
    ReturnStored(Vec<u8>),
}

/// A known original outcome. Indeterminate execution has no terminal variant.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OwnerRequestOutcomeV1 {
    Succeeded,
    Rejected,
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

    /// Only the first confirmed create returns PreparedNew. Reopening, races,
    /// or an uncertain create never turn existing evidence into a retry grant.
    pub fn prepare(
        &self,
        identity: &OwnerRequestIdentityV1,
    ) -> Result<OwnerRequestDispositionV1, OwnerJournalError> {
        let expected = self.expected(identity)?;
        let path = record_path(identity, "requests", "prepared");
        if let Some(bytes) = self.store.read_optional(&path, MAX_REQUEST_RECORD_BYTES)? {
            self.verify_prepared(&bytes, &expected)?;
            return self.existing_disposition(identity, &bytes);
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
            // A concurrent writer may have prepared the request after the
            // first read. A genuinely missing prepare still fails closed.
            let existing = self.required_prepared(identity)?;
            return self.existing_disposition(identity, &existing);
        }
        let bytes = expected.encode();
        match self.store.write_new(&path, &bytes) {
            Ok(()) => Ok(OwnerRequestDispositionV1::PreparedNew),
            Err(OwnerJournalError::Durability(HostDurabilityError::ExistingTarget)) => {
                let existing = self.required_prepared(identity)?;
                self.existing_disposition(identity, &existing)
            }
            Err(error) => Err(error),
        }
    }

    /// Persist a known original outcome before completion. The host supplies it
    /// only after querying or observing that original effect, never by retrying.
    pub fn record_audit(
        &self,
        identity: &OwnerRequestIdentityV1,
        outcome: OwnerRequestOutcomeV1,
        occurred_at: u64,
        response: &[u8],
    ) -> Result<(), OwnerJournalError> {
        ResultRecordV2::check_response_size(response.len())?;
        let prepared = self.required_prepared(identity)?;
        let prepared_digest = Digest32::of_bytes(&prepared);
        let audit = AuditRecordV2 {
            prepared_digest,
            outcome,
            occurred_at,
            response_digest: Digest32::of_bytes(response),
        }
        .encode();
        if let Some(stored) = self.read_terminal(identity, &prepared)?
            && stored != response
        {
            return Err(OwnerJournalError::ReplayConflict);
        }
        self.write_exact(
            &record_path(identity, "audit", "audit"),
            &audit,
            MAX_REQUEST_RECORD_BYTES,
        )
    }

    /// Complete only a fully bound prepared/audit chain. An uncertain write is
    /// returned as an error; a subsequent exact lookup may reconcile its bytes.
    pub fn complete(
        &self,
        identity: &OwnerRequestIdentityV1,
        response: &[u8],
    ) -> Result<Vec<u8>, OwnerJournalError> {
        ResultRecordV2::check_response_size(response.len())?;
        let prepared = self.required_prepared(identity)?;
        let prepared_digest = Digest32::of_bytes(&prepared);
        let audit_bytes = self
            .store
            .read_optional(
                &record_path(identity, "audit", "audit"),
                MAX_REQUEST_RECORD_BYTES,
            )?
            .ok_or(OwnerJournalError::Corrupt)?;
        let audit = AuditRecordV2::decode(&audit_bytes)?;
        if audit.prepared_digest != prepared_digest {
            return Err(OwnerJournalError::Corrupt);
        }
        if audit.response_digest != Digest32::of_bytes(response) {
            return Err(OwnerJournalError::ReplayConflict);
        }
        let result =
            ResultRecordV2::encode(prepared_digest, Digest32::of_bytes(&audit_bytes), response)?;
        self.write_exact(
            &record_path(identity, "results", "result"),
            &result,
            MAX_OWNER_RECORD_BYTES,
        )?;
        Ok(response.to_vec())
    }

    fn expected(
        &self,
        identity: &OwnerRequestIdentityV1,
    ) -> Result<PreparedRecordV2, OwnerJournalError> {
        if self.binding != self.store.binding() {
            return Err(OwnerJournalError::ReplayConflict);
        }
        Ok(PreparedRecordV2::new(self.binding, identity.clone()))
    }

    fn verify_prepared(
        &self,
        bytes: &[u8],
        expected: &PreparedRecordV2,
    ) -> Result<(), OwnerJournalError> {
        if PreparedRecordV2::decode(bytes)? != *expected {
            return Err(OwnerJournalError::ReplayConflict);
        }
        Ok(())
    }

    fn required_prepared(
        &self,
        identity: &OwnerRequestIdentityV1,
    ) -> Result<Vec<u8>, OwnerJournalError> {
        let expected = self.expected(identity)?;
        let bytes = self
            .store
            .read_optional(
                &record_path(identity, "requests", "prepared"),
                MAX_REQUEST_RECORD_BYTES,
            )?
            .ok_or(OwnerJournalError::Corrupt)?;
        self.verify_prepared(&bytes, &expected)?;
        Ok(bytes)
    }

    fn existing_disposition(
        &self,
        identity: &OwnerRequestIdentityV1,
        prepared: &[u8],
    ) -> Result<OwnerRequestDispositionV1, OwnerJournalError> {
        Ok(match self.read_terminal(identity, prepared)? {
            Some(response) => OwnerRequestDispositionV1::ReturnStored(response),
            None => OwnerRequestDispositionV1::ReconciliationRequired,
        })
    }

    fn read_terminal(
        &self,
        identity: &OwnerRequestIdentityV1,
        prepared: &[u8],
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        // Observe the later record first: a concurrent writer can publish the
        // result between reads, but cannot publish it before its durable audit.
        let result_bytes = self.store.read_optional(
            &record_path(identity, "results", "result"),
            MAX_OWNER_RECORD_BYTES,
        )?;
        let audit_bytes = self.store.read_optional(
            &record_path(identity, "audit", "audit"),
            MAX_REQUEST_RECORD_BYTES,
        )?;
        let Some(audit_bytes) = audit_bytes else {
            return if result_bytes.is_some() {
                Err(OwnerJournalError::Corrupt)
            } else {
                Ok(None)
            };
        };
        let audit = AuditRecordV2::decode(&audit_bytes)?;
        let prepared_digest = Digest32::of_bytes(prepared);
        if audit.prepared_digest != prepared_digest {
            return Err(OwnerJournalError::Corrupt);
        }
        let Some(result_bytes) = result_bytes else {
            return Ok(None);
        };
        let result = ResultRecordV2::decode(&result_bytes)?;
        if result.prepared_digest != prepared_digest
            || result.audit_digest != Digest32::of_bytes(&audit_bytes)
            || Digest32::of_bytes(&result.response) != audit.response_digest
        {
            return Err(OwnerJournalError::Corrupt);
        }
        Ok(Some(result.response))
    }

    fn write_exact(
        &self,
        path: &std::path::Path,
        bytes: &[u8],
        maximum: usize,
    ) -> Result<(), OwnerJournalError> {
        match self.store.write_new(path, bytes) {
            Ok(()) => Ok(()),
            Err(OwnerJournalError::Durability(HostDurabilityError::ExistingTarget)) => {
                let existing = self
                    .store
                    .read_optional(path, maximum)?
                    .ok_or(OwnerJournalError::Corrupt)?;
                if existing == bytes {
                    Ok(())
                } else {
                    Err(OwnerJournalError::ReplayConflict)
                }
            }
            Err(error) => Err(error),
        }
    }
}

fn record_path(identity: &OwnerRequestIdentityV1, directory: &str, extension: &str) -> PathBuf {
    // StableId is at most 128 ASCII letters/digits/._-:; the fixed suffix keeps
    // even "." and ".." IDs inside one normal filename. Retain the original
    // filenames so unsupported V1 records are rejected, not silently bypassed.
    PathBuf::from("host")
        .join(directory)
        .join(format!("{}.{extension}", identity.request_id))
}
