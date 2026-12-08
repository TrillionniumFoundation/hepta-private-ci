//! Durable terminal journal for control-engineering-owned self-iteration.
//!
//! Agentd hosts this owner-native checksum chain beside the bounded producer,
//! but the journal grants no selection, activation, topology-apply, promotion or
//! release authority. The runtime returns success only after the exact terminal
//! receipt is synced. Identical retries are idempotent; drift conflicts.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::fs::File;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::ops::Deref;
use std::ops::DerefMut;
use std::path::Path;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIdentity;
use crate::MutableOwnerStorageIdentityV1;
use crate::SelfIterationParameterReceiptV1;
use crate::SelfIterationPlasticityTerminalV1;
use crate::SelfIterationTopologyReceiptV1;
use crate::secure_mutable_file::open_or_create_private_mutable_file_v1;

#[path = "plasticity_iteration_journal_codec.rs"]
mod codec;
use codec::decode_frame;
use codec::encode_frame;
use codec::encode_header;
use codec::validate_header;
use codec::validate_record;

const FILE_NAME: &str = "control-engineering-plasticity-terminal-v1.journal";
const MAGIC: &[u8; 8] = b"HPTSIT01";
const HEADER_DOMAIN: &[u8] = b"hepta.control-engineering.plasticity-terminal-header.v1\0";
const FRAME_DOMAIN: &[u8] = b"hepta.control-engineering.plasticity-terminal-frame.v1\0";
const FORMAT_VERSION: u16 = 1;
const HEADER_PREFIX_SIZE: usize = 8 + 2 + 4 + 32;
const HEADER_SIZE: usize = HEADER_PREFIX_SIZE + 32;
const MAX_RECORDS: usize = 16_384;
const MAX_FRAME_BYTES: usize = 16 * 1024;
const MAX_FILE_BYTES: u64 = 256 * 1024 * 1024;
const MAX_ID_BYTES: usize = 1_024;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
enum TerminalKindV1 {
    Parameter,
    Topology,
}
impl TerminalKindV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Parameter => 0,
            Self::Topology => 1,
        }
    }
    fn decode(value: u8) -> Result<Self, SelfIterationTerminalJournalErrorV1> {
        match value {
            0 => Ok(Self::Parameter),
            1 => Ok(Self::Topology),
            _ => Err(SelfIterationTerminalJournalErrorV1::Corrupt),
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct TerminalRecordV1 {
    kind: TerminalKindV1,
    envelope_digest: Digest32,
    coverage_receipt_digest: Option<Digest32>,
    proposal_id: StableId,
    proposal_digest: Digest32,
    registry_sequence: u64,
    registry_frame_digest: Digest32,
    committed_anchor_frame_digest: Digest32,
    product_composition_digest: Digest32,
    terminal: SelfIterationPlasticityTerminalV1,
    terminal_receipt_digest: Digest32,
}

impl From<SelfIterationParameterReceiptV1> for TerminalRecordV1 {
    fn from(value: SelfIterationParameterReceiptV1) -> Self {
        Self {
            kind: TerminalKindV1::Parameter,
            envelope_digest: value.envelope_digest,
            coverage_receipt_digest: Some(value.coverage_receipt_digest),
            proposal_id: value.proposal_id,
            proposal_digest: value.proposal_digest,
            registry_sequence: value.registry_sequence,
            registry_frame_digest: value.registry_frame_digest,
            committed_anchor_frame_digest: value.committed_anchor_frame_digest,
            product_composition_digest: value.product_composition_digest,
            terminal: value.terminal,
            terminal_receipt_digest: value.receipt_digest,
        }
    }
}
impl From<SelfIterationTopologyReceiptV1> for TerminalRecordV1 {
    fn from(value: SelfIterationTopologyReceiptV1) -> Self {
        Self {
            kind: TerminalKindV1::Topology,
            envelope_digest: value.envelope_digest,
            coverage_receipt_digest: None,
            proposal_id: value.proposal_id,
            proposal_digest: value.proposal_digest,
            registry_sequence: value.registry_sequence,
            registry_frame_digest: value.registry_frame_digest,
            committed_anchor_frame_digest: value.committed_anchor_frame_digest,
            product_composition_digest: value.product_composition_digest,
            terminal: value.terminal,
            terminal_receipt_digest: value.receipt_digest,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SelfIterationTerminalAppendDispositionV1 {
    Inserted,
    Unchanged,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SelfIterationTerminalAppendReceiptV1 {
    pub sequence: u64,
    pub generation: u64,
    pub terminal_receipt_digest: Digest32,
    pub frame_digest: Digest32,
    pub predecessor_frame_digest: Digest32,
    pub disposition: SelfIterationTerminalAppendDispositionV1,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SelfIterationTerminalJournalAnchorV1 {
    pub sequence: u64,
    pub frame_digest: Digest32,
}

#[derive(Debug, Eq, PartialEq)]
pub enum SelfIterationTerminalJournalErrorV1 {
    Busy,
    InvalidScope,
    InvalidGeneration,
    InvalidLimit,
    NotRegular,
    ContextMismatch,
    GenerationRollback,
    Capacity,
    Conflict,
    Corrupt,
    Poisoned,
    Indeterminate,
    Io(std::io::ErrorKind),
}
impl fmt::Display for SelfIterationTerminalJournalErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for SelfIterationTerminalJournalErrorV1 {}
impl From<std::io::Error> for SelfIterationTerminalJournalErrorV1 {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value.kind())
    }
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct TerminalIdentityV1 {
    kind: TerminalKindV1,
    envelope_digest: Digest32,
    proposal_id: StableId,
}

struct LockedFile(File);
impl LockedFile {
    fn acquire(file: File) -> Result<Self, SelfIterationTerminalJournalErrorV1> {
        if !file.metadata()?.is_file() {
            return Err(SelfIterationTerminalJournalErrorV1::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(SelfIterationTerminalJournalErrorV1::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }
}
impl Deref for LockedFile {
    type Target = File;
    fn deref(&self) -> &File {
        &self.0
    }
}
impl DerefMut for LockedFile {
    fn deref_mut(&mut self) -> &mut File {
        &mut self.0
    }
}
impl Drop for LockedFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

pub struct SelfIterationTerminalJournalV1 {
    file: LockedFile,
    scope_digest: Digest32,
    current_generation: u64,
    maximum_records: usize,
    storage_identity: MutableOwnerStorageIdentityV1,
    records: BTreeMap<TerminalIdentityV1, TerminalRecordV1>,
    receipts: BTreeMap<TerminalIdentityV1, SelfIterationTerminalAppendReceiptV1>,
    frame_digests: Vec<Digest32>,
    last_generation: u64,
    poisoned: bool,
}

impl SelfIterationTerminalJournalV1 {
    pub fn open_for_agent(
        identity: &AgentdIdentity,
        maximum_records: usize,
    ) -> Result<Self, SelfIterationTerminalJournalErrorV1> {
        Self::open_for_parts(
            &identity.home_root,
            identity.agent_id.as_str(),
            identity.spawn_generation,
            maximum_records,
        )
    }

    fn open_for_parts(
        home_root: &Path,
        agent_id: &str,
        current_generation: u64,
        maximum_records: usize,
    ) -> Result<Self, SelfIterationTerminalJournalErrorV1> {
        let scope_digest = terminal_journal_scope_digest(agent_id);
        if scope_digest.is_zero() {
            return Err(SelfIterationTerminalJournalErrorV1::InvalidScope);
        }
        if current_generation == 0 {
            return Err(SelfIterationTerminalJournalErrorV1::InvalidGeneration);
        }
        if !(1..=MAX_RECORDS).contains(&maximum_records) {
            return Err(SelfIterationTerminalJournalErrorV1::InvalidLimit);
        }
        let opened =
            open_or_create_private_mutable_file_v1(home_root, FILE_NAME).map_err(|error| {
                match error {
                    crate::SecureMutableFileErrorV1::NotRegular => {
                        SelfIterationTerminalJournalErrorV1::NotRegular
                    }
                    crate::SecureMutableFileErrorV1::Io(kind) => {
                        SelfIterationTerminalJournalErrorV1::Io(kind)
                    }
                    _ => SelfIterationTerminalJournalErrorV1::ContextMismatch,
                }
            })?;
        let _created = opened.created;
        Self::open_file(
            opened.file,
            scope_digest,
            current_generation,
            maximum_records,
            opened.identity,
        )
    }

    fn open_file(
        file: File,
        scope_digest: Digest32,
        current_generation: u64,
        maximum_records: usize,
        storage_identity: MutableOwnerStorageIdentityV1,
    ) -> Result<Self, SelfIterationTerminalJournalErrorV1> {
        let expected_header = encode_header(scope_digest, maximum_records)?;
        let mut file = LockedFile::acquire(file)?;
        let physical_length = file.metadata()?.len();
        if physical_length > MAX_FILE_BYTES {
            return Err(SelfIterationTerminalJournalErrorV1::Capacity);
        }
        file.seek(SeekFrom::Start(0))?;
        if physical_length == 0 {
            file.write_all(&expected_header)
                .and_then(|_| file.sync_all())
                .map_err(|_| SelfIterationTerminalJournalErrorV1::Indeterminate)?;
        } else {
            if physical_length < HEADER_SIZE as u64 {
                return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
            }
            let mut actual = vec![0_u8; HEADER_SIZE];
            file.read_exact(&mut actual)?;
            validate_header(&actual)?;
            if actual != expected_header {
                return Err(SelfIterationTerminalJournalErrorV1::ContextMismatch);
            }
        }
        let mut value = Self {
            file,
            scope_digest,
            current_generation,
            maximum_records,
            storage_identity,
            records: BTreeMap::new(),
            receipts: BTreeMap::new(),
            frame_digests: Vec::new(),
            last_generation: 0,
            poisoned: false,
        };
        value.replay()?;
        Ok(value)
    }

    fn replay(&mut self) -> Result<(), SelfIterationTerminalJournalErrorV1> {
        let physical_length = self.file.metadata()?.len();
        let mut offset = HEADER_SIZE as u64;
        let mut incomplete_tail = false;
        while offset < physical_length {
            if physical_length - offset < 4 {
                incomplete_tail = true;
                break;
            }
            self.file.seek(SeekFrom::Start(offset))?;
            let mut length_bytes = [0_u8; 4];
            self.file.read_exact(&mut length_bytes)?;
            let frame_len = u32::from_be_bytes(length_bytes) as usize;
            if !(8 + 8 + 32 + 1 + 32..=MAX_FRAME_BYTES).contains(&frame_len) {
                return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
            }
            let total = 4_u64
                .checked_add(frame_len as u64)
                .ok_or(SelfIterationTerminalJournalErrorV1::Capacity)?;
            if physical_length - offset < total {
                incomplete_tail = true;
                break;
            }
            if self.frame_digests.len() >= self.maximum_records {
                return Err(SelfIterationTerminalJournalErrorV1::Capacity);
            }
            let mut frame = vec![0_u8; frame_len];
            self.file.read_exact(&mut frame)?;
            let decoded = decode_frame(&frame)?;
            let expected_sequence = self.frame_digests.len() as u64 + 1;
            let expected_predecessor = self.frame_digests.last().copied().unwrap_or(Digest32::ZERO);
            if decoded.sequence != expected_sequence
                || decoded.predecessor_frame_digest != expected_predecessor
                || decoded.generation < self.last_generation
                || decoded.generation > self.current_generation
            {
                return Err(SelfIterationTerminalJournalErrorV1::GenerationRollback);
            }
            let key = identity_for(&decoded.record);
            if self
                .records
                .insert(key.clone(), decoded.record.clone())
                .is_some()
            {
                return Err(SelfIterationTerminalJournalErrorV1::Corrupt);
            }
            self.receipts.insert(
                key,
                SelfIterationTerminalAppendReceiptV1 {
                    sequence: decoded.sequence,
                    generation: decoded.generation,
                    terminal_receipt_digest: decoded.record.terminal_receipt_digest,
                    frame_digest: decoded.frame_digest,
                    predecessor_frame_digest: decoded.predecessor_frame_digest,
                    disposition: SelfIterationTerminalAppendDispositionV1::Inserted,
                    authority: AuthorityPosture::DENY_ALL,
                },
            );
            self.frame_digests.push(decoded.frame_digest);
            self.last_generation = decoded.generation;
            offset = offset
                .checked_add(total)
                .ok_or(SelfIterationTerminalJournalErrorV1::Capacity)?;
        }
        if incomplete_tail {
            self.file
                .set_len(offset)
                .and_then(|_| self.file.sync_all())
                .map_err(|_| SelfIterationTerminalJournalErrorV1::Indeterminate)?;
        }
        Ok(())
    }

    pub(crate) fn preflight_parameter(
        &self,
        envelope_digest: Digest32,
        proposal_id: &StableId,
    ) -> Result<(), SelfIterationTerminalJournalErrorV1> {
        self.preflight(TerminalKindV1::Parameter, envelope_digest, proposal_id)
    }

    pub(crate) fn preflight_topology(
        &self,
        envelope_digest: Digest32,
        proposal_id: &StableId,
    ) -> Result<(), SelfIterationTerminalJournalErrorV1> {
        self.preflight(TerminalKindV1::Topology, envelope_digest, proposal_id)
    }

    fn preflight(
        &self,
        kind: TerminalKindV1,
        envelope_digest: Digest32,
        proposal_id: &StableId,
    ) -> Result<(), SelfIterationTerminalJournalErrorV1> {
        if self.poisoned {
            return Err(SelfIterationTerminalJournalErrorV1::Poisoned);
        }
        if self.current_generation < self.last_generation {
            return Err(SelfIterationTerminalJournalErrorV1::GenerationRollback);
        }
        let key = TerminalIdentityV1 {
            kind,
            envelope_digest,
            proposal_id: proposal_id.clone(),
        };
        if !self.records.contains_key(&key) && self.records.len() >= self.maximum_records {
            return Err(SelfIterationTerminalJournalErrorV1::Capacity);
        }
        Ok(())
    }

    pub fn append_parameter(
        &mut self,
        receipt: SelfIterationParameterReceiptV1,
    ) -> Result<SelfIterationTerminalAppendReceiptV1, SelfIterationTerminalJournalErrorV1> {
        self.append(receipt.into())
    }

    pub fn append_topology(
        &mut self,
        receipt: SelfIterationTopologyReceiptV1,
    ) -> Result<SelfIterationTerminalAppendReceiptV1, SelfIterationTerminalJournalErrorV1> {
        self.append(receipt.into())
    }

    fn append(
        &mut self,
        record: TerminalRecordV1,
    ) -> Result<SelfIterationTerminalAppendReceiptV1, SelfIterationTerminalJournalErrorV1> {
        if self.poisoned {
            return Err(SelfIterationTerminalJournalErrorV1::Poisoned);
        }
        validate_record(&record)?;
        let key = identity_for(&record);
        if let Some(existing) = self.records.get(&key) {
            if existing != &record {
                return Err(SelfIterationTerminalJournalErrorV1::Conflict);
            }
            let mut receipt = self
                .receipts
                .get(&key)
                .cloned()
                .ok_or(SelfIterationTerminalJournalErrorV1::Corrupt)?;
            receipt.disposition = SelfIterationTerminalAppendDispositionV1::Unchanged;
            return Ok(receipt);
        }
        if self.records.len() >= self.maximum_records {
            return Err(SelfIterationTerminalJournalErrorV1::Capacity);
        }
        if self.current_generation < self.last_generation {
            return Err(SelfIterationTerminalJournalErrorV1::GenerationRollback);
        }
        let sequence = self.frame_digests.len() as u64 + 1;
        let predecessor_frame_digest = self.frame_digests.last().copied().unwrap_or(Digest32::ZERO);
        let frame = encode_frame(
            sequence,
            self.current_generation,
            predecessor_frame_digest,
            &record,
        )?;
        let frame_digest = Digest32::from_array(
            frame[frame.len() - 32..]
                .try_into()
                .map_err(|_| SelfIterationTerminalJournalErrorV1::Corrupt)?,
        );
        let length = u32::try_from(frame.len())
            .map_err(|_| SelfIterationTerminalJournalErrorV1::Capacity)?;
        self.file.seek(SeekFrom::End(0))?;
        if self
            .file
            .write_all(&length.to_be_bytes())
            .and_then(|_| self.file.write_all(&frame))
            .and_then(|_| self.file.sync_all())
            .is_err()
        {
            self.poisoned = true;
            return Err(SelfIterationTerminalJournalErrorV1::Indeterminate);
        }
        let receipt = SelfIterationTerminalAppendReceiptV1 {
            sequence,
            generation: self.current_generation,
            terminal_receipt_digest: record.terminal_receipt_digest,
            frame_digest,
            predecessor_frame_digest,
            disposition: SelfIterationTerminalAppendDispositionV1::Inserted,
            authority: AuthorityPosture::DENY_ALL,
        };
        self.records.insert(key.clone(), record);
        self.receipts.insert(key, receipt.clone());
        self.frame_digests.push(frame_digest);
        self.last_generation = self.current_generation;
        Ok(receipt)
    }

    #[must_use]
    pub const fn storage_identity(&self) -> MutableOwnerStorageIdentityV1 {
        self.storage_identity
    }
    #[must_use]
    pub const fn scope_digest(&self) -> Digest32 {
        self.scope_digest
    }
    #[must_use]
    pub fn record_count(&self) -> usize {
        self.records.len()
    }
    #[must_use]
    pub fn current_anchor(&self) -> Option<SelfIterationTerminalJournalAnchorV1> {
        self.frame_digests.last().copied().map(|frame_digest| {
            SelfIterationTerminalJournalAnchorV1 {
                sequence: self.frame_digests.len() as u64,
                frame_digest,
            }
        })
    }
}

fn terminal_journal_scope_digest(agent_id: &str) -> Digest32 {
    let mut bytes = b"hepta.control-engineering.plasticity-terminal-scope.v1\0".to_vec();
    bytes.extend_from_slice(agent_id.as_bytes());
    Digest32::of_bytes(&bytes)
}

fn identity_for(record: &TerminalRecordV1) -> TerminalIdentityV1 {
    TerminalIdentityV1 {
        kind: record.kind,
        envelope_digest: record.envelope_digest,
        proposal_id: record.proposal_id.clone(),
    }
}

#[cfg(all(test, unix))]
#[path = "plasticity_iteration_journal_tests.rs"]
mod tests;
