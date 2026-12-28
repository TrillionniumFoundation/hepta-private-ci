//! Private retention of opaque evaluation inputs and acknowledged compute attempts.
//! The caller binds the actual holdout namespace, plans and limits into `job`.
//! A saved minimum witnesses a prefix; it cannot detect an unwitnessed lost tail.

use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;

#[path = "product_input_journal_types.rs"]
mod types;
pub(crate) use types::ProductComputeAttemptV1;
pub(crate) use types::ProductComputeFinishV1;
pub(crate) use types::ProductComputeOutcomeV1;
pub(crate) use types::ProductInputJournalAnchorV1;
pub(crate) use types::ProductInputJournalErrorV1;
pub(crate) use types::ProductInputJournalLimitsV1;
pub(crate) use types::ProductInputJournalStateV1;
pub(crate) use types::ProductInputJournalStatusV1;

const MAGIC: &[u8; 8] = b"HEPTEI01";
const HEADER_DOMAIN: &[u8] = b"hepta-product-input-header-v1\0";
const FRAME_DOMAIN: &[u8] = b"hepta-product-input-frame-v1\0";
const HEADER_BYTES: u64 = 72;
const FRAME_OVERHEAD: u64 = 76;
const BEGIN_BYTES: u64 = FRAME_OVERHEAD + 5;
const FINISH_BYTES: u64 = FRAME_OVERHEAD + 46;

type JournalResult<T> = Result<T, ProductInputJournalErrorV1>;
use ProductInputJournalErrorV1 as JournalError;

struct HeldFile(File);

impl Drop for HeldFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

enum Record {
    Release(Digest32),
    Inputs(Vec<u8>),
    Begin(u32),
    Finish(u32, ProductComputeFinishV1),
}

pub(crate) struct FileProductInputJournalV1 {
    file: HeldFile,
    limits: ProductInputJournalLimitsV1,
    capacity: u64,
    length: u64,
    anchor: ProductInputJournalAnchorV1,
    consumption: Option<Digest32>,
    inputs: Option<Vec<u8>>,
    attempts: Vec<ProductComputeAttemptV1>,
    poisoned: bool,
}

impl FileProductInputJournalV1 {
    pub(crate) fn create(
        file: File,
        job: Digest32,
        limits: ProductInputJournalLimitsV1,
    ) -> JournalResult<Self> {
        let (mut journal, header) = Self::open(file, job, limits)?;
        journal.write_parts(&[&header], HEADER_BYTES)?;
        Ok(journal)
    }

