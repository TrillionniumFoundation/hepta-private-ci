//! Bounded data retention for the original Circuit task adapter. This journal
//! grants no execution or learning authority. Original AutomationStore and Cell
//! owners still decide whether retained data matches an admitted operation.
//!
//! Reservation-bearing journal wire format V2 rejects the unpublished V1
//! journal and its witness. Opening never migrates old data or invents future
//! result allowances. Public source-profile and Rust API versions are unchanged.

use std::collections::BTreeMap;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;

use crate::CircuitTaskErrorV1 as Error;

const MAGIC: &[u8; 8] = b"HEPTCTD2";
const HEADER: usize = 40;
const MAX_FRAME: usize = 1_048_576;
const MAX_FILE: u64 = 32 * 1024 * 1024;
const MAX_ENTRIES: usize = 4096;

#[derive(Clone, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct Entry {
    key: String,
    value: Value,
    /// Maximum serialized body bytes for future entries. The current frame
    /// atomically retains this plan; replay never re-creates consumed promises.
    future: BTreeMap<String, usize>,
}

pub(crate) struct TaskDataJournal {
    file: File,
    witness: FileAnchorWitnessStore,
    head: Option<JournalAnchor>,
    entries: BTreeMap<String, Entry>,
    reserved: BTreeMap<String, usize>,
    chain: Digest32,
    length: u64,
    fenced: bool,
}

impl TaskDataJournal {
    /// The embedding owns the file and its directory durability. A partial or
    /// invalid tail is retained and rejected; opening never repairs or erases it.
    /// The witness file must be in the embedding's independent rollback domain.
    pub(super) fn open(
        mut file: File,
        witness: File,
        scope: Digest32,
        generation: Generation,
    ) -> Result<Self, Error> {
        if scope.is_zero() || !file.metadata().map_err(|_| Error::Unavailable)?.is_file() {
            return Err(Error::InvalidBinding);
        }
        file.try_lock().map_err(|_| Error::Unavailable)?;
        let metadata = file.metadata().map_err(|_| Error::Unavailable)?;
        if metadata.len() > MAX_FILE {
            return Err(Error::InvalidBinding);
        }
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(scope.as_array());
        let mut witness = FileAnchorWitnessStore::open(
            witness,
            JournalScope {
                scope_digest: scope,
                objective_digest: Digest32::of_bytes(b"hepta.circuit.task-data-retention.v2"),
            },
            generation,
            MAX_ENTRIES,
        )
        .map_err(|_| Error::ReconciliationRequired)?;
        let expected = witness
            .current()
            .map_err(|_| Error::ReconciliationRequired)?;
        if file.metadata().map_err(|_| Error::Unavailable)?.len() != metadata.len() {
            return Err(Error::InvalidBinding);
        }
        file.seek(SeekFrom::Start(0))
            .map_err(|_| Error::Unavailable)?;
        if metadata.len() == 0 {
            if expected.is_some() {
                return Err(Error::ReconciliationRequired);
            }
            file.write_all(&header)
                .map_err(|_| Error::CommitUncertain)?;
            file.sync_all().map_err(|_| Error::CommitUncertain)?;
        }
        file.seek(SeekFrom::Start(0))
            .map_err(|_| Error::Unavailable)?;
        let mut bytes = Vec::new();
        (&mut file)
            .take(MAX_FILE + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| Error::Unavailable)?;
        if bytes.len() as u64 > MAX_FILE || !bytes.starts_with(&header) {
            return Err(Error::InvalidBinding);
        }
        let mut entries = BTreeMap::new();
        let mut reserved = BTreeMap::new();
        let mut chain = Digest32::of_bytes(&header);
        let mut head = None;
        let mut witnessed = expected.is_none();
        let mut offset = HEADER;
        while offset < bytes.len() {
            let size_bytes = bytes
                .get(offset..offset + 4)
                .ok_or(Error::ReconciliationRequired)?;
            let size = u32::from_be_bytes(
                size_bytes
                    .try_into()
                    .map_err(|_| Error::ReconciliationRequired)?,
            ) as usize;
            if size > MAX_FRAME || entries.len() >= MAX_ENTRIES {
                return Err(Error::InvalidBinding);
            }
            let body_end = offset + 4 + size;
            let body = bytes
                .get(offset + 4..body_end)
                .ok_or(Error::ReconciliationRequired)?;
            let digest = bytes
                .get(body_end..body_end + 32)
                .ok_or(Error::ReconciliationRequired)?;
            let frame_checksum = frame_digest(chain, body);
            if digest != frame_checksum.as_array() {
                return Err(Error::ReconciliationRequired);
            }
            let entry: Entry = serde_json::from_slice(body).map_err(|_| Error::InvalidBinding)?;
            if entries.contains_key(&entry.key) {
                return Err(Error::InvalidBinding);
            }
            reserved =
                reservations_after(&entries, &reserved, &entry, size, (body_end + 32) as u64)?;
            entries.insert(entry.key.clone(), entry);
            chain = frame_checksum;
            head = Some(JournalAnchor {
                sequence: entries.len() as u64,
                checkpoint_digest: chain,
            });
            if expected == head {
                witnessed = true;
            }
            offset = body_end + 32;
        }
        if !witnessed {
            return Err(Error::ReconciliationRequired);
        }
        file.sync_data().map_err(|_| Error::CommitUncertain)?;
        if let Some(next) = head
            && expected != head
        {
            witness
                .compare_and_swap(expected, next)
                .map_err(|_| Error::CommitUncertain)?;
        }
        file.seek(SeekFrom::End(0))
            .map_err(|_| Error::Unavailable)?;
        Ok(Self {
            file,
            witness,
            head,
            entries,
            reserved,
            chain,
            length: bytes.len() as u64,
            fenced: false,
        })
    }

