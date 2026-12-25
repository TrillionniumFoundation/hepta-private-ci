//! Durable composition for the existing learning.artifacts parameter owner.
//! Only its authenticated host may call publish; no selection/install authority
//! is created here. Recovery never promotes a complete unwitnessed suffix.
use std::fmt;
use std::fs::File;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_learning_artifacts::CellParameterBundleAppendDispositionV1;
use codex_hepta_learning_artifacts::CellParameterBundleErrorV1;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_learning_artifacts::CellParameterBundlePublishRequestV1;
use codex_hepta_learning_artifacts::CellParameterBundleReceiptV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_types::Digest32;

#[path = "cell_parameter_journal_codec.rs"]
mod codec;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdCellParameterJournalConfigV1 {
    pub scope: CellScopeV1,
    /// Independently selected owner/storage identity, retained across reopen.
    pub owner_binding: Digest32,
    pub maximum_records: usize,
    pub maximum_journal_bytes: u64,
}

#[derive(Debug)]
pub enum AgentdCellParameterJournalErrorV1 {
    InvalidConfig,
    InvalidRecord,
    ScopeMismatch,
    BootstrapRequiresEmpty,
    WitnessMismatch,
    AcknowledgedHistoryMissing,
    UnwitnessedTail,
    Capacity,
    Busy,
    NotRegular,
    CommitUncertain,
    Poisoned,
    Io(std::io::ErrorKind),
    Owner(CellParameterBundleErrorV1),
    Witness(WitnessStoreError),
}
impl fmt::Display for AgentdCellParameterJournalErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "parameter owner journal rejected: {self:?}")
    }
}
impl std::error::Error for AgentdCellParameterJournalErrorV1 {}
impl From<std::io::Error> for AgentdCellParameterJournalErrorV1 {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value.kind())
    }
}
type Error = AgentdCellParameterJournalErrorV1;

struct LockedFile(File);
impl Drop for LockedFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

/// The original core stays private and is exposed only by an immutable borrow.
/// The host selects both actual files, authenticates the witness's rollback
/// domain and syncs their parent directories. Copies/new files are not recovery.
/// This profile intentionally has no first-commit or unwitnessed-tail repair:
/// those require a separate externally authenticated original durable intent.
pub struct AgentdCellParameterJournalV1<W: AnchorWitnessStore> {
    config: AgentdCellParameterJournalConfigV1,
    file: LockedFile,
    witness: W,
    owner: CellParameterBundleOwnerV1,
    header: Vec<u8>,
    anchor: Option<JournalAnchor>,
    length: u64,
    healthy: bool,
}

