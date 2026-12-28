//! Private single-publication file retention; durable bytes do not grant authority.
//! The owner supplies the bound job/contract and an independently witnessed exact
//! recovery anchor. It must obtain its authority's ACK after each durable append.

use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;

use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_input_journal::ProductInputJournalErrorV1;

const MAGIC: &[u8; 8] = b"HEPTQP01";
const HEADER_DOMAIN: &[u8] = b"hepta-qualification-publication-header-v1\0";
const FRAME_DOMAIN: &[u8] = b"hepta-qualification-publication-frame-v1\0";
const HEADER_BYTES: u64 = 112;
const FRAME_OVERHEAD: u64 = 77;
const MAX_PAYLOAD_BYTES: usize = 1024 * 1024;

type JournalResult<T> = Result<T, ProductInputJournalErrorV1>;
use ProductInputJournalErrorV1 as JournalError;

struct HeldFile(File);

impl Drop for HeldFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

pub(crate) struct FileQualificationPublicationJournalV1 {
    file: HeldFile,
    max_payload_bytes: usize,
    capacity: u64,
    length: u64,
    anchor: ProductInputJournalAnchorV1,
    publication: Option<Vec<u8>>,
    poisoned: bool,
}

impl FileQualificationPublicationJournalV1 {
    pub(crate) fn create(
        file: File,
        job: Digest32,
        contract: Digest32,
        max_payload_bytes: usize,
    ) -> JournalResult<Self> {
        let (mut journal, header) = Self::open(file, job, contract, max_payload_bytes)?;
        journal.write_parts(&[&header], HEADER_BYTES)?;
        Ok(journal)
    }

    pub(crate) fn recover(
        file: File,
        job: Digest32,
        contract: Digest32,
        max_payload_bytes: usize,
        exact: ProductInputJournalAnchorV1,
    ) -> JournalResult<Self> {
        let (mut journal, expected) = Self::open(file, job, contract, max_payload_bytes)?;
        if exact.sequence > 1 || exact.head.is_zero() {
            return Err(JournalError::AnchorNotFound);
        }
        let total = journal.file.0.metadata().map_err(JournalError::Io)?.len();
        if total < HEADER_BYTES || total > journal.capacity {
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
        if total > HEADER_BYTES {
            let mut prefix = [0; 44];
            read_exact(&mut journal.file.0, &mut prefix)?;
            let size = u32::from_le_bytes(array(&prefix[..4])?);
            let sequence = u64::from_le_bytes(array(&prefix[4..12])?);
            let previous = Digest32::from_array(array(&prefix[12..])?);
            let end = HEADER_BYTES
                .checked_add(FRAME_OVERHEAD - 1 + u64::from(size))
                .ok_or(JournalError::InvalidRecord)?;
            if size < 2
                || u64::from(size - 1) > max_payload_bytes as u64
                || sequence != 1
                || previous != journal.anchor.head
                || end != total
            {
                return Err(JournalError::InvalidRecord);
            }
            let mut tag = [0];
            read_exact(&mut journal.file.0, &mut tag)?;
            if tag != [1] {
                return Err(JournalError::InvalidRecord);
            }
            let count = size as usize - 1;
            let mut bytes = Vec::new();
            bytes
                .try_reserve_exact(count)
                .map_err(|_| JournalError::Allocation)?;
            bytes.resize(count, 0);
            read_exact(&mut journal.file.0, &mut bytes)?;
            let mut stored = [0; 32];
            read_exact(&mut journal.file.0, &mut stored)?;
            let head = Digest32::of_parts(&[FRAME_DOMAIN, &prefix, &tag, &bytes]);
            if head.as_array() != &stored {
                return Err(JournalError::InvalidRecord);
            }
            journal.anchor = ProductInputJournalAnchorV1 { sequence, head };
            journal.publication = Some(bytes);
            journal.length = end;
        }
        journal.check_length(total)?;
        if journal.anchor != exact {
            return Err(JournalError::AnchorNotFound);
        }
        Ok(journal)
    }

    /// Local durable diagnostics; the owner separately checks authority ACK.
    pub(crate) fn anchor(&self) -> ProductInputJournalAnchorV1 {
        self.anchor
    }

    pub(crate) fn publication_bytes(&self) -> Option<&[u8]> {
        self.publication.as_deref()
    }

    pub(crate) fn is_indeterminate(&self) -> bool {
        self.poisoned
    }

    pub(crate) fn publish(&mut self, bytes: Vec<u8>) -> JournalResult<()> {
        if self.poisoned {
            return Err(JournalError::Poisoned);
        }
        if self.publication.is_some() {
            return Err(JournalError::InvalidTransition);
        }
        if bytes.is_empty() {
            return Err(JournalError::InvalidRecord);
        }
        if bytes.len() > self.max_payload_bytes {
            return Err(JournalError::Capacity);
        }
        let size = u32::try_from(bytes.len() + 1).map_err(|_| JournalError::Capacity)?;
        let mut prefix = [0; 44];
        prefix[..4].copy_from_slice(&size.to_le_bytes());
        prefix[4..12].copy_from_slice(&1_u64.to_le_bytes());
        prefix[12..].copy_from_slice(self.anchor.head.as_array());
        let tag = [1];
        let head = Digest32::of_parts(&[FRAME_DOMAIN, &prefix, &tag, &bytes]);
        let length = HEADER_BYTES
            .checked_add(FRAME_OVERHEAD + bytes.len() as u64)
            .ok_or(JournalError::Capacity)?;
        self.write_parts(&[&prefix, &tag, &bytes, head.as_array()], length)?;
        self.anchor = ProductInputJournalAnchorV1 { sequence: 1, head };
        self.publication = Some(bytes);
        Ok(())
    }

    fn open(
        file: File,
        job: Digest32,
        contract: Digest32,
        max_payload_bytes: usize,
    ) -> JournalResult<(Self, [u8; HEADER_BYTES as usize])> {
        if max_payload_bytes == 0 || max_payload_bytes > MAX_PAYLOAD_BYTES {
            return Err(JournalError::InvalidLimits);
        }
        let capacity = HEADER_BYTES
            .checked_add(FRAME_OVERHEAD)
            .and_then(|value| value.checked_add(max_payload_bytes as u64))
            .ok_or(JournalError::InvalidLimits)?;
        if job.is_zero()
            || contract.is_zero()
            || !file.metadata().map_err(JournalError::Io)?.is_file()
        {
            return Err(JournalError::InvalidBinding);
        }
        file.try_lock().map_err(|error| match error {
            TryLockError::WouldBlock => JournalError::LockUnavailable,
            TryLockError::Error(error) => JournalError::Io(error),
        })?;
        let file = HeldFile(file);
        let mut header = [0; HEADER_BYTES as usize];
        header[..8].copy_from_slice(MAGIC);
        header[8..40].copy_from_slice(job.as_array());
        header[40..72].copy_from_slice(contract.as_array());
        header[72..80].copy_from_slice(&(max_payload_bytes as u64).to_le_bytes());
        let head = Digest32::of_parts(&[HEADER_DOMAIN, &header[..80]]);
        header[80..].copy_from_slice(head.as_array());
        Ok((
            Self {
                file,
                max_payload_bytes,
                capacity,
                length: 0,
                anchor: ProductInputJournalAnchorV1 { sequence: 0, head },
                publication: None,
                poisoned: false,
            },
            header,
        ))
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
#[path = "qualification_publication_journal_tests.rs"]
mod tests;
