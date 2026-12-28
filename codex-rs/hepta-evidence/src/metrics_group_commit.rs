//! Bounded append-only metrics group commit with one fsync per group.
//!
//! This journal is telemetry, not a signed evidence ledger. Its hash chain
//! detects torn/corrupt local lines; it cannot certify an operation or mint
//! authority. The caller must not retry an external effect after a telemetry
//! failure without independently reconciling that effect.

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Seek;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_types::Digest32;

const MAX_GROUP_ROWS: usize = 256;
const MAX_LINE_BYTES: usize = 65_536;
const MAX_JOURNAL_BYTES: u64 = 64 * 1024 * 1024;
const DOMAIN: &[u8] = b"hepta.metrics.group.v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MetricPhaseV1 {
    Admission = 1,
    Microbatch = 2,
    Cas = 3,
    Signature = 4,
    Cns = 5,
    NeuronFeature = 6,
    Wal = 7,
    NduRead = 8,
    FinalUse = 9,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MetricSampleV1 {
    pub scope_digest: Digest32,
    pub operation_digest: Digest32,
    pub phase: MetricPhaseV1,
    pub latency_micros: u64,
    pub succeeded: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MetricsCommitReceiptV1 {
    pub sequence: u64,
    pub head_digest: Digest32,
    pub rows: usize,
    pub sync_latency_micros: u64,
}

#[derive(Debug)]
pub enum MetricsJournalErrorV1 {
    Io(std::io::Error),
    Capacity,
    EmptyDigest,
    Corrupt,
    WriterUnavailable,
    Poisoned,
}
impl From<std::io::Error> for MetricsJournalErrorV1 {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}
impl std::fmt::Display for MetricsJournalErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for MetricsJournalErrorV1 {}

/// The single writer keeps a bounded group in memory. A torn append poisons
/// the instance until inspection/reopen, never silently skipping a record.
pub struct MetricsGroupCommitV1 {
    file: File,
    staged: Vec<MetricSampleV1>,
    sequence: u64,
    head: Digest32,
    committed_rows: u64,
    bytes: u64,
    poisoned: bool,
}

impl Drop for MetricsGroupCommitV1 {
    fn drop(&mut self) {
        // An owned writer lock must be released explicitly before the file
        // descriptor is closed. Some runner/file-system combinations can
        // otherwise leave the next owner seeing WriterUnavailable even after
        // the previous writer has left scope. Never flush uncommitted metrics
        // on Drop: after an abrupt exit only previously fsynced groups count.
        let _ = self.file.unlock();
    }
}

/// Release only the admission lock acquired by this open attempt. A caller
/// may retain a cloned descriptor, so closing this File alone is insufficient
/// to release the lock when replay returns an error.
struct MetricsOpenLockV1<'a> {
    file: &'a File,
    release_on_drop: bool,
}

impl Drop for MetricsOpenLockV1<'_> {
    fn drop(&mut self) {
        if self.release_on_drop {
            let _ = self.file.unlock();
        }
    }
}

impl MetricsGroupCommitV1 {
    pub fn open(path: impl AsRef<Path>) -> Result<Self, MetricsJournalErrorV1> {
        let path = path.as_ref();
        if let Some(parent) = path.parent().filter(|p| !p.as_os_str().is_empty()) {
            fs::create_dir_all(parent)?;
        }
        let mut options = OpenOptions::new();
        options.create(true).append(true).read(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(/*mode*/ 0o600);
        }
        let file = options.open(path)?;
        Self::open_file(file)
    }

