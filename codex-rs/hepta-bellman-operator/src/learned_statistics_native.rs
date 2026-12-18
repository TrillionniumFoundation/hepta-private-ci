//! Borrowed statistics frames for the existing tabular learner.
//! A complete reply is validated before any accumulator field is changed.

use codex_hepta_types::FixedQ32;

use super::CellAccumulator;
use super::LearnedOperatorError;
use super::MAX_QUALIFIED_SAMPLES;

const UPDATE: u64 = 0;
const MEAN: u64 = 1;
const INPUT_BYTES: usize = 72;
const OUTPUT_BYTES: usize = 64;
const WORKSPACE_BYTES: usize = 64;

#[derive(Debug, Eq, PartialEq)]
struct Reply {
    count: usize,
    sum: i128,
    minimum: FixedQ32,
    maximum: FixedQ32,
    mean: FixedQ32,
}

pub(super) fn push(
    group: &mut CellAccumulator,
    target: FixedQ32,
) -> Result<(), LearnedOperatorError> {
    let reply = invoke(group, UPDATE, target)?;
    group.count = reply.count;
    group.sum = reply.sum;
    group.minimum = Some(reply.minimum);
    group.maximum = Some(reply.maximum);
    Ok(())
}

pub(super) fn mean(group: &CellAccumulator) -> Result<FixedQ32, LearnedOperatorError> {
    Ok(invoke(group, MEAN, FixedQ32::ZERO)?.mean)
}

fn invoke(
    group: &CellAccumulator,
    operation: u64,
    target: FixedQ32,
) -> Result<Reply, LearnedOperatorError> {
    let source = encode(group, operation, target)?;
    let mut output = [0xa5_u8; OUTPUT_BYTES];
    let mut workspace = [0_u8; WORKSPACE_BYTES];
    let written = codex_utils_hia_native::tabular_statistics(
        &source,
        &mut output,
        &mut workspace,
    )
    .map_err(|_| LearnedOperatorError::Arithmetic)?;
    if written as usize != OUTPUT_BYTES {
        return Err(LearnedOperatorError::Arithmetic);
    }
    decode(&output, group, operation, target)
}

fn encode(
    group: &CellAccumulator,
    operation: u64,
    target: FixedQ32,
) -> Result<[u8; INPUT_BYTES], LearnedOperatorError> {
    if group.count > MAX_QUALIFIED_SAMPLES
        || (operation == UPDATE && group.count == MAX_QUALIFIED_SAMPLES)
        || (operation == MEAN && (group.count == 0 || target != FixedQ32::ZERO))
        || !matches!(operation, UPDATE | MEAN)
    {
        return Err(LearnedOperatorError::Arithmetic);
    }
    let (minimum, maximum) = match (group.count, group.minimum, group.maximum) {
        (0, None, None) if group.sum == 0 => (FixedQ32::ZERO, FixedQ32::ZERO),
        (1.., Some(minimum), Some(maximum)) if minimum <= maximum => (minimum, maximum),
        _ => return Err(LearnedOperatorError::Arithmetic),
    };
    let count = i128::try_from(group.count).map_err(|_| LearnedOperatorError::Arithmetic)?;
    if group.sum < i128::from(minimum.raw()) * count
        || group.sum > i128::from(maximum.raw()) * count
    {
        return Err(LearnedOperatorError::Arithmetic);
    }
    let mut source = [0_u8; INPUT_BYTES];
    source[0..8].copy_from_slice(&1_u64.to_le_bytes());
    source[8..16].copy_from_slice(&operation.to_le_bytes());
    source[16..24].copy_from_slice(
        &u64::try_from(group.count)
            .map_err(|_| LearnedOperatorError::Arithmetic)?
            .to_le_bytes(),
    );
    source[24..40].copy_from_slice(&group.sum.to_le_bytes());
    source[40..48].copy_from_slice(&minimum.raw().to_le_bytes());
    source[48..56].copy_from_slice(&maximum.raw().to_le_bytes());
    source[56..64].copy_from_slice(&target.raw().to_le_bytes());
    Ok(source)
}

fn decode(
    output: &[u8],
    group: &CellAccumulator,
    operation: u64,
    target: FixedQ32,
) -> Result<Reply, LearnedOperatorError> {
    if output.len() != OUTPUT_BYTES {
        return Err(LearnedOperatorError::Arithmetic);
    }
    let word = |offset: usize| {
        let mut bytes = [0_u8; 8];
        bytes.copy_from_slice(&output[offset..offset + 8]);
        u64::from_le_bytes(bytes)
    };
    let signed = |offset: usize| {
        let mut bytes = [0_u8; 8];
        bytes.copy_from_slice(&output[offset..offset + 8]);
        i64::from_le_bytes(bytes)
    };
    let count = word(8);
    if word(0) != 1 || word(56) != 0 || count == 0 || count > MAX_QUALIFIED_SAMPLES as u64 {
        return Err(LearnedOperatorError::Arithmetic);
    }
    let mut sum = [0_u8; 16];
    sum.copy_from_slice(&output[16..32]);
    let reply = Reply {
        count: usize::try_from(count).map_err(|_| LearnedOperatorError::Arithmetic)?,
        sum: i128::from_le_bytes(sum),
        minimum: FixedQ32::from_raw(signed(32)),
        maximum: FixedQ32::from_raw(signed(40)),
        mean: FixedQ32::from_raw(signed(48)),
    };
    if reply.minimum > reply.maximum
        || reply.sum < i128::from(reply.minimum.raw()) * i128::from(count)
        || reply.sum > i128::from(reply.maximum.raw()) * i128::from(count)
    {
        return Err(LearnedOperatorError::Arithmetic);
    }
    match operation {
        UPDATE => {
            let expected_count = group
                .count
                .checked_add(1)
                .ok_or(LearnedOperatorError::Arithmetic)?;
            if reply.count != expected_count
                || reply.mean != FixedQ32::ZERO
                || target < reply.minimum
                || target > reply.maximum
                || group.minimum.is_some_and(|minimum| reply.minimum > minimum)
                || group.maximum.is_some_and(|maximum| reply.maximum < maximum)
            {
                return Err(LearnedOperatorError::Arithmetic);
            }
        }
        MEAN => {
            if reply.count != group.count
                || reply.sum != group.sum
                || Some(reply.minimum) != group.minimum
                || Some(reply.maximum) != group.maximum
                || reply.mean < reply.minimum
                || reply.mean > reply.maximum
                || target != FixedQ32::ZERO
            {
                return Err(LearnedOperatorError::Arithmetic);
            }
        }
        _ => return Err(LearnedOperatorError::Arithmetic),
    }
    Ok(reply)
}

#[cfg(test)]
#[path = "learned_statistics_native_tests.rs"]
mod tests;
