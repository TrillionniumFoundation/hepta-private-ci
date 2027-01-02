//! Actual append journal + independent witness CAS. No logical sidecar authority.
use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1 as Error;
use super::RidgeReadoutFilesV1;
use super::RidgeReadoutHistoryV1;
use super::RidgeReadoutReceiptV1;
use super::files::LockedJournal;
use super::files::PairLease;
use super::state::Event;
use super::state::State;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

const MAGIC: &[u8; 8] = b"HPTRDS01";
const MAX_FRAME: usize = 4096;
const MAX_BYTES: u64 = 16 << 20;
pub(super) struct Journal {
    file: LockedJournal,
    witness: FileAnchorWitnessStore,
    _lease: PairLease,
    pub(super) binding: RidgeReadoutBindingV1,
    pub(super) binding_digest: Digest32,
    pub(super) state: State,
    pub(super) anchor: Option<JournalAnchor>,
    header_digest: Digest32,
    end: u64,
    capacity: usize,
    poisoned: bool,
}
impl Journal {
    #[cfg(any(test, feature = "qualification-owned-file-read"))]
    pub(super) fn qualification_file_bytes(
        &mut self,
        max_bytes: usize,
    ) -> Result<(Vec<u8>, Vec<u8>), Error> {
        self.reserve(0)?;
        if !(1..=1024 * 1024).contains(&max_bytes) {
            return Err(Error::Binding("qualification file limit"));
        }
        let file = &mut self.file.0;
        let position = file.stream_position()?;
        let read = (|| -> Result<Vec<u8>, Error> {
            let length = file.metadata()?.len();
            if length > max_bytes as u64 {
                return Err(Error::Capacity);
            }
            file.rewind()?;
            let mut bytes = vec![0; length as usize];
            file.read_exact(&mut bytes)?;
            let mut extra = [0];
            if file.read(&mut extra)? != 0 || file.metadata()?.len() != length {
                return Err(Error::Binding("qualification file length changed"));
            }
            Ok(bytes)
        })();
        // Restore even after a failed observation. No second file handle can
        // observe a Windows locked range, and no cached history is substituted.
        if let Err(error) = file.seek(SeekFrom::Start(position)) {
            self.poisoned = true;
            return Err(error.into());
        }
        let journal = match read {
            Ok(bytes) => bytes,
            Err(Error::Capacity) => return Err(Error::Capacity),
            Err(error) => {
                self.poisoned = true;
                return Err(error);
            }
        };
        let witness = self.witness.qualification_file_bytes(max_bytes)?;
        Ok((journal, witness))
    }

