use crate::AutomationError;

pub(super) const REQUEST_BYTES: usize = 64;
pub(super) const REPLY_BYTES: usize = 80;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u64)]
pub(super) enum Step {
    Baseline = 1,
    FirstAfter = 2,
    LatestNotAfter = 3,
    InitialCatchUp = 4,
}

#[cfg(feature = "hia-native")]
pub(super) fn value(step: Step, fields: [u64; 5]) -> Result<u64, AutomationError> {
    let source = encode(step, fields);
    let mut output = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::automation_interval_math(&source, &mut output, &mut [])
        .map_err(|_| AutomationError::Corrupt)?;
    decode(&output, written, step, fields)
}

pub(super) fn encode(step: Step, fields: [u64; 5]) -> [u8; REQUEST_BYTES] {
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

pub(super) fn decode(
    output: &[u8; REPLY_BYTES],
    written: u32,
    step: Step,
    fields: [u64; 5],
) -> Result<u64, AutomationError> {
    if written != REPLY_BYTES as u32 {
        return Err(AutomationError::Corrupt);
    }
    let mut words = [0_u64; 10];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(bytes.try_into().map_err(|_| AutomationError::Corrupt)?);
    }
    if words[0] != 1 || words[1] != step as u64 || words[4..9] != fields || words[9] != 0 {
        return Err(AutomationError::Corrupt);
    }
    match (words[2], words[3]) {
        (0, value) => {
            if step == Step::InitialCatchUp && value > u64::from(u16::MAX) {
                return Err(AutomationError::Corrupt);
            }
            Ok(value)
        }
        (1, 0) => Err(AutomationError::Invalid),
        (2, 0)
            if matches!(step, Step::FirstAfter | Step::LatestNotAfter)
                && fields[1] == 0
                && fields[0] <= fields[2] =>
        {
            // The original private helpers use integer division at this point.
            panic!("attempt to divide by zero")
        }
        _ => Err(AutomationError::Corrupt),
    }
}