    pub(crate) fn get(&self, key: &str) -> Result<Option<&Value>, Error> {
        if self.fenced {
            return Err(Error::ReconciliationRequired);
        }
        Ok(self.entries.get(key).map(|entry| &entry.value))
    }

    pub(crate) fn require_retained_or_reserved(
        &self,
        key: &str,
        minimum_body_bytes: usize,
    ) -> Result<(), Error> {
        if self.get(key)?.is_some()
            || self
                .reserved
                .get(key)
                .is_some_and(|size| *size >= minimum_body_bytes)
        {
            Ok(())
        } else {
            Err(Error::ReconciliationRequired)
        }
    }

    pub(crate) fn retain(&mut self, key: String, value: Value) -> Result<(), Error> {
        self.retain_reserving(key, value, BTreeMap::new())
    }

    /// Future frame space is a logical journal reservation, not an execution
    /// grant or a promise of physical free disk. It survives exact cold replay.
    pub(crate) fn retain_reserving(
        &mut self,
        key: String,
        value: Value,
        future: BTreeMap<String, usize>,
    ) -> Result<(), Error> {
        self.get(&key)?;
        let entry = Entry { key, value, future };
        if let Some(original) = self.entries.get(&entry.key) {
            return if original == &entry {
                Ok(())
            } else {
                Err(Error::InvalidBinding)
            };
        }
        let body = serde_json::to_vec(&entry).map_err(|_| Error::InvalidBinding)?;
        let length = self
            .length
            .checked_add(body.len() as u64)
            .and_then(|length| length.checked_add(36))
            .ok_or(Error::InvalidBinding)?;
        let reserved =
            reservations_after(&self.entries, &self.reserved, &entry, body.len(), length)?;
        let chain = frame_digest(self.chain, &body);
        let mut frame = (body.len() as u32).to_be_bytes().to_vec();
        frame.extend_from_slice(&body);
        frame.extend_from_slice(chain.as_array());
        // A failed write or sync may have persisted some or all bytes. Keep the
        // owner fenced; a caller must reopen and observe before any continuation.
        self.fenced = true;
        if self.file.metadata().map_err(|_| Error::Unavailable)?.len() != self.length {
            return Err(Error::ReconciliationRequired);
        }
        self.file
            .seek(SeekFrom::End(0))
            .map_err(|_| Error::Unavailable)?;
        self.file
            .write_all(&frame)
            .map_err(|_| Error::CommitUncertain)?;
        self.file.sync_data().map_err(|_| Error::CommitUncertain)?;
        let head = JournalAnchor {
            sequence: self.entries.len() as u64 + 1,
            checkpoint_digest: chain,
        };
        self.witness
            .compare_and_swap(self.head, head)
            .map_err(|_| Error::CommitUncertain)?;
        self.entries.insert(entry.key.clone(), entry);
        self.reserved = reserved;
        self.chain = chain;
        self.head = Some(head);
        self.length = length;
        self.fenced = false;
        Ok(())
    }
}

fn reservations_after(
    entries: &BTreeMap<String, Entry>,
    pending: &BTreeMap<String, usize>,
    entry: &Entry,
    body_bytes: usize,
    next_length: u64,
) -> Result<BTreeMap<String, usize>, Error> {
    if entry.key.is_empty()
        || entry.key.len() > 256
        || body_bytes > MAX_FRAME
        || entry.future.len() > 2
    {
        return Err(Error::InvalidBinding);
    }
    let mut reserved = pending.clone();
    if let Some(maximum) = reserved.remove(&entry.key)
        && body_bytes > maximum
    {
        return Err(Error::InvalidBinding);
    }
    for (key, maximum) in &entry.future {
        if key.is_empty()
            || key.len() > 256
            || key == &entry.key
            || entries.contains_key(key)
            || !(1..=MAX_FRAME).contains(maximum)
            || reserved.insert(key.clone(), *maximum).is_some()
        {
            return Err(Error::InvalidBinding);
        }
    }
    let promised = reserved
        .values()
        .try_fold(0_u64, |total, size| {
            total.checked_add(*size as u64)?.checked_add(36)
        })
        .ok_or(Error::InvalidBinding)?;
    let slots = entries
        .len()
        .checked_add(1)
        .and_then(|slots| slots.checked_add(reserved.len()))
        .ok_or(Error::InvalidBinding)?;
    if slots > MAX_ENTRIES
        || next_length
            .checked_add(promised)
            .ok_or(Error::InvalidBinding)?
            > MAX_FILE
    {
        return Err(Error::InvalidBinding);
    }
    Ok(reserved)
}

impl Drop for TaskDataJournal {
    fn drop(&mut self) {
        let _ = self.file.unlock();
    }
}

fn frame_digest(previous: Digest32, body: &[u8]) -> Digest32 {
    let mut bytes = b"hepta.circuit.task-data-frame.v2\0".to_vec();
    bytes.extend_from_slice(previous.as_array());
    bytes.extend_from_slice(&(body.len() as u32).to_be_bytes());
    bytes.extend_from_slice(body);
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "circuit_task_data_journal_tests.rs"]
mod tests;
