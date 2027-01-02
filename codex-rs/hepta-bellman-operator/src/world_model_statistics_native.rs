//! World-model accumulation through the existing HIA signed statistics kernel.
//! Native refusal or an incomplete reply leaves the caller-owned state unchanged.

use codex_hepta_types::FixedQ32;

use super::MAX_QUALIFIED_SAMPLES;
use super::WorldModelError;

const INPUT_BYTES: usize = 72;
const OUTPUT_BYTES: usize = 64;

#[derive(Clone, Copy)]
enum Operation {
    Append,
    Mean,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Statistics {
    count: u32,
    sum: i128,
    minimum: FixedQ32,
    maximum: FixedQ32,
}

struct Reply {
    state: Statistics,
    mean: FixedQ32,
}

impl Default for Statistics {
    fn default() -> Self {
        Self {
            count: 0,
            sum: 0,
            minimum: FixedQ32::ZERO,
            maximum: FixedQ32::ZERO,
        }
    }
}

impl Statistics {
    pub(super) fn push(&mut self, outcome: FixedQ32) -> Result<u32, WorldModelError> {
        let reply = self.invoke(Operation::Append, outcome)?;
        *self = reply.state;
        Ok(self.count)
    }

    pub(super) fn mean(&self) -> Result<FixedQ32, WorldModelError> {
        Ok(self.invoke(Operation::Mean, FixedQ32::ZERO)?.mean)
    }

    fn invoke(&self, operation: Operation, outcome: FixedQ32) -> Result<Reply, WorldModelError> {
        let source = self.encode(operation, outcome)?;
        let mut output = [0xa5_u8; OUTPUT_BYTES];
        let mut workspace = [0_u8; OUTPUT_BYTES];
        let written =
            codex_utils_hia_native::tabular_statistics(&source, &mut output, &mut workspace)
                .map_err(|_| WorldModelError::Arithmetic)?;
        if written as usize != OUTPUT_BYTES {
            return Err(WorldModelError::Arithmetic);
        }
        self.decode(&output, operation, outcome)
    }

    fn valid(&self) -> bool {
        if self.count as usize > MAX_QUALIFIED_SAMPLES
            || self.minimum.raw() < -FixedQ32::ONE.raw()
            || self.maximum > FixedQ32::ONE
            || self.minimum > self.maximum
        {
            return false;
        }
        if self.count == 0 {
            return self.sum == 0
                && self.minimum == FixedQ32::ZERO
                && self.maximum == FixedQ32::ZERO;
        }
        let count = i128::from(self.count);
        self.sum >= i128::from(self.minimum.raw()) * count
            && self.sum <= i128::from(self.maximum.raw()) * count
    }

    fn encode(
        &self,
        operation: Operation,
        outcome: FixedQ32,
    ) -> Result<[u8; INPUT_BYTES], WorldModelError> {
        if !self.valid() || !(-FixedQ32::ONE.raw()..=FixedQ32::ONE.raw()).contains(&outcome.raw()) {
            return Err(WorldModelError::Arithmetic);
        }
        let tag = match operation {
            Operation::Append if (self.count as usize) < MAX_QUALIFIED_SAMPLES => 0_u64,
            Operation::Mean if self.count > 0 && outcome == FixedQ32::ZERO => 1_u64,
            Operation::Append | Operation::Mean => return Err(WorldModelError::Arithmetic),
        };
        let mut source = [0_u8; INPUT_BYTES];
        source[0..8].copy_from_slice(&1_u64.to_le_bytes());
        source[8..16].copy_from_slice(&tag.to_le_bytes());
        source[16..24].copy_from_slice(&u64::from(self.count).to_le_bytes());
        source[24..40].copy_from_slice(&self.sum.to_le_bytes());
        source[40..48].copy_from_slice(&self.minimum.raw().to_le_bytes());
        source[48..56].copy_from_slice(&self.maximum.raw().to_le_bytes());
        source[56..64].copy_from_slice(&outcome.raw().to_le_bytes());
        Ok(source)
    }

    fn decode(
        &self,
        output: &[u8],
        operation: Operation,
        outcome: FixedQ32,
    ) -> Result<Reply, WorldModelError> {
        if output.len() != OUTPUT_BYTES {
            return Err(WorldModelError::Arithmetic);
        }
        let word = |offset: usize| {
            let mut bytes = [0_u8; 8];
            bytes.copy_from_slice(&output[offset..offset + 8]);
            u64::from_le_bytes(bytes)
        };
        let signed = |offset: usize| {
            let mut bytes = [0_u8; 8];
            bytes.copy_from_slice(&output[offset..offset + 8]);
            FixedQ32::from_raw(i64::from_le_bytes(bytes))
        };
        if word(0) != 1 || word(56) != 0 || word(8) == 0 {
            return Err(WorldModelError::Arithmetic);
        }
        let mut sum = [0_u8; 16];
        sum.copy_from_slice(&output[16..32]);
        let reply = Reply {
            state: Self {
                count: u32::try_from(word(8)).map_err(|_| WorldModelError::Arithmetic)?,
                sum: i128::from_le_bytes(sum),
                minimum: signed(32),
                maximum: signed(40),
            },
            mean: signed(48),
        };
        if !reply.state.valid() {
            return Err(WorldModelError::Arithmetic);
        }
        match operation {
            Operation::Append => {
                let expected_count = self
                    .count
                    .checked_add(1)
                    .ok_or(WorldModelError::Arithmetic)?;
                if reply.state.count != expected_count
                    || reply.mean != FixedQ32::ZERO
                    || outcome < reply.state.minimum
                    || outcome > reply.state.maximum
                    || (self.count > 0
                        && (reply.state.minimum > self.minimum
                            || reply.state.maximum < self.maximum))
                {
                    return Err(WorldModelError::Arithmetic);
                }
            }
            Operation::Mean => {
                if reply.state != *self
                    || reply.mean < self.minimum
                    || reply.mean > self.maximum
                    || outcome != FixedQ32::ZERO
                {
                    return Err(WorldModelError::Arithmetic);
                }
            }
        }
        Ok(reply)
    }
}

#[cfg(test)]
#[path = "world_model_statistics_native_tests.rs"]
mod tests;
