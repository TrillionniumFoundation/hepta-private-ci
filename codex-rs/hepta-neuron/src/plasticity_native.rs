//! Bounded native Q24 calculation. Identity, digest and publication owners stay
//! with the typed caller; no history or projection is flattened into a large buffer.
use super::*;

fn boundary(message: &str) -> PlasticityError {
    PlasticityError::NativeBoundary(message.to_owned())
}
fn push(bytes: &mut Vec<u8>, value: u64) {
    bytes.extend_from_slice(&value.to_le_bytes());
}
fn word(bytes: &[u8], index: usize) -> u64 {
    let mut result = [0_u8; 8];
    result.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(result)
}
fn invoke(source: &[u8], size: usize) -> Result<Vec<u8>, PlasticityError> {
    let mut output = vec![0xa5; size];
    let written = codex_utils_hia_native::neuron_plasticity(source, &mut output, &mut [])
        .map_err(|error| PlasticityError::NativeBoundary(error.to_string()))?;
    if written as usize != size || word(&output, 0) != 1 {
        return Err(boundary(
            "plasticity native reply length or version differs",
        ));
    }
    Ok(output)
}
fn header(output: &[u8], op: u64, count: usize) -> Result<u64, PlasticityError> {
    if word(output, 1) != op || word(output, 3) != count as u64 {
        return Err(boundary("plasticity native reply binding differs"));
    }
    Ok(word(output, 2))
}
fn history_values(
    source: &[u8],
    operation: u64,
    dimension: usize,
) -> Result<Vec<i64>, PlasticityError> {
    let output = invoke(source, 32 + 8 * dimension)?;
    let status = header(&output, operation, dimension)?;
    if status != 0 {
        if output[32..].iter().any(|byte| *byte != 0) {
            return Err(boundary("plasticity error contains successor values"));
        }
        return Err(match status {
            1 => PlasticityError::HistoryCountOutOfRange,
            2 => PlasticityError::EligibilityDimensionOutOfRange,
            3 if operation == 1 => PlasticityError::EmptyCheckpointDigest,
            4 if operation == 1 => PlasticityError::EligibilityDimensionMismatch,
            5 if operation == 1 => PlasticityError::EligibilityNormExceeded,
            _ => return Err(boundary("plasticity native history status is invalid")),
        });
    }
    Ok(output[32..]
        .chunks_exact(8)
        .map(|bytes| {
            let mut value = [0_u8; 8];
            value.copy_from_slice(bytes);
            i64::from_le_bytes(value)
        })
        .collect())
}
pub(super) fn aggregate(history: &[EligibilityTraceSampleV1]) -> Result<Vec<i64>, PlasticityError> {
    let count = history.len();
    let dimension = history
        .first()
        .map_or(0, |sample| sample.eligibility_q24.len());
    let framed = if (1..=MAX_ELIGIBILITY_DIMENSION).contains(&dimension) {
        dimension
    } else {
        0
    };
    let mut sums = vec![0_i64; framed];
    // One invalid frame still reaches the native domain gate for an empty history.
    for index in 0..count.max(1) {
        let sample = history.get(index);
        let sample_length = sample.map_or(0, |sample| sample.eligibility_q24.len());
        let mut source = Vec::with_capacity(96 + 16 * framed);
        for value in [
            1,
            1,
            dimension as u64,
            count as u64,
            index as u64,
            sample_length as u64,
            0,
            0,
        ] {
            push(&mut source, value);
        }
        source.extend_from_slice(
            sample.map_or(&[0; 32], |sample| sample.checkpoint_digest.as_array()),
        );
        for value in &sums {
            push(&mut source, *value as u64);
        }
        for column in 0..framed {
            let value = sample
                .filter(|sample| sample.eligibility_q24.len() == dimension)
                .map_or(0, |sample| sample.eligibility_q24[column]);
            push(&mut source, value as u64);
        }
        let next = history_values(&source, 1, framed)?;
        let bound = (index as u64 + 1) * ELIGIBILITY_L1 as u64;
        if next.iter().any(|value| value.unsigned_abs() > bound)
            || next
                .iter()
                .map(|value| u128::from(value.unsigned_abs()))
                .sum::<u128>()
                > u128::from(bound)
        {
            return Err(boundary("plasticity native history escaped its L1 bound"));
        }
        sums = next;
    }
    let mut source = Vec::with_capacity(64 + 8 * framed);
    for value in [1, 2, dimension as u64, count as u64, count as u64, 0, 0, 0] {
        push(&mut source, value);
    }
    for value in sums {
        push(&mut source, value as u64);
    }
    let result = history_values(&source, 2, framed)?;
    if result
        .iter()
        .map(|value| u128::from(value.unsigned_abs()))
        .sum::<u128>()
        > ELIGIBILITY_L1 as u128
    {
        return Err(boundary("plasticity native mean escaped its L1 bound"));
    }
    Ok(result)
}