impl<W: AnchorWitnessStore> AgentdCellParameterJournalV1<W> {
    fn locked(
        file: File,
        witness: W,
        config: AgentdCellParameterJournalConfigV1,
    ) -> Result<Self, Error> {
        if config.scope.principal_digest.is_zero()
            || config.owner_binding.is_zero()
            || !(1..=4096).contains(&config.maximum_records)
            || !(4096..=64 * 1024 * 1024).contains(&config.maximum_journal_bytes)
        {
            return Err(Error::InvalidConfig);
        }
        let header = codec::header(&config)?;
        let owner = CellParameterBundleOwnerV1::new(config.scope.digest()).map_err(Error::Owner)?;
        if !file.metadata()?.is_file() {
            return Err(Error::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => {}
            Err(TryLockError::WouldBlock) => return Err(Error::Busy),
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }
        Ok(Self {
            config,
            file: LockedFile(file),
            witness,
            owner,
            header,
            anchor: None,
            length: 0,
            healthy: false,
        })
    }

    /// Explicit new-owner bootstrap, never a fallback after recovery rejection.
    /// The host must use newly allocated original journal and witness files.
    pub fn bootstrap(
        file: File,
        witness: W,
        config: AgentdCellParameterJournalConfigV1,
    ) -> Result<Self, Error> {
        let mut value = Self::locked(file, witness, config)?;
        if value.file.0.metadata()?.len() != 0
            || value.witness.current().map_err(Error::Witness)?.is_some()
        {
            return Err(Error::BootstrapRequiresEmpty);
        }
        value.file.0.seek(SeekFrom::Start(0))?;
        value
            .file
            .0
            .write_all(&value.header)
            .and_then(|()| value.file.0.sync_all())
            .map_err(|_| Error::CommitUncertain)?;
        value.length = value.header.len() as u64;
        value.healthy = true;
        Ok(value)
    }

    /// `expected` is retained independently, never derived from this journal.
    /// The actual witness must still equal it. Only an incomplete suffix after
    /// that exact acknowledged frontier can be removed; no witness is advanced.
    pub fn recover(
        file: File,
        witness: W,
        config: AgentdCellParameterJournalConfigV1,
        expected: JournalAnchor,
    ) -> Result<Self, Error> {
        let mut value = Self::locked(file, witness, config)?;
        if expected.sequence == 0
            || expected.checkpoint_digest.is_zero()
            || value.witness.current().map_err(Error::Witness)? != Some(expected)
        {
            return Err(Error::WitnessMismatch);
        }
        let original_length = value.file.0.metadata()?.len();
        let header_length = value.header.len() as u64;
        if original_length < header_length {
            return Err(Error::AcknowledgedHistoryMissing);
        }
        if original_length > value.config.maximum_journal_bytes {
            return Err(Error::Capacity);
        }
        value.file.0.seek(SeekFrom::Start(0))?;
        let mut actual_header = vec![0; value.header.len()];
        value.file.0.read_exact(&mut actual_header)?;
        if actual_header != value.header {
            return Err(Error::ScopeMismatch);
        }
        let mut length = header_length;
        while length < original_length {
            if original_length - length < 4 {
                break;
            }
            let mut raw_size = [0; 4];
            value.file.0.read_exact(&mut raw_size)?;
            let size = u32::from_be_bytes(raw_size) as usize;
            if size == 0 || size > codec::MAX_RECORD_BYTES {
                return Err(Error::InvalidRecord);
            }
            let end = length
                .checked_add(size as u64 + 36)
                .ok_or(Error::Capacity)?;
            if end > original_length {
                break;
            }
            if value.anchor == Some(expected) {
                return Err(Error::UnwitnessedTail);
            }
            if value.owner.records().len() >= value.config.maximum_records {
                return Err(Error::Capacity);
            }
            let mut payload = vec![0; size];
            let mut hash = [0; 32];
            value.file.0.read_exact(&mut payload)?;
            value.file.0.read_exact(&mut hash)?;
            let next = value.next_anchor(&payload)?;
            if next.checkpoint_digest.as_array() != &hash {
                return Err(Error::InvalidRecord);
            }
            let (request, receipt) = codec::decode(&payload)?;
            if request.bundle.identity.cell_id != value.config.scope.cell_id {
                return Err(Error::ScopeMismatch);
            }
            if value.owner.publish(request).map_err(Error::Owner)? != receipt {
                return Err(Error::InvalidRecord);
            }
            value.anchor = Some(next);
            length = end;
        }
        if value.anchor != Some(expected) {
            return Err(Error::AcknowledgedHistoryMissing);
        }
        if value.witness.current().map_err(Error::Witness)? != Some(expected)
            || value.file.0.metadata()?.len() != original_length
        {
            return Err(Error::CommitUncertain);
        }
        if length != original_length {
            value
                .file
                .0
                .set_len(length)
                .map_err(|_| Error::CommitUncertain)?;
        }
        value
            .file
            .0
            .sync_all()
            .map_err(|_| Error::CommitUncertain)?;
        value.length = length;
        value.healthy = true;
        Ok(value)
    }

    fn require_current(&mut self) -> Result<(), Error> {
        if !self.healthy {
            return Err(Error::Poisoned);
        }
        self.healthy = false;
        if self.witness.current().map_err(Error::Witness)? != self.anchor
            || self.file.0.metadata()?.len() != self.length
        {
            return Err(Error::CommitUncertain);
        }
        self.healthy = true;
        Ok(())
    }

    /// Read-only view of the same recovered owner. A clone is not this journal.
    pub fn owner(&mut self) -> Result<&CellParameterBundleOwnerV1, Error> {
        self.require_current()?;
        Ok(&self.owner)
    }

    pub fn current_anchor(&mut self) -> Result<Option<JournalAnchor>, Error> {
        self.require_current()?;
        Ok(self.anchor)
    }

    /// Existing authorized host entry. Request/receipt bytes reach durable
    /// storage before the independent witness CAS and before acknowledgement.
    /// A raw candidate or a selector's DENY_ALL observation is not permission.
    pub fn publish(
        &mut self,
        request: CellParameterBundlePublishRequestV1,
    ) -> Result<CellParameterBundleReceiptV1, Error> {
        self.require_current()?;
        if request.bundle.identity.cell_id != self.config.scope.cell_id {
            return Err(Error::ScopeMismatch);
        }
        let mut staged = self.owner.clone();
        let receipt = staged.publish(request.clone()).map_err(Error::Owner)?;
        if receipt.disposition == CellParameterBundleAppendDispositionV1::IdempotentReplay {
            return Ok(receipt);
        }
        let payload = codec::encode(&request, &receipt)?;
        let next = self.next_anchor(&payload)?;
        let end = self
            .length
            .checked_add(payload.len() as u64 + 36)
            .ok_or(Error::Capacity)?;
        if end > self.config.maximum_journal_bytes
            || staged.records().len() > self.config.maximum_records
        {
            return Err(Error::Capacity);
        }
        self.healthy = false;
        if self
            .file
            .0
            .seek(SeekFrom::End(0))
            .map_err(|_| Error::CommitUncertain)?
            != self.length
        {
            return Err(Error::CommitUncertain);
        }
        self.file
            .0
            .write_all(&(payload.len() as u32).to_be_bytes())
            .and_then(|()| self.file.0.write_all(&payload))
            .and_then(|()| self.file.0.write_all(next.checkpoint_digest.as_array()))
            .and_then(|()| self.file.0.sync_all())
            .map_err(|_| Error::CommitUncertain)?;
        self.witness
            .compare_and_swap(self.anchor, next)
            .map_err(|_| Error::CommitUncertain)?;
        self.owner = staged;
        self.anchor = Some(next);
        self.length = end;
        self.healthy = true;
        Ok(receipt)
    }

    fn next_anchor(&self, payload: &[u8]) -> Result<JournalAnchor, Error> {
        let sequence = self
            .anchor
            .map_or(0, |anchor| anchor.sequence)
            .checked_add(/*rhs*/ 1)
            .ok_or(Error::Capacity)?;
        let prior = self
            .anchor
            .map_or_else(|| Digest32::of_bytes(&self.header), |a| a.checkpoint_digest);
        let digest = Digest32::of_parts(&[
            b"hepta.agentd.cell-parameter-journal.frame.v1\0",
            prior.as_array(),
            &sequence.to_be_bytes(),
            &(payload.len() as u64).to_be_bytes(),
            payload,
        ]);
        Ok(JournalAnchor {
            sequence,
            checkpoint_digest: digest,
        })
    }
}

#[cfg(test)]
#[path = "cell_parameter_journal_tests.rs"]
mod tests;
