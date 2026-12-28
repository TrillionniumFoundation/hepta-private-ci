//! Little-endian typed transport and strict admission of HIA-owned preimages.
//!
//! This module does not construct canonical bytes. The inverse reader rejects
//! a reply whose fields differ from the supplied typed transport; only HIA's
//! admitted output reaches the existing standard hash implementation.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CalibratedError;

#[path = "calibrated_encoding_admission.rs"]
mod admission;

pub(super) const ITEMS_PER_CHUNK: usize = 1024;
const ID_BYTES: usize = 128;
const REPLY_HEADER: usize = 64;
const SENTINEL: u8 = 0xa5;

pub(super) struct Frame {
    bytes: Vec<u8>,
}

impl Frame {
    pub(super) fn new(operation: u64, total: u32, cursor: u32) -> Self {
        let mut frame = Self { bytes: Vec::new() };
        frame.words(&[1, operation, u64::from(total), u64::from(cursor)]);
        frame
    }

    pub(super) fn words(&mut self, values: &[u64]) {
        for value in values {
            self.bytes.extend_from_slice(&value.to_le_bytes());
        }
    }

    pub(super) fn digests(&mut self, values: &[Digest32]) {
        for value in values {
            self.bytes.extend_from_slice(value.as_array());
        }
    }

    pub(super) fn identifier(&mut self, value: Option<&StableId>) {
        let raw = value.map_or(&[][..], |id| id.as_str().as_bytes());
        assert!(raw.len() <= ID_BYTES, "StableId exceeds its original bound");
        let length = u64::try_from(raw.len())
            .unwrap_or_else(|_| panic!("bounded Intuition identifier length"));
        self.words(&[length]);
        self.bytes.extend_from_slice(raw);
        self.bytes.resize(self.bytes.len() + ID_BYTES - raw.len(), 0);
    }

    pub(super) fn encode(self) -> Vec<u8> {
        let capacity = self
            .bytes
            .len()
            .checked_mul(2)
            .and_then(|value| value.checked_add(1024))
            .unwrap_or_else(|| panic!("bounded Intuition reply capacity"));
        let mut reply = vec![SENTINEL; capacity];
        let written = codex_utils_hia_native::intuition_encoding(
            &self.bytes,
            &mut reply,
            &mut [],
        )
        .unwrap_or_else(|error| panic!("HIA Intuition encoding ABI failed: {error}"));
        admit_reply(&self.bytes, written, &reply)
            .unwrap_or_else(|| panic!("HIA Intuition encoding reply differs"))
            .to_vec()
    }
}

pub(super) fn count(value: usize) -> Result<u32, CalibratedError> {
    u32::try_from(value).map_err(|_| CalibratedError::Arithmetic)
}

fn word(source: &[u8], offset: usize) -> Option<u64> {
    let end = offset.checked_add(8)?;
    Some(u64::from_le_bytes(source.get(offset..end)?.try_into().ok()?))
}

fn admit_reply<'a>(source: &[u8], written: u32, reply: &'a [u8]) -> Option<&'a [u8]> {
    let written = usize::try_from(written).ok()?;
    let payload_start = REPLY_HEADER.checked_add(source.len())?;
    if source.len() < 32
        || source.len() > 147_488
        || reply.len() > 1_048_576
        || written < payload_start
        || written > reply.len()
    {
        return None;
    }
    let operation = word(source, 8)?;
    let total = word(source, 16)?;
    let cursor = word(source, 24)?;
    if word(source, 0)? != 1
        || operation > 8
        || total > u64::from(u32::MAX)
        || cursor > total
    {
        return None;
    }
    let coordinates_match = match operation {
        0..=2 => (1..=128).contains(&total) && cursor == 0,
        3 | 8 => cursor == 0,
        4 => true,
        5 => cursor == total,
        6 | 7 => total == 0 && cursor == 0,
        _ => false,
    };
    if !coordinates_match {
        return None;
    }
    let next = if operation == 4 {
        let rows = source.len().checked_sub(32)?.checked_div(144)?;
        cursor.checked_add(u64::try_from(rows).ok()?)?
    } else {
        cursor
    };
    let expected = [
        1,
        operation,
        u64::try_from(source.len()).ok()?,
        u64::try_from(written.checked_sub(payload_start)?).ok()?,
        total,
        cursor,
        next,
        0,
    ];
    if expected
        .iter()
        .enumerate()
        .any(|(index, value)| word(reply, index * 8) != Some(*value))
        || reply.get(REPLY_HEADER..payload_start)? != source
        || reply.get(written..)?.iter().any(|byte| *byte != SENTINEL)
    {
        return None;
    }
    let payload = reply.get(payload_start..written)?;
    admission::matches(source, payload)?;
    Some(payload)
}

#[cfg(test)]
#[path = "calibrated_encoding_reply_tests.rs"]
mod tests;
