//! Transport anchor heads to HIA and admit its complete reply before publishing state.

use codex_hepta_types::Digest32;

use super::PlannerJournalHeadV1;
use super::PlannerJournalStoreError;

const REQUEST_BYTES: usize = 208;
const REPLY_BYTES: usize = 432;
const WIRE_BYTES: usize = 48;
const WORKSPACE_BYTES: usize = 16;
const ENCODE: u64 = 0;
const DECODE: u64 = 1;
const VALIDATE: u64 = 2;
const COMPARE_AND_ADVANCE: u64 = 3;

struct Request {
    bytes: [u8; REQUEST_BYTES],
}

impl Request {
    fn new(mode: u64) -> Self {
        let mut bytes = [0; REQUEST_BYTES];
        bytes[..8].copy_from_slice(&1_u64.to_le_bytes());
        bytes[8..16].copy_from_slice(&mode.to_le_bytes());
        Self { bytes }
    }

    fn heads(
        mode: u64,
        current: PlannerJournalHeadV1,
        expected: PlannerJournalHeadV1,
        next: PlannerJournalHeadV1,
    ) -> Self {
        let mut request = Self::new(mode);
        put_head(&mut request.bytes, /*offset*/ 16, current);
        put_head(&mut request.bytes, /*offset*/ 56, expected);
        put_head(&mut request.bytes, /*offset*/ 96, next);
        request
    }
}

#[derive(Debug, Eq, PartialEq)]
struct Reply {
    head: PlannerJournalHeadV1,
    wire: [u8; WIRE_BYTES],
}

