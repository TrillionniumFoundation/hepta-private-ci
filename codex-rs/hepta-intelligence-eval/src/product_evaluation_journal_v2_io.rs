//! Strict V2 wire reader and append-only file I/O; no format migration or tail repair.

use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;

use super::FileProductEvaluationJournalV2;
use super::JournalError;
use super::JournalResult;
use super::ProductComputeFinishV1;
use super::ProductComputeOutcomeV1;
use super::ProductEvaluationJournalLimitsV2;
use super::ProductInputJournalAnchorV1;
use super::Record;
use super::ResultHeader;
use super::StoredInputOriginV2;

const MAGIC: &[u8; 8] = b"HEPTEI02";
const HEADER_DOMAIN: &[u8] = b"hepta-product-input-header-v2\0";
const FRAME_DOMAIN: &[u8] = b"hepta-product-input-frame-v2\0";
const HEADER_BYTES: u64 = 72;
const FRAME_OVERHEAD: u64 = 76;
pub(super) const BEGIN_BYTES: u64 = FRAME_OVERHEAD + 5;
pub(super) const FINISH_BYTES: u64 = FRAME_OVERHEAD + 46;
pub(super) const RESULT_EXTRA_BYTES: u64 = 33;

pub(super) struct HeldFile(pub(super) File);

impl Drop for HeldFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

impl FileProductEvaluationJournalV2 {
    pub(crate) fn create(
        file: File,
        job: Digest32,
        limits: ProductEvaluationJournalLimitsV2,
    ) -> JournalResult<Self> {
        let (mut journal, header) = Self::open(file, job, limits)?;
        journal.write_parts(&[&header], HEADER_BYTES)?;
        Ok(journal)
    }

    pub(crate) fn recover(
        file: File,
        job: Digest32,
        limits: ProductEvaluationJournalLimitsV2,
        minimum: ProductInputJournalAnchorV1,
    ) -> JournalResult<Self> {
        let (mut journal, expected) = Self::open(file, job, limits)?;
        let total = journal.file.0.metadata().map_err(JournalError::Io)?.len();
        if total < HEADER_BYTES || total > journal.capacity || minimum.head.is_zero() {
            return Err(JournalError::InvalidRecord);
        }
        journal.check_length(total)?;
        journal.file.0.rewind().map_err(JournalError::Io)?;
        let mut header = [0; HEADER_BYTES as usize];
        read_exact(&mut journal.file.0, &mut header)?;
        if header != expected {
            return Err(JournalError::InvalidBinding);
        }
        journal.length = HEADER_BYTES;
        let mut witnessed = journal.anchor == minimum;
        while journal.length < total {
            journal.check_length(total)?;
            journal.read_frame(total)?;
            witnessed |= journal.anchor == minimum;
        }
        journal.check_length(total)?;
        if !witnessed {
            return Err(JournalError::AnchorNotFound);
        }
        Ok(journal)
    }

    fn open(
        file: File,
        job: Digest32,
        limits: ProductEvaluationJournalLimitsV2,
    ) -> JournalResult<(Self, [u8; HEADER_BYTES as usize])> {
        if limits.max_input_bytes == 0
            || limits.max_input_bytes > 256 * 1024 * 1024
            || limits.max_result_bytes == 0
            || limits.max_result_bytes > 16 * 1024 * 1024
            || limits.max_attempts == 0
            || limits.max_attempts > 1024
        {
            return Err(JournalError::InvalidLimits);
        }
        let capacity = (BEGIN_BYTES + FINISH_BYTES)
            .checked_mul(u64::from(limits.max_attempts))
            .and_then(|value| value.checked_add(limits.max_input_bytes as u64))
            .and_then(|value| value.checked_add(limits.max_result_bytes as u64))
            .and_then(|value| {
                value.checked_add(HEADER_BYTES + 2 * FRAME_OVERHEAD + 34 + RESULT_EXTRA_BYTES)
            })
            .ok_or(JournalError::InvalidLimits)?;
        if job.is_zero() || !file.metadata().map_err(JournalError::Io)?.is_file() {
            return Err(JournalError::InvalidBinding);
        }
        let mut attempts = Vec::new();
        attempts
            .try_reserve_exact(limits.max_attempts as usize)
            .map_err(|_| JournalError::Allocation)?;
        file.try_lock().map_err(|error| match error {
            TryLockError::WouldBlock => JournalError::LockUnavailable,
            TryLockError::Error(error) => JournalError::Io(error),
        })?;
        let file = HeldFile(file);
        let head = Digest32::of_parts(&[
            HEADER_DOMAIN,
            MAGIC,
            job.as_array(),
            &(limits.max_input_bytes as u64).to_be_bytes(),
            &(limits.max_result_bytes as u64).to_be_bytes(),
            &limits.max_attempts.to_be_bytes(),
        ]);
        let mut header = [0; HEADER_BYTES as usize];
        header[..8].copy_from_slice(MAGIC);
        header[8..40].copy_from_slice(job.as_array());
        header[40..].copy_from_slice(head.as_array());
        Ok((
            Self {
                file,
                limits,
                capacity,
                length: 0,
                anchor: ProductInputJournalAnchorV1 { sequence: 0, head },
                consumption: None,
                inputs: None,
                raw_inputs: None,
                attempts,
                result: None,
                poisoned: false,
            },
            header,
        ))
    }

