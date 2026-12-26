//! One original attempt, two bounded witnessed frames, exclusive file ownership.

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;

use super::CellHeadTrainingErrorV1 as E;
use super::*;
use crate::AnchorWitnessStore;
use crate::JournalAnchor;
use crate::journal_lock::LockedFile;

const MAGIC: &[u8; 8] = b"HPTCTJ01";
const HEADER_BYTES: usize = 40;
const MAX_BYTES: usize = HEADER_BYTES + 2 * (codec::MAX_FRAME_BYTES + 36);

pub(super) struct Store<W: AnchorWitnessStore> {
    pub(super) owners: CellHeadTrainingOwnerBindingV1,
    pub(super) status: CellHeadTrainingStatusV1,
    pub(super) dual_evidence: Option<CellHeadTrainingDualEvidenceV1>,
    pub(super) file: LockedFile,
    pub(super) witness: W,
    header: Vec<u8>,
    head: Option<JournalAnchor>,
    length: u64,
    healthy: bool,
}

impl<W: AnchorWitnessStore> Store<W> {
    pub(super) fn open(
        file: File,
        witness: W,
        owners: CellHeadTrainingOwnerBindingV1,
    ) -> Result<Self, E> {
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(Digest32::of_bytes(&codec::owners_bytes(&owners)?).as_array());
        let mut file = LockedFile::acquire(file).map_err(|_| E::OwnerUnavailable)?;
        if file.metadata().map_err(|_| E::OwnerUnavailable)?.len() == 0 {
            if witness
                .current()
                .map_err(|_| E::OwnerUnavailable)?
                .is_some()
            {
                return Err(E::AcknowledgedHistoryMissing);
            }
            file.seek(SeekFrom::Start(0))
                .map_err(|_| E::OwnerUnavailable)?;
            file.write_all(&header).map_err(|_| E::CommitUncertain)?;
            file.sync_all().map_err(|_| E::CommitUncertain)?;
        }
        let mut store = Self {
            owners,
            status: CellHeadTrainingStatusV1::Empty,
            dual_evidence: None,
            file,
            witness,
            header,
            head: None,
            length: 0,
            healthy: false,
        };
        store.recover()?;
        Ok(store)
    }

    pub(super) fn require_healthy(&mut self) -> Result<(), E> {
        if !self.healthy {
            return Err(E::CommitUncertain);
        }
        let current = match self.witness.current() {
            Ok(current) => current,
            Err(_) => {
                self.healthy = false;
                return Err(E::OwnerUnavailable);
            }
        };
        if current != self.head {
            self.healthy = false;
            return Err(E::CommitUncertain);
        }
        Ok(())
    }