    /// Recover a journal from an already opened, read/append file descriptor.
    /// Host owners can enforce directory and no-follow checks without reopening
    /// the pathname between those checks and this writer's exclusive lock.
    pub fn open_file(file: File) -> Result<Self, MetricsJournalErrorV1> {
        if !file.metadata()?.is_file() {
            return Err(MetricsJournalErrorV1::WriterUnavailable);
        }
        file.try_lock()
            .map_err(|_| MetricsJournalErrorV1::WriterUnavailable)?;
        let mut admission = MetricsOpenLockV1 {
            file: &file,
            release_on_drop: true,
        };
        // Descriptor callers may have inspected or appended the file already.
        // Replay must always cover the complete journal from its first byte.
        let mut replay_file = &file;
        replay_file.rewind()?;
        let mut reader = BufReader::new(file.try_clone()?);
        let mut line = Vec::new();
        let mut total = 0_u64;
        let mut sequence = 0_u64;
        let mut committed_rows = 0_u64;
        let mut head = Digest32::ZERO;
        loop {
            line.clear();
            let remaining = MAX_JOURNAL_BYTES
                .saturating_sub(total)
                .saturating_add(/*rhs*/ 1);
            let read = (&mut reader)
                .take(remaining.min(MAX_LINE_BYTES as u64 + 1))
                .read_until(b'\n', &mut line)?;
            if read == 0 {
                break;
            }
            total = total
                .checked_add(read as u64)
                .ok_or(MetricsJournalErrorV1::Capacity)?;
            if read > MAX_LINE_BYTES || total > MAX_JOURNAL_BYTES || line.pop() != Some(b'\n') {
                return Err(MetricsJournalErrorV1::Corrupt);
            }
            let contents =
                std::str::from_utf8(&line).map_err(|_| MetricsJournalErrorV1::Corrupt)?;
            let (next_sequence, next_head, rows) = parse_group(contents, sequence, head)?;
            sequence = next_sequence;
            committed_rows = committed_rows
                .checked_add(rows as u64)
                .ok_or(MetricsJournalErrorV1::Capacity)?;
            head = next_head;
        }
        // Transfer the successfully recovered lock to MetricsGroupCommitV1,
        // whose existing Drop explicitly unlocks it before closing the File.
        admission.release_on_drop = false;
        drop(admission);
        Ok(Self {
            file,
            staged: Vec::new(),
            sequence,
            head,
            committed_rows,
            bytes: total,
            poisoned: false,
        })
    }

    pub fn stage(&mut self, sample: MetricSampleV1) -> Result<(), MetricsJournalErrorV1> {
        if self.poisoned {
            return Err(MetricsJournalErrorV1::Poisoned);
        }
        if sample.scope_digest.is_zero() || sample.operation_digest.is_zero() {
            return Err(MetricsJournalErrorV1::EmptyDigest);
        }
        if self.staged.len() >= MAX_GROUP_ROWS {
            return Err(MetricsJournalErrorV1::Capacity);
        }
        self.staged.push(sample);
        Ok(())
    }

    pub fn pending(&self) -> usize {
        self.staged.len()
    }

    /// Committed rows recovered from the complete hash-checked journal, plus
    /// groups durably synchronized by this owner. Unflushed staged rows are
    /// intentionally excluded: an abrupt process exit can lose those rows.
    pub fn committed_rows(&self) -> u64 {
        self.committed_rows
    }

    pub fn committed_groups(&self) -> u64 {
        self.sequence
    }

    pub fn committed_head(&self) -> Digest32 {
        self.head
    }

    pub fn flush(&mut self) -> Result<Option<MetricsCommitReceiptV1>, MetricsJournalErrorV1> {
        if self.poisoned {
            return Err(MetricsJournalErrorV1::Poisoned);
        }
        if self.staged.is_empty() {
            return Ok(None);
        }
        let sequence = self
            .sequence
            .checked_add(/*rhs*/ 1)
            .ok_or(MetricsJournalErrorV1::Capacity)?;
        let payload = self
            .staged
            .iter()
            .map(encode_sample)
            .collect::<Vec<_>>()
            .join(";");
        let next_head = digest_group(sequence, self.head, &payload);
        let encoded = format!(
            "M1|{sequence}|{}|{next_head}|{}|{payload}\n",
            self.head,
            self.staged.len()
        );
        let next_bytes = self
            .bytes
            .checked_add(encoded.len() as u64)
            .ok_or(MetricsJournalErrorV1::Capacity)?;
        let next_rows = self
            .committed_rows
            .checked_add(self.staged.len() as u64)
            .ok_or(MetricsJournalErrorV1::Capacity)?;
        if encoded.len() > MAX_LINE_BYTES || next_bytes > MAX_JOURNAL_BYTES {
            return Err(MetricsJournalErrorV1::Capacity);
        }
        let started = Instant::now();
        if let Err(error) = self
            .file
            .write_all(encoded.as_bytes())
            .and_then(|()| self.file.sync_all())
        {
            self.poisoned = true;
            return Err(MetricsJournalErrorV1::Io(error));
        }
        self.bytes = next_bytes;
        self.sequence = sequence;
        self.committed_rows = next_rows;
        self.head = next_head;
        let receipt = MetricsCommitReceiptV1 {
            sequence,
            head_digest: next_head,
            rows: self.staged.len(),
            sync_latency_micros: u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX),
        };
        self.staged.clear();
        Ok(Some(receipt))
    }
}