    pub(crate) fn recover(
        file: File,
        job: Digest32,
        limits: ProductInputJournalLimitsV1,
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

    pub(crate) fn anchor(&self) -> ProductInputJournalAnchorV1 {
        self.anchor
    }

    pub(crate) fn status(&self) -> ProductInputJournalStateV1 {
        use ProductInputJournalStatusV1 as Status;
        let status = match self.attempts.last() {
            Some(attempt) if attempt.finished.is_some() => Status::ComputeFinished {
                attempt_id: attempt.id,
            },
            Some(attempt) => Status::Computing {
                attempt_id: attempt.id,
            },
            None if self.inputs.is_some() => Status::InputsDurable,
            None if self.consumption.is_some() => Status::ReleaseStarted,
            None => Status::Prepared,
        };
        ProductInputJournalStateV1 {
            status,
            started_attempts: self.attempts.len() as u32,
            poisoned: self.poisoned,
        }
    }

    pub(crate) fn attempts(&self) -> &[ProductComputeAttemptV1] {
        &self.attempts
    }

    pub(crate) fn consumption_digest(&self) -> Option<Digest32> {
        self.consumption
    }

    pub(crate) fn input_bytes(&self) -> Option<&[u8]> {
        self.inputs.as_deref()
    }

    pub(crate) fn last_success_digest(&self) -> Option<Digest32> {
        self.attempts
            .iter()
            .rev()
            .find_map(|attempt| match attempt.finished {
                Some(ProductComputeFinishV1 {
                    outcome: ProductComputeOutcomeV1::Success(digest),
                    ..
                }) => Some(digest),
                Some(ProductComputeFinishV1 {
                    outcome: ProductComputeOutcomeV1::Failure(_),
                    ..
                })
                | None => None,
            })
    }

    pub(crate) fn mark_release_started(&mut self, original_record: Digest32) -> JournalResult<()> {
        self.append(Record::Release(original_record))
    }

    pub(crate) fn retain_inputs(&mut self, bytes: Vec<u8>) -> JournalResult<()> {
        self.append(Record::Inputs(bytes))
    }

    pub(crate) fn begin_compute(&mut self) -> JournalResult<u32> {
        let id = self.attempts.len() as u32 + 1;
        self.append(Record::Begin(id))?;
        Ok(id)
    }

    pub(crate) fn finish_compute(
        &mut self,
        id: u32,
        outcome: ProductComputeOutcomeV1,
        measured_ns: u64,
    ) -> JournalResult<()> {
        self.append(Record::Finish(
            id,
            ProductComputeFinishV1 {
                outcome,
                measured_ns,
            },
        ))
    }

    fn open(
        file: File,
        job: Digest32,
        limits: ProductInputJournalLimitsV1,
    ) -> JournalResult<(Self, [u8; HEADER_BYTES as usize])> {
        if limits.max_input_bytes == 0
            || limits.max_input_bytes > 256 * 1024 * 1024
            || limits.max_attempts == 0
            || limits.max_attempts > 1024
        {
            return Err(JournalError::InvalidLimits);
        }
        let capacity = (BEGIN_BYTES + FINISH_BYTES)
            .checked_mul(u64::from(limits.max_attempts))
            .and_then(|value| value.checked_add(limits.max_input_bytes as u64))
            .and_then(|value| value.checked_add(HEADER_BYTES + 2 * FRAME_OVERHEAD + 34))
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
                attempts,
                poisoned: false,
            },
            header,
        ))
    }

    fn validate(&self, record: &Record) -> JournalResult<()> {
        match record {
            Record::Release(digest) => {
                if digest.is_zero() {
                    return Err(JournalError::InvalidBinding);
                }
                if self.consumption.is_some() {
                    return Err(JournalError::InvalidTransition);
                }
            }
            Record::Inputs(bytes) => {
                if self.consumption.is_none() || self.inputs.is_some() {
                    return Err(JournalError::InvalidTransition);
                }
                if bytes.len() > self.limits.max_input_bytes {
                    return Err(JournalError::Capacity);
                }
            }
            Record::Begin(id) => {
                if self.inputs.is_none() || *id != self.attempts.len() as u32 + 1 {
                    return Err(JournalError::InvalidTransition);
                }
                if self.attempts.len() >= self.limits.max_attempts as usize
                    || self
                        .length
                        .checked_add(BEGIN_BYTES + FINISH_BYTES)
                        .is_none_or(|length| length > self.capacity)
                {
                    return Err(JournalError::Capacity);
                }
            }
            Record::Finish(id, finish) => {
                if !self
                    .attempts
                    .last()
                    .is_some_and(|attempt| attempt.id == *id && attempt.finished.is_none())
                {
                    return Err(JournalError::InvalidTransition);
                }
                let (ProductComputeOutcomeV1::Success(digest)
                | ProductComputeOutcomeV1::Failure(digest)) = finish.outcome;
                if digest.is_zero() {
                    return Err(JournalError::InvalidBinding);
                }
            }
        }
        Ok(())
    }

    fn apply(&mut self, record: Record) {
        match record {
            Record::Release(digest) => self.consumption = Some(digest),
            Record::Inputs(bytes) => self.inputs = Some(bytes),
            Record::Begin(id) => self
                .attempts
                .push(ProductComputeAttemptV1 { id, finished: None }),
            Record::Finish(_, finish) => {
                if let Some(attempt) = self.attempts.last_mut() {
                    attempt.finished = Some(finish);
                }
            }
        }
    }

    fn append(&mut self, record: Record) -> JournalResult<()> {
        if self.poisoned {
            return Err(JournalError::Poisoned);
        }
        self.validate(&record)?;
        let mut small = [0; 45];
        let (tag, payload): (u8, &[u8]) = match &record {
            Record::Release(digest) => (1, digest.as_array()),
            Record::Inputs(bytes) => (2, bytes),
            Record::Begin(id) => {
                small[..4].copy_from_slice(&id.to_be_bytes());
                (3, &small[..4])
            }
            Record::Finish(id, finish) => {
                small[..4].copy_from_slice(&id.to_be_bytes());
                let (kind, digest) = match finish.outcome {
                    ProductComputeOutcomeV1::Success(digest) => (1, digest),
                    ProductComputeOutcomeV1::Failure(digest) => (2, digest),
                };
                small[4] = kind;
                small[5..37].copy_from_slice(digest.as_array());
                small[37..].copy_from_slice(&finish.measured_ns.to_be_bytes());
                (4, &small)
            }
        };
        let sequence = self
            .anchor
            .sequence
            .checked_add(1)
            .ok_or(JournalError::Capacity)?;
        let size = u32::try_from(payload.len() + 1).map_err(|_| JournalError::Capacity)?;
        let mut header = [0; 44];
        header[..8].copy_from_slice(&sequence.to_be_bytes());
        header[8..40].copy_from_slice(self.anchor.head.as_array());
        header[40..].copy_from_slice(&size.to_be_bytes());
        let tag = [tag];
        let head = Digest32::of_parts(&[FRAME_DOMAIN, &header, &tag, payload]);
        let length = self
            .length
            .checked_add(FRAME_OVERHEAD + u64::from(size))
            .ok_or(JournalError::Capacity)?;
        self.write_parts(&[&header, &tag, payload, head.as_array()], length)?;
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
        match tag[0] {
            1 if count == 32 => {}
            2 if count <= self.limits.max_input_bytes => {
                if self.inputs.is_some() || self.consumption.is_none() {
                    return Err(JournalError::InvalidTransition);
                }
            }
            3 if count == 4 => {}
            4 if count == 45 => {}
            _ => return Err(JournalError::InvalidRecord),
        }
        let mut bytes = Vec::new();
        bytes
            .try_reserve_exact(count)
            .map_err(|_| JournalError::Allocation)?;
        bytes.resize(count, 0);
        read_exact(&mut self.file.0, &mut bytes)?;
        let mut stored = [0; 32];
        read_exact(&mut self.file.0, &mut stored)?;
        let head = Digest32::of_parts(&[FRAME_DOMAIN, &header, &tag, &bytes]);
        if head.as_array() != &stored {
            return Err(JournalError::InvalidRecord);
        }
        let record = match tag[0] {
            1 => Record::Release(Digest32::from_array(array(&bytes)?)),
            2 => Record::Inputs(bytes),
            3 => Record::Begin(u32::from_be_bytes(array(&bytes)?)),
            4 => {
                let digest = Digest32::from_array(array(&bytes[5..37])?);
                let outcome = match bytes[4] {
                    1 => ProductComputeOutcomeV1::Success(digest),
                    2 => ProductComputeOutcomeV1::Failure(digest),
                    _ => return Err(JournalError::InvalidRecord),
                };
                Record::Finish(
                    u32::from_be_bytes(array(&bytes[..4])?),
                    ProductComputeFinishV1 {
                        outcome,
                        measured_ns: u64::from_be_bytes(array(&bytes[37..])?),
                    },
                )
            }
            _ => return Err(JournalError::InvalidRecord),
        };
        self.validate(&record)?;
        self.apply(record);
        self.anchor = ProductInputJournalAnchorV1 { sequence, head };
        self.length = end;
        Ok(())
    }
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

#[cfg(test)]
#[path = "product_input_journal_tests.rs"]
mod tests;
