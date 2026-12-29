//! Bounded common-clock Riccati flow; separate from discounted recursion and CE.
//! Caller-declared conditional laws are not authenticated population estimates.
//! Preferences P are two utility axes, not the four modality output tensors.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

#[path = "riccati_counted_law.rs"]
mod counted_law;

#[path = "riccati_cohort_numeric_v2.rs"]
mod cohort_numeric_v2;
pub use cohort_numeric_v2::CohortTransportArithmeticV2;
pub(crate) use cohort_numeric_v2::transport_counted_sums_v2;

pub use counted_law::CountedRiccatiAtomV1;
pub use counted_law::CountedRiccatiContextV1;
pub use counted_law::CountedRiccatiReceiptV1;
pub use counted_law::CountedRiccatiServiceV1;
pub use counted_law::RICCATI_COUNTED_MAX_ATOMS_V1;
pub use counted_law::RICCATI_COUNTED_MAX_SAMPLES_V1;
pub use counted_law::counted_riccati_profile_digest_v1;
pub use counted_law::evaluate_counted_riccati_v1;

#[path = "riccati_joint_model.rs"]
mod joint_model;

pub use joint_model::JOINT_COUNTED_PREDICTION_COPY_WORK_V1;
pub use joint_model::JointCountedContinuationV1;
pub use joint_model::JointCountedErrorV1;
pub use joint_model::JointCountedReceiptV1;
pub use joint_model::JointCountedRequestV1;
pub(crate) use joint_model::evaluate_joint_counted_riccati_metered_v1;
pub use joint_model::evaluate_joint_counted_riccati_v1;

const Q: i64 = 1_i64 << 32;
const S: u128 = 1_u128 << 48;
const EXP_DENOMINATOR: u128 = 1_u128 << 38;
const TERMS: u16 = 40;
pub const RICCATI_MAX_ATOMS_V1: usize = 32;
pub const RICCATI_MAX_CLOCK_V1: u8 = 11;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RiccatiIntervalV1 {
    pub lower: FixedQ32,
    pub upper: FixedQ32,
}

impl RiccatiIntervalV1 {
    pub fn point(value: FixedQ32) -> Result<Self, RiccatiErrorV1> {
        let result = Self {
            lower: value,
            upper: value,
        };
        result.validate()?;
        Ok(result)
    }

    fn validate(self) -> Result<(), RiccatiErrorV1> {
        if self.lower.raw() < -4 * Q || self.upper.raw() > 0 || self.lower > self.upper {
            return Err(RiccatiErrorV1::ValueDomain);
        }
        Ok(())
    }
}

/// A visible conditional uniform law over a nonempty subset of 64 labelled worlds.
/// This mask is the conditional support, never the actual hidden world's identity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiContextV1 {
    pub objective_digest: Digest32,
    pub units_digest: Digest32,
    pub conditional_law_digest: Digest32,
    pub continuation_digest: Digest32,
    pub preference_digest: Digest32,
    pub world_mask: u64,
    pub preference_axes_q32: [FixedQ32; 2],
    pub clock: u8,
    pub deadline: u8,
    pub accumulated_cost_q32: FixedQ32,
}

/// Child values already include the SAME complete terminal-cost semantics.
/// Do not provide reward + continuation, or deduct this service's fee again.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiContinuationV1 {
    pub evidence_digest: Digest32,
    pub world_mask: u64,
    pub value: RiccatiIntervalV1,
    pub child_clock: u8,
    pub child_accumulated_cost_q32: FixedQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiServiceV1 {
    pub duration: u8,
    pub terminal_fee_q32: FixedQ32,
    pub children: Vec<RiccatiContinuationV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiServiceReceiptV1 {
    pub profile_digest: Digest32,
    pub evidence_digest: Digest32,
    pub mass: u32,
    pub mean_lower_q32_numerator: i128,
    pub mean_upper_q32_numerator: i128,
    pub exponent_numerator_q38: u64,
    pub exp_lower_q48: u64,
    pub exp_upper_q48: u64,
    pub value: RiccatiIntervalV1,
    pub projected_child_clock: u8,
    pub projected_child_cost_q32: FixedQ32,
    pub series_terms: u16,
    pub atoms: u16,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiccatiErrorV1 {
    MissingDigest,
    PreferenceDomain,
    Clock,
    Cost,
    Shape,
    Partition,
    DuplicateEvidence,
    ValueDomain,
    Arithmetic,
}

impl fmt::Display for RiccatiErrorV1 {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}
impl Error for RiccatiErrorV1 {}

pub fn riccati_common_clock_profile_digest_v1() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.ndu.riccati-common-clock.uniform64.q38-exp40-q48.q32.v1\
          :mean-before-flow:terminal-cumulative-cost:integer-clock",
    )
}

fn mul(a: u128, b: u128) -> Result<u128, RiccatiErrorV1> {
    a.checked_mul(b).ok_or(RiccatiErrorV1::Arithmetic)
}

