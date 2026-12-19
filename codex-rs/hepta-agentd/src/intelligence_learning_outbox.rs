//! Durable exact-replay outbox for canonical intelligence learning facts.
//!
//! The outbox stores the complete canonical payload before the learning owner is
//! called. A process restart replays only the same payload and predecessor. It
//! never treats an ambiguous append as success and never authorizes a model or
//! external effect. A zero predecessor denotes only the legitimate empty-chain
//! input; the existing ledger owner still compares the actual predecessor.

use std::collections::BTreeMap;
use std::fs::File;
use std::fs::TryLockError;
use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::str::FromStr;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

// Read old V1 rows without rewriting them. New rows encode the independently
// confirmed commit state in V2; V1 Indeterminate never implies a commit.
const OUTBOX_SCHEMA_VERSION: u32 = 2;
// V3 marks policy provenance; a retained digest is not the full admission proof.
const POLICY_OUTBOX_SCHEMA_VERSION: u32 = 3;
const MAX_OUTBOX_RECORDS: usize = 16_384;
const MAX_OUTBOX_BYTES: u64 = 64 * 1024 * 1024;
const MAX_OUTBOX_LINE_BYTES: usize = 8 * 1024 * 1024;
const MAX_OUTBOX_PAYLOAD_BYTES: usize = 2 * 1024 * 1024;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum IntelligenceLearningIntentKindV1 {
    Decision,
    Outcome,
    PolicyDecision,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum IntelligenceLearningOutboxStateV1 {
    Prepared,
    Indeterminate,
    CommittedUnacknowledged,
    Acknowledged,
    Rejected,
    Revoked,
}

impl IntelligenceLearningOutboxStateV1 {
    #[must_use]
    pub const fn terminal(self) -> bool {
        matches!(self, Self::Acknowledged | Self::Rejected | Self::Revoked)
    }

    #[must_use]
    pub const fn reconcileable(self) -> bool {
        matches!(
            self,
            Self::Prepared | Self::Indeterminate | Self::CommittedUnacknowledged
        )
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct IntelligenceLearningIntentV1 {
    pub intent_id: StableId,
    pub run_id: StableId,
    pub kind: IntelligenceLearningIntentKindV1,
    pub expected_predecessor: Digest32,
    pub run_snapshot_digest: Digest32,
    pub decision_digest: Digest32,
    pub selected_candidate_id: StableId,
    pub payload_digest: Digest32,
    pub payload: Vec<u8>,
}

impl IntelligenceLearningIntentV1 {
    pub fn validate(&self) -> Result<(), IntelligenceLearningOutboxError> {
        if self.run_snapshot_digest.is_zero()
            || self.decision_digest.is_zero()
            || self.payload_digest.is_zero()
            || self.payload.is_empty()
            || self.payload.len() > MAX_OUTBOX_PAYLOAD_BYTES
            || Digest32::of_bytes(&self.payload) != self.payload_digest
        {
            return Err(IntelligenceLearningOutboxError::InvalidIntent);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct IntelligenceLearningOutboxRecordV1 {
    pub revision: u64,
    pub state: IntelligenceLearningOutboxStateV1,
    pub intent: IntelligenceLearningIntentV1,
    pub terminal_evidence_digest: Option<Digest32>,
}

#[derive(Debug, thiserror::Error)]
pub enum IntelligenceLearningOutboxError {
    #[error("outbox file must be regular")]
    NotRegular,
    #[error("outbox file already has a cooperative writer")]
    Busy,
    #[error("outbox containing directory could not be synchronized: {0}")]
    DirectorySync(codex_hepta_learning_ledger::DurableLedgerError),
    #[error("outbox intent is invalid")]
    InvalidIntent,
    #[error("outbox journal is corrupt")]
    Corrupt,
    #[error("outbox capacity exceeded")]
    Capacity,
    #[error("outbox record is missing")]
    Missing,
    #[error("outbox semantic conflict")]
    Conflict,
    #[error("outbox revision is stale")]
    StaleRevision,
    #[error("outbox transition is invalid")]
    InvalidTransition,
    #[error("outbox writer is fenced after an ambiguous I/O result")]
    WriterFenced,
    #[error("outbox I/O failed: {0}")]
    Io(#[from] std::io::Error),
    #[error("outbox encoding failed: {0}")]
    Json(#[from] serde_json::Error),
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
enum IntentKindWireV1 {
    Decision,
    Outcome,
    PolicyDecision,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
enum StateWireV1 {
    Prepared,
    Indeterminate,
    CommittedUnacknowledged,
    Acknowledged,
    Rejected,
    Revoked,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct JournalRowV1 {
    schema_version: u32,
    revision: u64,
    state: StateWireV1,
    intent_id: String,
    run_id: String,
    kind: IntentKindWireV1,
    expected_predecessor: String,
    run_snapshot_digest: String,
    decision_digest: String,
    selected_candidate_id: String,
    payload_digest: String,
    payload: Vec<u8>,
    terminal_evidence_digest: Option<String>,
}

pub struct IntelligenceLearningOutboxV1 {
    writer: LockedOutboxFile,
    records: BTreeMap<StableId, IntelligenceLearningOutboxRecordV1>,
    bytes: u64,
    writer_fenced: bool,
}

impl IntelligenceLearningOutboxV1 {
    #[cfg(test)]
    pub(crate) fn bytes_for_test(&mut self) -> Result<Vec<u8>, IntelligenceLearningOutboxError> {
        let offset = self.writer.0.stream_position()?;
        let result = (|| {
            self.writer.0.seek(SeekFrom::Start(0))?;
            let mut bytes = Vec::new();
            (&mut self.writer.0)
                .take(MAX_OUTBOX_BYTES + 1)
                .read_to_end(&mut bytes)?;
            if bytes.len() as u64 > MAX_OUTBOX_BYTES {
                return Err(IntelligenceLearningOutboxError::Capacity);
            }
            Ok(bytes)
        })();
        self.writer.0.seek(SeekFrom::Start(offset))?;
        result
    }

    #[cfg(test)]
    pub(crate) fn truncate_for_test(&mut self) -> Result<(), IntelligenceLearningOutboxError> {
        // Inject the original backing-file fault while retaining the same lock.
        // In-memory length, records, and fencing state deliberately stay intact.
        self.writer.0.set_len(/*size*/ 0)?;
        Ok(())
    }

    /// Consume one authorized, independently opened read/write file.
    ///
    /// The caller owns private path resolution and supplies the actual containing
    /// directory. The cooperative file lock lasts until this value is dropped.
    /// Cloned/inherited handles already locked elsewhere are unsupported.
    /// Recovery reads this held file; it never reopens a pathname or repairs a tail.
    pub fn from_owned_file(
        file: File,
        directory: &File,
    ) -> Result<Self, IntelligenceLearningOutboxError> {
        let mut writer = LockedOutboxFile::acquire(file)?;
        let length = writer.0.metadata()?.len();
        if length > MAX_OUTBOX_BYTES {
            return Err(IntelligenceLearningOutboxError::Capacity);
        }
        writer.0.seek(SeekFrom::Start(0))?;
        let mut records = BTreeMap::new();
        let mut read_bytes = 0_u64;
        {
            let mut reader = BufReader::new(&mut writer.0);
            loop {
                // Bound the allocation before read_until can consume a long row.
                let mut line = Vec::new();
                let read = reader
                    .by_ref()
                    .take((MAX_OUTBOX_LINE_BYTES + 2) as u64)
                    .read_until(b'\n', &mut line)?;
                if read == 0 {
                    break;
                }
                read_bytes = read_bytes
                    .checked_add(
                        u64::try_from(read)
                            .map_err(|_| IntelligenceLearningOutboxError::Capacity)?,
                    )
                    .ok_or(IntelligenceLearningOutboxError::Capacity)?;
                if read_bytes > length
                    || line.last() != Some(&b'\n')
                    || line.len() - 1 > MAX_OUTBOX_LINE_BYTES
                {
                    return Err(IntelligenceLearningOutboxError::Corrupt);
                }
                line.pop();
                if line.is_empty() {
                    continue;
                }
                let row: JournalRowV1 = serde_json::from_slice(&line)?;
                let record = record_from_row(row)?;
                if !records.contains_key(&record.intent.intent_id)
                    && records.len() >= MAX_OUTBOX_RECORDS
                {
                    return Err(IntelligenceLearningOutboxError::Capacity);
                }
                apply_replayed_record(&mut records, record)?;
            }
        }
        if read_bytes != length {
            return Err(IntelligenceLearningOutboxError::Corrupt);
        }
        writer.0.sync_all()?;
        codex_hepta_learning_ledger::sync_directory_handle(directory)
            .map_err(IntelligenceLearningOutboxError::DirectorySync)?;
        Ok(Self {
            writer,
            records,
            bytes: length,
            writer_fenced: false,
        })
    }

    #[must_use]
    pub fn backlog(&self) -> usize {
        self.records
            .values()
            .filter(|record| record.state.reconcileable())
            .count()
    }

    #[must_use]
    pub fn record(&self, intent_id: &StableId) -> Option<IntelligenceLearningOutboxRecordV1> {
        self.records.get(intent_id).cloned()
    }

    #[must_use]
    pub fn reconcileable(&self) -> Vec<IntelligenceLearningOutboxRecordV1> {
        self.records
            .values()
            .filter(|record| record.state.reconcileable())
            .cloned()
            .collect()
    }

    pub fn prepare(
        &mut self,
        intent: IntelligenceLearningIntentV1,
    ) -> Result<IntelligenceLearningOutboxRecordV1, IntelligenceLearningOutboxError> {
        self.require_writer()?;
        intent.validate()?;
        if let Some(existing) = self.records.get(&intent.intent_id) {
            if existing.intent == intent {
                return Ok(existing.clone());
            }
            return Err(IntelligenceLearningOutboxError::Conflict);
        }
        if self.records.len() >= MAX_OUTBOX_RECORDS {
            return Err(IntelligenceLearningOutboxError::Capacity);
        }
        let record = IntelligenceLearningOutboxRecordV1 {
            revision: 1,
            state: IntelligenceLearningOutboxStateV1::Prepared,
            intent,
            terminal_evidence_digest: None,
        };
        self.append(record.clone())?;
        self.records
            .insert(record.intent.intent_id.clone(), record.clone());
        Ok(record)
    }

    pub(crate) fn transition(
        &mut self,
        intent_id: &StableId,
        expected_revision: u64,
        state: IntelligenceLearningOutboxStateV1,
        evidence_digest: Digest32,
    ) -> Result<IntelligenceLearningOutboxRecordV1, IntelligenceLearningOutboxError> {
        self.require_writer()?;
        if evidence_digest.is_zero() || state == IntelligenceLearningOutboxStateV1::Prepared {
            return Err(IntelligenceLearningOutboxError::InvalidTransition);
        }
        let existing = self
            .records
            .get(intent_id)
            .cloned()
            .ok_or(IntelligenceLearningOutboxError::Missing)?;
        if existing.state == state && existing.terminal_evidence_digest == Some(evidence_digest) {
            return Ok(existing);
        }
        if existing.revision != expected_revision {
            return Err(IntelligenceLearningOutboxError::StaleRevision);
        }
        let allowed = transition_allowed(&existing, state, evidence_digest);
        if !allowed {
            return Err(IntelligenceLearningOutboxError::InvalidTransition);
        }
        let revision = existing
            .revision
            .checked_add(1)
            .ok_or(IntelligenceLearningOutboxError::Capacity)?;
        let next = IntelligenceLearningOutboxRecordV1 {
            revision,
            state,
            intent: existing.intent,
            terminal_evidence_digest: Some(evidence_digest),
        };
        self.append(next.clone())?;
        self.records.insert(intent_id.clone(), next.clone());
        Ok(next)
    }

    fn require_writer(&self) -> Result<(), IntelligenceLearningOutboxError> {
        if self.writer_fenced {
            Err(IntelligenceLearningOutboxError::WriterFenced)
        } else {
            Ok(())
        }
    }

    fn append(
        &mut self,
        record: IntelligenceLearningOutboxRecordV1,
    ) -> Result<(), IntelligenceLearningOutboxError> {
        let mut encoded = serde_json::to_vec(&row_from_record(&record))?;
        if encoded.len() > MAX_OUTBOX_LINE_BYTES {
            return Err(IntelligenceLearningOutboxError::Capacity);
        }
        encoded.push(b'\n');
        let encoded_len =
            u64::try_from(encoded.len()).map_err(|_| IntelligenceLearningOutboxError::Capacity)?;
        if self
            .bytes
            .checked_add(encoded_len)
            .is_none_or(|value| value > MAX_OUTBOX_BYTES)
        {
            return Err(IntelligenceLearningOutboxError::Capacity);
        }
        if self.writer.0.metadata()?.len() != self.bytes {
            self.writer_fenced = true;
            return Err(IntelligenceLearningOutboxError::Corrupt);
        }
        if let Err(error) = self
            .writer
            .0
            .seek(SeekFrom::Start(self.bytes))
            .and_then(|_| self.writer.0.write_all(&encoded))
            .and_then(|()| self.writer.0.sync_data())
        {
            self.writer_fenced = true;
            return Err(IntelligenceLearningOutboxError::Io(error));
        }
        self.bytes += encoded_len;
        Ok(())
    }
}

fn apply_replayed_record(
    records: &mut BTreeMap<StableId, IntelligenceLearningOutboxRecordV1>,
    record: IntelligenceLearningOutboxRecordV1,
) -> Result<(), IntelligenceLearningOutboxError> {
    record.intent.validate()?;
    match records.get(&record.intent.intent_id) {
        None if record.revision == 1
            && record.state == IntelligenceLearningOutboxStateV1::Prepared
            && record.terminal_evidence_digest.is_none() => {}
        Some(previous)
            if previous.intent == record.intent
                && Some(record.revision) == previous.revision.checked_add(1)
                && record.state != IntelligenceLearningOutboxStateV1::Prepared
                && record.terminal_evidence_digest.is_some()
                && record.terminal_evidence_digest.is_some_and(|evidence| {
                    transition_allowed(previous, record.state, evidence)
                }) => {}
        _ => return Err(IntelligenceLearningOutboxError::Corrupt),
    }
    records.insert(record.intent.intent_id.clone(), record);
    Ok(())
}

fn transition_allowed(
    previous: &IntelligenceLearningOutboxRecordV1,
    next: IntelligenceLearningOutboxStateV1,
    evidence: Digest32,
) -> bool {
    use IntelligenceLearningOutboxStateV1 as State;
    match previous.state {
        State::Prepared | State::Indeterminate => next != State::Prepared,
        State::CommittedUnacknowledged => {
            matches!(next, State::CommittedUnacknowledged | State::Acknowledged)
                && previous.terminal_evidence_digest == Some(evidence)
        }
        State::Acknowledged | State::Rejected | State::Revoked => false,
    }
}

fn row_from_record(record: &IntelligenceLearningOutboxRecordV1) -> JournalRowV1 {
    JournalRowV1 {
        schema_version: if record.intent.kind == IntelligenceLearningIntentKindV1::PolicyDecision {
            POLICY_OUTBOX_SCHEMA_VERSION
        } else {
            OUTBOX_SCHEMA_VERSION
        },
        revision: record.revision,
        state: state_to_wire(record.state),
        intent_id: record.intent.intent_id.to_string(),
        run_id: record.intent.run_id.to_string(),
        kind: match record.intent.kind {
            IntelligenceLearningIntentKindV1::Decision => IntentKindWireV1::Decision,
            IntelligenceLearningIntentKindV1::Outcome => IntentKindWireV1::Outcome,
            IntelligenceLearningIntentKindV1::PolicyDecision => IntentKindWireV1::PolicyDecision,
        },
        expected_predecessor: record.intent.expected_predecessor.to_string(),
        run_snapshot_digest: record.intent.run_snapshot_digest.to_string(),
        decision_digest: record.intent.decision_digest.to_string(),
        selected_candidate_id: record.intent.selected_candidate_id.to_string(),
        payload_digest: record.intent.payload_digest.to_string(),
        payload: record.intent.payload.clone(),
        terminal_evidence_digest: record
            .terminal_evidence_digest
            .map(|digest| digest.to_string()),
    }
}

fn record_from_row(
    row: JournalRowV1,
) -> Result<IntelligenceLearningOutboxRecordV1, IntelligenceLearningOutboxError> {
    if !matches!(
        row.schema_version,
        1 | OUTBOX_SCHEMA_VERSION | POLICY_OUTBOX_SCHEMA_VERSION
    ) || (row.kind == IntentKindWireV1::PolicyDecision
        && row.schema_version != POLICY_OUTBOX_SCHEMA_VERSION)
        || row.revision == 0
        || (row.schema_version == 1 && row.state == StateWireV1::CommittedUnacknowledged)
    {
        return Err(IntelligenceLearningOutboxError::Corrupt);
    }
    let terminal_evidence_digest = row
        .terminal_evidence_digest
        .map(|value| parse_digest(&value))
        .transpose()?;
    Ok(IntelligenceLearningOutboxRecordV1 {
        revision: row.revision,
        state: state_from_wire(row.state),
        intent: IntelligenceLearningIntentV1 {
            intent_id: StableId::new(row.intent_id)
                .map_err(|_| IntelligenceLearningOutboxError::Corrupt)?,
            run_id: StableId::new(row.run_id)
                .map_err(|_| IntelligenceLearningOutboxError::Corrupt)?,
            kind: match row.kind {
                IntentKindWireV1::Decision => IntelligenceLearningIntentKindV1::Decision,
                IntentKindWireV1::Outcome => IntelligenceLearningIntentKindV1::Outcome,
                IntentKindWireV1::PolicyDecision => {
                    IntelligenceLearningIntentKindV1::PolicyDecision
                }
            },
            expected_predecessor: Digest32::from_str(&row.expected_predecessor)
                .map_err(|_| IntelligenceLearningOutboxError::Corrupt)?,
            run_snapshot_digest: parse_digest(&row.run_snapshot_digest)?,
            decision_digest: parse_digest(&row.decision_digest)?,
            selected_candidate_id: StableId::new(row.selected_candidate_id)
                .map_err(|_| IntelligenceLearningOutboxError::Corrupt)?,
            payload_digest: parse_digest(&row.payload_digest)?,
            payload: row.payload,
        },
        terminal_evidence_digest,
    })
}

fn state_to_wire(state: IntelligenceLearningOutboxStateV1) -> StateWireV1 {
    match state {
        IntelligenceLearningOutboxStateV1::Prepared => StateWireV1::Prepared,
        IntelligenceLearningOutboxStateV1::Indeterminate => StateWireV1::Indeterminate,
        IntelligenceLearningOutboxStateV1::CommittedUnacknowledged => {
            StateWireV1::CommittedUnacknowledged
        }
        IntelligenceLearningOutboxStateV1::Acknowledged => StateWireV1::Acknowledged,
        IntelligenceLearningOutboxStateV1::Rejected => StateWireV1::Rejected,
        IntelligenceLearningOutboxStateV1::Revoked => StateWireV1::Revoked,
    }
}

fn state_from_wire(state: StateWireV1) -> IntelligenceLearningOutboxStateV1 {
    match state {
        StateWireV1::Prepared => IntelligenceLearningOutboxStateV1::Prepared,
        StateWireV1::Indeterminate => IntelligenceLearningOutboxStateV1::Indeterminate,
        StateWireV1::CommittedUnacknowledged => {
            IntelligenceLearningOutboxStateV1::CommittedUnacknowledged
        }
        StateWireV1::Acknowledged => IntelligenceLearningOutboxStateV1::Acknowledged,
        StateWireV1::Rejected => IntelligenceLearningOutboxStateV1::Rejected,
        StateWireV1::Revoked => IntelligenceLearningOutboxStateV1::Revoked,
    }
}

fn parse_digest(value: &str) -> Result<Digest32, IntelligenceLearningOutboxError> {
    let digest = Digest32::from_str(value).map_err(|_| IntelligenceLearningOutboxError::Corrupt)?;
    if digest.is_zero() {
        return Err(IntelligenceLearningOutboxError::Corrupt);
    }
    Ok(digest)
}

struct LockedOutboxFile(File);

impl LockedOutboxFile {
    fn acquire(file: File) -> Result<Self, IntelligenceLearningOutboxError> {
        if !file.metadata()?.is_file() {
            return Err(IntelligenceLearningOutboxError::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(IntelligenceLearningOutboxError::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }
}

impl Drop for LockedOutboxFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

#[cfg(test)]
#[path = "intelligence_learning_outbox_tests.rs"]
mod tests;
