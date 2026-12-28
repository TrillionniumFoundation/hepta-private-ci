//! Outward Q32 derivatives of the smooth Riccati extension, not of rounding.
//! Inputs come only from a retained successful canonical service receipt.

use super::RiccatiCotangentQ32V1 as Interval;
use super::RiccatiGraphCreditErrorV1 as Error;

pub(super) const Q: i128 = 1_i128 << 32;
const S: u128 = 1_u128 << 48;
// A bounded diagnostic range, not a saturation rule. Exceeding it rejects.
const LIMIT: i128 = 1_i128 << 48;

pub(super) fn interval(lower: i128, upper: i128) -> Result<Interval, Error> {
    if lower > upper || lower < -LIMIT || upper > LIMIT {
        return Err(Error::Arithmetic);
    }
    Ok(Interval {
        lower_raw: i64::try_from(lower).map_err(|_| Error::Arithmetic)?,
        upper_raw: i64::try_from(upper).map_err(|_| Error::Arithmetic)?,
    })
}

pub(super) fn add(left: Interval, right: Interval) -> Result<Interval, Error> {
    interval(
        i128::from(left.lower_raw) + i128::from(right.lower_raw),
        i128::from(left.upper_raw) + i128::from(right.upper_raw),
    )
}

pub(super) fn product(left: Interval, right: Interval) -> Result<Interval, Error> {
    let values = [
        i128::from(left.lower_raw) * i128::from(right.lower_raw),
        i128::from(left.lower_raw) * i128::from(right.upper_raw),
        i128::from(left.upper_raw) * i128::from(right.lower_raw),
        i128::from(left.upper_raw) * i128::from(right.upper_raw),
    ];
    let lower = *values.iter().min().ok_or(Error::Arithmetic)?;
    let upper = *values.iter().max().ok_or(Error::Arithmetic)?;
    interval(lower.div_euclid(Q), -(-upper).div_euclid(Q))
}

pub(super) fn probability(value: Interval, count: u32, total: u32) -> Result<Interval, Error> {
    if value.lower_raw < 0 || count == 0 || count > total {
        return Err(Error::Binding);
    }
    let denominator = i128::from(total);
    let lower = i128::from(value.lower_raw) * i128::from(count);
    let upper = i128::from(value.upper_raw) * i128::from(count);
    interval(
        lower.div_euclid(denominator),
        -(-upper).div_euclid(denominator),
    )
}

fn mul(left: u128, right: u128) -> Result<u128, Error> {
    left.checked_mul(right).ok_or(Error::Arithmetic)
}

fn ceil(numerator: u128, denominator: u128) -> Result<u128, Error> {
    if denominator == 0 {
        return Err(Error::Arithmetic);
    }
    let base = numerator / denominator;
    base.checked_add(u128::from(!numerator.is_multiple_of(denominator)))
        .ok_or(Error::Arithmetic)
}

/// F_m and F_logE, with D = 4 + (E - 1)(-m).
/// The Q48 E bounds and Q32 mean bounds include the original primal errors.
pub(super) fn derivatives(
    mean: crate::RiccatiIntervalV1,
    exp_lower_q48: u64,
    exp_upper_q48: u64,
) -> Result<(Interval, Interval), Error> {
    let lo = i128::from(mean.lower.raw());
    let hi = i128::from(mean.upper.raw());
    let elo = u128::from(exp_lower_q48);
    let ehi = u128::from(exp_upper_q48);
    if lo < -4 * Q || hi > 0 || lo > hi || elo < S || elo > ehi || ehi >= 5 * S / 2 {
        return Err(Error::Binding);
    }
    let q = Q as u128;
    let xmin = u128::try_from(-hi).map_err(|_| Error::Arithmetic)?;
    let xmax = u128::try_from(-lo).map_err(|_| Error::Arithmetic)?;
    let dlo = 4 * q + mul(elo - S, xmin)? / S;
    let dhi = 4 * q + ceil(mul(ehi - S, xmax)?, S)?;
    // 16 * e * Q^3 / S = 16 * e * S; numerator < 2^102.
    let a_lower = mul(mul(/*left*/ 16, elo)?, S)? / mul(dhi, dhi)?;
    let a_upper = ceil(mul(mul(/*left*/ 16, ehi)?, S)?, mul(dlo, dlo)?)?;
    let a = interval(
        i128::try_from(a_lower).map_err(|_| Error::Arithmetic)?,
        i128::try_from(a_upper).map_err(|_| Error::Arithmetic)?,
    )?;
    let at_min = mul(xmin, 4 * q - xmin)?;
    let at_max = mul(xmax, 4 * q - xmax)?;
    let h_min = at_min.min(at_max);
    let h_max = if xmin <= 2 * q && 2 * q <= xmax {
        4 * q * q
    } else {
        at_min.max(at_max)
    };
    // F_logE = -F_m * x(4-x)/4; retain the sign before outward rounding.
    let magnitude_lower = mul(a_lower, h_min)? / (4 * q * q);
    let magnitude_upper = ceil(mul(a_upper, h_max)?, 4 * q * q)?;
    let b = interval(
        -i128::try_from(magnitude_upper.min(q)).map_err(|_| Error::Arithmetic)?,
        -i128::try_from(magnitude_lower).map_err(|_| Error::Arithmetic)?,
    )?;
    Ok((a, b))
}

#[cfg(test)]
#[path = "riccati_credit_bounds_tests.rs"]
mod tests;
