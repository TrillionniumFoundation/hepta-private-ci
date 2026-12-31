//! Typed admission for the existing implicit-Euler Q24 temporal trace.
//! Validation and checkpoint publication remain in the original caller.
use super::CellExecutionError;
use super::CellKernelTickV1;
use super::H;
use super::TemporalTraceCheckpointV1;
use super::TemporalTraceConfigV1;

const HEADER_BYTES: usize = 64;
const HEADER_WORDS: usize = 8;

pub(super) struct NumericTrace {
    pub(super) trace_q24: Vec<i64>,
    pub(super) prediction_error_q24: i64,
    pub(super) active_fraction_ppm: u32,
}

fn rejected() -> CellExecutionError {
    CellExecutionError::StateTransitionRejected
}

fn word(bytes: &[u8], index: usize) -> Result<u64, CellExecutionError> {
    let begin = index.checked_mul(8).ok_or_else(rejected)?;
    let end = begin.checked_add(8).ok_or_else(rejected)?;
    let raw: [u8; 8] = bytes
        .get(begin..end)
        .ok_or_else(rejected)?
        .try_into()
        .map_err(|_| rejected())?;
    Ok(u64::from_le_bytes(raw))
}

fn interval(
    config: &TemporalTraceConfigV1,
    input: &CellKernelTickV1,
    previous: Option<&TemporalTraceCheckpointV1>,
) -> Result<u64, CellExecutionError> {
    if !(1..=256).contains(&config.width)
        || !(1..=86_400_000_000).contains(&config.time_constant_micros)
        || input.drive_q24.len() != config.width
        || input.prediction_q24.len() != config.width
        || input
            .drive_q24
            .iter()
            .chain(&input.prediction_q24)
            .any(|value| !(-H..=H).contains(value))
    {
        return Err(rejected());
    }
    match previous {
        None => Ok(0),
        Some(prior) => {
            if prior.trace_q24.len() != config.width
                || prior
                    .trace_q24
                    .iter()
                    .any(|value| !(-H..=H).contains(value))
            {
                return Err(rejected());
            }
            input
                .monotonic_micros
                .checked_sub(prior.monotonic_micros)
                .filter(|value| *value != 0)
                .ok_or_else(rejected)
        }
    }
}

pub(super) fn step(
    config: &TemporalTraceConfigV1,
    input: &CellKernelTickV1,
    previous: Option<&TemporalTraceCheckpointV1>,
) -> Result<NumericTrace, CellExecutionError> {
    let dt = interval(config, input, previous)?;
    let mut source = Vec::with_capacity(HEADER_BYTES + 24 * config.width);
    for value in [
        1,
        u64::from(previous.is_some()),
        config.width as u64,
        config.time_constant_micros,
        dt,
        0,
        0,
        0,
    ] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for index in 0..config.width {
        let old = previous.map_or(0, |prior| prior.trace_q24[index]);
        source.extend_from_slice(&old.to_le_bytes());
    }
    for value in input.drive_q24.iter().chain(&input.prediction_q24) {
        source.extend_from_slice(&value.to_le_bytes());
    }
    let mut output = vec![0xa5; HEADER_BYTES + 32 * config.width];
    let written = codex_utils_hia_native::neuron_temporal_trace(&source, &mut output, &mut [])
        .map_err(|_| rejected())?;
    admit_reply(config, input, previous, &output, written)
}

fn admitted_quotient(tau: u64, dt: u64, old: i64, drive: i64, trace: i64) -> bool {
    // These products cover the complete original interval domain. This only
    // verifies the HIA reply; it never calculates or substitutes a host quotient.
    let numerator = i128::from(tau) * i128::from(old) + i128::from(dt) * i128::from(drive);
    let denominator = i128::from(tau) + i128::from(dt);
    let value = i128::from(trace);
    if numerator >= 0 {
        trace >= 0 && value * denominator <= numerator && numerator < (value + 1) * denominator
    } else {
        trace <= 0 && value * denominator >= numerator && numerator > (value - 1) * denominator
    }
}

fn admit_reply(
    config: &TemporalTraceConfigV1,
    input: &CellKernelTickV1,
    previous: Option<&TemporalTraceCheckpointV1>,
    reply: &[u8],
    written: u32,
) -> Result<NumericTrace, CellExecutionError> {
    let dt = interval(config, input, previous)?;
    let expected_length = HEADER_BYTES + 32 * config.width;
    if reply.len() != expected_length
        || usize::try_from(written).map_err(|_| rejected())? != expected_length
        || word(reply, /*index*/ 0)? != 1
        || word(reply, /*index*/ 1)? != u64::from(previous.is_some())
        || word(reply, /*index*/ 2)? != config.width as u64
        || word(reply, /*index*/ 3)? != config.time_constant_micros
        || word(reply, /*index*/ 4)? != dt
        || word(reply, /*index*/ 7)? != 0
    {
        return Err(rejected());
    }
    let mut trace_q24 = Vec::with_capacity(config.width);
    let mut error_sum = 0_u64;
    let mut positive = 0_u64;
    for index in 0..config.width {
        let old = previous.map_or(0, |prior| prior.trace_q24[index]);
        let drive = input.drive_q24[index];
        let prediction = input.prediction_q24[index];
        let trace = word(reply, HEADER_WORDS + 3 * config.width + index)? as i64;
        if word(reply, HEADER_WORDS + index)? as i64 != old
            || word(reply, HEADER_WORDS + config.width + index)? as i64 != drive
            || word(reply, HEADER_WORDS + 2 * config.width + index)? as i64 != prediction
            || !(-H..=H).contains(&trace)
            || if previous.is_some() {
                !admitted_quotient(config.time_constant_micros, dt, old, drive, trace)
            } else {
                trace != drive
            }
        {
            return Err(rejected());
        }
        error_sum = error_sum
            .checked_add((trace - prediction).unsigned_abs())
            .ok_or_else(rejected)?;
        positive += u64::from(trace > 0);
        trace_q24.push(trace);
    }
    let expected_error = error_sum / config.width as u64;
    let expected_active = positive * 1_000_000 / config.width as u64;
    let error = word(reply, /*index*/ 6)?;
    let active = word(reply, /*index*/ 5)?;
    if error != expected_error || active != expected_active {
        return Err(rejected());
    }
    Ok(NumericTrace {
        trace_q24,
        prediction_error_q24: i64::try_from(error).map_err(|_| rejected())?,
        active_fraction_ppm: u32::try_from(active).map_err(|_| rejected())?,
    })
}

#[cfg(test)]
#[path = "temporal_trace_native_tests.rs"]
mod tests;