fn ceil(numerator: u128, denominator: u128) -> Result<u128, RiccatiErrorV1> {
    if denominator == 0 {
        return Err(RiccatiErrorV1::Arithmetic);
    }
    let base = numerator / denominator;
    base.checked_add(u128::from(!numerator.is_multiple_of(denominator)))
        .ok_or(RiccatiErrorV1::Arithmetic)
}

/// e^(U/2^38), U in [0,54*2^32]. No platform floating exponential.
fn exp_bounds(u: u128) -> Result<(u128, u128), RiccatiErrorV1> {
    if u > 54 * Q as u128 {
        return Err(RiccatiErrorV1::PreferenceDomain);
    }
    if u == 0 {
        return Ok((S, S));
    }
    let (mut lower, mut upper, mut lo_term, mut hi_term) = (S, S, S, S);
    for n in 1..=TERMS {
        let denominator = mul(u128::from(n), EXP_DENOMINATOR)?;
        lo_term = mul(lo_term, u)? / denominator;
        hi_term = ceil(mul(hi_term, u)?, denominator)?;
        lower = lower
            .checked_add(lo_term)
            .ok_or(RiccatiErrorV1::Arithmetic)?;
        upper = upper
            .checked_add(hi_term)
            .ok_or(RiccatiErrorV1::Arithmetic)?;
    }
    let tail_numerator = mul(mul(hi_term, u)?, /*b*/ 42)?;
    let tail_denominator = mul(/*a*/ 41, mul(/*a*/ 42, EXP_DENOMINATOR)? - u)?;
    upper = upper
        .checked_add(ceil(tail_numerator, tail_denominator)?)
        .ok_or(RiccatiErrorV1::Arithmetic)?;
    if upper < lower || upper - lower > 54 || upper >= 5 * S / 2 {
        return Err(RiccatiErrorV1::Arithmetic);
    }
    Ok((lower, upper))
}

#[derive(Clone, Copy)]
enum MagnitudeRounding {
    Down,
    Up,
}

/// Return one outward endpoint using nonnegative magnitude, never signed / ceil.
/// z=-sum(count*child_raw), so the conditional mean is -z/(mass*2^32).
fn flow_endpoint(
    e: u128,
    z: u128,
    mass: u32,
    rounding: MagnitudeRounding,
) -> Result<FixedQ32, RiccatiErrorV1> {
    let numerator = mul(mul(mul(/*a*/ 4, e)?, z)?, Q as u128)?;
    let denominator = mul(mul(mul(/*a*/ 4, S)?, u128::from(mass))?, Q as u128)?
        .checked_add(mul(e - S, z)?)
        .ok_or(RiccatiErrorV1::Arithmetic)?;
    let magnitude = match rounding {
        MagnitudeRounding::Up => ceil(numerator, denominator)?,
        MagnitudeRounding::Down => numerator / denominator,
    };
    let raw = i64::try_from(magnitude).map_err(|_| RiccatiErrorV1::Arithmetic)?;
    Ok(FixedQ32::from_raw(-raw))
}

/// The sole subtraction of cumulative utility fees is at terminal assessment.
pub fn riccati_terminal_assessment_v1(
    gross_assessment: FixedQ32,
    cumulative_cost: FixedQ32,
) -> Result<RiccatiIntervalV1, RiccatiErrorV1> {
    if cumulative_cost.raw() < 0 || cumulative_cost.raw() > 4 * Q {
        return Err(RiccatiErrorV1::Cost);
    }
    let raw = gross_assessment
        .raw()
        .checked_sub(cumulative_cost.raw())
        .ok_or(RiccatiErrorV1::Arithmetic)?;
    RiccatiIntervalV1::point(FixedQ32::from_raw(raw))
}