    pub(super) fn actual_file_pair_digest(&self) -> Digest32 {
        self._lease.digest
    }
    pub(super) fn open(
        files: RidgeReadoutFilesV1,
        slot: &StableId,
        expected: Option<&RidgeReadoutBindingV1>,
    ) -> Result<Self, Error> {
        if !(3..=4096).contains(&files.record_capacity) {
            return Err(Error::Capacity);
        }
        // Reject any overlap before try_lock: a rejected dup must never unlock
        // an existing owner that shares the same open-file description.
        let lease = PairLease::acquire(&files.journal, &files.witness)?;
        let mut file = LockedJournal::acquire(files.journal)?;
        let mut bytes = Vec::new();
        let length = file.0.metadata()?.len();
        if length > MAX_BYTES {
            return Err(Error::Capacity);
        }
        let witness_length = files.witness.metadata()?.len();
        if length == 0 {
            if witness_length != 0 {
                return Err(Error::Binding("empty journal with existing witness"));
            }
            let binding = expected.ok_or(Error::Binding("historical journal absent"))?;
            let mut body = Vec::new();
            lease.digest.put(&mut body)?;
            files.record_capacity.put(&mut body)?;
            binding.put(&mut body)?;
            if body.len() > MAX_FRAME {
                return Err(Error::Capacity);
            }
            bytes.extend_from_slice(MAGIC);
            (body.len() as u32).put(&mut bytes)?;
            bytes.extend_from_slice(&body);
            let digest = Digest32::of_bytes(&bytes);
            digest.put(&mut bytes)?;
            file.0.seek(SeekFrom::Start(0))?;
            file.0.write_all(&bytes)?;
            file.0.sync_all()?;
        } else {
            file.0.seek(SeekFrom::Start(0))?;
            (&mut file.0).take(MAX_BYTES + 1).read_to_end(&mut bytes)?;
            if bytes.len() as u64 != length {
                return Err(Error::Binding("journal length changed"));
            }
        }
        let mut reader = Reader::new(&bytes);
        if reader.take(8)? != MAGIC {
            return Err(Error::Binding("journal magic"));
        }
        let size = u32::get(&mut reader)? as usize;
        if size > MAX_FRAME {
            return Err(Error::Capacity);
        }
        let body = reader.take(size)?;
        let header_digest = Digest32::get(&mut reader)?;
        let header_end = 12 + size + 32;
        if Digest32::of_bytes(&bytes[..12 + size]) != header_digest {
            return Err(Error::Binding("journal header checksum"));
        }
        let mut header = Reader::new(body);
        if Digest32::get(&mut header)? != lease.digest
            || usize::get(&mut header)? != files.record_capacity
        {
            return Err(Error::Binding("actual file pair/capacity"));
        }
        let binding = RidgeReadoutBindingV1::get(&mut header)?;
        if header.remaining() != 0
            || &binding.slot_id != slot
            || !(1..=64).contains(&binding.feature_width)
            || !(1..=16).contains(&binding.action_width)
            || expected.is_some_and(|value| value != &binding)
        {
            return Err(Error::Binding("readout binding"));
        }
        if witness_length == 0 && bytes.len() > header_end {
            return Err(Error::Binding("recorded journal lost witness"));
        }
        let binding_digest = binding.digest()?;
        let scope = JournalScope {
            scope_digest: Digest32::of_parts(&[
                b"hepta.ridge-readout.journal-scope.v1",
                binding_digest.as_array(),
                lease.digest.as_array(),
            ]),
            objective_digest: binding.original_objective_digest,
        };
        let mut witness = FileAnchorWitnessStore::open(
            files.witness,
            scope,
            Generation::new(2).map_err(|_| Error::Binding("g2"))?,
            files.record_capacity,
        )?;
        let acknowledged = witness.current()?;
        let mut state = State::default();
        let mut anchor = None;
        let mut offset = header_end;
        while offset < bytes.len() {
            if bytes.len() - offset < 4 {
                break;
            }
            let frame_size = u32::from_be_bytes(
                bytes[offset..offset + 4]
                    .try_into()
                    .map_err(|_| Error::Binding("frame length"))?,
            ) as usize;
            if !(49..=MAX_FRAME).contains(&frame_size) {
                return Err(Error::Binding("journal frame size"));
            }
            let end = offset
                .checked_add(4 + frame_size + 32)
                .ok_or(Error::Capacity)?;
            if end > bytes.len() {
                break;
            }
            let frame = &bytes[offset + 4..offset + 4 + frame_size];
            let digest = Digest32::from_array(
                bytes[end - 32..end]
                    .try_into()
                    .map_err(|_| Error::Binding("frame digest"))?,
            );
            if digest
                != Digest32::of_parts(&[
                    b"hepta.ridge-readout.frame.v1",
                    header_digest.as_array(),
                    frame,
                ])
            {
                return Err(Error::Binding("journal frame checksum"));
            }
            let mut input = Reader::new(frame);
            let sequence = u64::get(&mut input)?;
            let predecessor = Digest32::get(&mut input)?;
            let epoch = u64::get(&mut input)?;
            let event = Event::get(&mut input)?;
            let previous: Option<JournalAnchor> = anchor;
            if input.remaining() != 0
                || sequence != previous.map_or(1, |v| v.sequence + 1)
                || predecessor != previous.map_or(Digest32::ZERO, |v| v.checkpoint_digest)
                || sequence > files.record_capacity as u64
            {
                return Err(Error::Binding("journal predecessor/sequence"));
            }
            let next = JournalAnchor {
                sequence,
                checkpoint_digest: digest,
            };
            state.apply(event, epoch, next, &binding)?;
            anchor = Some(next);
            offset = end;
        }
        let ack_sequence = acknowledged.map_or(0, |v| v.sequence);
        if let Some(ack) = acknowledged {
            let actual = state
                .receipts
                .get((ack.sequence - 1) as usize)
                .ok_or(Error::Binding("journal below acknowledged witness"))?;
            if actual.checkpoint_digest != ack.checkpoint_digest {
                return Err(Error::Binding("witness prefix mismatch"));
            }
        }
        let complete_count = state.receipts.len() as u64;
        if complete_count > ack_sequence + 1 || complete_count < ack_sequence {
            return Err(Error::Binding("unacknowledged journal sequence"));
        }
        let partial = offset < bytes.len();
        if partial && complete_count != ack_sequence {
            return Err(Error::Binding("multiple unacknowledged tails"));
        }
        if complete_count == ack_sequence + 1 {
            file.0.sync_data()?;
            witness.compare_and_swap(
                acknowledged,
                anchor.ok_or(Error::Binding("missing complete frame"))?,
            )?;
        }
        // Only incomplete, unacknowledged bytes after a proven witness prefix
        // may be retired. A full invalid frame is retained and rejected above.
        if partial {
            file.0.set_len(offset as u64)?;
            file.0.sync_data()?;
        }
        Ok(Self {
            file,
            witness,
            _lease: lease,
            binding,
            binding_digest,
            state,
            anchor,
            header_digest,
            end: offset as u64,
            capacity: files.record_capacity,
            poisoned: false,
        })
    }
    pub(super) fn reserve(&self, records: usize) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::Closed);
        }
        if self
            .state
            .receipts
            .len()
            .checked_add(records)
            .is_none_or(|n| n > self.capacity)
            || self
                .end
                .checked_add((records * (MAX_FRAME + 36)) as u64)
                .is_none_or(|n| n > MAX_BYTES)
        {
            return Err(Error::Capacity);
        }
        Ok(())
    }
    pub(super) fn append(
        &mut self,
        event: Event,
        epoch: u64,
    ) -> Result<RidgeReadoutReceiptV1, Error> {
        self.reserve(1)?;
        let sequence = self.anchor.map_or(1, |v| v.sequence + 1);
        let mut frame = Vec::new();
        sequence.put(&mut frame)?;
        self.anchor
            .map_or(Digest32::ZERO, |v| v.checkpoint_digest)
            .put(&mut frame)?;
        epoch.put(&mut frame)?;
        event.put(&mut frame)?;
        if frame.len() > MAX_FRAME {
            return Err(Error::Capacity);
        }
        let digest = Digest32::of_parts(&[
            b"hepta.ridge-readout.frame.v1",
            self.header_digest.as_array(),
            &frame,
        ]);
        let next = JournalAnchor {
            sequence,
            checkpoint_digest: digest,
        };
        let mut state = self.state.clone();
        state.apply(event, epoch, next, &self.binding)?;
        let mut bytes = Vec::new();
        (frame.len() as u32).put(&mut bytes)?;
        bytes.extend_from_slice(&frame);
        digest.put(&mut bytes)?;
        self.poisoned = true;
        if self.file.0.seek(SeekFrom::End(0))? != self.end {
            return Err(Error::Binding("journal changed outside owner"));
        }
        self.file.0.write_all(&bytes)?;
        self.file.0.sync_data()?;
        self.witness.compare_and_swap(self.anchor, next)?;
        self.end += bytes.len() as u64;
        self.anchor = Some(next);
        self.state = state;
        self.poisoned = false;
        self.state
            .receipts
            .last()
            .cloned()
            .ok_or(Error::Binding("missing committed receipt"))
    }
    pub(super) fn history(&self) -> RidgeReadoutHistoryV1 {
        RidgeReadoutHistoryV1 {
            binding: self.binding.clone(),
            epoch: self.state.epoch,
            records: self.state.receipts.clone(),
        }
    }
}
