//! Native temporal Q24 accumulation. The caller keeps identity checks, canonical
//! order, visibility counts, digests and DENY_ALL authority.
use super::*;

const HEADER: usize = 128;
const REPLY_HEADER: usize = 64;
const SUM_BOUND: u64 = 4 * Q as u64;

fn boundary(message: &str) -> TemporalCreditError {
    PlasticityError::NativeBoundary(message.to_owned()).into()
}

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

fn put(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

fn row(bytes: &mut [u8], values: &[i64]) {
    for (destination, value) in bytes.chunks_exact_mut(8).zip(values) {
        destination.copy_from_slice(&value.to_le_bytes());
    }
}

#[cfg(test)]
thread_local! {
    // Per-thread fault seam: wait for successful calls, then reject a real
    // malformed request or corrupt one real reply. It cannot affect production.
    static TEST_FAULT: std::cell::Cell<(usize, u8)> = const { std::cell::Cell::new((0, 0)) };
}

fn invoke(source: &[u8], output: &mut [u8]) -> Result<(), TemporalCreditError> {
    #[cfg(test)]
    let fault = TEST_FAULT.with(|state| {
        let (remaining, mode) = state.get();
        if remaining == 0 {
            state.set((0, 0));
            mode
        } else {
            state.set((remaining - 1, mode));
            0
        }
    });
    #[cfg(test)]
    let corrupted;
    #[cfg(test)]
    let source = if fault == 1 {
        corrupted = {
            let mut bytes = source.to_vec();
            bytes[120] = 1;
            bytes
        };
        corrupted.as_slice()
    } else {
        source
    };
    output.fill(0xa5);
    let written = codex_utils_hia_native::neuron_temporal_credit(source, output, &mut [])
        .map_err(|error| boundary(&error.to_string()))?;
    #[cfg(test)]
    if fault == 2 {
        output[24] ^= 1;
    }
    #[cfg(test)]
    if fault == 3 {
        put(output, 8, i64::MIN as u64);
    }
    if written as usize != output.len()
        || word(output, 0) != 1
        || word(output, 1) != word(source, 1)
        || word(output, 2) != word(source, 2)
        || word(output, 7) != 0
    {
        return Err(boundary("temporal native reply framing differs"));
    }
    Ok(())
}

pub(super) struct Accumulator {
    source: Vec<u8>,
    output: Vec<u8>,
    dimension: usize,
    modulator_dimension: usize,
    groups: usize,
    processed: usize,
}

impl Accumulator {
    pub(super) fn new(
        groups: &[&ParameterGroupMapV1],
        dimension: usize,
        modulator_dimension: usize,
        contract: TemporalCreditContractV1,
        arm: TemporalCreditArmV1,
    ) -> Result<Self, TemporalCreditError> {
        if !(1..=MAX_GROUPS).contains(&groups.len())
            || !(1..=MAX_ELIGIBILITY_DIMENSION).contains(&dimension)
            || !(1..=MAX_MODULATORS).contains(&modulator_dimension)
        {
            return Err(boundary("temporal native shape was not validated"));
        }
        let width = dimension + modulator_dimension;
        let size = HEADER + 8 * ((groups.len() + 1) * width + groups.len());
        let mut source = vec![0; size];
        for (index, value) in [
            1,
            1,
            groups.len() as u64,
            dimension as u64,
            modulator_dimension as u64,
            0,
            0,
            contract.decay_q24 as u64,
            contract.trust_region.learning_rate_q24 as u64,
            contract.trust_region.maximum_group_delta_q24 as u64,
            contract.trust_region.maximum_global_l1_q24 as u64,
            match arm {
                TemporalCreditArmV1::Routed => 0,
                TemporalCreditArmV1::Shuffled => 1,
                TemporalCreditArmV1::Scalar => 2,
                TemporalCreditArmV1::NoEligibility => 3,
            },
        ]
        .into_iter()
        .enumerate()
        {
            put(&mut source, index, value);
        }
        let mut offset = HEADER + 8 * width;
        for group in groups {
            for values in [
                group.eligibility_projection_q24.as_slice(),
                group.modulator_projection_q24.as_slice(),
            ] {
                row(&mut source[offset..offset + 8 * values.len()], values);
                offset += 8 * values.len();
            }
        }
        Ok(Self {
            source,
            output: vec![0; REPLY_HEADER + 8 * groups.len()],
            dimension,
            modulator_dimension,
            groups: groups.len(),
            processed: 0,
        })
    }

    pub(super) fn step(
        &mut self,
        action: &TemporalEligibilityActionV1,
        feedback: &TemporalFeedbackV1,
        lag: u64,
    ) -> Result<(), TemporalCreditError> {
        if action.eligibility_q24.len() != self.dimension
            || feedback.modulator_q24.len() != self.modulator_dimension
        {
            return Err(boundary("temporal native sample shape differs"));
        }
        let middle = HEADER + 8 * self.dimension;
        row(&mut self.source[HEADER..middle], &action.eligibility_q24);
        row(
            &mut self.source[middle..middle + 8 * self.modulator_dimension],
            &feedback.modulator_q24,
        );
        put(&mut self.source, 6, lag);
        invoke(&self.source, &mut self.output)?;
        let next = self.processed + 1;
        let bound = next as u64 * SUM_BOUND;
        if word(&self.output, 3) != next as u64
            || word(&self.output, 4) > Q as u64
            || (word(&self.output, 5) as i64).unsigned_abs() > Q as u64
            || (word(&self.source, 11) != 2 && word(&self.output, 5) != 0)
            || word(&self.output, 6) != 0
            || (0..self.groups)
                .any(|index| (word(&self.output, 8 + index) as i64).unsigned_abs() > bound)
        {
            return Err(boundary("temporal native accumulation escaped its bounds"));
        }
        let start = self.source.len() - 8 * self.groups;
        self.source[start..].copy_from_slice(&self.output[REPLY_HEADER..]);
        self.processed = next;
        put(&mut self.source, 5, next as u64);
        Ok(())
    }

    pub(super) fn step_with_decay(
        &mut self,
        action: &TemporalEligibilityActionV1,
        feedback: &TemporalFeedbackV1,
        decay: i64,
    ) -> Result<(), TemporalCreditError> {
        if !(0..=Q).contains(&decay) {
            return Err(boundary("real-time decay was not validated"));
        }
        let original_base = word(&self.source, 7);
        put(&mut self.source, 7, decay as u64);
        let result = self.step(action, feedback, 1);
        put(&mut self.source, 7, original_base);
        result
    }

    pub(super) fn finish(
        mut self,
        groups: &[&ParameterGroupMapV1],
    ) -> Result<(Vec<TemporalGroupDeltaV1>, u32), TemporalCreditError> {
        if groups.len() != self.groups {
            return Err(boundary("temporal native final group binding differs"));
        }
        let mut source = vec![0; HEADER + 8 * self.groups];
        for (index, value) in [
            (0, 1),
            (1, 2),
            (2, self.groups as u64),
            (5, self.processed as u64),
            (9, word(&self.source, 9)),
            (10, word(&self.source, 10)),
        ] {
            put(&mut source, index, value);
        }
        source[HEADER..].copy_from_slice(&self.source[self.source.len() - 8 * self.groups..]);
        invoke(&source, &mut self.output)?;
        let projection_count = word(&self.output, 4);
        let l1 = word(&self.output, 5);
        let globally_projected = word(&self.output, 6);
        let group_cap = word(&source, 9);
        let global_cap = word(&source, 10);
        if word(&self.output, 3) != self.processed as u64
            || projection_count > self.groups as u64 + 1
            || l1 > self.groups as u64 * group_cap
            || globally_projected != u64::from(l1 > global_cap)
            || projection_count < globally_projected
        {
            return Err(boundary("temporal native projection metadata differs"));
        }
        let mut total = 0_u64;
        let mut deltas = Vec::with_capacity(self.groups);
        for (index, group) in groups.iter().enumerate() {
            let before = word(&source, 16 + index) as i64;
            let delta = word(&self.output, 8 + index) as i64;
            if delta.unsigned_abs() > group_cap
                || delta.unsigned_abs() > before.unsigned_abs()
                || (delta != 0 && delta.signum() != before.signum())
            {
                return Err(boundary("temporal native projection changed a direction"));
            }
            total += delta.unsigned_abs();
            deltas.push(TemporalGroupDeltaV1 {
                group_id: group.group_id.clone(),
                delta_q24: delta,
            });
        }
        if total > global_cap {
            return Err(boundary("temporal native projection escaped its L1 bound"));
        }
        Ok((deltas, projection_count as u32))
    }
}

#[cfg(test)]
#[path = "temporal_credit_native_tests.rs"]
mod tests;

#[cfg(test)]
pub(super) fn with_test_fault<T>(after: usize, mode: u8, operation: impl FnOnce() -> T) -> T {
    struct Reset;
    impl Drop for Reset {
        fn drop(&mut self) {
            TEST_FAULT.with(|state| state.set((0, 0)));
        }
    }
    TEST_FAULT.with(|state| state.set((after, mode)));
    let _reset = Reset;
    operation()
}

#[cfg(test)]
#[path = "real_time_credit_accumulator_tests.rs"]
mod real_time_tests;
