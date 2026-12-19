//! One bounded affine-yz implicit step, using exact represented inputs.
//!
//! Seconds are the time unit. Q16 p is dimensionless; W has units sqrt(second),
//! kappa 1/sqrt(second), beta 1/second. Q32 v/fees are maximize-utility units;
//! Q32 r is utility/second. This is a finite scheme, not a Brownian-model claim.
//! U = (E[(1+kappa.W)*(v-right_fee)] + dt*r)/(1+beta*dt).
//! The driver uses y=U; the reported pre-event value is U-new_left_fee.
//! The new left fee is an additive event jump; already-paid costs are not charged
//! again. History/identity commitments do not prove the law, timing or fee facts.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::InformationContextV1;
use crate::InformationCostErrorV1;
use crate::InformationCostObservationV1;

const S: i128 = 1_i128 << 16;
const Q: i128 = 1_i128 << 32;
const S3: i128 = 1_i128 << 48;
const S4: i128 = 1_i128 << 64;
const S5: i128 = 1_i128 << 80;
const MICROS: i128 = 1_000_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AffineYzIntervalQ32ShadowV1 {
    pub lower: FixedQ32,
    pub upper: FixedQ32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AffineYzDurationShadowV1 {
    /// Caller declares this duration is known at the left conditioning state.
    KnownAtLeftMicros(u32),
    /// A realized random holding time cannot be replaced by its average here.
    RandomMacro,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AffineYzAtomShadowV1 {
    pub atom_id: Digest32,
    /// Exact p = probability_q16 / 2^16, including zero-probability rows.
    pub probability_q16: u32,
    /// Exact W_j = innovation_q16[j] / 2^16; each |W_j| <= 1.
    pub innovation_q16: Vec<i32>,
    /// Both endpoints in [-64,64]; actual continuation containment is external.
    pub continuation: AffineYzIntervalQ32ShadowV1,
    pub right_fee: InformationCostObservationV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AffineYzStepRequestShadowV1 {
    pub context: InformationContextV1,
    pub history_bytes: Vec<u8>,
    pub scalar_units_digest: Digest32,
    pub conditional_law_digest: Digest32,
    pub innovation_coordinates_digest: Digest32,
    pub accounting_manifest_digest: Digest32,
    pub complete_fee_evidence_digest: Digest32,
    pub duration: AffineYzDurationShadowV1,
    /// beta = beta_q16 / 2^16 in [0,16].
    pub beta_q16: u32,
    /// One to four kappa_j = kappa_q16[j] / 2^16, each in [-1/4,1/4].
    pub kappa_q16: Vec<i32>,
    /// Left-predictable r in [-64,64] utility/second.
    pub running_utility_rate: FixedQ32,
    /// A new certain left-end utility jump in [0,64], not a sunk fee.
    pub new_left_fee: InformationCostObservationV1,
    pub atoms: Vec<AffineYzAtomShadowV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct AffineYzStepReceiptShadowV1 {
    pub value: AffineYzIntervalQ32ShadowV1,
    pub mean_net: AffineYzIntervalQ32ShadowV1,
    /// Z = E[(v-right_fee) W]/dt in the declared innovation coordinates.
    pub z: Vec<AffineYzIntervalQ32ShadowV1>,
    /// In request atom order: xi-E[xi]-Z.W, using unrounded internal moments.
    /// The underlying exact remainder is orthogonal to 1 and W; it need not
    /// vanish. Interval endpoints themselves need not have zero moments.
    pub orthogonal_remainder: Vec<AffineYzIntervalQ32ShadowV1>,
    pub profile_digest: Digest32,
    pub input_digest: Digest32,
    pub evidence_digest: Digest32,
    pub continuous_model_error_upper: Option<FixedQ32>,
    pub continuous_discretization_error_upper: Option<FixedQ32>,
    pub critic_error_upper: Option<FixedQ32>,
    pub owner_evidence_error_upper: Option<FixedQ32>,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AffineYzStepErrorShadowV1 {
    Shape,
    Duration,
    RandomDurationUnsupported,
    Context(InformationCostErrorV1),
    MissingIdentity,
    HistoryMismatch,
    DuplicateAtom,
    UnknownFee,
    NumericDomain,
    ProbabilityMass,
    MeanMoment,
    CovarianceMoment,
    NegativeTilt,
    Arithmetic,
}

impl fmt::Display for AffineYzStepErrorShadowV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for AffineYzStepErrorShadowV1 {}

use AffineYzStepErrorShadowV1 as E;

fn measured_fee(value: InformationCostObservationV1) -> Result<i128, E> {
    match value {
        InformationCostObservationV1::Measured(value) => {
            let raw = i128::from(value.raw());
            if !(0..=64 * Q).contains(&raw) {
                return Err(E::NumericDomain);
            }
            Ok(raw)
        }
        InformationCostObservationV1::Pending | InformationCostObservationV1::Unknown => {
            Err(E::UnknownFee)
        }
    }
}

/// Euclidean long division computes floor(2^32*n/d) without forming 2^32*n.
fn floor_q32(n: i128, d: i128) -> Result<(i128, bool), E> {
    if d <= 0 {
        return Err(E::Arithmetic);
    }
    let mut raw = n.div_euclid(d);
    let mut remainder = n.rem_euclid(d);
    for _ in 0..32 {
        remainder = remainder.checked_mul(2).ok_or(E::Arithmetic)?;
        raw = raw.checked_mul(2).ok_or(E::Arithmetic)?;
        if remainder >= d {
            remainder -= d;
            raw = raw.checked_add(1).ok_or(E::Arithmetic)?;
        }
    }
    Ok((raw, remainder != 0))
}

fn enclose(lower: i128, upper: i128, denominator: i128) -> Result<AffineYzIntervalQ32ShadowV1, E> {
    if lower > upper {
        return Err(E::Arithmetic);
    }
    let (lo, _) = floor_q32(lower, denominator)?;
    let (hi, fractional) = floor_q32(upper, denominator)?;
    let hi = hi
        .checked_add(if fractional { 1 } else { 0 })
        .ok_or(E::Arithmetic)?;
    Ok(AffineYzIntervalQ32ShadowV1 {
        lower: FixedQ32::from_raw(i64::try_from(lo).map_err(|_| E::Arithmetic)?),
        upper: FixedQ32::from_raw(i64::try_from(hi).map_err(|_| E::Arithmetic)?),
    })
}

struct Row {
    p: i128,
    w: Vec<i128>,
    x: [i128; 2],
    ell: i128,
}

/// Pure arithmetic over a declared finite conditional law; no policy selection,
/// owner action, random sampling or time observation. All fee rows must settle,
/// even if their physical probability or tilted probability is zero.
/// Measured is a caller tag; neither it nor a digest authenticates a fee.
pub fn evaluate_affine_yz_step_shadow_v1(
    request: &AffineYzStepRequestShadowV1,
) -> Result<AffineYzStepReceiptShadowV1, AffineYzStepErrorShadowV1> {
    let dimension = request.kappa_q16.len();
    if !(1..=128).contains(&request.atoms.len())
        || !(1..=4).contains(&dimension)
        || request.history_bytes.len() > 4096
    {
        return Err(E::Shape);
    }
    let n = match request.duration {
        AffineYzDurationShadowV1::KnownAtLeftMicros(n) if (1..=1_000_000).contains(&n) => {
            i128::from(n)
        }
        AffineYzDurationShadowV1::KnownAtLeftMicros(_) => return Err(E::Duration),
        AffineYzDurationShadowV1::RandomMacro => return Err(E::RandomDurationUnsupported),
    };
    let beta = i128::from(request.beta_q16);
    let rate = i128::from(request.running_utility_rate.raw());
    if beta > 16 * S
        || rate.abs() > 64 * Q
        || request
            .kappa_q16
            .iter()
            .any(|k| i128::from(*k).abs() > S / 4)
    {
        return Err(E::NumericDomain);
    }
    let context = request.context.digest().map_err(E::Context)?;
    let identities = [
        request.scalar_units_digest,
        request.conditional_law_digest,
        request.innovation_coordinates_digest,
        request.accounting_manifest_digest,
        request.complete_fee_evidence_digest,
    ];
    if identities.iter().copied().any(Digest32::is_zero) {
        return Err(E::MissingIdentity);
    }
    if Digest32::of_bytes(&request.history_bytes) != request.context.information_state_digest {
        return Err(E::HistoryMismatch);
    }
    let left = measured_fee(request.new_left_fee)?;
    let profile_digest = Digest32::of_bytes(b"hepta.ndu.affine-yz.implicit.q16-q32.outward.v1\0");
    let mut bytes = b"hepta.ndu.affine-yz.request.shadow.v1\0".to_vec();
    bytes.extend_from_slice(profile_digest.as_array());
    bytes.extend_from_slice(context.as_array());
    for identity in identities {
        bytes.extend_from_slice(identity.as_array());
    }
    for value in [n, beta, dimension as i128, rate, left] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for k in &request.kappa_q16 {
        bytes.extend_from_slice(&k.to_be_bytes());
    }
    bytes.extend_from_slice(&(request.history_bytes.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&request.history_bytes);
    bytes.extend_from_slice(&(request.atoms.len() as u32).to_be_bytes());
    let mut seen = BTreeSet::new();
    let mut rows = Vec::with_capacity(request.atoms.len());
    let mut mass = 0_i128;
    let mut mean = [0_i128; 4];
    let mut second = [[0_i128; 4]; 4];
    for atom in &request.atoms {
        if atom.innovation_q16.len() != dimension {
            return Err(E::Shape);
        }
        if atom.atom_id.is_zero() {
            return Err(E::MissingIdentity);
        }
        if !seen.insert(atom.atom_id) {
            return Err(E::DuplicateAtom);
        }
        let fee = measured_fee(atom.right_fee)?;
        let p = i128::from(atom.probability_q16);
        let lo = i128::from(atom.continuation.lower.raw());
        let hi = i128::from(atom.continuation.upper.raw());
        if p > S
            || lo < -64 * Q
            || hi > 64 * Q
            || lo > hi
            || atom.innovation_q16.iter().any(|w| i128::from(*w).abs() > S)
        {
            return Err(E::NumericDomain);
        }
        let w: Vec<i128> = atom
            .innovation_q16
            .iter()
            .copied()
            .map(i128::from)
            .collect();
        let mut ell = Q;
        for j in 0..dimension {
            ell += i128::from(request.kappa_q16[j]) * w[j];
            mean[j] += p * w[j];
            for k in 0..dimension {
                second[j][k] += p * w[j] * w[k];
            }
        }
        if ell < 0 {
            return Err(E::NegativeTilt);
        }
        mass += p;
        rows.push(Row {
            p,
            w,
            x: [lo - fee, hi - fee],
            ell,
        });
        bytes.extend_from_slice(atom.atom_id.as_array());
        bytes.extend_from_slice(&atom.probability_q16.to_be_bytes());
        for w in &atom.innovation_q16 {
            bytes.extend_from_slice(&w.to_be_bytes());
        }
        for value in [lo, hi, fee] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    if mass != S {
        return Err(E::ProbabilityMass);
    }
    if mean[..dimension].iter().any(|value| *value != 0) {
        return Err(E::MeanMoment);
    }
    for (j, row) in second.iter().enumerate().take(dimension) {
        for (k, value) in row.iter().enumerate().take(dimension) {
            let expected = if j == k { n * S3 } else { 0 };
            if MICROS * *value != expected {
                return Err(E::CovarianceMoment);
            }
        }
    }
    // X is in [-128*Q,64*Q], not [-64*Q,64*Q]. Validated mass/mean give
    // sum P*ell=S^3. Thus |A|<=128*S^5, |T|<=128*S^3, |B_j|<=128*S^4.
    let mut a = [0_i128; 2];
    let mut t = [0_i128; 2];
    let mut b = [[0_i128; 2]; 4];
    for row in &rows {
        for endpoint in 0..2 {
            a[endpoint] += row.p * row.ell * row.x[endpoint];
            t[endpoint] += row.p * row.x[endpoint];
        }
        for (j, bounds) in b.iter_mut().enumerate().take(dimension) {
            let x = if row.w[j] >= 0 {
                row.x
            } else {
                [row.x[1], row.x[0]]
            };
            for endpoint in 0..2 {
                bounds[endpoint] += row.p * row.w[j] * x[endpoint];
            }
        }
    }
    // Cancel one S from the common rational before computing:
    // N=M*A+n*r*S^3-left*S^2*(M*S+beta*n), D=S^4*(M*S+beta*n).
    // |N|<=1280*M*S^5<2^111; D<=17*M*S^5<2^105.
    let time_denominator = MICROS * S + beta * n;
    let shift = (n * rate * S3)
        .checked_sub(left * Q * time_denominator)
        .ok_or(E::Arithmetic)?;
    let lo = (MICROS * a[0]).checked_add(shift).ok_or(E::Arithmetic)?;
    let hi = (MICROS * a[1]).checked_add(shift).ok_or(E::Arithmetic)?;
    let value = enclose(lo, hi, S4 * time_denominator)?;
    let mean_net = enclose(t[0], t[1], S3)?;
    let mut z = Vec::with_capacity(dimension);
    for bounds in &b[..dimension] {
        z.push(enclose(MICROS * bounds[0], MICROS * bounds[1], n * S4)?);
    }
    let mut orthogonal_remainder = Vec::with_capacity(rows.len());
    for row in &rows {
        let mut projection = [0_i128; 2];
        for (j, bounds) in b.iter().enumerate().take(dimension) {
            let chosen = if row.w[j] >= 0 {
                *bounds
            } else {
                [bounds[1], bounds[0]]
            };
            for endpoint in 0..2 {
                projection[endpoint] += row.w[j] * chosen[endpoint];
            }
        }
        // xi-E[xi]-Z.W; interval dependencies can widen this enclosure.
        // Numerators are bounded by 768*M*S^5<2^110, denominator n*S^5.
        let lo = n * S3 * row.x[0] - n * Q * t[1] - MICROS * projection[1];
        let hi = n * S3 * row.x[1] - n * Q * t[0] - MICROS * projection[0];
        orthogonal_remainder.push(enclose(lo, hi, n * S5)?);
    }
    let input_digest = Digest32::of_bytes(&bytes);
    let mut evidence = b"hepta.ndu.affine-yz.result.shadow.v1\0".to_vec();
    evidence.extend_from_slice(input_digest.as_array());
    for interval in [&value, &mean_net]
        .into_iter()
        .chain(z.iter())
        .chain(orthogonal_remainder.iter())
    {
        evidence.extend_from_slice(&interval.lower.raw().to_be_bytes());
        evidence.extend_from_slice(&interval.upper.raw().to_be_bytes());
    }
    Ok(AffineYzStepReceiptShadowV1 {
        value,
        mean_net,
        z,
        orthogonal_remainder,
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
#[path = "affine_yz_step_shadow_tests.rs"]
mod tests;
