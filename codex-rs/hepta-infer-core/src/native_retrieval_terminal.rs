//! Borrowed projection of one owner-recorded retrieval consumer terminal.
//!
//! Only the live journal owner can construct this view. A separate persisted
//! Started event, current physical-record digest and exact owner-context digest
//! are required. The view carries observed facts, not a reward, a remote
//! attestation or permission to train or repeat an external effect.

use codex_hepta_types::Digest32;

use super::DurableInferenceControl;
use super::Error;
use super::capture::native_capture_record_digest_v1;
use super::native::NativeBoundaryStatus;
use super::native::NativeOwnerAuthority;
use super::native::NativeReservationState;
use super::native::NativeRunRecord;

/// Keeps the source owner immutably borrowed while exposing the selected record.
/// Copied digests remain historical observations and require a fresh owner query
/// before a later operation relies on their currentness.
#[derive(Debug)]
pub struct NativeRetrievalTerminalViewV1<'owner> {
    record: &'owner NativeRunRecord,
    physical_record_digest: Digest32,
    owner_context_digest: Digest32,
    started_revision: u64,
}

impl<'owner> NativeRetrievalTerminalViewV1<'owner> {
    pub fn record(&self) -> &'owner NativeRunRecord {
        self.record
    }

    pub fn physical_record_digest(&self) -> Digest32 {
        self.physical_record_digest
    }

    pub fn owner_context_digest(&self) -> Digest32 {
        self.owner_context_digest
    }

    pub fn started_revision(&self) -> u64 {
        self.started_revision
    }
}

impl DurableInferenceControl {
    /// Read a currently matching terminal through this existing exclusive owner.
    /// Reading never appends an event, opens another writer or contacts a model.
    pub fn current_native_retrieval_terminal(
        &self,
        request_id: &str,
        expected_physical_record_digest: Digest32,
        expected_owner_context_digest: Digest32,
    ) -> Result<NativeRetrievalTerminalViewV1<'_>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if expected_physical_record_digest.is_zero() || expected_owner_context_digest.is_zero() {
            return Err(Error::InvalidDigest("retrieval terminal selector"));
        }
        let metadata = self.file.metadata()?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if metadata.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity("native journal must be owner-only"));
            }
        }
        if metadata.len() != self.journal_bytes {
            return Err(Error::CorruptJournal("native journal length changed"));
        }
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let physical_record_digest = native_capture_record_digest_v1(record)?;
        if physical_record_digest != expected_physical_record_digest {
            return Err(Error::Conflict);
        }
        let started_revision = *self
            .native
            .started_revisions
            .get(request_id)
            .ok_or(Error::TerminalObservationMissing)?;
        let dispatch = record
            .dispatch
            .as_ref()
            .ok_or(Error::TerminalObservationMissing)?;
        let output = record
            .observation
            .as_ref()
            .ok_or(Error::TerminalObservationMissing)?;
        if record.state != NativeReservationState::Released
            || started_revision >= record.revision
            || record.turn_id.as_deref() != Some(output.turn_id.as_str())
            || !output.terminal_observed
            || output.owner_authority != NativeOwnerAuthority::ObservedReady
            || output.codex_terminal_correlation_digest.is_none()
            || matches!(
                output.boundary_status,
                NativeBoundaryStatus::Indeterminate | NativeBoundaryStatus::Quarantined
            )
            || dispatch.codex_request_digest.is_none()
            || dispatch.codex_source_admission_digest.is_none()
            || dispatch.codex_home_digest.is_none()
            || dispatch.codex_connection_id.is_none()
            || dispatch.codex_session_id.is_none()
            || dispatch.codex_deadline_ms.is_none()
            || dispatch.codex_authority_epoch.is_none()
            || dispatch.codex_revocation_revision.is_none()
            || dispatch.codex_revocation_head_sha256.is_none()
            || dispatch.codex_authority_witness_sha256.is_none()
        {
            return Err(Error::TerminalObservationMissing);
        }
        let owner_context_digest = dispatch
            .owner_context_digest
            .as_deref()
            .ok_or(Error::TerminalObservationMissing)?
            .parse::<Digest32>()
            .map_err(|_| Error::InvalidDigest("native owner context"))?;
        if owner_context_digest != expected_owner_context_digest {
            return Err(Error::AssignmentMismatch);
        }
        Ok(NativeRetrievalTerminalViewV1 {
            record,
            physical_record_digest,
            owner_context_digest,
            started_revision,
        })
    }
}

#[cfg(test)]
#[path = "native_retrieval_terminal_tests.rs"]
mod tests;
