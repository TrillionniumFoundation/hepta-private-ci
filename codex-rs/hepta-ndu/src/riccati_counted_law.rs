//! Exact counted-law aggregation with an outward Q32 mean intermediate.
//! Counts are declared empirical evidence, not authenticated population laws.

use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::MagnitudeRounding;
use super::Q;
use super::RICCATI_MAX_CLOCK_V1;
use super::RiccatiErrorV1;
use super::RiccatiIntervalV1;
use super::TERMS;
use super::ceil;
use super::exp_bounds;
use super::flow_endpoint;

pub const RICCATI_COUNTED_MAX_ATOMS_V1: usize = 1024;
pub const RICCATI_COUNTED_MAX_SAMPLES_V1: u32 = 16_384;

/// A separate conditional counted-law context, with no labelled-world mask.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedRiccatiContextV1 {
    pub objective_digest: Digest32,
    pub units_digest: Digest32,
    pub conditional_law_digest: Digest32,
    pub source_counts_digest: Digest32,
    pub continuation_digest: Digest32,
    pub preference_digest: Digest32,
    pub preference_axes_q32: [FixedQ32; 2],
    pub clock: u8,
    pub deadline: u8,
    pub accumulated_cost_q32: FixedQ32,
}

/// Values already include the same complete terminal-cost semantics.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedRiccatiAtomV1 {
    pub atom_digest: Digest32,
    pub evidence_digest: Digest32,
    pub count: u32,
    pub value: RiccatiIntervalV1,
    pub child_clock: u8,
    pub child_accumulated_cost_q32: FixedQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedRiccatiServiceV1 {
    pub duration: u8,
    pub terminal_fee_q32: FixedQ32,
    /// The original declared count, checked against all supplied positive atoms.
    pub sample_count: u32,
    pub children: Vec<CountedRiccatiAtomV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedRiccatiReceiptV1 {
    pub profile_digest: Digest32,
    pub evidence_digest: Digest32,
    pub sample_count: u32,
    pub atoms: u16,
    pub mean_lower_q32_numerator: i128,
    pub mean_upper_q32_numerator: i128,
    pub mean_interval: RiccatiIntervalV1,
    /// Divide by sample_count * 2^32 for the exact excess mean-interval width.
    pub mean_rounding_extra_raw_numerator: u32,
    pub exponent_numerator_q38: u64,
    pub exp_lower_q48: u64,
    pub exp_upper_q48: u64,
    pub value: RiccatiIntervalV1,
    pub projected_child_clock: u8,
    pub projected_child_cost_q32: FixedQ32,
    pub series_terms: u16,
    pub authority: AuthorityPosture,
}

pub fn counted_riccati_profile_digest_v1() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.ndu.riccati-counted.q32-outward-mean.q38-exp40-q48.v1\
          :1024-positive-atoms:16384-samples:terminal-cumulative-cost\
          :integer-clock:caller-declared-empirical-law",
    )
}