fn put_head(bytes: &mut [u8], offset: usize, head: PlannerJournalHeadV1) {
    bytes[offset..offset + 8].copy_from_slice(&head.sequence.to_le_bytes());
    bytes[offset + 8..offset + 40].copy_from_slice(head.entry_digest.as_array());
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, PlannerJournalStoreError> {
    let raw = bytes
        .get(offset..offset + 8)
        .and_then(|raw| raw.try_into().ok())
        .ok_or(PlannerJournalStoreError::NativeBoundary)?;
    Ok(u64::from_le_bytes(raw))
}

fn head(bytes: &[u8], offset: usize) -> Result<PlannerJournalHeadV1, PlannerJournalStoreError> {
    let digest = bytes
        .get(offset + 8..offset + 40)
        .and_then(|raw| raw.try_into().ok())
        .ok_or(PlannerJournalStoreError::NativeBoundary)?;
    Ok(PlannerJournalHeadV1 {
        sequence: word(bytes, offset)?,
        entry_digest: Digest32::from_array(digest),
    })
}

fn zero(bytes: &[u8]) -> bool {
    bytes.iter().all(|byte| *byte == 0)
}

fn admit(
    request: &Request,
    output: &[u8; REPLY_BYTES],
    workspace: &[u8; WORKSPACE_BYTES],
    written: u32,
) -> Result<Reply, PlannerJournalStoreError> {
    let mode = word(&request.bytes, /*offset*/ 8)?;
    let status = word(output, /*offset*/ 16)?;
    if written as usize != REPLY_BYTES
        || word(output, /*offset*/ 0)? != 1
        || word(output, /*offset*/ 8)? != mode
        || !zero(workspace)
        || !zero(&output[216..224])
        || output[224..] != request.bytes
        || mode > COMPARE_AND_ADVANCE
        || status > 3
    {
        return Err(PlannerJournalStoreError::NativeBoundary);
    }
    let current = head(&request.bytes, /*offset*/ 16)?;
    let expected = head(&request.bytes, /*offset*/ 56)?;
    let next = head(&request.bytes, /*offset*/ 96)?;
    let advances = next.sequence > current.sequence || next == current;
    let canonical_wire = word(&request.bytes, /*offset*/ 136)? == WIRE_BYTES as u64
        && &request.bytes[160..168] == b"HCPANC01"
        && zero(&request.bytes[168..176]) == zero(&request.bytes[176..208]);
    // Check the returned decision against its inputs; an inconsistent decision
    // is rejected, and this boundary never substitutes a host-computed result.
    let allowed_status = match (mode, status) {
        (ENCODE, 0) => true,
        (DECODE, 0) => canonical_wire,
        (DECODE, 1) => !canonical_wire,
        (VALIDATE, 0) => advances,
        (VALIDATE, 2) => !advances,
        (COMPARE_AND_ADVANCE, 0) => current == expected && advances,
        (COMPARE_AND_ADVANCE, 2) => current == expected && !advances,
        (COMPARE_AND_ADVANCE, 3) => current != expected,
        _ => false,
    };
    let publishes = mode == COMPARE_AND_ADVANCE && status == 0;
    let state_present = status != 1;
    let wire_present = mode == ENCODE && status == 0;
    if !allowed_status
        || word(output, /*offset*/ 24)? != u64::from(publishes)
        || word(output, /*offset*/ 32)? != u64::from(state_present)
        || word(output, /*offset*/ 160)? != if wire_present { WIRE_BYTES as u64 } else { 0 }
        || (!wire_present && !zero(&output[168..216]))
        || (wire_present
            && (&output[168..176] != b"HCPANC01"
                || output[176..184] != current.sequence.to_be_bytes()
                || &output[184..216] != current.entry_digest.as_array()))
    {
        return Err(PlannerJournalStoreError::NativeBoundary);
    }
    let returned = head(output, /*offset*/ 40)?;
    let admitted_state = if publishes {
        returned == next
    } else if mode == DECODE && status == 0 {
        request.bytes[168..176] == returned.sequence.to_be_bytes()
            && &request.bytes[176..208] == returned.entry_digest.as_array()
    } else if state_present {
        returned == current
    } else {
        zero(&output[40..80])
    };
    let admitted_error = match status {
        0 | 1 => zero(&output[80..160]),
        2 => head(output, /*offset*/ 80)? == current && head(output, /*offset*/ 120)? == next,
        3 => head(output, /*offset*/ 80)? == expected && head(output, /*offset*/ 120)? == current,
        _ => false,
    };
    if !admitted_state || !admitted_error {
        return Err(PlannerJournalStoreError::NativeBoundary);
    }
    match status {
        0 => {
            let mut wire = [0; WIRE_BYTES];
            wire.copy_from_slice(&output[168..216]);
            Ok(Reply {
                head: returned,
                wire,
            })
        }
        1 => Err(PlannerJournalStoreError::CorruptAnchor),
        2 => Err(PlannerJournalStoreError::AnchorRegression {
            current,
            proposed: next,
        }),
        3 => Err(PlannerJournalStoreError::Conflict {
            expected,
            actual: current,
        }),
        _ => Err(PlannerJournalStoreError::NativeBoundary),
    }
}

fn invoke(request: &Request) -> Result<Reply, PlannerJournalStoreError> {
    let mut output = [0xa5; REPLY_BYTES];
    let mut workspace = [0; WORKSPACE_BYTES];
    let written =
        codex_utils_hia_native::control_journal_anchor(&request.bytes, &mut output, &mut workspace)
            .map_err(|_| PlannerJournalStoreError::NativeBoundary)?;
    admit(request, &output, &workspace, written)
}

pub(super) fn encode(
    head: PlannerJournalHeadV1,
) -> Result<[u8; WIRE_BYTES], PlannerJournalStoreError> {
    let request = Request::heads(
        ENCODE,
        head,
        PlannerJournalHeadV1::empty(),
        PlannerJournalHeadV1::empty(),
    );
    Ok(invoke(&request)?.wire)
}

pub(super) fn decode(bytes: &[u8]) -> Result<PlannerJournalHeadV1, PlannerJournalStoreError> {
    let mut request = Request::new(DECODE);
    let length = u64::try_from(bytes.len()).map_err(|_| PlannerJournalStoreError::CorruptAnchor)?;
    request.bytes[136..144].copy_from_slice(&length.to_le_bytes());
    if bytes.len() == WIRE_BYTES {
        request.bytes[160..208].copy_from_slice(bytes);
    }
    Ok(invoke(&request)?.head)
}

pub(super) fn validate(
    current: PlannerJournalHeadV1,
    proposed: PlannerJournalHeadV1,
) -> Result<(), PlannerJournalStoreError> {
    let request = Request::heads(VALIDATE, current, PlannerJournalHeadV1::empty(), proposed);
    invoke(&request)?;
    Ok(())
}

pub(super) fn compare_and_advance(
    current: PlannerJournalHeadV1,
    expected: PlannerJournalHeadV1,
    next: PlannerJournalHeadV1,
) -> Result<PlannerJournalHeadV1, PlannerJournalStoreError> {
    let request = Request::heads(COMPARE_AND_ADVANCE, current, expected, next);
    Ok(invoke(&request)?.head)
}

pub(super) fn validate_committed_head(
    expected: PlannerJournalHeadV1,
    committed: PlannerJournalHeadV1,
) -> Result<(), PlannerJournalStoreError> {
    match compare_and_advance(committed, expected, committed) {
        Ok(_) => Ok(()),
        Err(PlannerJournalStoreError::Conflict { expected, actual }) => {
            Err(PlannerJournalStoreError::ForkDetected {
                anchor: expected,
                journal: actual,
            })
        }
        Err(error) => Err(error),
    }
}

#[cfg(test)]
#[path = "journal_anchor_native_tests.rs"]
mod tests;