    /// Retain complete lost-ack frames and witness them; never regenerate a
    /// learner or permit. Verify acknowledged history before trimming a tail.
    pub(super) fn recover(&mut self) -> Result<(), E> {
        self.healthy = false;
        let expected = self.witness.current().map_err(|_| E::OwnerUnavailable)?;
        let length = self.file.metadata().map_err(|_| E::OwnerUnavailable)?.len();
        if !(HEADER_BYTES as u64..=MAX_BYTES as u64).contains(&length) {
            return Err(E::JournalCorrupt);
        }
        self.file.rewind().map_err(|_| E::OwnerUnavailable)?;
        let mut bytes = vec![0; length as usize];
        self.file
            .read_exact(&mut bytes)
            .map_err(|_| E::OwnerUnavailable)?;
        if bytes[..HEADER_BYTES] != self.header {
            return Err(E::ContextMismatch);
        }
        let mut status = CellHeadTrainingStatusV1::Empty;
        let mut dual_evidence = None;
        let mut head = None;
        let mut witnessed = expected.is_none();
        let mut offset = HEADER_BYTES;
        while offset < bytes.len() {
            if bytes.len() - offset < 4 {
                break;
            }
            let size = u32::from_be_bytes(
                bytes[offset..offset + 4]
                    .try_into()
                    .map_err(|_| E::JournalCorrupt)?,
            ) as usize;
            if !(1..=codec::MAX_FRAME_BYTES).contains(&size) {
                return Err(E::JournalCorrupt);
            }
            let end = offset.checked_add(4 + size + 32).ok_or(E::JournalCorrupt)?;
            if end > bytes.len() {
                break;
            }
            let payload = &bytes[offset + 4..end - 32];
            let anchor = self.next_anchor(head, payload)?;
            if anchor.checkpoint_digest.as_array() != &bytes[end - 32..end] {
                return Err(E::JournalCorrupt);
            }
            status = match status {
                CellHeadTrainingStatusV1::Empty => CellHeadTrainingStatusV1::AdmittedUnknown(
                    Box::new(codec::decode_admission(payload, &self.owners)?),
                ),
                CellHeadTrainingStatusV1::AdmittedUnknown(admission) => {
                    let (completion, evidence) =
                        super::dual_completion::decode(payload, &admission)?;
                    dual_evidence = evidence;
                    let completion = Box::new(completion);
                    CellHeadTrainingStatusV1::Completed {
                        admission,
                        completion,
                    }
                }
                CellHeadTrainingStatusV1::Completed { .. } => return Err(E::JournalCorrupt),
            };
            if expected == Some(anchor) {
                witnessed = true;
            }
            head = Some(anchor);
            offset = end;
        }
        if !witnessed {
            return Err(E::AcknowledgedHistoryMissing);
        }
        if offset < bytes.len() {
            self.file
                .set_len(offset as u64)
                .map_err(|_| E::CommitUncertain)?;
        }
        self.file.sync_all().map_err(|_| E::CommitUncertain)?;
        if let Some(next) = head
            && expected != Some(next)
        {
            self.witness
                .compare_and_swap(expected, next)
                .map_err(|_| E::CommitUncertain)?;
        }
        self.status = status;
        self.dual_evidence = dual_evidence;
        self.head = head;
        self.length = offset as u64;
        self.healthy = true;
        Ok(())
    }

    pub(super) fn persist(&mut self, payload: &[u8]) -> Result<(), E> {
        self.require_healthy()?;
        if payload.is_empty() || payload.len() > codec::MAX_FRAME_BYTES {
            return Err(E::CapacityExceeded);
        }
        let next = self.next_anchor(self.head, payload)?;
        if self.length + payload.len() as u64 + 36 > MAX_BYTES as u64 {
            return Err(E::CapacityExceeded);
        }
        let mut frame = Vec::with_capacity(payload.len() + 36);
        frame.extend_from_slice(&(payload.len() as u32).to_be_bytes());
        frame.extend_from_slice(payload);
        frame.extend_from_slice(next.checkpoint_digest.as_array());
        self.healthy = false;
        if self.file.metadata().map_err(|_| E::CommitUncertain)?.len() != self.length {
            return Err(E::CommitUncertain);
        }
        self.file
            .seek(SeekFrom::Start(self.length))
            .map_err(|_| E::CommitUncertain)?;
        self.file
            .write_all(&frame)
            .map_err(|_| E::CommitUncertain)?;
        self.file.sync_all().map_err(|_| E::CommitUncertain)?;
        self.witness
            .compare_and_swap(self.head, next)
            .map_err(|_| E::CommitUncertain)?;
        self.head = Some(next);
        self.length += frame.len() as u64;
        self.healthy = true;
        Ok(())
    }

    fn next_anchor(
        &self,
        previous: Option<JournalAnchor>,
        payload: &[u8],
    ) -> Result<JournalAnchor, E> {
        let sequence = previous.map_or(/*default*/ 1, |a| a.sequence + 1);
        if sequence > 2 {
            return Err(E::CapacityExceeded);
        }
        let prior =
            previous.map_or_else(|| Digest32::of_bytes(&self.header), |a| a.checkpoint_digest);
        Ok(JournalAnchor {
            sequence,
            checkpoint_digest: Digest32::of_parts(&[
                b"hepta.cell-head-training.frame.v1",
                prior.as_array(),
                &sequence.to_be_bytes(),
                &(payload.len() as u64).to_be_bytes(),
                payload,
            ]),
        })
    }
}
