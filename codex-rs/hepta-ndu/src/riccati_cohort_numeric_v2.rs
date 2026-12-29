//! Pure counted transport for an already validated V2 event edge set.
//! This is not a V1 service receipt: it has no invented common child cost.
//! Callers must precharge their same episode meter before invoking this helper.

use super::MagnitudeRounding;
use super::Q;
use super::RiccatiErrorV1;
use super::RiccatiIntervalV1;
use super::TERMS;
use super::ceil;
use super::exp_bounds;
use super::flow_endpoint;
use codex_hepta_types::FixedQ32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CohortTransportArithmeticV2 {
    pub sample_count: u32,
    pub lower_sum_raw: i128,
    pub upper_sum_raw: i128,
    pub mean_interval: RiccatiIntervalV1,
    pub mean_rounding_extra_raw_numerator: u32,
    pub exponent_numerator_q38: u64,
    pub exp_lower_q48: u64,
    pub exp_upper_q48: u64,
    pub value: RiccatiIntervalV1,
    pub series_terms: u16,
}

/// All arguments are numerical, not a physical observation or source authority.
/// This reproduces the original counted mean enclosure before mass=1 endpoints.
pub(crate) fn transport_counted_sums_v2(
    preference: [FixedQ32; 2],
    duration: u8,
    mass: u32,
    lo_sum: i128,
    hi_sum: i128,
) -> Result<CohortTransportArithmeticV2, RiccatiErrorV1> {
    if !(1..=16_384).contains(&mass) {
        return Err(RiccatiErrorV1::Shape);
    }
    if duration > 9 {
        return Err(RiccatiErrorV1::Clock);
    }
    if preference.iter().any(|p| !(-Q..=Q).contains(&p.raw())) {
        return Err(RiccatiErrorV1::PreferenceDomain);
    }
    let minimum = -4 * i128::from(Q) * i128::from(mass);
    if lo_sum < minimum || hi_sum > 0 || lo_sum > hi_sum {
        return Err(RiccatiErrorV1::ValueDomain);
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
    let u =
        u128::try_from((4 * Q - preference[0].raw() - preference[1].raw()) * i64::from(duration))
            .map_err(|_| RiccatiErrorV1::Arithmetic)?;
    let (elo, ehi) = exp_bounds(u)?;
    let value = RiccatiIntervalV1 {
        lower: flow_endpoint(ehi, lower_magnitude, 1, MagnitudeRounding::Up)?,
        upper: flow_endpoint(elo, upper_magnitude, 1, MagnitudeRounding::Down)?,
    };
    value.validate()?;
    Ok(CohortTransportArithmeticV2 {
        sample_count: mass,
        lower_sum_raw: lo_sum,
        upper_sum_raw: hi_sum,
        mean_interval,
        mean_rounding_extra_raw_numerator: u32::try_from(extra)
            .map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exponent_numerator_q38: u64::try_from(u).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exp_lower_q48: u64::try_from(elo).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        exp_upper_q48: u64::try_from(ehi).map_err(|_| RiccatiErrorV1::Arithmetic)?,
        value,
        series_terms: if u == 0 { 0 } else { TERMS },
    })
}
