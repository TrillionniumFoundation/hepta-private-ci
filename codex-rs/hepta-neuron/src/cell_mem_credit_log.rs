//! Independent HPTAMC01 framing with an exclusive file and original witness.
//! Semantic replay must succeed before tail repair or a new witness is published.
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::JournalAnchor;
use crate::cell_mem_credit_records::MAX_RECORD_BYTES;
use crate::cell_mem_credit_records::Record;
use crate::journal_lock::LockedFile;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

pub(crate) struct Log<W: AnchorWitnessStore> {
    file: LockedFile,
    witness: W,
    header: [u8; 40],
    head: Option<JournalAnchor>,
    length: u64,
    max_bytes: u64,
    max_records: usize,
    healthy: bool,
}
pub(crate) struct Replay {
    pub(crate) records: Vec<Record>,
    head: Option<JournalAnchor>,
    length: u64,
    original_length: u64,
    expected: Option<JournalAnchor>,
}
impl<W: AnchorWitnessStore> Log<W> {
    pub(crate) fn open(
        file: File,
        witness: W,
        header: [u8; 40],
        max_bytes: u64,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let mut file =
            LockedFile::acquire(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if file
            .metadata()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            .len()
            == 0
        {
            if witness
                .current()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .is_some()
            {
                return Err(CellExecutionError::AcknowledgedHistoryMissing);
            }
            file.seek(SeekFrom::Start(0))
                .and_then(|_| file.write_all(&header))
                .and_then(|()| file.sync_all())
                .map_err(|_| CellExecutionError::CommitUncertain)?;
        }
        Ok(Self {
            file,
            witness,
            header,
            head: None,
            length: 0,
            max_bytes,
            max_records,
            healthy: false,
        })
    }
    pub(crate) fn begin_recovery(&mut self) -> Result<Replay, CellExecutionError> {
        self.healthy = false;
        let expected = self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let original_length = self
            .file
            .metadata()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            .len();
        if !(40..=self.max_bytes).contains(&original_length) {
            return Err(CellExecutionError::JournalCorrupt);
        }
        self.file
            .seek(SeekFrom::Start(0))
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let mut header = [0; 40];
        self.file
            .read_exact(&mut header)
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if header != self.header {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let mut length = 40_u64;
        let mut head = None;
        let mut records = Vec::new();
        let mut witnessed = expected.is_none();
        while length < original_length {
            if original_length - length < 4 {
                break;
            }
            let mut raw_size = [0; 4];
            self.file
                .read_exact(&mut raw_size)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            let size = u32::from_be_bytes(raw_size) as usize;
            if size == 0 || size > MAX_RECORD_BYTES {
                return Err(CellExecutionError::JournalCorrupt);
            }
            let end = length
                .checked_add(size as u64 + 36)
                .ok_or(CellExecutionError::JournalCorrupt)?;
            if end > original_length {
                break;
            }
            if records.len() >= self.max_records {
                return Err(CellExecutionError::CapacityExceeded);
            }
            let mut payload = vec![0; size];
            let mut hash = [0; 32];
            self.file
                .read_exact(&mut payload)
                .and_then(|()| self.file.read_exact(&mut hash))
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            let anchor = next_anchor(&self.header, head, &payload)?;
            if anchor.checkpoint_digest.as_array() != &hash {
                return Err(CellExecutionError::JournalCorrupt);
            }
            records.push(Record::decode(&payload)?);
            if expected == Some(anchor) {
                witnessed = true;
            }
            head = Some(anchor);
            length = end;
        }
        if !witnessed {
            return Err(CellExecutionError::AcknowledgedHistoryMissing);
        }
        Ok(Replay {
            records,
            head,
            length,
            original_length,
            expected,
        })
    }

    /// Call only after complete semantic/cross-owner replay succeeds.
    pub(crate) fn finish_recovery(
        &mut self,
        replay: &Replay,
        reserved: usize,
    ) -> Result<(), CellExecutionError> {
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != replay.expected
            || self
                .file
                .metadata()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .len()
                != replay.original_length
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        capacity(
            replay.length,
            replay.head.map_or(0, |a| a.sequence),
            0,
            reserved,
            self.max_bytes,
            self.max_records,
        )?;
        if replay.length != replay.original_length {
            self.file
                .set_len(replay.length)
                .map_err(|_| CellExecutionError::CommitUncertain)?;
        }
        self.file
            .sync_all()
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        if let Some(next) = replay.head
            && replay.expected != Some(next)
        {
            self.witness
                .compare_and_swap(replay.expected, next)
                .map_err(|_| CellExecutionError::CommitUncertain)?;
        }
        self.head = replay.head;
        self.length = replay.length;
        self.healthy = true;
        Ok(())
    }
    pub(crate) fn check_capacity(
        &self,
        bytes: usize,
        remaining: usize,
    ) -> Result<(), CellExecutionError> {
        self.require_current()?;
        if bytes == 0 || bytes > MAX_RECORD_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        capacity(
            self.length,
            self.head.map_or(0, |a| a.sequence),
            bytes + 36,
            remaining,
            self.max_bytes,
            self.max_records,
        )
    }
    pub(crate) fn append(
        &mut self,
        record: &Record,
        remaining: usize,
    ) -> Result<(), CellExecutionError> {
        let payload = record.encode()?;
        self.check_capacity(payload.len(), remaining)?;
        let next = next_anchor(&self.header, self.head, &payload)?;
        self.healthy = false;
        if self
            .file
            .metadata()
            .map_err(|_| CellExecutionError::CommitUncertain)?
            .len()
            != self.length
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        self.file
            .seek(SeekFrom::Start(self.length))
            .and_then(|_| self.file.write_all(&(payload.len() as u32).to_be_bytes()))
            .and_then(|()| self.file.write_all(&payload))
            .and_then(|()| self.file.write_all(next.checkpoint_digest.as_array()))
            .and_then(|()| self.file.sync_all())
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        self.witness
            .compare_and_swap(self.head, next)
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        self.head = Some(next);
        self.length += payload.len() as u64 + 36;
        self.healthy = true;
        Ok(())
    }
    pub(crate) fn require_current(&self) -> Result<(), CellExecutionError> {
        if !self.healthy {
            return Err(CellExecutionError::CommitUncertain);
        }
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != self.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(())
    }
    pub(crate) fn check_replayed_reservation(
        &self,
        length: u64,
        sequence: u64,
        reserved: usize,
    ) -> Result<(), CellExecutionError> {
        capacity(
            length,
            sequence,
            0,
            reserved,
            self.max_bytes,
            self.max_records,
        )
    }
    pub(crate) fn length(&self) -> u64 {
        self.length
    }
    pub(crate) fn current_anchor(&self) -> Result<Option<JournalAnchor>, CellExecutionError> {
        self.require_current()?;
        Ok(self.head)
    }
    pub(crate) fn invalidate(&mut self) {
        self.healthy = false;
    }
}
fn capacity(
    length: u64,
    sequence: u64,
    next_bytes: usize,
    remaining: usize,
    max_bytes: u64,
    max_records: usize,
) -> Result<(), CellExecutionError> {
    let records = sequence
        .checked_add(u64::from(next_bytes != 0))
        .and_then(|n| n.checked_add(remaining as u64));
    let bytes = (remaining as u64)
        .checked_mul(MAX_RECORD_BYTES as u64 + 36)
        .and_then(|n| n.checked_add(length))
        .and_then(|n| n.checked_add(next_bytes as u64));
    if records.is_none_or(|n| n > max_records as u64) || bytes.is_none_or(|n| n > max_bytes) {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(())
}
fn next_anchor(
    header: &[u8; 40],
    previous: Option<JournalAnchor>,
    payload: &[u8],
) -> Result<JournalAnchor, CellExecutionError> {
    let sequence = previous
        .map_or(0, |a| a.sequence)
        .checked_add(1)
        .ok_or(CellExecutionError::CapacityExceeded)?;
    let mut bytes = b"hepta.cell.mem-credit.frame.v1\0".to_vec();
    bytes.extend_from_slice(
        previous
            .map_or_else(|| Digest32::of_bytes(header), |a| a.checkpoint_digest)
            .as_array(),
    );
    bytes.extend_from_slice(&sequence.to_be_bytes());
    bytes.extend_from_slice(&(payload.len() as u64).to_be_bytes());
    bytes.extend_from_slice(payload);
    Ok(JournalAnchor {
        sequence,
        checkpoint_digest: Digest32::of_bytes(&bytes),
    })
}
