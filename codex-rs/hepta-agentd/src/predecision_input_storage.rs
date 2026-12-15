//! Original predecision frames with an independent acknowledgement witness.

use std::collections::BTreeMap;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::Digest32;

use super::PredecisionInputErrorV1 as E;
use super::PredecisionInputScopeV1;
use super::wire;

const MAGIC: &[u8; 8] = b"HPTPDI01";
const HEADER: usize = 40;

// Acquire ownership immediately so every constructor failure releases only its
// own lock. Cloned/inherited handles and hostile writers are outside this owner.
struct Locked(File);
impl Locked {
    fn acquire(file: File) -> Result<Self, E> {
        if !file.metadata()?.is_file() {
            return Err(E::InvalidInput);
        }
        file.try_lock().map_err(|_| E::OwnerUnavailable)?;
        Ok(Self(file))
    }
}
impl Drop for Locked {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

pub(super) struct Store {
    file: Locked,
    witness: Box<dyn AnchorWitnessStore + Send>,
    scope: PredecisionInputScopeV1,
    header: Vec<u8>,
    rows: BTreeMap<String, (wire::Record, JournalAnchor)>,
    head: Option<JournalAnchor>,
    length: u64,
    healthy: bool,
}

impl Store {
    pub(super) fn open(
        file: File,
        witness: Box<dyn AnchorWitnessStore + Send>,
        scope: PredecisionInputScopeV1,
    ) -> Result<Self, E> {
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(scope.digest()?.as_array());
        let mut file = Locked::acquire(file)?;
        if file.0.metadata()?.len() == 0 {
            if witness
                .current()
                .map_err(|_| E::OwnerUnavailable)?
                .is_some()
            {
                return Err(E::AcknowledgedHistoryMissing);
            }
            file.0.rewind()?;
            file.0.write_all(&header).map_err(|_| E::CommitUncertain)?;
            file.0.sync_all().map_err(|_| E::CommitUncertain)?;
        }
        let mut store = Self {
            file,
            witness,
            scope,
            header,
            rows: BTreeMap::new(),
            head: None,
            length: 0,
            healthy: false,
        };
        store.recover()?;
        Ok(store)
    }

    fn limit(&self) -> u64 {
        HEADER as u64
            + u64::from(self.scope.maximum_records)
                * (u64::from(self.scope.maximum_record_bytes) + 36)
    }

    fn require_healthy(&mut self) -> Result<(), E> {
        if !self.healthy {
            return Err(E::CommitUncertain);
        }
        if self.witness.current().map_err(|_| E::OwnerUnavailable)? != self.head
            || self.file.0.metadata()?.len() != self.length
        {
            self.healthy = false;
            return Err(E::CommitUncertain);
        }
        Ok(())
    }

