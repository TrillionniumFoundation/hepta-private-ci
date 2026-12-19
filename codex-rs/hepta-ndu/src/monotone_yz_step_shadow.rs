//! Bounded monotone-yz implicit shadow step: g=r-beta*U-gamma*U*|U|+kappa.Z.
//! Seconds and utility are fixed declared units. Q16 gamma has units
//! 1/(utility*second); beta, kappa, fees and moments retain the affine units.
//! Solve for U before subtracting the new left fee. Cash translation is not
//! valid inside this nonlinear driver. No owner action or policy is selected.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::AffineYzDurationShadowV1;
use crate::AffineYzIntervalQ32ShadowV1;
use crate::AffineYzStepErrorShadowV1;
use crate::AffineYzStepRequestShadowV1;
use crate::InformationCostObservationV1;
use crate::evaluate_affine_yz_step_shadow_v1;

const S: i128 = 1_i128 << 16;
const Q: i128 = 1_i128 << 32;
const MICROS: i128 = 1_000_000;
const MS: i128 = MICROS * S;
const BOUND: i128 = 192 * Q;
use AffineYzStepErrorShadowV1 as E;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MonotoneYzStepRequestShadowV1 {
    pub affine: AffineYzStepRequestShadowV1,
    /// gamma = gamma_q16 / 2^16 in [0,1], in 1/(utility*second).
    pub gamma_q16: u32,
}

#[derive(Clone, Debug, PartialEq)]
pub struct MonotoneYzStepReceiptShadowV1 {
    /// U before the new left fee; includes the affine RHS enclosure width.
    pub implicit_value: AffineYzIntervalQ32ShadowV1,
    pub value: AffineYzIntervalQ32ShadowV1,
    /// C=E[(1+kappa.W)*(v-right_fee)]+dt*r, already outward-rounded to Q32.
    pub right_hand_side: AffineYzIntervalQ32ShadowV1,
    pub mean_net: AffineYzIntervalQ32ShadowV1,
    /// Inherited exact represented-law projection; not a Brownian PRP claim.
    pub z: Vec<AffineYzIntervalQ32ShadowV1>,
    pub orthogonal_remainder: Vec<AffineYzIntervalQ32ShadowV1>,
    /// Sum of two bounded endpoint bisections, at most 82.
    pub iterations: u32,
    pub rhs_input_digest: Digest32,
    pub rhs_evidence_digest: Digest32,
    pub profile_digest: Digest32,
    pub input_digest: Digest32,
    pub evidence_digest: Digest32,
    pub continuous_model_error_upper: Option<FixedQ32>,
    pub continuous_discretization_error_upper: Option<FixedQ32>,
    pub critic_error_upper: Option<FixedQ32>,
    pub owner_evidence_error_upper: Option<FixedQ32>,
    pub authority: AuthorityPosture,
}

struct Polynomial {
    linear: i128,
    quadratic: i128,
}

impl Polynomial {
    fn numerator(&self, x: i128) -> Result<i128, E> {
        let linear = self.linear.checked_mul(x).ok_or(E::Arithmetic)?;
        let nonlinear = self
            .quadratic
            .checked_mul(x)
            .and_then(|v| v.checked_mul(x.checked_abs()?))
            .ok_or(E::Arithmetic)?;
        linear.checked_add(nonlinear).ok_or(E::Arithmetic)
    }