    pub(super) fn append(&mut self, record: Record) -> JournalResult<()> {
        if self.poisoned {
            return Err(JournalError::Poisoned);
        }
        self.validate(&record)?;
        let mut small = [0; 78];
        let (tag, prefix, payload): (u8, &[u8], &[u8]) = match &record {
            Record::Release(digest) => (1, digest.as_array(), &[]),
            Record::Inputs(bytes) => (2, &[], bytes),
            Record::Begin(id) => {
                small[..4].copy_from_slice(&id.to_be_bytes());
                (3, &small[..4], &[])
            }
            Record::Finish(id, finish) => {
                write_finish(&mut small[..45], *id, *finish);
                (4, &small[..45], &[])
            }
            Record::Result(header, bytes) => {
                write_finish(
                    &mut small[..45],
                    header.attempt_id,
                    ProductComputeFinishV1 {
                        outcome: ProductComputeOutcomeV1::Success(header.execution_digest),
                        measured_ns: header.measured_ns,
                    },
                );
                small[45] = match header.origin {
                    StoredInputOriginV2::FreshProvider => 0,
                    StoredInputOriginV2::RetainedInputs => 1,
                };
                small[46..].copy_from_slice(header.raw_inputs_digest.as_array());
                (5, &small, bytes)
            }
        };
        let sequence = self
            .anchor
            .sequence
            .checked_add(1)
            .ok_or(JournalError::Capacity)?;
        let size = prefix
            .len()
            .checked_add(payload.len())
            .and_then(|size| size.checked_add(1))
            .and_then(|size| u32::try_from(size).ok())
            .ok_or(JournalError::Capacity)?;
        let mut header = [0; 44];
        header[..8].copy_from_slice(&sequence.to_be_bytes());
        header[8..40].copy_from_slice(self.anchor.head.as_array());
        header[40..].copy_from_slice(&size.to_be_bytes());
        let tag = [tag];
        let head = Digest32::of_parts(&[FRAME_DOMAIN, &header, &tag, prefix, payload]);
        let length = self
            .length
            .checked_add(FRAME_OVERHEAD + u64::from(size))
            .ok_or(JournalError::Capacity)?;
        self.write_parts(&[&header, &tag, prefix, payload, head.as_array()], length)?;
        self.anchor = ProductInputJournalAnchorV1 { sequence, head };
        self.apply(record);
        Ok(())
    }

    fn check_length(&mut self, expected: u64) -> JournalResult<()> {
        if self.poisoned {
            return Err(JournalError::Poisoned);
        }
        match self.file.0.metadata() {
            Ok(metadata) if metadata.len() == expected => Ok(()),
            result => {
                self.poisoned = true;
                Err(match result {
                    Ok(_) => JournalError::Conflict,
                    Err(error) => JournalError::Io(error),
                })
            }
        }
    }

    fn write_parts(&mut self, parts: &[&[u8]], length: u64) -> JournalResult<()> {
        if length > self.capacity {
            return Err(JournalError::Capacity);
        }
        self.check_length(self.length)?;
        if let Err(error) = self.file.0.seek(SeekFrom::Start(self.length)) {
            self.poisoned = true;
            return Err(JournalError::Io(error));
        }
        let result = (|| -> io::Result<_> {
            for part in parts {
                self.file.0.write_all(part)?;
            }
            self.file.0.sync_all()?;
            self.file.0.metadata()
        })();
        match result {
            Ok(metadata) if metadata.len() == length => {
                self.length = length;
                Ok(())
            }
            result => {
                self.poisoned = true;
                Err(match result {
                    Ok(_) => JournalError::Conflict,
                    Err(error) => JournalError::Indeterminate(error.kind()),
                })
            }
        }
    }

