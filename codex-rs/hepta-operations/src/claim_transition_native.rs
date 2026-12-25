use crate::DurableOperationError;
use crate::MAX_DURABLE_OUTBOX_ATTEMPTS;

const REQUEST_BYTES: usize = 64;
const REPLY_BYTES: usize = 80;

#[derive(Clone, Copy)]
#[repr(u64)]
pub(super) enum Step {
    Eligibility = 1,
    Generation = 2,
    Attempts = 3,
    Counter = 4,
    Deadline = 5,
}

#[derive(Debug, PartialEq, Eq)]
pub(super) struct Reply {
    pub status: u64,
    pub value: u64,
}

#[cfg(feature = "hia-native")]
pub(super) fn decide(step: Step, fields: [u64; 5]) -> Result<Reply, DurableOperationError> {
    let source = encode(step, fields);
    let mut output = [0_u8; REPLY_BYTES];
    let written =
        codex_utils_hia_native::operations_claim_transition(&source, &mut output, &mut [])
            .map_err(|_| DurableOperationError::NativeBoundary)?;
    decode_reply(&output, written, step, fields)
}

fn encode(step: Step, fields: [u64; 5]) -> [u8; REQUEST_BYTES] {
    let words = [
        1,
        step as u64,
        fields[0],
        fields[1],
        fields[2],
        fields[3],
        fields[4],
        0,
    ];
    let mut source = [0_u8; REQUEST_BYTES];
    for (target, word) in source.chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&word.to_le_bytes());
    }
    source
}

fn decode_reply(
    output: &[u8; REPLY_BYTES],
    written: u32,
    step: Step,
    fields: [u64; 5],
) -> Result<Reply, DurableOperationError> {
    if written != REPLY_BYTES as u32 {
        return Err(DurableOperationError::NativeBoundary);
    }
    let mut words = [0_u64; 10];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(
            bytes
                .try_into()
                .map_err(|_| DurableOperationError::NativeBoundary)?,
        );
    }
    if words[0] != 1 || words[1] != step as u64 || words[4..9] != fields || words[9] != 0 {
        return Err(DurableOperationError::NativeBoundary);
    }
    let (status, value) = (words[2], words[3]);
    let valid = match step {
        Step::Eligibility => status == 0 && value <= 1,
        Step::Generation => matches!(status, 0 | 1) && value == 0,
        Step::Attempts => {
            (status == 0 && (1..=u64::from(MAX_DURABLE_OUTBOX_ATTEMPTS)).contains(&value))
                || (status == 2 && value == 0)
        }
        Step::Counter => (status == 0 && value != 0) || (status == 3 && value == 0),
        Step::Deadline => status == 0 || (status == 3 && value == 0),
    };
    if !valid {
        return Err(DurableOperationError::NativeBoundary);
    }
    Ok(Reply { status, value })
}

#[cfg(test)]
#[path = "claim_transition_native_tests.rs"]
mod tests;