    fn floor_root(&self, c_raw: i64) -> Result<(i128, bool, u32), E> {
        let c = i128::from(c_raw);
        if !(-192 * Q..=128 * Q).contains(&c) {
            return Err(E::Arithmetic);
        }
        let right = c
            .checked_mul(MS)
            .and_then(|v| v.checked_mul(Q))
            .ok_or(E::Arithmetic)?;
        let mut lo = -BOUND;
        let mut hi = BOUND;
        let left = self.numerator(lo)?;
        let upper = self.numerator(hi)?;
        if left > right || upper < right {
            return Err(E::Arithmetic);
        }
        if left == right {
            return Ok((lo, true, 0));
        }
        if upper == right {
            return Ok((hi, true, 0));
        }
        let mut iterations = 0;
        while hi - lo > 1 {
            if iterations >= 41 {
                return Err(E::Arithmetic);
            }
            iterations += 1;
            let mid = lo + (hi - lo) / 2;
            let value = self.numerator(mid)?;
            if value == right {
                return Ok((mid, true, iterations));
            }
            if value < right {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        Ok((lo, false, iterations))
    }
}

fn interval(lower: i128, upper: i128) -> Result<AffineYzIntervalQ32ShadowV1, E> {
    if lower > upper {
        return Err(E::Arithmetic);
    }
    Ok(AffineYzIntervalQ32ShadowV1 {
        lower: FixedQ32::from_raw(i64::try_from(lower).map_err(|_| E::Arithmetic)?),
        upper: FixedQ32::from_raw(i64::try_from(upper).map_err(|_| E::Arithmetic)?),
    })
}

/// Exact comparisons bound the finite implicit root, not continuous-model error.
/// Original beta/left fee and every variable-length field are checked BEFORE
/// normalizing and cloning. All other affine validation remains authoritative.
pub fn evaluate_monotone_yz_step_shadow_v1(
    request: &MonotoneYzStepRequestShadowV1,
) -> Result<MonotoneYzStepReceiptShadowV1, AffineYzStepErrorShadowV1> {
    let original = &request.affine;
    let dimension = original.kappa_q16.len();
    if !(1..=128).contains(&original.atoms.len())
        || !(1..=4).contains(&dimension)
        || original.history_bytes.len() > 4096
        || original
            .atoms
            .iter()
            .any(|atom| atom.innovation_q16.len() != dimension)
    {
        return Err(E::Shape);
    }
    let n = match original.duration {
        AffineYzDurationShadowV1::KnownAtLeftMicros(n) if (1..=1_000_000).contains(&n) => {
            i128::from(n)
        }
        AffineYzDurationShadowV1::KnownAtLeftMicros(_) => return Err(E::Duration),
        AffineYzDurationShadowV1::RandomMacro => return Err(E::RandomDurationUnsupported),
    };
    let beta = i128::from(original.beta_q16);
    let gamma = i128::from(request.gamma_q16);
    if beta > 16 * S || gamma > S {
        return Err(E::NumericDomain);
    }
    let left = match original.new_left_fee {
        InformationCostObservationV1::Measured(value) => i128::from(value.raw()),
        InformationCostObservationV1::Unknown | InformationCostObservationV1::Pending => {
            return Err(E::UnknownFee);
        }
    };
    if !(0..=64 * Q).contains(&left) {
        return Err(E::NumericDomain);
    }
    let mut normalized = original.clone();
    normalized.beta_q16 = 0;
    normalized.new_left_fee = InformationCostObservationV1::Measured(FixedQ32::ZERO);
    let rhs = evaluate_affine_yz_step_shadow_v1(&normalized)?;
    // xi in [-128,64], E[ell]=1 and dt*r in [-64,64] give C in [-192,128].
    // N=(MS+n*beta)*x*Q+n*gamma*x*abs(x), R=c*MS*Q.
    // On |x|<=192Q: |N|<=40128*MS*Q^2<2^116, |R|<2^108.
    let linear = MS
        .checked_add(n.checked_mul(beta).ok_or(E::Arithmetic)?)
        .and_then(|v| v.checked_mul(Q))
        .ok_or(E::Arithmetic)?;
    let polynomial = Polynomial {
        linear,
        quadratic: n.checked_mul(gamma).ok_or(E::Arithmetic)?,
    };
    let (lo, _, lower_iterations) = polynomial.floor_root(rhs.value.lower.raw())?;
    let (floor_hi, exact, upper_iterations) = polynomial.floor_root(rhs.value.upper.raw())?;
    let hi = floor_hi
        .checked_add(if exact { 0 } else { 1 })
        .ok_or(E::Arithmetic)?;
    let implicit_value = interval(lo, hi)?;
    let value = interval(
        lo.checked_sub(left).ok_or(E::Arithmetic)?,
        hi.checked_sub(left).ok_or(E::Arithmetic)?,
    )?;
    let iterations = lower_iterations + upper_iterations;
    let profile_digest =
        Digest32::of_bytes(b"hepta.ndu.monotone-yz.implicit.q16-q32.outward.v1\0");
    let mut bytes = b"hepta.ndu.monotone-yz.request.shadow.v1\0".to_vec();
    bytes.extend_from_slice(profile_digest.as_array());
    bytes.extend_from_slice(rhs.input_digest.as_array());
    for parameter in [beta, gamma, left] {
        bytes.extend_from_slice(&parameter.to_be_bytes());
    }
    let input_digest = Digest32::of_bytes(&bytes);
    let mut evidence = b"hepta.ndu.monotone-yz.result.shadow.v1\0".to_vec();
    evidence.extend_from_slice(input_digest.as_array());
    evidence.extend_from_slice(rhs.evidence_digest.as_array());
    for bounds in [&implicit_value, &value] {
        evidence.extend_from_slice(&bounds.lower.raw().to_be_bytes());
        evidence.extend_from_slice(&bounds.upper.raw().to_be_bytes());
    }
    evidence.extend_from_slice(&iterations.to_be_bytes());
    Ok(MonotoneYzStepReceiptShadowV1 {
        implicit_value,
        value,
        right_hand_side: rhs.value,
        mean_net: rhs.mean_net,
        z: rhs.z,
        orthogonal_remainder: rhs.orthogonal_remainder,
        iterations,
        rhs_input_digest: rhs.input_digest,
        rhs_evidence_digest: rhs.evidence_digest,
        profile_digest,
        input_digest,
        evidence_digest: Digest32::of_bytes(&evidence),
        continuous_model_error_upper: None,
        continuous_discretization_error_upper: None,
        critic_error_upper: None,
        owner_evidence_error_upper: None,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "monotone_yz_step_shadow_tests.rs"]
mod tests;
