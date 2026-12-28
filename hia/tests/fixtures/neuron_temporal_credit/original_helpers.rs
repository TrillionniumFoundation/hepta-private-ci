const Q: i64 = 1 << 24;
const ELIGIBILITY_L1: i64 = 4 * Q;
const MAX_HISTORY: usize = 1024;
const MAX_ELIGIBILITY_DIMENSION: usize = 256;
const MAX_MODULATORS: usize = 8;
const MAX_GROUPS: usize = 256;

fn validate_projection(
    group_id: &StableId,
    row: &[i64],
    expected_dimension: usize,
) -> Result<(), PlasticityError> {
    if row.len() != expected_dimension {
        return Err(PlasticityError::ProjectionDimensionMismatch(
            group_id.to_string(),
        ));
    }
    let norm = row.iter().try_fold(0_i64, |sum, value| {
        if !(-Q..=Q).contains(value) {
            return Err(PlasticityError::ProjectionNormExceeded(
                group_id.to_string(),
            ));
        }
        sum.checked_add(value.abs())
            .ok_or(PlasticityError::Arithmetic)
    })?;
    if norm > Q {
        return Err(PlasticityError::ProjectionNormExceeded(
            group_id.to_string(),
        ));
    }
    Ok(())
}

fn validate_trust_region(value: PlasticityTrustRegionV1) -> Result<(), PlasticityError> {
    if !(0..=Q).contains(&value.learning_rate_q24)
        || !(1..=ELIGIBILITY_L1).contains(&value.maximum_group_delta_q24)
        || !(1..=ELIGIBILITY_L1).contains(&value.maximum_global_l1_q24)
    {
        return Err(PlasticityError::InvalidTrustRegion);
    }
    Ok(())
}

fn dot_q24(left: &[i64], right: &[i64]) -> Result<i64, PlasticityError> {
    let mut sum = 0_i128;
    for (left, right) in left.iter().zip(right) {
        sum = sum
            .checked_add(i128::from(*left) * i128::from(*right))
            .ok_or(PlasticityError::Arithmetic)?;
    }
    round_q24(sum)
}

fn mul_q24(left: i64, right: i64) -> Result<i64, PlasticityError> {
    round_q24(i128::from(left) * i128::from(right))
}

fn round_q24(product: i128) -> Result<i64, PlasticityError> {
    let scale = i128::from(Q);
    let magnitude = product.abs();
    let quotient = magnitude / scale;
    let remainder = magnitude % scale;
    let round_up = remainder * 2 > scale || (remainder * 2 == scale && quotient % 2 != 0);
    let rounded = (quotient + i128::from(round_up)) * product.signum();
    i64::try_from(rounded).map_err(|_| PlasticityError::Arithmetic)
}

fn scale_toward_zero(value: i64, numerator: i64, denominator: i64) -> Result<i64, PlasticityError> {
    let scaled = i128::from(value)
        .checked_mul(i128::from(numerator))
        .ok_or(PlasticityError::Arithmetic)?
        / i128::from(denominator);
    i64::try_from(scaled).map_err(|_| PlasticityError::Arithmetic)
}

fn group_map_digest(groups: &[&ParameterGroupMapV1]) -> Digest32 {
    let mut bytes = b"hepta.neuron.parameter-group-map.v1".to_vec();
    for group in groups {
        push_id(&mut bytes, &group.group_id);
        push_q24(&mut bytes, &group.eligibility_projection_q24);
        push_q24(&mut bytes, &group.modulator_projection_q24);
    }
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

fn push_q24(bytes: &mut Vec<u8>, values: &[i64]) {
    bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
    for value in values {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
}
