//! Bounded host-owned attempt facts. No fit, authorization, repair or automatic retry.
use std::fs::File;
use std::io::{Read, Seek, SeekFrom, Write};
use std::ops::{Deref, DerefMut};
use codex_hepta_neuron::{AnchorWitnessStore, FileAnchorWitnessStore, JournalAnchor, JournalScope, WitnessStoreError};
use codex_hepta_types::{Digest32, Generation};
use serde::{Deserialize, Serialize};
use serde_json::Value;

const MAGIC: &[u8] = b"HPTATJ01";
const MAX_ATTEMPTS: usize = 8;
const MAGIC_V2: &[u8] = b"HPTATJ02";
const MAX_ATTEMPTS_V2: usize = 16;
const FRAME_CAP: usize = 1_048_576;
const FILE_CAP: u64 = 16_777_216;
#[path = "shared_terminal_attempt_lifecycle.rs"]
mod lifecycle;
use lifecycle::{CursorV3, MAGIC_V3, RECORD_CAP_V3};
pub use lifecycle::{TerminalAttemptCheckpointV3, TerminalAttemptHistoryV3};

#[derive(Clone, Copy, Debug)]
pub enum TerminalAttemptOpenV1 { CreateEmpty, CreateEmptyV2, RecoverReadOnly, CreateEmptyV3, RecoverVersionedV3 }
#[derive(Debug, thiserror::Error)]
pub enum TerminalAttemptStoreErrorV1 {
    #[error("terminal attempt store: {0}")]
    Invalid(&'static str),
    #[error("terminal attempt store I/O: {0}")]
    Io(#[from] std::io::Error),
    #[error("terminal attempt witness: {0}")]
    Witness(#[from] WitnessStoreError),
    #[error("terminal attempt record: {0}")]
    Json(#[from] serde_json::Error),
}
use TerminalAttemptStoreErrorV1 as Error;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Record { attempt: String, kind: String, observation: Value }
#[derive(Clone, Debug, Serialize)]
pub struct TerminalAttemptReadbackV1 {
    scope: String, attempt: String, state: &'static str,
    start: Option<Value>, final_observation: Option<Value>,
    final_witnessed: bool, complete_history: bool,
}
impl TerminalAttemptReadbackV1 {
    pub fn state(&self) -> &'static str { self.state }
    pub fn start(&self) -> Option<&Value> { self.start.as_ref() }
    pub fn final_observation(&self) -> Option<&Value> { self.final_observation.as_ref() }
    pub fn final_witnessed(&self) -> bool { self.final_witnessed }
    pub fn complete_history(&self) -> bool { self.complete_history }
}
struct JournalFile(File);
impl JournalFile {
    fn acquire(file: File) -> Result<Self, Error> {
        file.try_lock().map_err(|_| Error::Invalid("journal busy"))?;
        Ok(Self(file))
    }
}
impl Deref for JournalFile { type Target = File; fn deref(&self) -> &File { &self.0 } }
impl DerefMut for JournalFile { fn deref_mut(&mut self) -> &mut File { &mut self.0 } }
impl Drop for JournalFile { fn drop(&mut self) { let _ = self.0.unlock(); } }
pub(super) struct TerminalAttemptStoreV1 {
    file: JournalFile, witness: FileAnchorWitnessStore, header: Vec<u8>,
    records: Vec<(Record, JournalAnchor)>, acknowledged: u64,
    complete: bool, writable: bool, length: u64, max_attempts: usize,
    version: u8, record_cap: usize, cursor: CursorV3, resume_eligible: bool,
}
fn require(ok: bool, reason: &'static str) -> Result<(), Error> {
    if ok { Ok(()) } else { Err(Error::Invalid(reason)) }
}
#[cfg(unix)]
fn distinct_regular(a: &File, b: &File) -> std::io::Result<bool> {
    use std::os::unix::fs::MetadataExt;
    let x = a.metadata()?;
    let y = b.metadata()?;
    Ok(x.is_file() && y.is_file() && x.nlink() == 1 && y.nlink() == 1
        && (x.dev(), x.ino()) != (y.dev(), y.ino()))
}
#[cfg(not(unix))]
fn distinct_regular(_: &File, _: &File) -> std::io::Result<bool> { Ok(false) }

impl TerminalAttemptStoreV1 {
    pub(super) fn open(file: File, witness_file: File, scope: Digest32, mode: TerminalAttemptOpenV1) -> Result<Self, Error> {
        require(!scope.is_zero() && distinct_regular(&file, &witness_file)?, "exclusive regular files")?;
        let mut file = JournalFile::acquire(file)?;
        let fresh = matches!(mode, TerminalAttemptOpenV1::CreateEmpty | TerminalAttemptOpenV1::CreateEmptyV2 | TerminalAttemptOpenV1::CreateEmptyV3);
        require(if fresh { file.metadata()?.len() == 0 && witness_file.metadata()?.len() == 0 }
            else { file.metadata()?.len() >= 40 && witness_file.metadata()?.len() >= 112 }, "explicit creation or retained history")?;
        let version = match mode {
            TerminalAttemptOpenV1::CreateEmpty => 1,
            TerminalAttemptOpenV1::CreateEmptyV2 => 2,
            TerminalAttemptOpenV1::CreateEmptyV3 => 3,
            TerminalAttemptOpenV1::RecoverReadOnly | TerminalAttemptOpenV1::RecoverVersionedV3 => {
                let mut prefix = [0_u8; 40];
                file.seek(SeekFrom::Start(0))?; file.read_exact(&mut prefix)?;
                require(&prefix[8..] == scope.as_array(), "stored owner scope")?;
                if &prefix[..8] == MAGIC { 1 }
                else if &prefix[..8] == MAGIC_V2 { 2 }
                else if &prefix[..8] == MAGIC_V3 { 3 }
                else { return Err(Error::Invalid("store header version")); }
            }
        };
        let (magic, max_attempts, objective): (&[u8], usize, &[u8]) = if version == 1 {
            (MAGIC, MAX_ATTEMPTS, b"hepta.terminal-attempt-facts.v1")
        } else if version == 2 {
            (MAGIC_V2, MAX_ATTEMPTS_V2, b"hepta.terminal-attempt-facts.v2")
        } else { (MAGIC_V3, MAX_ATTEMPTS_V2, b"hepta.terminal-attempt-facts.v3") };
        let record_cap = if version == 3 { RECORD_CAP_V3 } else { max_attempts * 2 };
        let resume_eligible = version == 3 && !matches!(mode, TerminalAttemptOpenV1::RecoverReadOnly);
        let witness = FileAnchorWitnessStore::open(witness_file, JournalScope {
            scope_digest: scope, objective_digest: Digest32::of_bytes(objective),
        }, Generation::new(1).map_err(|_| Error::Invalid("store epoch"))?, record_cap)?;
        let mut header = magic.to_vec();
        header.extend_from_slice(scope.as_array());
        if fresh { file.seek(SeekFrom::Start(0))?; file.write_all(&header)?; file.sync_all()?; }
        let length = file.metadata()?.len();
        require((40..=FILE_CAP).contains(&length), "journal byte cap")?;
        file.seek(SeekFrom::Start(0))?;
        let mut bytes = vec![0; length as usize];
        file.read_exact(&mut bytes)?;
        require(bytes[..40] == header && file.metadata()?.len() == length, "journal header or changed length")?;
        let expected = witness.current()?;
        let mut records = Vec::new();
        let mut offset = 40;
        let mut cursor = CursorV3::default();
        let mut matched = expected.is_none();
        while bytes.len() - offset >= 4 {
            let size = u32::from_be_bytes(bytes[offset..offset+4].try_into().map_err(|_| Error::Invalid("frame size"))?) as usize;
            require((1..=FRAME_CAP).contains(&size), "frame cap")?;
            let end = offset + 4 + size + 32;
            if end > bytes.len() { break; }
            require(records.len() < record_cap, "record cap")?;
            let raw = &bytes[offset+4..end-32];
            let anchor = Self::anchor(&header, records.last().map(|(_, a)| *a), raw);
            require(anchor.checkpoint_digest.as_array() == &bytes[end-32..end], "record chain")?;
            let record: Record = serde_json::from_slice(raw)?;
            cursor = cursor.next(&record, records.last().map(|(_, a)| *a), version, max_attempts)?;
            if Some(anchor) == expected { matched = true; }
            records.push((record, anchor)); offset = end;
        }
        require(matched, "acknowledged history missing")?;
        let acknowledged = expected.map_or(0, |a| a.sequence);
        require(records.len() as u64 <= acknowledged + 1, "unwitnessed suffix")?;
        let complete = offset == bytes.len();
        // RecoverReadOnly never truncates, acknowledges or resumes a fit.
        Ok(Self { file, witness, header, records, acknowledged, complete,
            writable: fresh, length, max_attempts, version, record_cap, cursor, resume_eligible })
    }
    pub(super) fn history_v3(&self) -> TerminalAttemptHistoryV3 { self.lifecycle_history_v3() }
    pub(super) fn hold_v3(&mut self) { self.lifecycle_hold_v3(); }
    pub(super) fn resume_v3(&mut self, expected: &TerminalAttemptCheckpointV3) -> Result<TerminalAttemptHistoryV3, Error> {
        self.lifecycle_resume_v3(expected)
    }
    pub(super) fn roll_v3(&mut self, expected: &TerminalAttemptCheckpointV3) -> Result<TerminalAttemptHistoryV3, Error> {
        self.lifecycle_roll_v3(expected)
    }
    fn anchor(header: &[u8], previous: Option<JournalAnchor>, raw: &[u8]) -> JournalAnchor {
        let mut bytes = header.to_vec();
        let sequence = previous.map_or(1, |a| a.sequence + 1);
        bytes.extend_from_slice(&sequence.to_be_bytes());
        bytes.extend_from_slice(previous.map_or(Digest32::ZERO, |a| a.checkpoint_digest).as_array());
        bytes.extend_from_slice(raw);
        JournalAnchor { sequence, checkpoint_digest: Digest32::of_bytes(&bytes) }
    }
    pub(super) fn read(&self, id: &str) -> TerminalAttemptReadbackV1 {
        let start = self.records.iter().find(|(r, _)| r.attempt == id && r.kind == "start");
        let final_row = self.records.iter().find(|(r, _)| r.attempt == id && r.kind == "final");
        let final_witnessed = final_row.is_some_and(|(_, a)| a.sequence <= self.acknowledged);
        let complete_history = self.complete && self.records.len() as u64 == self.acknowledged;
        let state = if final_witnessed { "final_witnessed" }
            else if final_row.is_some() { "final_unacknowledged" }
            else if start.is_some() { "started_outcome_unknown" }
            else if complete_history { "not_started" } else { "history_unknown" };
        TerminalAttemptReadbackV1 { scope: Digest32::of_bytes(&self.header).to_string(), attempt: id.into(), state,
            start: start.map(|(r, _)| r.observation.clone()),
            final_observation: final_row.map(|(r, _)| r.observation.clone()),
            final_witnessed, complete_history }
    }
    pub(super) fn begin(&mut self, id: &str, value: Value) -> Result<(), Error> {
        require(self.writable && self.complete && self.records.len() as u64 == self.acknowledged, "store read only or uncertain")?;
        require(self.cursor.pending.is_none() && (self.cursor.completed as usize) < self.max_attempts
            && self.records.len() + 2 <= self.record_cap, "pending attempt or final reservation")?;
        require(!id.is_empty() && id.len() <= 256 && self.read(id).state == "not_started", "attempt ID or already exists")?;
        require(self.length + 2 * (FRAME_CAP as u64 + 36) <= FILE_CAP, "final byte reservation")?;
        self.append(Record { attempt: id.into(), kind: "start".into(), observation: value })
    }
    pub(super) fn finish(&mut self, id: &str, value: Value) -> Result<(), Error> {
        require(self.records.last().is_some_and(|(r, _)| r.attempt == id && r.kind == "start"), "pending final")?;
        self.append(Record { attempt: id.into(), kind: "final".into(), observation: value })
    }
    fn append(&mut self, record: Record) -> Result<(), Error> {
        require(self.writable && self.complete && self.records.len() as u64 == self.acknowledged, "write refused")?;
        let raw = serde_json::to_vec(&record)?;
        require(raw.len() <= FRAME_CAP && self.records.len() < self.record_cap
            && self.length + raw.len() as u64 + 36 <= FILE_CAP, "record bound")?;
        let previous = self.records.last().map(|(_, a)| *a);
        let next = self.cursor.next(&record, previous, self.version, self.max_attempts)?;
        let anchor = Self::anchor(&self.header, previous, &raw);
        self.writable = false; self.complete = false;
        require(self.file.seek(SeekFrom::End(0))? == self.length, "journal changed")?;
        self.file.write_all(&(raw.len() as u32).to_be_bytes())?;
        self.file.write_all(&raw)?;
        self.file.write_all(anchor.checkpoint_digest.as_array())?;
        self.file.sync_data()?;
        self.length += raw.len() as u64 + 36;
        require(self.file.metadata()?.len() == self.length, "journal changed after write")?;
        self.records.push((record, anchor));
        self.cursor = next;
        self.complete = true;
        self.witness.compare_and_swap(previous, anchor)?;
        self.acknowledged = anchor.sequence;
        self.writable = true;
        Ok(())
    }
}

#[cfg(test)]
#[path = "shared_terminal_attempt_store_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "shared_terminal_attempt_lifecycle_tests.rs"]
mod lifecycle_tests;