/// No world identities, probabilities, terminal fees or old profiles are changed.
/// The projected clock/cost are not evidence of physical service completion.
pub fn evaluate_counted_riccati_v1(
    context: &CountedRiccatiContextV1,
    service: &CountedRiccatiServiceV1,
) -> Result<CountedRiccatiReceiptV1, RiccatiErrorV1> {
    let digests = [
        context.objective_digest,
        context.units_digest,
        context.conditional_law_digest,
        context.source_counts_digest,
        context.continuation_digest,
        context.preference_digest,
    ];
    if digests.iter().any(|digest| digest.is_zero()) {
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
    if service.sample_count == 0
        || service.sample_count > RICCATI_COUNTED_MAX_SAMPLES_V1
        || service.children.is_empty()
        || service.children.len() > RICCATI_COUNTED_MAX_ATOMS_V1
    {
        return Err(RiccatiErrorV1::Shape);
    }
    let (mut atoms, mut evidence) = (BTreeSet::new(), BTreeSet::new());
    let (mut mass, mut lo_sum, mut hi_sum) = (0_u32, 0_i128, 0_i128);
    let mut bytes = b"hepta.ndu.counted-riccati-service.v1\0".to_vec();
    bytes.extend_from_slice(counted_riccati_profile_digest_v1().as_array());
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    for p in context.preference_axes_q32 {
        bytes.extend_from_slice(&p.raw().to_be_bytes());
    }
    bytes.extend_from_slice(&[context.clock, context.deadline, service.duration]);
    bytes.extend_from_slice(&context.accumulated_cost_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&service.terminal_fee_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&service.sample_count.to_be_bytes());
    bytes.extend_from_slice(&(service.children.len() as u64).to_be_bytes());
    for child in &service.children {
        child.value.validate()?;
        if child.atom_digest.is_zero() || child.evidence_digest.is_zero() {
            return Err(RiccatiErrorV1::MissingDigest);
        }
        if !atoms.insert(*child.atom_digest.as_array())
            || !evidence.insert(*child.evidence_digest.as_array())
        {
            return Err(RiccatiErrorV1::DuplicateEvidence);
        }
        if child.count == 0 || child.count > RICCATI_COUNTED_MAX_SAMPLES_V1 {
            return Err(RiccatiErrorV1::Shape);
        }
        mass = mass
            .checked_add(child.count)
            .ok_or(RiccatiErrorV1::Arithmetic)?;
        if mass > service.sample_count {
            return Err(RiccatiErrorV1::Partition);
        }
        if child.child_clock != child_clock {
            return Err(RiccatiErrorV1::Clock);
        }
        if child.child_accumulated_cost_q32.raw() != child_cost {
            return Err(RiccatiErrorV1::Cost);
        }
        let lo = i128::from(child.count)
            .checked_mul(i128::from(child.value.lower.raw()))
            .ok_or(RiccatiErrorV1::Arithmetic)?;
        let hi = i128::from(child.count)
            .checked_mul(i128::from(child.value.upper.raw()))
            .ok_or(RiccatiErrorV1::Arithmetic)?;
        lo_sum = lo_sum.checked_add(lo).ok_or(RiccatiErrorV1::Arithmetic)?;
        hi_sum = hi_sum.checked_add(hi).ok_or(RiccatiErrorV1::Arithmetic)?;
        bytes.extend_from_slice(child.atom_digest.as_array());
        bytes.extend_from_slice(child.evidence_digest.as_array());
        bytes.extend_from_slice(&child.count.to_be_bytes());
        bytes.extend_from_slice(&child.value.lower.raw().to_be_bytes());
        bytes.extend_from_slice(&child.value.upper.raw().to_be_bytes());
        bytes.extend_from_slice(&[child.child_clock]);
        bytes.extend_from_slice(&child.child_accumulated_cost_q32.raw().to_be_bytes());
    }
    if mass != service.sample_count {
        return Err(RiccatiErrorV1::Partition);
    }
    let lower_magnitude = ceil(
        u128::try_from(-lo_sum).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        u128::from(mass),
    )?;
    let upper_magnitude =
        u128::try_from(-hi_sum).map_err(|_| RiccatiErrorV1::Arithmetic)? / u128::from(mass);
    let lower_raw = -i64::try_from(lower_magnitude).map_err(|_| RiccatiErrorV1::Arithmetic)?;
    let upper_raw = -i64::try_from(upper_magnitude).map_err(|_| RiccatiErrorV1::Arithmetic)?;
    let mean_interval = RiccatiIntervalV1 {
        lower: FixedQ32::from_raw(lower_raw),
        upper: FixedQ32::from_raw(upper_raw),
    };
    mean_interval.validate()?;
    let mean_width = upper_raw
        .checked_sub(lower_raw)
        .ok_or(RiccatiErrorV1::Arithmetic)?;
    let inherited_width = hi_sum
        .checked_sub(lo_sum)
        .ok_or(RiccatiErrorV1::Arithmetic)?;
    let extra = i128::from(mass)
        .checked_mul(i128::from(mean_width))
        .and_then(|width| width.checked_sub(inherited_width))
        .ok_or(RiccatiErrorV1::Arithmetic)?;
    if extra < 0 || extra >= 2 * i128::from(mass) {
        return Err(RiccatiErrorV1::Arithmetic);
    }
    let p = context.preference_axes_q32;
    let u = u128::try_from((4 * Q - p[0].raw() - p[1].raw()) * i64::from(service.duration))
        .map_err(|_| RiccatiErrorV1::Arithmetic)?;
    let (elo, ehi) = exp_bounds(u)?;
    // mass=1 is only the pure numeric image of the enclosed mean, not a law.
    let value = RiccatiIntervalV1 {
        lower: flow_endpoint(ehi, lower_magnitude, /*mass*/ 1, MagnitudeRounding::Up)?,
        upper: flow_endpoint(
            elo,
            upper_magnitude,
            /*mass*/ 1,
            MagnitudeRounding::Down,
        )?,
    };
    value.validate()?;
    bytes.extend_from_slice(&lower_raw.to_be_bytes());
    bytes.extend_from_slice(&upper_raw.to_be_bytes());
    bytes.extend_from_slice(&value.lower.raw().to_be_bytes());
    bytes.extend_from_slice(&value.upper.raw().to_be_bytes());
    Ok(CountedRiccatiReceiptV1 {
        profile_digest: counted_riccati_profile_digest_v1(),
        evidence_digest: Digest32::of_bytes(&bytes),
        sample_count: mass,
        atoms: service.children.len() as u16,
        mean_lower_q32_numerator: lo_sum,
        mean_upper_q32_numerator: hi_sum,
        mean_interval,
        mean_rounding_extra_raw_numerator: u32::try_from(extra)
            .map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exponent_numerator_q38: u64::try_from(u).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exp_lower_q48: u64::try_from(elo).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exp_upper_q48: u64::try_from(ehi).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        value,
        projected_child_clock: child_clock,
        projected_child_cost_q32: FixedQ32::from_raw(child_cost),
        series_terms: if u == 0 { 0 } else { TERMS },
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "riccati_counted_law_tests.rs"]
mod tests;