    pub(super) fn recover(&mut self) -> Result<(), E> {
        self.healthy = false;
        let expected = self.witness.current().map_err(|_| E::OwnerUnavailable)?;
        let length = self.file.0.metadata()?.len();
        if !(HEADER as u64..=self.limit()).contains(&length) {
            return Err(E::Corrupt);
        }
        let mut bytes = vec![0; length as usize];
        self.file.0.rewind()?;
        self.file.0.read_exact(&mut bytes)?;
        if bytes[..HEADER] != self.header {
            return Err(E::ContextMismatch);
        }
        let mut rows = BTreeMap::new();
        let mut head = None;
        let mut witnessed = expected.is_none();
        let mut offset = HEADER;
        while bytes.len() - offset >= 4 {
            let size = u32::from_be_bytes(
                bytes[offset..offset + 4]
                    .try_into()
                    .map_err(|_| E::Corrupt)?,
            ) as usize;
            if !(1..=self.scope.maximum_record_bytes as usize).contains(&size) {
                return Err(E::Corrupt);
            }
            let end = offset.checked_add(size + 36).ok_or(E::Corrupt)?;
            if end > bytes.len() {
                break;
            }
            let payload = &bytes[offset + 4..end - 32];
            let next = self.anchor(head, payload)?;
            if next.checkpoint_digest.as_array() != &bytes[end - 32..end] {
                return Err(E::Corrupt);
            }
            let record = wire::decode(payload)?;
            if record.owner != self.scope.owner.as_str()
                || record.spawn_generation != self.scope.spawn_generation
                || rows.insert(record.run_id.clone(), (record, next)).is_some()
            {
                return Err(E::ContextMismatch);
            }
            witnessed |= expected == Some(next);
            head = Some(next);
            offset = end;
        }
        // Check independent acknowledged history before changing even one byte.
        if !witnessed {
            return Err(E::AcknowledgedHistoryMissing);
        }
        if offset < bytes.len() {
            self.file
                .0
                .set_len(offset as u64)
                .map_err(|_| E::CommitUncertain)?;
        }
        self.file.0.sync_all().map_err(|_| E::CommitUncertain)?;
        if let Some(next) = head
            && expected != Some(next)
        {
            self.witness
                .compare_and_swap(expected, next)
                .map_err(|_| E::CommitUncertain)?;
        }
        self.rows = rows;
        self.head = head;
        self.length = offset as u64;
        self.healthy = true;
        Ok(())
    }

    pub(super) fn read(&mut self, run: &str) -> Result<Option<(wire::Record, JournalAnchor)>, E> {
        self.require_healthy()?;
        Ok(self.rows.get(run).cloned())
    }

    pub(super) fn append(&mut self, record: wire::Record) -> Result<JournalAnchor, E> {
        self.require_healthy()?;
        if record.owner != self.scope.owner.as_str()
            || record.spawn_generation != self.scope.spawn_generation
        {
            return Err(E::ContextMismatch);
        }
        if let Some((original, anchor)) = self.rows.get(&record.run_id) {
            return if original == &record {
                Ok(*anchor)
            } else {
                Err(E::ContextMismatch)
            };
        }
        let payload = serde_json::to_vec(&record).map_err(|_| E::InvalidInput)?;
        if payload.len() > self.scope.maximum_record_bytes as usize {
            return Err(E::Capacity);
        }
        if wire::decode(&payload)? != record {
            return Err(E::Corrupt);
        }
        let next = self.anchor(self.head, &payload)?;
        if self.length + payload.len() as u64 + 36 > self.limit() {
            return Err(E::Capacity);
        }
        let mut frame = Vec::with_capacity(payload.len() + 36);
        frame.extend_from_slice(&(payload.len() as u32).to_be_bytes());
        frame.extend_from_slice(&payload);
        frame.extend_from_slice(next.checkpoint_digest.as_array());
        self.healthy = false;
        self.file.0.seek(SeekFrom::Start(self.length))?;
        self.file
            .0
            .write_all(&frame)
            .map_err(|_| E::CommitUncertain)?;
        self.file.0.sync_all().map_err(|_| E::CommitUncertain)?;
        self.witness
            .compare_and_swap(self.head, next)
            .map_err(|_| E::CommitUncertain)?;
        self.length += frame.len() as u64;
        self.head = Some(next);
        self.rows.insert(record.run_id.clone(), (record, next));
        self.healthy = true;
        Ok(next)
    }

    fn anchor(&self, prior: Option<JournalAnchor>, payload: &[u8]) -> Result<JournalAnchor, E> {
        let sequence = prior.map_or(1, |p| p.sequence + 1);
        if sequence > u64::from(self.scope.maximum_records) {
            return Err(E::Capacity);
        }
        let previous =
            prior.map_or_else(|| Digest32::of_bytes(&self.header), |p| p.checkpoint_digest);
        Ok(JournalAnchor {
            sequence,
            checkpoint_digest: Digest32::of_parts(&[
                b"hepta.agentd.predecision-frame.v1",
                previous.as_array(),
                &sequence.to_be_bytes(),
                &(payload.len() as u64).to_be_bytes(),
                payload,
            ]),
        })
    }
}
