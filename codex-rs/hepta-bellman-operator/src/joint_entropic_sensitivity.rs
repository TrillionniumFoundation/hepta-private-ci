//! Sensitivity of a frozen entropic target to a supplied joint-law TV bound.
//! This does not infer population error from an empirical fit or grant authority.

use crate::JointEntropicError;

/// Approximate the sharp real-arithmetic modulus
/// `ln(1 + delta * (exp(eta * range) - 1)) / eta` in F64.
///
/// If two probability laws have total variation at most `delta` (half their L1
/// distance), and the same payoff function has range width at most `range`,
/// their fixed-eta entropic certainty equivalents differ by at most this real
/// expression. The caller must independently justify both bounds, including
/// unobserved outcomes. A sample range or an empirical fit is not such evidence.
///
/// This point approximation has no directed-rounding envelope. It must not fill
/// `population_error_bound` or `numerical_error_bound` on a fitted estimate.
/// Eta is strictly positive, as in the existing V1 target; its risk-neutral
/// limit is `delta * range`. Negative/nonfinite inputs and unrepresentably small
/// positive results are rejected. Exact zero cases return positive zero.
pub fn joint_entropic_tv_modulus_f64_v1(
    eta: f64,
    payoff_range: f64,
    total_variation_bound: f64,
) -> Result<f64, JointEntropicError> {
    if !eta.is_finite() || eta <= 0.0 {
        return Err(JointEntropicError::InvalidEta);
    }
    if !payoff_range.is_finite() || payoff_range < 0.0 {
        return Err(JointEntropicError::NumericalFailure("invalid payoff range"));
    }
    if !total_variation_bound.is_finite() || !(0.0..=1.0).contains(&total_variation_bound) {
        return Err(JointEntropicError::NumericalFailure(
            "invalid total variation bound",
        ));
    }
    if payoff_range == 0.0 || total_variation_bound == 0.0 {
        return Ok(0.0);
    }
    if total_variation_bound == 1.0 {
        return Ok(payoff_range);
    }

    let scaled_range = eta * payoff_range;
    let value = if scaled_range.is_infinite() {
        // The correction to range is at most |ln(delta)| / eta. With a finite
        // F64 delta > 0 and eta * range overflowing, it is far below one ulp.
        payoff_range
    } else if scaled_range <= 1e-6 {
        // Expand the normalized modulus before dividing by tiny eta. This also
        // handles eta * range underflow without losing a representable result.
        let complement = 1.0 - total_variation_bound;
        let correction = complement
            * scaled_range
            * (0.5 + (1.0 - 2.0 * total_variation_bound) * scaled_range / 6.0);
        let leading = total_variation_bound * payoff_range;
        if leading == 0.0 {
            // A product at half the least subnormal can round to zero before
            // the positive risk correction lifts it. Compare in units of the
            // least subnormal, scaling each factor by an exact power of two.
            let units = (total_variation_bound * 2.0_f64.powi(/*n*/ 512))
                * (payoff_range * 2.0_f64.powi(/*n*/ 562));
            if units * (1.0 + correction) >= 0.5 {
                f64::from_bits(/*v*/ 1)
            } else {
                0.0
            }
        } else {
            leading * (1.0 + correction)
        }
    } else {
        // log(expm1(x)), without ever evaluating exp(x) for large positive x.
        let log_excess = if scaled_range <= std::f64::consts::LN_2 {
            scaled_range.exp_m1().ln()
        } else {
            scaled_range + (-(-scaled_range).exp()).ln_1p()
        };
        let log_weighted_excess = total_variation_bound.ln() + log_excess;
        if log_weighted_excess < -37.0 {
            // log1p(z) / z differs from 1 by less than half an F64 epsilon.
            // Divide in log space so tiny delta does not underflow before a
            // tiny eta rescales the answer into the representable range.
            (log_weighted_excess - eta.ln()).exp()
        } else if log_weighted_excess <= 0.0 {
            log_weighted_excess.exp().ln_1p() / eta
        } else {
            (log_weighted_excess + (-log_weighted_excess).exp().ln_1p()) / eta
        }
    };
    if !value.is_finite() || value <= 0.0 {
        return Err(JointEntropicError::NumericalFailure(
            "unrepresentable TV modulus",
        ));
    }
    // Preserve the analytic range of the modulus against final rounding.
    Ok(value.min(payoff_range))
}

#[cfg(test)]
#[path = "joint_entropic_sensitivity_tests.rs"]
mod tests;
