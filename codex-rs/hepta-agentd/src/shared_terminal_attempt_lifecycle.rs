//! V3 bounded logical segments. This module contains no fit or permission issuer.
use super::{require, Error, Record, TerminalAttemptStoreV1, FRAME_CAP, FILE_CAP};
use codex_hepta_neuron::{AnchorWitnessStore, JournalAnchor};
use codex_hepta_types::Digest32;
use serde::{Deserialize, Serialize};
use std::io::{Read, Seek, SeekFrom};

pub(super) const MAGIC_V3: &[u8] = b"HPTATJ03";
pub(super) const RECORD_CAP_V3: usize = 527;
#[derive(Clone, Default)]
pub(super) struct CursorV3 {
    pub(super) pending: Option<String>,
    pub(super) segment: u8,
    pub(super) completed: u8,
    pub(super) total: u16,
    seen: Vec<String>,
}
#[derive(Clone, Debug, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct TerminalAttemptCheckpointV3 {
    scope: String, version: u8, sequence: u64, acknowledged: u64, head: String,
    segment: u8, completed: u8, total: u16,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct BoundaryV3 { from: u8, to: u8, prior_sequence: u64, prior_head: String, prior_completed: u16 }
#[derive(Clone, Debug, Serialize)]
pub struct TerminalAttemptHistoryV3 {
    checkpoint: TerminalAttemptCheckpointV3, event: &'static str,
    complete_history: bool, pending: Option<String>, writable: bool,
    resume_eligible: bool, retained_bytes: u64, boundary: Option<BoundaryV3>,
}
impl TerminalAttemptHistoryV3 {
    pub fn checkpoint(&self) -> &TerminalAttemptCheckpointV3 { &self.checkpoint }
    pub fn event(&self) -> &'static str { self.event }
    pub fn version(&self) -> u8 { self.checkpoint.version }
    pub fn writable(&self) -> bool { self.writable }
    pub fn complete_history(&self) -> bool { self.complete_history }
    pub fn segment(&self) -> u8 { self.checkpoint.segment }
    pub fn completed_in_segment(&self) -> u8 { self.checkpoint.completed }
    pub fn total_completed(&self) -> u16 { self.checkpoint.total }
}
impl CursorV3 {
    pub(super) fn next(&self, record: &Record, previous: Option<JournalAnchor>, version: u8,
        max_attempts: usize) -> Result<Self, Error> {
        let mut next = self.clone();
        match record.kind.as_str() {
            "start" => {
                require(!record.attempt.is_empty() && record.attempt.len() <= 256, "attempt ID")?;
                require(self.pending.is_none() && !self.seen.contains(&record.attempt), "unique serial start")?;
                require((self.completed as usize) < max_attempts, "segment attempt cap")?;
                next.seen.push(record.attempt.clone()); next.pending = Some(record.attempt.clone());
            }
            "final" => {
                require(!record.attempt.is_empty() && record.attempt.len() <= 256, "attempt ID")?;
                require(self.pending.as_ref() == Some(&record.attempt), "matching final")?;
                next.pending = None; next.completed += 1; next.total += 1;
            }
            "boundary-v3" => {
                require(version == 3 && record.attempt.is_empty(), "versioned boundary")?;
                let b: BoundaryV3 = serde_json::from_value(record.observation.clone())?;
                let prior = previous.ok_or(Error::Invalid("boundary predecessor"))?;
                require(self.pending.is_none() && self.completed == 16 && self.segment < 15
                    && b.from == self.segment && b.to == self.segment + 1
                    && b.prior_sequence == prior.sequence && b.prior_head == prior.checkpoint_digest.to_string()
                    && b.prior_completed == self.total, "boundary chain or incomplete segment")?;
                next.segment = b.to; next.completed = 0;
            }
            _ => return Err(Error::Invalid("record kind")),
        }
        Ok(next)
    }
}
impl TerminalAttemptStoreV1 {
    fn checkpoint_v3(&self) -> TerminalAttemptCheckpointV3 {
        let head = self.records.last().map(|(_, a)| *a);
        TerminalAttemptCheckpointV3 {
            scope: Digest32::of_bytes(&self.header).to_string(), version:self.version,
            sequence:head.map_or(0, |a| a.sequence), acknowledged:self.acknowledged,
            head:head.map_or(Digest32::ZERO, |a| a.checkpoint_digest).to_string(),
            segment:self.cursor.segment, completed:self.cursor.completed, total:self.cursor.total,
        }
    }
    fn make_history_v3(&self, event: &'static str, boundary: Option<BoundaryV3>) -> TerminalAttemptHistoryV3 {
        TerminalAttemptHistoryV3 { checkpoint:self.checkpoint_v3(), event,
            complete_history:self.complete && self.records.len() as u64 == self.acknowledged,
            pending:self.cursor.pending.clone(), writable:self.writable,
            resume_eligible:self.resume_eligible, retained_bytes:self.length, boundary }
    }
    pub(super) fn lifecycle_history_v3(&self) -> TerminalAttemptHistoryV3 { self.make_history_v3("read", None) }
    pub(super) fn lifecycle_hold_v3(&mut self) { if self.version == 3 { self.writable = false; } }
    // Verify retained journal bytes against the parsed chain under the original locks.
    // witness.current() is the owned witness's state, not a new external attestation.
    fn check_retained_v3(&mut self) -> Result<(), Error> {
        let result = self.scan_retained_v3();
        if result.is_err() { self.writable = false; self.complete = false; }
        result
    }
    fn scan_retained_v3(&mut self) -> Result<(), Error> {
        require(self.complete && self.records.len() as u64 == self.acknowledged, "incomplete or unacknowledged history")?;
        require(self.file.metadata()?.len() == self.length && self.length <= FILE_CAP, "retained journal length")?;
        self.file.seek(SeekFrom::Start(0))?;
        let mut bytes = vec![0_u8; self.length as usize]; self.file.read_exact(&mut bytes)?;
        require(self.file.metadata()?.len() == self.length && bytes[..40] == self.header, "retained journal header")?;
        let mut offset = 40; let mut previous = None;
        for (_, expected) in &self.records {
            require(bytes.len() - offset >= 4, "retained frame prefix")?;
            let size = u32::from_be_bytes(bytes[offset..offset+4].try_into().map_err(|_| Error::Invalid("retained size"))?) as usize;
            require((1..=FRAME_CAP).contains(&size), "retained frame cap")?;
            let end = offset + 4 + size + 32;
            require(end <= bytes.len(), "retained frame")?;
            let actual = Self::anchor(&self.header, previous, &bytes[offset+4..end-32]);
            require(actual == *expected && actual.checkpoint_digest.as_array() == &bytes[end-32..end], "retained chain")?;
            previous = Some(actual); offset = end;
        }
        require(offset == bytes.len() && self.witness.current()? == previous, "retained witness head")?;
        Ok(())
    }
    pub(super) fn lifecycle_resume_v3(&mut self, expected: &TerminalAttemptCheckpointV3) -> Result<TerminalAttemptHistoryV3, Error> {
        require(self.version == 3 && self.resume_eligible, "explicit V3 resume unavailable")?;
        self.writable = false;
        require(expected == &self.checkpoint_v3() && self.cursor.pending.is_none(), "resume checkpoint or pending attempt")?;
        self.check_retained_v3()?;
        self.writable = true;
        Ok(self.make_history_v3("resumed", None))
    }
    pub(super) fn lifecycle_roll_v3(&mut self, expected: &TerminalAttemptCheckpointV3) -> Result<TerminalAttemptHistoryV3, Error> {
        require(self.version == 3 && expected.version == 3
            && expected.scope == Digest32::of_bytes(&self.header).to_string()
            && expected.acknowledged == expected.sequence && expected.completed == 16, "roll checkpoint scope")?;
        // Exact already-acknowledged marker is a historical lookup, never an implicit resume.
        for (record, anchor) in &self.records {
            if record.kind == "boundary-v3" && anchor.sequence <= self.acknowledged {
                let b: BoundaryV3 = serde_json::from_value(record.observation.clone())?;
                if b.from == expected.segment && b.prior_sequence == expected.sequence
                    && b.prior_head == expected.head && b.prior_completed == expected.total {
                    return Ok(self.make_history_v3("already_rolled", Some(b)));
                }
            }
        }
        require(self.writable && self.resume_eligible && expected == &self.checkpoint_v3()
            && self.cursor.pending.is_none() && self.cursor.completed == 16
            && self.cursor.segment < 15, "roll requires writable complete full segment")?;
        self.check_retained_v3()?;
        let b = BoundaryV3 { from:self.cursor.segment, to:self.cursor.segment+1,
            prior_sequence:expected.sequence, prior_head:expected.head.clone(), prior_completed:self.cursor.total };
        let record = Record { attempt:String::new(), kind:"boundary-v3".into(), observation:serde_json::to_value(&b)? };
        let raw = serde_json::to_vec(&record)?;
        require(raw.len() <= FRAME_CAP && self.records.len() + 3 <= self.record_cap
            && self.length + raw.len() as u64 + 36 + 2 * (FRAME_CAP as u64 + 36) <= FILE_CAP,
            "boundary and next final reservation")?;
        self.append(record)?;
        Ok(self.make_history_v3("rolled", Some(b)))
    }
}
