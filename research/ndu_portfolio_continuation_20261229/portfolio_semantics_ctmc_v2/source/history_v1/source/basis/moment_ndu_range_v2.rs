//! A separate constructor using monotonicity before the invariant-domain bound.
//! This child module preserves the V1 constructor and backup implementation.
use super::Digest32;
use super::MomentNduError;
use super::MomentNduParametersV1;
use super::MomentNduProfileV1;

fn multiply_lower(left: f64, right: f64) -> f64 {
    (left * right).next_down().max(0.0)
}

/// Compare a product of finite nonnegative F64 inputs to one as exact dyadics.
fn exact_product_at_most_one(left: f64, right: f64) -> bool {
    fn parts(value: f64) -> (u64, i32) {
        let bits = value.to_bits();
        let exponent = ((bits >> 52) & 0x7ff) as i32;
        let fraction = bits & ((1_u64 << 52) - 1);
        if exponent == 0 {
            (fraction, -1074)
        } else {
            (fraction | (1_u64 << 52), exponent - 1075)
        }
    }
    let (left_mantissa, left_exponent) = parts(left);
    let (right_mantissa, right_exponent) = parts(right);
    let product = u128::from(left_mantissa) * u128::from(right_mantissa);
    if product == 0 {
        return true;
    }
    let exponent = left_exponent + right_exponent;
    if exponent >= 0 {
        return exponent == 0 && product <= 1;
    }
    let power = exponent.unsigned_abs();
    power >= 128 || product <= (1_u128 << power)
}

impl MomentNduProfileV1 {
    /// Admit a separately identified V2 sufficient range using exact beta*M<=1.
    /// The capacity lower bound uses M-log(cosh M)>=M-M²/2 for M<=1,
    /// and M-log(cosh M)>=1/2 for M>=1. No transcendental admission is used.
    /// All backup point estimates still have numerical_error_bound=None.
    pub fn new_monotone_range_v2(
        parameters: MomentNduParametersV1,
    ) -> Result<Self, MomentNduError> {
        let p = parameters;
        let words = [p.delta, p.rho, p.lambda, p.beta, p.bound, p.reward_bound];
        if words.iter().any(|value| !value.is_finite() || *value < 0.0)
            || !(1e-8..=1e6).contains(&p.delta)
            || !(1e-8..=1e6).contains(&p.bound)
            || p.rho <= p.lambda
            || p.rho > 1e6
            || p.reward_bound > 1e6
            || !exact_product_at_most_one(p.beta, p.bound)
        {
            return Err(MomentNduError::InvalidProfile);
        }
        let kappa_lower = (p.rho - p.lambda).next_down();
        if kappa_lower <= 0.0 {
            return Err(MomentNduError::InvalidProfile);
        }
        let correction_lower = if p.bound < 1.0 {
            multiply_lower(p.bound, (1.0 - 0.5 * p.bound).next_down().max(0.0))
        } else {
            0.5
        };
        let capacity_lower = (multiply_lower(kappa_lower, p.bound)
            + multiply_lower(p.lambda, correction_lower))
        .next_down()
        .max(0.0);
        let denominator_lower = (1.0 + multiply_lower(p.delta, kappa_lower)).next_down();
        let contraction = (1.0 / denominator_lower).next_up();
        if capacity_lower <= p.reward_bound || !(0.0..1.0).contains(&contraction) {
            return Err(MomentNduError::InvalidProfile);
        }
        let mut bytes = b"hepta.moment-ndu.profile.monotone-range.v2".to_vec();
        for value in words {
            bytes.extend_from_slice(&value.to_bits().to_be_bytes());
        }
        Ok(Self {
            parameters,
            contraction,
            digest: Digest32::of_bytes(&bytes),
        })
    }
}

#[cfg(test)]
#[path = "moment_ndu_range_v2_tests.rs"]
mod tests;