pub(super) fn project(
    eligibility: &[i64],
    modulator: &IndependentModulatorV1,
    groups: &[&ParameterGroupMapV1],
    trust: PlasticityTrustRegionV1,
) -> Result<(Vec<ParameterGroupDeltaV1>, u32), PlasticityError> {
    let mut result = Vec::with_capacity(groups.len());
    let mut projection_count = 0_u32;
    for group in groups {
        let mut source =
            Vec::with_capacity(64 + 16 * (eligibility.len() + modulator.values_q24.len()));
        for value in [
            1,
            3,
            eligibility.len() as u64,
            modulator.values_q24.len() as u64,
            trust.learning_rate_q24 as u64,
            trust.maximum_group_delta_q24 as u64,
            0,
            0,
        ] {
            push(&mut source, value);
        }
        for row in [
            eligibility,
            modulator.values_q24.as_slice(),
            group.eligibility_projection_q24.as_slice(),
            group.modulator_projection_q24.as_slice(),
        ] {
            for value in row {
                push(&mut source, *value as u64);
            }
        }
        let output = invoke(&source, 64)?;
        if header(&output, 3, 0)? != 0 {
            return Err(boundary("plasticity native group status differs"));
        }
        let eligibility_q24 = word(&output, 4) as i64;
        let modulator_q24 = word(&output, 5) as i64;
        let delta_q24 = word(&output, 6) as i64;
        let projected = word(&output, 7);
        if eligibility_q24.unsigned_abs() > ELIGIBILITY_L1 as u64
            || modulator_q24.unsigned_abs() > Q as u64
            || delta_q24.unsigned_abs() > trust.maximum_group_delta_q24 as u64
            || projected > 1
            || (projected == 1 && delta_q24.unsigned_abs() != trust.maximum_group_delta_q24 as u64)
        {
            return Err(boundary(
                "plasticity native group result escaped its bounds",
            ));
        }
        projection_count += projected as u32;
        result.push(ParameterGroupDeltaV1 {
            group_id: group.group_id.clone(),
            eligibility_q24,
            modulator_q24,
            delta_q24,
        });
    }
    let mut source = Vec::with_capacity(32 + 8 * result.len());
    for value in [
        1,
        4,
        result.len() as u64,
        trust.maximum_global_l1_q24 as u64,
    ] {
        push(&mut source, value);
    }
    for group in &result {
        push(&mut source, group.delta_q24 as u64);
    }
    let output = invoke(&source, source.len())?;
    let projected = header(&output, 4, result.len())?;
    if projected > 1 {
        return Err(boundary("plasticity native global projection flag differs"));
    }
    let before_l1 = result
        .iter()
        .map(|row| row.delta_q24.unsigned_abs())
        .sum::<u64>();
    if projected != u64::from(before_l1 > trust.maximum_global_l1_q24 as u64) {
        return Err(boundary(
            "plasticity native global projection decision differs",
        ));
    }
    let mut after_l1 = 0_u64;
    for (index, row) in result.iter_mut().enumerate() {
        let delta = word(&output, 4 + index) as i64;
        if delta.unsigned_abs() > row.delta_q24.unsigned_abs()
            || (delta != 0 && delta.signum() != row.delta_q24.signum())
            || (projected == 0 && delta != row.delta_q24)
        {
            return Err(boundary(
                "plasticity native global projection changed a direction",
            ));
        }
        after_l1 += delta.unsigned_abs();
        row.delta_q24 = delta;
    }
    if after_l1 > trust.maximum_global_l1_q24 as u64 {
        return Err(boundary(
            "plasticity native global projection escaped its L1 bound",
        ));
    }
    projection_count += projected as u32;
    Ok((result, projection_count))
}
