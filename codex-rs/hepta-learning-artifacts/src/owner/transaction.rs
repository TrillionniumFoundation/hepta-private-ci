//! Exact immutable terminal records and their derived audit records.
//!
//! The embedding host holds one command mutex across prepare, execute and
//! complete. A prepared record alone does not grant concurrent execution.

use std::error::Error as StdError;
use std::fmt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use crate::HostDurabilityError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[path = "transaction_records.rs"]
mod records;
#[path = "transaction_store.rs"]
mod store;
use records::RequestIdentity;
use records::TerminalRecord;
pub use store::FsOwnerDurableStoreV1;

const MAX_REQUEST_RECORD_BYTES: usize = 64 * 1024;
const MAX_RESULT_BYTES: usize = 1024 * 1024;
// Terminal records hex-encode the response and also retain request identity,
// typed fields and a checksum. Every accepted completion must fit the replay
// read budget, including its envelope rather than only its response bytes.
const MAX_RESULT_RECORD_BYTES: usize = MAX_RESULT_BYTES * 2 + MAX_REQUEST_RECORD_BYTES;

/// Private-root durability adapter. `sync_exact` must validate and synchronize
/// the same open file, then its parent directory; merely reading visible bytes
/// is insufficient after an indeterminate create or directory sync.
pub trait OwnerDurableStoreV1: Send + Sync {
    fn root(&self) -> &Path;
    fn ensure_directory(&self, relative: &Path) -> Result<(), OwnerJournalError>;
    fn write_new(&self, relative: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError>;
    fn read_optional(
        &self,
        relative: &Path,
        maximum_bytes: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError>;
    fn sync_exact(&self, relative: &Path, expected: &[u8]) -> Result<(), OwnerJournalError>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OwnerCommandOutcomeV1 {
    Success,
    Error,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnerStoredResultV1 {
    pub response: Vec<u8>,
    pub should_shutdown: bool,
    pub outcome: OwnerCommandOutcomeV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum OwnerRequestDispositionV1 {
    Execute,
    ReturnStored(OwnerStoredResultV1),
}

pub struct OwnerRequestJournalV1 {
    store: Arc<dyn OwnerDurableStoreV1>,
}

impl fmt::Debug for OwnerRequestJournalV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("OwnerRequestJournalV1")
            .field("root", &self.store.root())
            .finish()
    }
}

impl OwnerRequestJournalV1 {
    #[must_use]
    pub fn new(store: Arc<dyn OwnerDurableStoreV1>) -> Self {
        Self { store }
    }

    pub fn prepare(
        &self,
        request_id: &StableId,
        request_digest: Digest32,
        client_id: &StableId,
        action: &str,
    ) -> Result<OwnerRequestDispositionV1, OwnerJournalError> {
        if let Some(result) = self.lookup_terminal(request_id, request_digest, client_id, action)? {
            return Ok(OwnerRequestDispositionV1::ReturnStored(result));
        }
        let identity = RequestIdentity::new(request_id, request_digest, client_id, action)?;
        self.ensure_new_or_exact(&prepared_path(request_id), &identity.encode())?;
        Ok(OwnerRequestDispositionV1::Execute)
    }

    /// Only an existing exact terminal record can enter this path. It may repair
    /// that record's deterministic audit, but never prepares or executes work.
    pub fn lookup_terminal(
        &self,
        request_id: &StableId,
        request_digest: Digest32,
        client_id: &StableId,
        action: &str,
    ) -> Result<Option<OwnerStoredResultV1>, OwnerJournalError> {
        let result_path = result_path(request_id);
        let Some(bytes) = self
            .store
            .read_optional(&result_path, MAX_RESULT_RECORD_BYTES)?
        else {
            return Ok(None);
        };
        let terminal = TerminalRecord::decode(&bytes)?;
        let identity = RequestIdentity::new(request_id, request_digest, client_id, action)?;
        if terminal.identity != identity {
            return Err(OwnerJournalError::ReplayConflict);
        }
        self.require_prepared(&identity)?;
        self.store.sync_exact(&result_path, &bytes)?;
        self.ensure_new_or_exact(&audit_path(request_id), &terminal.audit_bytes())?;
        Ok(Some(terminal.result))
    }

    pub fn complete(
        &self,
        request_id: &StableId,
        request_digest: Digest32,
        client_id: &StableId,
        action: &str,
        occurred_at: u64,
        result: OwnerStoredResultV1,
    ) -> Result<OwnerStoredResultV1, OwnerJournalError> {
        if result.response.len() > MAX_RESULT_BYTES {
            return Err(OwnerJournalError::Capacity);
        }
        let identity = RequestIdentity::new(request_id, request_digest, client_id, action)?;
        self.require_prepared(&identity)?;
        let terminal = TerminalRecord {
            identity,
            occurred_at,
            result,
        };
        let encoded = terminal.encode();
        if encoded.len() > MAX_RESULT_RECORD_BYTES {
            return Err(OwnerJournalError::Capacity);
        }
        TerminalRecord::decode(&encoded)?;
        self.ensure_new_or_exact(&result_path(request_id), &encoded)?;
        self.ensure_new_or_exact(&audit_path(request_id), &terminal.audit_bytes())?;
        Ok(terminal.result)
    }

    fn require_prepared(&self, identity: &RequestIdentity) -> Result<(), OwnerJournalError> {
        let path = prepared_path(&identity.request_id);
        let bytes = self
            .store
            .read_optional(&path, MAX_REQUEST_RECORD_BYTES)?
            .ok_or(OwnerJournalError::Corrupt)?;
        if bytes != identity.encode() {
            return Err(OwnerJournalError::ReplayConflict);
        }
        self.store.sync_exact(&path, &bytes)
    }

    fn ensure_new_or_exact(&self, path: &Path, expected: &[u8]) -> Result<(), OwnerJournalError> {
        match self.store.write_new(path, expected) {
            Ok(()) => Ok(()),
            Err(OwnerJournalError::Durability(HostDurabilityError::ExistingTarget)) => {
                self.store.sync_exact(path, expected)
            }
            Err(error) => Err(error),
        }
    }
}

fn prepared_path(id: &StableId) -> PathBuf {
    PathBuf::from("host/requests").join(format!("{id}.prepared"))
}
fn result_path(id: &StableId) -> PathBuf {
    PathBuf::from("host/results").join(format!("{id}.result"))
}
fn audit_path(id: &StableId) -> PathBuf {
    PathBuf::from("host/audit").join(format!("{id}.audit"))
}

#[derive(Debug)]
pub enum OwnerJournalError {
    Io(std::io::Error),
    Durability(HostDurabilityError),
    InvalidPath,
    Corrupt,
    ReplayConflict,
    Capacity,
}
impl fmt::Display for OwnerJournalError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for OwnerJournalError {}
impl From<std::io::Error> for OwnerJournalError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}