/// Evaluate F_exp(4ad)(E[child]) with all costs already inside each child value.
/// The projected clock/cost are NOT evidence that a physical service completed.
pub fn evaluate_riccati_common_clock_v1(
    context: &RiccatiContextV1,
    service: &RiccatiServiceV1,
) -> Result<RiccatiServiceReceiptV1, RiccatiErrorV1> {
    let digests = [
        context.objective_digest,
        context.units_digest,
        context.conditional_law_digest,
        context.continuation_digest,
        context.preference_digest,
    ];
    if digests.iter().any(|d| d.is_zero()) {
        return Err(RiccatiErrorV1::MissingDigest);
    }
    if context
        .preference_axes_q32
        .iter()
        .any(|p| p.raw() < -Q || p.raw() > Q)
    {
        return Err(RiccatiErrorV1::PreferenceDomain);
    }
    let child_clock = context
        .clock
        .checked_add(service.duration)
        .ok_or(RiccatiErrorV1::Clock)?;
    if service.duration > 9
        || context.clock > context.deadline
        || context.deadline > RICCATI_MAX_CLOCK_V1
        || child_clock > context.deadline
    {
        return Err(RiccatiErrorV1::Clock);
    }
    let child_cost = context
        .accumulated_cost_q32
        .raw()
        .checked_add(service.terminal_fee_q32.raw())
        .ok_or(RiccatiErrorV1::Cost)?;
    if context.accumulated_cost_q32.raw() < 0
        || service.terminal_fee_q32.raw() < 0
        || child_cost > 4 * Q
    {
        return Err(RiccatiErrorV1::Cost);
    }
    if context.world_mask == 0
        || service.children.is_empty()
        || service.children.len() > RICCATI_MAX_ATOMS_V1
    {
        return Err(RiccatiErrorV1::Shape);
    }
    let mut seen = BTreeSet::new();
    let (mut partition, mut lo_sum, mut hi_sum) = (0_u64, 0_i128, 0_i128);
    let mut bytes = b"hepta.ndu.riccati-service.v1\0".to_vec();
    bytes.extend_from_slice(riccati_common_clock_profile_digest_v1().as_array());
    for d in digests {
        bytes.extend_from_slice(d.as_array());
    }
    bytes.extend_from_slice(&context.world_mask.to_be_bytes());
    for p in context.preference_axes_q32 {
        bytes.extend_from_slice(&p.raw().to_be_bytes());
    }
    bytes.extend_from_slice(&[context.clock, context.deadline, service.duration]);
    bytes.extend_from_slice(&context.accumulated_cost_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&service.terminal_fee_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&(service.children.len() as u64).to_be_bytes());
    for child in &service.children {
        child.value.validate()?;
        if child.evidence_digest.is_zero() || !seen.insert(*child.evidence_digest.as_array()) {
            return Err(RiccatiErrorV1::DuplicateEvidence);
        }
        if child.world_mask == 0
            || child.world_mask & !context.world_mask != 0
            || child.world_mask & partition != 0
        {
            return Err(RiccatiErrorV1::Partition);
        }
        if child.child_clock != child_clock {
            return Err(RiccatiErrorV1::Clock);
        }
        if child.child_accumulated_cost_q32.raw() != child_cost {
            return Err(RiccatiErrorV1::Cost);
        }
        partition |= child.world_mask;
        let count = i128::from(child.world_mask.count_ones());
        let lo = count
            .checked_mul(i128::from(child.value.lower.raw()))
            .ok_or(RiccatiErrorV1::Arithmetic)?;
        let hi = count
            .checked_mul(i128::from(child.value.upper.raw()))
            .ok_or(RiccatiErrorV1::Arithmetic)?;
        lo_sum = lo_sum.checked_add(lo).ok_or(RiccatiErrorV1::Arithmetic)?;
        hi_sum = hi_sum.checked_add(hi).ok_or(RiccatiErrorV1::Arithmetic)?;
        bytes.extend_from_slice(child.evidence_digest.as_array());
        bytes.extend_from_slice(&child.world_mask.to_be_bytes());
        bytes.extend_from_slice(&child.value.lower.raw().to_be_bytes());
        bytes.extend_from_slice(&child.value.upper.raw().to_be_bytes());
        bytes.extend_from_slice(&[child.child_clock]);
        bytes.extend_from_slice(&child.child_accumulated_cost_q32.raw().to_be_bytes());
    }
    if partition != context.world_mask {
        return Err(RiccatiErrorV1::Partition);
    }
    let mass = context.world_mask.count_ones();
    let p = context.preference_axes_q32;
    let u = u128::try_from((4 * Q - p[0].raw() - p[1].raw()) * i64::from(service.duration))
        .map_err(|_| RiccatiErrorV1::Arithmetic)?;
    let (elo, ehi) = exp_bounds(u)?;
    let zlo = u128::try_from(-lo_sum).map_err(|_| RiccatiErrorV1::Arithmetic)?;
    let zhi = u128::try_from(-hi_sum).map_err(|_| RiccatiErrorV1::Arithmetic)?;
    let value = RiccatiIntervalV1 {
        lower: flow_endpoint(ehi, zlo, mass, MagnitudeRounding::Up)?,
        upper: flow_endpoint(elo, zhi, mass, MagnitudeRounding::Down)?,
    };
    value.validate()?;
    bytes.extend_from_slice(&value.lower.raw().to_be_bytes());
    bytes.extend_from_slice(&value.upper.raw().to_be_bytes());
    Ok(RiccatiServiceReceiptV1 {
        profile_digest: riccati_common_clock_profile_digest_v1(),
        evidence_digest: Digest32::of_bytes(&bytes),
        mass,
        mean_lower_q32_numerator: lo_sum,
        mean_upper_q32_numerator: hi_sum,
        exponent_numerator_q38: u64::try_from(u).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exp_lower_q48: u64::try_from(elo).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exp_upper_q48: u64::try_from(ehi).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        value,
        projected_child_clock: child_clock,
        projected_child_cost_q32: FixedQ32::from_raw(child_cost),
        series_terms: if u == 0 { 0 } else { TERMS },
        atoms: service.children.len() as u16,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "riccati_common_clock_tests.rs"]
mod tests;
