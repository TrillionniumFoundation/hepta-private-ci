//! Joint first-hit / ever-hit feasibility for one pair of distinct barriers.
//! No simultaneous first hit is allowed. All observations share one window.

/// Exact dyadic input feasibility, or an explicitly bounded decoded residual.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum BarrierToleranceV1 {
    ExactDyadic,
    AbsoluteResidual(f64),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum BarrierEventErrorV1 {
    Tolerance,
    NonFinite,
    Range,
    Normalization,
    Survival,
    EverUp,
    EverDown,
    FirstUp,
    FirstDown,
    Witness,
}

#[derive(Clone, Debug, PartialEq)]
pub struct BarrierEventLawV1 {
    /// [neither, only_up, only_down, both_up_first, both_down_first].
    /// ExactDyadic proves existence over the supplied dyadic inputs; these
    /// returned masses may round when the exact differences are not binary64.
    /// AbsoluteResidual defines the actual probability law as the rational
    /// masses m_i / S, with S the exact dyadic sum of these five raw masses.
    /// The raw binary64 masses need not sum to exactly one.
    pub rounded_masses: [f64; 5],
    /// Diagnostic binary64 residual, not an outward-rounded error bound.
    pub projection_residual: f64,
}

/// Validate first=[none,up,down], joint=[neither,only_up,only_down,both],
/// ever=[up,down]. Positive tolerance never admits out-of-range probabilities.
/// ExactDyadic checks necessary and sufficient conditions using integer sums.
/// AbsoluteResidual additionally requires a normalized rational witness.
/// For each raw projection A and observation o, exact integer arithmetic checks
/// |A-o| + |S-1| <= tolerance. Since 0 <= A <= S, this guarantees
/// |A/S-o| <= tolerance for the normalized law. The sufficient construction
/// need not accept every approximately feasible set of input heads.
pub fn validate_joint_barrier_events_v1(
    first: [f64; 3],
    joint: [f64; 4],
    ever: [f64; 2],
    tolerance: BarrierToleranceV1,
) -> Result<BarrierEventLawV1, BarrierEventErrorV1> {
    use BarrierEventErrorV1 as E;
    let tol = match tolerance {
        BarrierToleranceV1::ExactDyadic => 0.0,
        BarrierToleranceV1::AbsoluteResidual(value)
            if value.is_finite() && value > 0.0 && value <= 1e-8 =>
        {
            value
        }
        BarrierToleranceV1::AbsoluteResidual(_) => return Err(E::Tolerance),
    };
    for value in first.iter().chain(&joint).chain(&ever) {
        if !value.is_finite() {
            return Err(E::NonFinite);
        }
        if !(0.0..=1.0).contains(value) {
            return Err(E::Range);
        }
    }
    if !close(&first, &[1.0], tol) || !close(&joint, &[1.0], tol) {
        return Err(E::Normalization);
    }
    let [f, up, down] = first;
    let [none, only_up, only_down, both] = joint;
    for (a, b, error) in [
        (vec![f], vec![none], E::Survival),
        (vec![only_up, both], vec![ever[0]], E::EverUp),
        (vec![only_down, both], vec![ever[1]], E::EverDown),
    ] {
        if !close(&a, &b, tol) {
            return Err(error);
        }
    }
    if !le(&[only_up], &[up], tol) {
        return Err(E::FirstUp);
    }
    if !le(&[only_down], &[down], tol) {
        return Err(E::FirstDown);
    }
    let sum = match tolerance {
        BarrierToleranceV1::ExactDyadic => 1.0,
        BarrierToleranceV1::AbsoluteResidual(_) => joint.iter().sum(),
    };
    let [none, only_up, only_down, both] = joint.map(|value| value / sum);
    let (up_first, down_first) = match tolerance {
        BarrierToleranceV1::ExactDyadic => (up - only_up, down - only_down),
        BarrierToleranceV1::AbsoluteResidual(_) => {
            let split = (0.5 * ((up - only_up) + (both - (down - only_down)))).clamp(0.0, both);
            (split, both - split)
        }
    };
    let rounded_masses = [none, only_up, only_down, up_first, down_first];
    let projections: [&[f64]; 10] = [
        &[none],
        &[only_up, up_first],
        &[only_down, down_first],
        &[none],
        &[only_up],
        &[only_down],
        &[up_first, down_first],
        &[only_up, up_first, down_first],
        &[only_down, up_first, down_first],
        &rounded_masses,
    ];
    let observations = [
        f, up, down, joint[0], joint[1], joint[2], joint[3], ever[0], ever[1], 1.0,
    ];
    let normalization_error = absolute_difference(
        units(&rounded_masses, /*extra*/ 0.0),
        units(&[1.0], /*extra*/ 0.0),
    );
    let mut projection_residual = 0.0_f64;
    for (terms, observed) in projections.into_iter().zip(observations) {
        let raw_error = absolute_difference(
            units(terms, /*extra*/ 0.0),
            units(&[observed], /*extra*/ 0.0),
        );
        if tol > 0.0
            && add_units(raw_error, normalization_error) > units(&[tol], /*extra*/ 0.0)
        {
            return Err(E::Witness);
        }
        projection_residual = projection_residual.max((terms.iter().sum::<f64>() - observed).abs());
    }
    Ok(BarrierEventLawV1 {
        rounded_masses,
        projection_residual,
    })
}

// Nonnegative binary64 sums in units of 2^-1074. At most six terms <=1
// (including tolerance); 17 limbs cover every carry. Big-endian limb order
// makes array comparison an exact comparison of the represented real sums.
fn units(values: &[f64], extra: f64) -> [u64; 17] {
    let mut result = [0_u64; 17];
    for value in values.iter().chain([&extra]) {
        let bits = value.to_bits() & !(1_u64 << 63);
        let exponent = (bits >> 52) as usize;
        let mantissa = (bits & ((1_u64 << 52) - 1)) | (u64::from(exponent != 0) << 52);
        let shift = exponent.saturating_sub(1);
        let mut carry = u128::from(mantissa) << (shift % 64);
        let mut index = 16 - shift / 64;
        while carry != 0 {
            carry += u128::from(result[index]);
            result[index] = carry as u64;
            carry >>= 64;
            if carry != 0 {
                index -= 1;
            }
        }
    }
    result
}

fn le(a: &[f64], b: &[f64], tolerance: f64) -> bool {
    units(a, /*extra*/ 0.0) <= units(b, tolerance)
}

fn close(a: &[f64], b: &[f64], tolerance: f64) -> bool {
    le(a, b, tolerance) && le(b, a, tolerance)
}

fn absolute_difference(a: [u64; 17], b: [u64; 17]) -> [u64; 17] {
    let (greater, lesser) = if a >= b { (a, b) } else { (b, a) };
    let mut result = [0_u64; 17];
    let mut borrow = false;
    for index in (0..17).rev() {
        let (difference, first_borrow) = greater[index].overflowing_sub(lesser[index]);
        let (difference, second_borrow) = difference.overflowing_sub(u64::from(borrow));
        result[index] = difference;
        borrow = first_borrow || second_borrow;
    }
    result
}

fn add_units(a: [u64; 17], b: [u64; 17]) -> [u64; 17] {
    let mut result = [0_u64; 17];
    let mut carry = 0_u128;
    for index in (0..17).rev() {
        let value = u128::from(a[index]) + u128::from(b[index]) + carry;
        result[index] = value as u64;
        carry = value >> 64;
    }
    result
}

#[cfg(test)]
#[path = "barrier_event_tests.rs"]
mod tests;