/// Timed operation and its result stay together. Telemetry is separate so an
/// I/O failure cannot turn a successful CAS/signature/CNS effect into a retry.
pub fn measure_phase_v1<T, E>(
    scope_digest: Digest32,
    operation_digest: Digest32,
    phase: MetricPhaseV1,
    operation: impl FnOnce() -> Result<T, E>,
) -> (Result<T, E>, MetricSampleV1) {
    let start = Instant::now();
    let result = operation();
    let sample = MetricSampleV1 {
        scope_digest,
        operation_digest,
        phase,
        latency_micros: u64::try_from(start.elapsed().as_micros()).unwrap_or(u64::MAX),
        succeeded: result.is_ok(),
    };
    (result, sample)
}

fn encode_sample(sample: &MetricSampleV1) -> String {
    format!(
        "{}:{}:{}:{}:{}",
        sample.scope_digest,
        sample.operation_digest,
        sample.phase as u8,
        sample.latency_micros,
        u8::from(sample.succeeded)
    )
}

fn digest_group(sequence: u64, previous: Digest32, payload: &str) -> Digest32 {
    let mut bytes = DOMAIN.to_vec();
    bytes.extend_from_slice(&sequence.to_be_bytes());
    bytes.extend_from_slice(previous.as_array());
    bytes.extend_from_slice(&(payload.len() as u64).to_be_bytes());
    bytes.extend_from_slice(payload.as_bytes());
    Digest32::of_bytes(&bytes)
}

fn parse_group(
    line: &str,
    previous_sequence: u64,
    previous_head: Digest32,
) -> Result<(u64, Digest32, usize), MetricsJournalErrorV1> {
    let mut fields = line.split('|');
    if fields.next() != Some("M1") {
        return Err(MetricsJournalErrorV1::Corrupt);
    }
    let sequence = fields
        .next()
        .and_then(|s| s.parse::<u64>().ok())
        .ok_or(MetricsJournalErrorV1::Corrupt)?;
    if sequence
        != previous_sequence
            .checked_add(/*rhs*/ 1)
            .ok_or(MetricsJournalErrorV1::Corrupt)?
    {
        return Err(MetricsJournalErrorV1::Corrupt);
    }
    let predecessor_hex = previous_head.to_string();
    if fields.next() != Some(predecessor_hex.as_str()) {
        return Err(MetricsJournalErrorV1::Corrupt);
    }
    let head = fields.next().ok_or(MetricsJournalErrorV1::Corrupt)?;
    let count = fields
        .next()
        .and_then(|s| s.parse::<usize>().ok())
        .ok_or(MetricsJournalErrorV1::Corrupt)?;
    let payload = fields.next().ok_or(MetricsJournalErrorV1::Corrupt)?;
    if fields.next().is_some() || count == 0 || count > MAX_GROUP_ROWS {
        return Err(MetricsJournalErrorV1::Corrupt);
    }
    let rows: Vec<_> = payload.split(';').collect();
    if rows.len() != count {
        return Err(MetricsJournalErrorV1::Corrupt);
    }
    for row in rows {
        let columns: Vec<_> = row.split(':').collect();
        if columns.len() != 5
            || !digest_hex(columns[0])
            || !digest_hex(columns[1])
            || !matches!(
                columns[2],
                "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9"
            )
            || columns[3].parse::<u64>().is_err()
            || !matches!(columns[4], "0" | "1")
        {
            return Err(MetricsJournalErrorV1::Corrupt);
        }
    }
    let expected = digest_group(sequence, previous_head, payload);
    if head != expected.to_string() {
        return Err(MetricsJournalErrorV1::Corrupt);
    }
    Ok((sequence, expected, count))
}

fn digest_hex(s: &str) -> bool {
    s.len() == 64
        && s.bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

#[cfg(test)]
#[path = "metrics_group_commit_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "metrics_group_commit_opened_file_tests.rs"]
mod opened_file_tests;
