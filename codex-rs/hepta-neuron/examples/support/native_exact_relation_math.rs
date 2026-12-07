use super::CellHeadV1;
use super::Input;
use super::Q;
use super::Result;
use super::Value;
use super::dot;
use super::json;
use super::require;
use num_bigint::BigInt;

fn ratio(numerator: BigInt, denominator: &BigInt) -> Value {
    json!({"numerator":numerator.to_string(),"denominator":denominator.to_string()})
}

pub(super) fn ridge_fraction(value: f64) -> Result<(BigInt, BigInt)> {
    require(
        value.is_finite() && value > 0.0 && value <= 1_000_000.0,
        "positive finite ridge",
    )?;
    let bits = value.to_bits();
    let exponent = ((bits >> 52) & 0x7ff) as i32;
    let fraction = bits & ((1_u64 << 52) - 1);
    let (mantissa, shift) = if exponent == 0 {
        (fraction, -1074)
    } else {
        (fraction | (1_u64 << 52), exponent - 1023 - 52)
    };
    if shift >= 0 {
        Ok((
            BigInt::from(mantissa) << shift as usize,
            BigInt::from(/*n*/ 1),
        ))
    } else {
        Ok((
            BigInt::from(mantissa),
            BigInt::from(/*n*/ 1) << (-shift) as usize,
        ))
    }
}

pub(super) fn objective(
    source: &Input,
    parent: &CellHeadV1,
    candidate: &CellHeadV1,
) -> Result<Value> {
    // validate/kernel run first. Q24 parameter products and summed z*error fit
    // i128 under d<=4096, n<=256, |x|,|w|,|bias|<=8Q. Checked squares additionally
    // defend this entry if a future caller misses the full-head output guard.
    let (a, b) = ridge_fraction(source.ridge)?;
    let (d, k) = (source.input_width, source.action_width);
    let q = i128::from(Q);
    let q2 = q * q;
    let (mut errors_squared, mut prior_errors_squared, mut deltas_squared) =
        (0_i128, 0_i128, 0_i128);
    let mut residuals_squared = BigInt::from(/*n*/ 0);
    for action in 0..k {
        let mut errors = Vec::with_capacity(source.train.len());
        for row in &source.train {
            let target = if row.action == action { q2 } else { 0 };
            let error = dot(row, candidate, action) - target;
            let prior_error = dot(row, parent, action) - target;
            errors_squared = errors_squared
                .checked_add(error.checked_mul(error).ok_or("error square overflow")?)
                .ok_or("error sum overflow")?;
            prior_errors_squared = prior_errors_squared
                .checked_add(
                    prior_error
                        .checked_mul(prior_error)
                        .ok_or("prior error square overflow")?,
                )
                .ok_or("prior error sum overflow")?;
            errors.push(error);
        }
        for j in 0..=d {
            let delta = if j == d {
                i128::from(candidate.bias_q24()[action]) - i128::from(parent.bias_q24()[action])
            } else {
                i128::from(candidate.weights_q24()[action * d + j])
                    - i128::from(parent.weights_q24()[action * d + j])
            };
            deltas_squared = deltas_squared
                .checked_add(delta * delta)
                .ok_or("delta sum overflow")?;
            let sum = source
                .train
                .iter()
                .zip(&errors)
                .map(|(row, error)| {
                    let feature = if j == d {
                        q
                    } else {
                        i128::from(row.features_q24[j])
                    };
                    feature * error
                })
                .sum::<i128>();
            let residual = &b * BigInt::from(sum) + &a * BigInt::from(delta * q2);
            residuals_squared += &residual * &residual;
        }
    }
    let q4 = BigInt::from(Q).pow(/*exponent*/ 4);
    let objective_denominator = &b * &q4;
    let objective_numerator =
        &b * BigInt::from(errors_squared) + &a * BigInt::from(q2) * BigInt::from(deltas_squared);
    let prior_numerator = &b * BigInt::from(prior_errors_squared);
    let gap_denominator = &a * &b * BigInt::from(Q).pow(/*exponent*/ 6);
    let lower_numerator = (&objective_numerator * &a * BigInt::from(q2) - &residuals_squared)
        .max(BigInt::from(/*n*/ 0));
    Ok(json!({
        "objective":ratio(objective_numerator.clone(), &objective_denominator),
        "parent_objective":ratio(prior_numerator.clone(), &objective_denominator),
        "improvement":ratio(prior_numerator-objective_numerator, &objective_denominator),
        "objective_gap_upper_bound":ratio(residuals_squared.clone(), &gap_denominator),
        "optimum_lower_bound":ratio(lower_numerator, &gap_denominator),
        "absolute_gap_le_one_millionth":residuals_squared * BigInt::from(/*n*/ 1_000_000) <= gap_denominator,
    }))
}
