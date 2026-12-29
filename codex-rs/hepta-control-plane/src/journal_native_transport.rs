use codex_hepta_types::Digest32;

use super::super::PlannerJournalEntryV1;
use super::super::PlannerJournalHeadV1;
use super::super::PlannerJournalKindV1;

pub(super) const REQUEST: usize = 160;
pub(super) const REPLY: usize = 320;
pub(super) const RECORD: usize = 144;
pub(super) const WORKSPACE: usize = 608;
pub(super) const MAX_RECORDS: usize = 4096;
const MAX_WIRE: usize = 12 + MAX_RECORDS * 137;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Mode {
    Reopen = 0,
    Append = 1,
    Export = 2,
    Query = 3,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) enum Fault {
    Frame,
    Metadata,
    Entry,
    Workspace,
}

pub(super) struct Request {
    pub(super) bytes: Vec<u8>,
    pub(super) mode: Mode,
    pub(super) records: usize,
    pub(super) capacity: usize,
}

pub(super) fn zeroed(length: usize) -> Vec<u8> {
    let mut bytes = Vec::new();
    if let Err(error) = bytes.try_reserve_exact(length) {
        panic!("Control Journal native allocation failed: {error:?}");
    }
    bytes.resize(length, /*value*/ 0);
    bytes
}

impl Request {
    fn raw(entries: &[PlannerJournalEntryV1], mode: Mode) -> Self {
        assert!(
            entries.len() <= MAX_RECORDS,
            "sealed journal exceeds its original bound"
        );
        let mut bytes = zeroed(REQUEST + entries.len() * RECORD);
        put_word(&mut bytes, 0, 1);
        put_word(&mut bytes, 8, mode as u64);
        put_word(&mut bytes, 16, entries.len() as u64);
        put_word(&mut bytes, 24, (entries.len() * RECORD) as u64);
        for (index, entry) in entries.iter().enumerate() {
            let offset = REQUEST + index * RECORD;
            put_word(&mut bytes, offset, entry.sequence);
            put_word(&mut bytes, offset + 8, u64::from(entry.kind.tag()));
            for (field, digest) in [
                entry.identity_digest,
                entry.payload_digest,
                entry.predecessor_entry_digest,
                entry.entry_digest,
            ]
            .into_iter()
            .enumerate()
            {
                bytes[offset + 16 + field * 32..offset + 48 + field * 32]
                    .copy_from_slice(digest.as_array());
            }
        }
        let capacity = match mode {
            Mode::Append => REPLY + RECORD,
            Mode::Export => REPLY + 12 + entries.len() * 137,
            Mode::Query => REPLY,
            Mode::Reopen => unreachable!("reopen owns a distinct wire request"),
        };
        Self {
            bytes,
            mode,
            records: entries.len(),
            capacity,
        }
    }

    pub(super) fn append(
        entries: &[PlannerJournalEntryV1],
        kind: PlannerJournalKindV1,
        identity: Digest32,
        payload: Digest32,
    ) -> Self {
        let mut request = Self::raw(entries, Mode::Append);
        put_word(&mut request.bytes, 32, u64::from(kind.tag()));
        request.bytes[40..72].copy_from_slice(identity.as_array());
        request.bytes[72..104].copy_from_slice(payload.as_array());
        request
    }

    pub(super) fn query(entries: &[PlannerJournalEntryV1], head: PlannerJournalHeadV1) -> Self {
        let mut request = Self::raw(entries, Mode::Query);
        put_word(&mut request.bytes, 104, head.sequence);
        request.bytes[112..144].copy_from_slice(head.entry_digest.as_array());
        request
    }

    pub(super) fn export(entries: &[PlannerJournalEntryV1]) -> Self {
        Self::raw(entries, Mode::Export)
    }

    pub(super) fn reopen(original: &[u8]) -> Self {
        let copied = original.len().min(MAX_WIRE);
        let mut bytes = zeroed(REQUEST + copied);
        put_word(&mut bytes, 0, 1);
        put_word(&mut bytes, 8, Mode::Reopen as u64);
        put_word(&mut bytes, 16, original.len() as u64);
        put_word(&mut bytes, 24, copied as u64);
        bytes[REQUEST..].copy_from_slice(&original[..copied]);
        // Only reserve a bounded output extent. HIA determines every domain error.
        let records = original.get(8..12).map_or(0, |raw| {
            let mut count = [0; 4];
            count.copy_from_slice(raw);
            let count = u32::from_be_bytes(count) as usize;
            if count <= MAX_RECORDS { count } else { 0 }
        });
        Self {
            bytes,
            mode: Mode::Reopen,
            records,
            capacity: REPLY + records * RECORD,
        }
    }
}

pub(super) fn put_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

pub(super) fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(raw)
}

pub(super) fn digest(bytes: &[u8], offset: usize) -> Digest32 {
    let mut raw = [0; 32];
    raw.copy_from_slice(&bytes[offset..offset + 32]);
    Digest32::from_array(raw)
}

pub(super) fn entry(raw: &[u8]) -> Result<PlannerJournalEntryV1, Fault> {
    if raw.len() != RECORD || word(raw, 8) > 3 {
        return Err(Fault::Entry);
    }
    let kind = match word(raw, 8) {
        0 => PlannerJournalKindV1::Snapshot,
        1 => PlannerJournalKindV1::Decision,
        2 => PlannerJournalKindV1::SelectedPlan,
        3 => PlannerJournalKindV1::Revocation,
        _ => return Err(Fault::Entry),
    };
    Ok(PlannerJournalEntryV1 {
        sequence: word(raw, 0),
        kind,
        identity_digest: digest(raw, 16),
        payload_digest: digest(raw, 48),
        predecessor_entry_digest: digest(raw, 80),
        entry_digest: digest(raw, 112),
    })
}
