//! Finite binary64 RN-even operations with integer intermediates.
//!
//! This follows the existing HIA RN64 specification: separate product/add
//! rounding, gradual underflow, signed zero and first-error ordered reduction.
//! A 53-bit product fits u128 exactly; no host floating-point mode is consulted.

const SIGN: u64 = 1 << 63;
const FRACTION: u64 = (1 << 52) - 1;
const MAGNITUDE: u64 = !SIGN;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Rn64Error {
    InvalidInput,
    Overflow,
}

pub(crate) const fn finite(word: u64) -> bool {
    (word >> 52) & 2047 != 2047
}

fn shift_jam(value: u128, distance: u32) -> u128 {
    if distance == 0 {
        value
    } else if distance < 128 {
        (value >> distance) | u128::from(value & ((1_u128 << distance) - 1) != 0)
    } else {
        u128::from(value != 0)
    }
}

fn pack(sign: u64, mut exponent: i32, mut extended: u128) -> Result<u64, Rn64Error> {
    if extended == 0 {
        return Ok(sign << 63);
    }
    if extended >= 1_u128 << 56 {
        extended = shift_jam(extended, /*distance*/ 1);
        exponent += 1;
    }
    while extended < 1_u128 << 55 && exponent > 1 {
        extended <<= 1;
        exponent -= 1;
    }
    if exponent < 1 {
        extended = shift_jam(extended, (1 - exponent) as u32);
        exponent = 1;
    }
    let guard = extended & 7;
    let mut mantissa = (extended >> 3) as u64;
    if guard > 4 || (guard == 4 && mantissa & 1 != 0) {
        mantissa += 1;
    }
    if mantissa >= 1 << 53 {
        mantissa >>= 1;
        exponent += 1;
    }
    if exponent >= 2047 {
        return Err(Rn64Error::Overflow);
    }
    let raw_exponent = if mantissa < 1 << 52 {
        0
    } else {
        exponent as u64
    };
    Ok((sign << 63) | (raw_exponent << 52) | (mantissa & FRACTION))
}

pub(crate) fn add(mut left: u64, mut right: u64) -> Result<u64, Rn64Error> {
    if !finite(left) || !finite(right) {
        return Err(Rn64Error::InvalidInput);
    }
    if left & MAGNITUDE < right & MAGNITUDE {
        std::mem::swap(&mut left, &mut right);
    }
    let left_raw = ((left >> 52) & 2047) as i32;
    let right_raw = ((right >> 52) & 2047) as i32;
    let exponent = left_raw.max(1);
    let a = u128::from((left & FRACTION) | (u64::from(left_raw != 0) << 52)) << 3;
    let b = u128::from((right & FRACTION) | (u64::from(right_raw != 0) << 52)) << 3;
    let b = shift_jam(b, (exponent - right_raw.max(1)) as u32);
    if left >> 63 == right >> 63 {
        pack(left >> 63, exponent, a + b)
    } else if a == b {
        Ok(0)
    } else {
        pack(left >> 63, exponent, a - b)
    }
}

fn normalized(word: u64) -> (u128, i32) {
    let raw = ((word >> 52) & 2047) as i32;
    let mut exponent = raw.max(1);
    let mut mantissa = u128::from((word & FRACTION) | (u64::from(raw != 0) << 52));
    while mantissa < 1_u128 << 52 {
        mantissa <<= 1;
        exponent -= 1;
    }
    (mantissa, exponent)
}

pub(crate) fn multiply(left: u64, right: u64) -> Result<u64, Rn64Error> {
    if !finite(left) || !finite(right) {
        return Err(Rn64Error::InvalidInput);
    }
    let sign = (left ^ right) >> 63;
    if left & MAGNITUDE == 0 || right & MAGNITUDE == 0 {
        return Ok(sign << 63);
    }
    let (a, ea) = normalized(left);
    let (b, eb) = normalized(right);
    let product = a * b;
    let high = product >= 1_u128 << 105;
    let distance = if high { 50 } else { 49 };
    pack(
        sign,
        ea + eb - 1023 + i32::from(high),
        shift_jam(product, distance),
    )
}

pub(crate) fn dot53(left: &[u64], right: &[u64]) -> Result<u64, Rn64Error> {
    if left.len() != 53 || right.len() != 53 {
        return Err(Rn64Error::InvalidInput);
    }
    let mut total = 0;
    for (&a, &b) in left.iter().zip(right) {
        total = add(total, multiply(a, b)?)?;
    }
    Ok(total)
}

#[cfg(test)]
#[path = "hcsn_rn64_v3_tests.rs"]
mod tests;