    fn read_frame(&mut self, total: u64) -> JournalResult<()> {
        let mut header = [0; 44];
        read_exact(&mut self.file.0, &mut header)?;
        let sequence = u64::from_be_bytes(array(&header[..8])?);
        let previous = Digest32::from_array(array(&header[8..40])?);
        let size = u32::from_be_bytes(array(&header[40..])?);
        let end = self
            .length
            .checked_add(FRAME_OVERHEAD + u64::from(size))
            .ok_or(JournalError::InvalidRecord)?;
        if size == 0
            || end > total
            || previous != self.anchor.head
            || Some(sequence) != self.anchor.sequence.checked_add(1)
        {
            return Err(JournalError::InvalidRecord);
        }
        let mut tag = [0];
        read_exact(&mut self.file.0, &mut tag)?;
        let count = size as usize - 1;
        let mut small = [0; 78];
        let (record, prefix_len) = match tag[0] {
            1 if count == 32 => {
                read_exact(&mut self.file.0, &mut small[..32])?;
                (
                    Record::Release(Digest32::from_array(array(&small[..32])?)),
                    32,
                )
            }
            2 if count <= self.limits.max_input_bytes => {
                if self.inputs.is_some() || self.consumption.is_none() {
                    return Err(JournalError::InvalidTransition);
                }
                (Record::Inputs(read_owned(&mut self.file.0, count)?), 0)
            }
            3 if count == 4 => {
                read_exact(&mut self.file.0, &mut small[..4])?;
                (Record::Begin(u32::from_be_bytes(array(&small[..4])?)), 4)
            }
            4 if count == 45 => {
                read_exact(&mut self.file.0, &mut small[..45])?;
                let (id, finish) = parse_finish(&small[..45])?;
                (Record::Finish(id, finish), 45)
            }
            5 if count > 78 && count - 78 <= self.limits.max_result_bytes => {
                if self.result.is_some() {
                    return Err(JournalError::InvalidTransition);
                }
                read_exact(&mut self.file.0, &mut small)?;
                let (attempt_id, finish) = parse_finish(&small[..45])?;
                let ProductComputeOutcomeV1::Success(execution_digest) = finish.outcome else {
                    return Err(JournalError::InvalidRecord);
                };
                let origin = match small[45] {
                    0 => StoredInputOriginV2::FreshProvider,
                    1 => StoredInputOriginV2::RetainedInputs,
                    _ => return Err(JournalError::InvalidRecord),
                };
                let result_header = ResultHeader {
                    attempt_id,
                    execution_digest,
                    measured_ns: finish.measured_ns,
                    origin,
                    raw_inputs_digest: Digest32::from_array(array(&small[46..])?),
                };
                self.validate_result_header(result_header, count - 78)?;
                (
                    Record::Result(result_header, read_owned(&mut self.file.0, count - 78)?),
                    78,
                )
            }
            _ => return Err(JournalError::InvalidRecord),
        };
        let payload: &[u8] = match &record {
            Record::Inputs(bytes) | Record::Result(_, bytes) => bytes,
            Record::Release(_) | Record::Begin(_) | Record::Finish(_, _) => &[],
        };
        let mut stored = [0; 32];
        read_exact(&mut self.file.0, &mut stored)?;
        let head =
            Digest32::of_parts(&[FRAME_DOMAIN, &header, &tag, &small[..prefix_len], payload]);
        if head.as_array() != &stored {
            return Err(JournalError::InvalidRecord);
        }
        self.validate(&record)?;
        self.apply(record);
        self.anchor = ProductInputJournalAnchorV1 { sequence, head };
        self.length = end;
        Ok(())
    }
}

fn write_finish(bytes: &mut [u8], id: u32, finish: ProductComputeFinishV1) {
    bytes[..4].copy_from_slice(&id.to_be_bytes());
    let (kind, digest) = match finish.outcome {
        ProductComputeOutcomeV1::Success(digest) => (1, digest),
        ProductComputeOutcomeV1::Failure(digest) => (2, digest),
    };
    bytes[4] = kind;
    bytes[5..37].copy_from_slice(digest.as_array());
    bytes[37..].copy_from_slice(&finish.measured_ns.to_be_bytes());
}

fn parse_finish(bytes: &[u8]) -> JournalResult<(u32, ProductComputeFinishV1)> {
    let digest = Digest32::from_array(array(&bytes[5..37])?);
    let outcome = match bytes[4] {
        1 => ProductComputeOutcomeV1::Success(digest),
        2 => ProductComputeOutcomeV1::Failure(digest),
        _ => return Err(JournalError::InvalidRecord),
    };
    Ok((
        u32::from_be_bytes(array(&bytes[..4])?),
        ProductComputeFinishV1 {
            outcome,
            measured_ns: u64::from_be_bytes(array(&bytes[37..])?),
        },
    ))
}

fn read_owned(file: &mut File, count: usize) -> JournalResult<Vec<u8>> {
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(count)
        .map_err(|_| JournalError::Allocation)?;
    bytes.resize(count, 0);
    read_exact(file, &mut bytes)?;
    Ok(bytes)
}

fn array<const N: usize>(bytes: &[u8]) -> JournalResult<[u8; N]> {
    bytes.try_into().map_err(|_| JournalError::InvalidRecord)
}

fn read_exact(file: &mut File, bytes: &mut [u8]) -> JournalResult<()> {
    file.read_exact(bytes).map_err(|error| match error.kind() {
        io::ErrorKind::UnexpectedEof => JournalError::InvalidRecord,
        _ => JournalError::Io(error),
    })
}
