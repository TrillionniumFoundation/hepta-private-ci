//! A posteriori bounds for the exact real equation at supplied binary64 data.
//! Parameters are independently re-admitted by V2 guards, with bound<=4.
use crate::MomentContinuationAtomV1;
use crate::MomentNduError;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use crate::moment_ndu::tick;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "moment_ndu_interval.rs"]
mod interval;
use interval::Interval;

/// Float words denote exact dyadic reals; counts denote exact rational laws.
/// Statistical, model, encoder and discretization errors are additional.
#[derive(Clone, Debug, PartialEq)]
pub struct MomentNduEnclosureV1 {
    pub profile_digest: Digest32,
    pub validated_profile_digest: Digest32,
    pub law_digest: Digest32,
    pub point_f64: f64,
    pub mean_interval_f64: [f64; 2],
    pub variance_interval_f64: [f64; 2],
    pub right_hand_side_interval_f64: [f64; 2],
    pub left_hand_side_interval_f64: [f64; 2],
    pub equation_residual_interval_f64: [f64; 2],
    pub absolute_error_bound_f64: f64,
    pub root_interval_f64: [f64; 2],
    pub contraction_upper_f64: f64,
    pub completed_operations: u64,
    pub authority: AuthorityPosture,
}

/// Bound a supplied point independently of the point solver's exp/log/powi.
/// Requires ordinary IEEE binary64 arithmetic with gradual underflow and the
/// Rust squareRoot/nextUp/nextDown contracts; no relaxed/algebraic arithmetic.
pub fn enclose_moment_ndu_at_value_controlled_v1(
    profile: &MomentNduProfileV1,
    atoms: &[MomentContinuationAtomV1],
    reward: f64,
    point: f64,
    control: &WorkControlV1,
) -> Result<MomentNduEnclosureV1, MomentNduError> {
    enclose(profile, atoms, reward, point, control, &mut 0)
}

pub(crate) fn enclose(
    profile: &MomentNduProfileV1,
    atoms: &[MomentContinuationAtomV1],
    reward: f64,
    point: f64,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<MomentNduEnclosureV1, MomentNduError> {
    tick(control, completed)?;
    let p = profile.parameters;
    let validated = MomentNduProfileV1::new_monotone_range_v2(p)?;
    if p.bound > 4.0 {
        return Err(MomentNduError::InvalidProfile);
    }
    if !point.is_finite() || point < -p.bound || point > 0.0 {
        return Err(MomentNduError::ContinuationOutsideRange);
    }
    if !reward.is_finite() || reward < -p.reward_bound || reward > 0.0 {
        return Err(MomentNduError::RewardOutsideRange);
    }
    if atoms.is_empty() || atoms.len() > 1_024 {
        return Err(MomentNduError::InvalidLaw);
    }
    let mut count_sum = 0_u64;
    let mut bytes = b"hepta.moment-ndu.count-law.v1".to_vec();
    bytes.extend_from_slice(profile.digest().as_array());
    bytes.extend_from_slice(&reward.to_bits().to_be_bytes());
    bytes.extend_from_slice(&(atoms.len() as u64).to_be_bytes());
    for atom in atoms {
        tick(control, completed)?;
        if !atom.value.is_finite() || atom.value < -p.bound || atom.value > 0.0 {
            return Err(MomentNduError::ContinuationOutsideRange);
        }
        count_sum += u64::from(atom.count);
        bytes.extend_from_slice(&atom.count.to_be_bytes());
        bytes.extend_from_slice(&atom.value.to_bits().to_be_bytes());
    }
    if count_sum == 0 || count_sum > 1_000_000_000 {
        return Err(MomentNduError::InvalidLaw);
    }
    let total = Interval::point(count_sum as f64);
    let mut mean = Interval::point(/*x*/ 0.0);
    for atom in atoms {
        tick(control, completed)?;
        if atom.count != 0 {
            let weight = Interval::point(f64::from(atom.count)).div(total);
            mean = mean.add(weight.mul(Interval::point(atom.value)));
        }
    }
    mean = Interval {
        lo: mean.lo.max(-p.bound),
        hi: mean.hi.min(0.0),
    }
    .checked()?;
    let mut variance = Interval::point(/*x*/ 0.0);
    for atom in atoms {
        tick(control, completed)?;
        if atom.count != 0 {
            let weight = Interval::point(f64::from(atom.count)).div(total);
            variance = variance.add(weight.mul(Interval::point(atom.value).sub(mean).square()));
        }
    }
    let variance_limit = Interval::point(p.bound)
        .square()
        .mul(Interval::point(/*x*/ 0.25))
        .hi;
    variance = Interval {
        lo: variance.lo.max(0.0),
        hi: variance.hi.min(variance_limit),
    }
    .checked()?;
    let delta = Interval::point(p.delta);
    let one = Interval::point(/*x*/ 1.0);
    let denominator = one
        .add(variance.div(delta))
        .sqrt_nonnegative()
        .add(one)
        .checked()?;
    if denominator.lo <= 0.0 {
        return Err(MomentNduError::NumericalFailure("risk denominator"));
    }
    let penalty = Interval::point(p.beta).mul(variance).div(denominator);
    let rhs = mean
        .sub(penalty)
        .add(delta.mul(Interval::point(reward)))
        .checked()?;
    let logarithm = interval::log_cosh_enclosure(point, control, completed)?;
    let lhs = one
        .add(delta.mul(Interval::point(p.rho)))
        .mul(Interval::point(point))
        .add(delta.mul(Interval::point(p.lambda)).mul(logarithm))
        .checked()?;
    let residual = lhs.sub(rhs).checked()?;
    let absolute_residual = residual.lo.abs().max(residual.hi.abs());
    let error = (absolute_residual * validated.contraction_f64()).next_up();
    if !error.is_finite() || error < 0.0 {
        return Err(MomentNduError::NumericalFailure("error bound"));
    }
    let root = Interval {
        lo: (point - error).next_down().max(-p.bound),
        hi: (point + error).next_up().min(0.0),
    }
    .checked()?;
    tick(control, completed)?;
    Ok(MomentNduEnclosureV1 {
        profile_digest: profile.digest(),
        validated_profile_digest: validated.digest(),
        law_digest: Digest32::of_bytes(&bytes),
        point_f64: point,
        mean_interval_f64: mean.array(),
        variance_interval_f64: variance.array(),
        right_hand_side_interval_f64: rhs.array(),
        left_hand_side_interval_f64: lhs.array(),
        equation_residual_interval_f64: residual.array(),
        absolute_error_bound_f64: error,
        root_interval_f64: root.array(),
        contraction_upper_f64: validated.contraction_f64(),
        completed_operations: *completed,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "moment_ndu_enclosure_tests.rs"]
mod tests;
