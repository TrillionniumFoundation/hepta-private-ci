use super::RestartBudgetError;

const REQUEST_BYTES: usize = 88;
const REPLY_BYTES: usize = 120;

#[derive(Clone, Copy)]
#[repr(u64)]
pub(super) enum Step {
    Claim = 1,
    Backoff = 2,
}

pub(super) struct Reply {
    pub status: u64,
    pub values: [u64; 3],
}

pub(super) fn boundary_error() -> RestartBudgetError {
    RestartBudgetError::Invalid("HIA restart calculation returned an invalid response".to_string())
}

pub(super) fn decide(step: Step, fields: [u64; 8]) -> Result<Reply, RestartBudgetError> {
    let words = [
        1,
        step as u64,
        fields[0],
        fields[1],
        fields[2],
        fields[3],
        fields[4],
        fields[5],
        fields[6],
        fields[7],
        0,
    ];
    let mut source = [0_u8; REQUEST_BYTES];
    for (target, word) in source.chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::supervisor_restart(&source, &mut output, &mut [])
        .map_err(|_| boundary_error())?;
    decode(&output, written, step, fields)
}

fn decode(
    output: &[u8; REPLY_BYTES],
    written: u32,
    step: Step,
    fields: [u64; 8],
) -> Result<Reply, RestartBudgetError> {
    if written != REPLY_BYTES as u32 {
        return Err(boundary_error());
    }
    let mut words = [0_u64; 15];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(bytes.try_into().map_err(|_| boundary_error())?);
    }
    if words[0] != 1 || words[1] != step as u64 || words[6..14] != fields || words[14] != 0 {
        return Err(boundary_error());
    }
    let status = words[2];
    let values = [words[3], words[4], words[5]];
    let valid = match step {
        Step::Claim => {
            (status == 0
                && (1..=fields[3]).contains(&values[0])
                && values[1] != 0
                && values[2] == 0)
                || (status == 1 && values[0] <= fields[3] && values[1] != 0)
                || (matches!(status, 2..=4) && values == [0; 3])
        }
        Step::Backoff => {
            (status == 0 && values[1] < 1_000_000_000 && values[2] == 0)
                || (status == 5 && values == [0; 3])
        }
    };
    if !valid {
        return Err(boundary_error());
    }
    Ok(Reply { status, values })
}

#[cfg(test)]
#[path = "restart_calculation_native_tests.rs"]
mod tests;
