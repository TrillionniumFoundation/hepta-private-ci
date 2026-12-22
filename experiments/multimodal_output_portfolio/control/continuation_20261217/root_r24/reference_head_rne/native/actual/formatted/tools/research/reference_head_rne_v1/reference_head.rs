// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! New binary32 reference profile, independent of hardware float and MKL.
//!
//! Inputs and outputs are IEEE binary32 words. Every primitive rounds the exact
//! finite result to nearest, ties to even, with gradual underflow. No fused
//! multiply-add, reassociation, transcendental library, global mode, IO or AD.
//! The caller owns complete checkpoint identity and exact whole-theta ball
//! admission. This profile never changes or certifies a historical J1/J2 run.

pub const PROFILE: &str = "hepta.head-rational-rne-binary32.v1";
pub const WIDTH: usize = 16;
pub const OUTPUTS: usize = 3072;
pub const PARAMETER_BYTES: usize = (OUTPUTS * WIDTH + OUTPUTS) * 4;
pub const REQUEST_BYTES: usize = 8 + WIDTH * 4;
pub const RESPONSE_BYTES: usize = 4 + OUTPUTS * 4;
const SIGN: u32 = 0x8000_0000;
const ABS: u32 = 0x7fff_ffff;
const ONE: u32 = 0x3f80_0000;
const FOUR: u32 = 0x4080_0000;
const LIMIT: u32 = 0x3f90_0000; // exact 9/8
const NINE: u32 = 0x4110_0000;
const TWENTY_SEVEN: u32 = 0x41d8_0000;
pub const DELTA_BITS: [u32; WIDTH] = [
    0xbd80_0000,
    0xbd5d_ddde,
    0xbd3b_bbbc,
    0xbd19_999a,
    0xbcee_eeef,
    0xbcaa_aaab,
    0xbc4c_cccd,
    0xbb88_8889,
    0x3b88_8889,
    0x3c4c_cccd,
    0x3caa_aaab,
    0x3cee_eeef,
    0x3d19_999a,
    0x3d3b_bbbc,
    0x3d5d_ddde,
    0x3d80_0000,
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    NonFinite,
    Overflow,
    DivisionByZero,
    OutOfDomain,
    Shape,
    InvalidRequest,
    ParameterRange,
}

/// Decode finite words as (-1)^sign * mantissa * 2^exponent.
fn parts(word: u32) -> Result<(bool, u64, i32), Error> {
    let field = (word >> 23) & 255;
    if field == 255 {
        return Err(Error::NonFinite);
    }
    let fraction = u64::from(word & 0x007f_ffff);
    if field == 0 {
        Ok((word & SIGN != 0, fraction, -149))
    } else {
        Ok((word & SIGN != 0, fraction | 0x0080_0000, field as i32 - 150))
    }
}

/// Exact integer quotient rounding; the right shift is never a masked shift.
fn right_even(value: u64, shift: u32) -> u64 {
    if shift == 0 {
        return value;
    }
    if shift > 64 {
        return 0;
    }
    if shift == 64 {
        return u64::from(value > (1_u64 << 63));
    }
    let quotient = value >> shift;
    let remainder = value & ((1_u64 << shift) - 1);
    let half = 1_u64 << (shift - 1);
    quotient + u64::from(remainder > half || (remainder == half && quotient & 1 != 0))
}

/// All call sites have magnitude below 2^57; shifts preserve at most 24 bits.
fn encode(sign: bool, magnitude: u64, exponent: i32) -> Result<u32, Error> {
    let sign_word = if sign { SIGN } else { 0 };
    if magnitude == 0 {
        return Ok(sign_word);
    }
    let top = 63 - magnitude.leading_zeros();
    let mut power = top as i32 + exponent;
    if power > 127 {
        return Err(Error::Overflow);
    }
    if power >= -126 {
        let mut mantissa = if top > 23 {
            right_even(magnitude, top - 23)
        } else {
            magnitude << (23 - top)
        };
        if mantissa == 1_u64 << 24 {
            mantissa >>= 1;
            power += 1;
            if power > 127 {
                return Err(Error::Overflow);
            }
        }
        return Ok(sign_word | ((power + 127) as u32) << 23 | (mantissa as u32 & 0x007f_ffff));
    }
    let shift = -149 - exponent;
    let mantissa = if shift > 0 {
        right_even(magnitude, shift as u32)
    } else {
        magnitude << ((-shift) as u32)
    };
    // 2^23 here is exactly the smallest normal value, with field == 1.
    Ok(sign_word | mantissa as u32)
}

/// Separate RN-even add, including signed zeros and exact cancellation.
pub fn add_bits(a: u32, b: u32) -> Result<u32, Error> {
    let (sa, ma, ea) = parts(a)?;
    let (sb, mb, eb) = parts(b)?;
    if ma == 0 && mb == 0 {
        return Ok(if sa && sb { SIGN } else { 0 });
    }
    if ma == 0 {
        return Ok(b);
    }
    if mb == 0 {
        return Ok(a);
    }
    if ea - eb > 32 {
        return Ok(a);
    }
    if eb - ea > 32 {
        return Ok(b);
    }
    let common = ea.min(eb);
    let aa = (ma << (ea - common) as u32) as i64;
    let bb = (mb << (eb - common) as u32) as i64;
    let sum = (if sa { -aa } else { aa }) + (if sb { -bb } else { bb });
    encode(sum < 0, sum.unsigned_abs(), common)
}

/// A 24-by-24-bit product is exact in u64 before the one output rounding.
pub fn mul_bits(a: u32, b: u32) -> Result<u32, Error> {
    let (sa, ma, ea) = parts(a)?;
    let (sb, mb, eb) = parts(b)?;
    encode(sa ^ sb, ma * mb, ea + eb)
}

fn ratio_even(numerator: u64, denominator: u64) -> u64 {
    let quotient = numerator / denominator;
    let remainder = numerator % denominator;
    let complement = denominator - remainder;
    quotient + u64::from(remainder > complement || (remainder == complement && quotient & 1 != 0))
}

/// Normalized division needs at most 48 numerator bits. Tiny subnormal results
/// use an exact < half-min-subnormal test before any large shift.
pub fn div_bits(a: u32, b: u32) -> Result<u32, Error> {
    let (sa, ma, ea) = parts(a)?;
    let (sb, mb, eb) = parts(b)?;
    if mb == 0 {
        return Err(Error::DivisionByZero);
    }
    let sign = sa ^ sb;
    if ma == 0 {
        return Ok(if sign { SIGN } else { 0 });
    }
    let mut ratio_power = (63 - ma.leading_zeros()) as i32 - (63 - mb.leading_zeros()) as i32;
    let below = if ratio_power >= 0 {
        ma < (mb << ratio_power as u32)
    } else {
        (ma << ((-ratio_power) as u32)) < mb
    };
    if below {
        ratio_power -= 1;
    }
    let power = ratio_power + ea - eb;
    if power > 127 {
        return Err(Error::Overflow);
    }
    if power >= -126 {
        let numerator = ma << (23 - ratio_power) as u32;
        return encode(sign, ratio_even(numerator, mb), power - 23);
    }
    let shift = ea - eb + 149;
    let (numerator, denominator) = if shift >= 0 {
        (ma << shift as u32, mb)
    } else {
        let right = (-shift) as u32;
        if right > 24 {
            return Ok(if sign { SIGN } else { 0 });
        }
        (ma, mb << right)
    };
    encode(sign, ratio_even(numerator, denominator), -149)
}

/// Six separately rounded operations for x*(27+x*x)/(27+9*x*x).
pub fn rational_tanh_bits(x: u32) -> Result<u32, Error> {
    parts(x)?;
    if (x & ABS) > LIMIT {
        return Err(Error::OutOfDomain);
    }
    let square = mul_bits(x, x)?;
    let numerator_factor = add_bits(TWENTY_SEVEN, square)?;
    let numerator = mul_bits(x, numerator_factor)?;
    let denominator_term = mul_bits(NINE, square)?;
    let denominator = add_bits(TWENTY_SEVEN, denominator_term)?;
    div_bits(numerator, denominator)
}

/// Bias first, then exactly 16 rounded products and 16 rounded additions.
pub fn affine16_bits(
    weights: &[u32; WIDTH],
    inputs: &[u32; WIDTH],
    bias: u32,
) -> Result<u32, Error> {
    parts(bias)?;
    let mut sum = bias;
    for index in 0..WIDTH {
        let product = mul_bits(weights[index], inputs[index])?;
        sum = add_bits(sum, product)?;
    }
    Ok(sum)
}

fn read_word(bytes: &[u8], offset: usize) -> u32 {
    u32::from_le_bytes([
        bytes[offset],
        bytes[offset + 1],
        bytes[offset + 2],
        bytes[offset + 3],
    ])
}

/// Fixed parameter wire: W[3072][16] row-major, then b[3072], all LE words.
/// Public input is a finite cube; sigma is -1, 0 or 1. Parameter identity and
/// whole-theta ball qualification are external mandatory protocol conditions.
pub fn image_head_bits(
    parameters: &[u8],
    h: &[u32; WIDTH],
    sigma: i32,
) -> Result<[u32; OUTPUTS], Error> {
    if parameters.len() != PARAMETER_BYTES {
        return Err(Error::Shape);
    }
    if !(-1..=1).contains(&sigma) {
        return Err(Error::InvalidRequest);
    }
    for value in h {
        parts(*value)?;
        if (*value & ABS) > ONE {
            return Err(Error::OutOfDomain);
        }
    }
    for bytes in parameters.chunks_exact(4) {
        let word = read_word(bytes, 0);
        parts(word)?;
        if (word & ABS) > FOUR {
            return Err(Error::ParameterRange);
        }
    }
    let mut private = *h;
    if sigma != 0 {
        for index in 0..WIDTH {
            let delta = DELTA_BITS[index] ^ if sigma < 0 { SIGN } else { 0 };
            private[index] = rational_tanh_bits(add_bits(h[index], delta)?)?;
        }
    }
    let mut output = [0_u32; OUTPUTS];
    let mut row = [0_u32; WIDTH];
    for index in 0..OUTPUTS {
        for column in 0..WIDTH {
            row[column] = read_word(parameters, (index * WIDTH + column) * 4);
        }
        let bias = read_word(parameters, (OUTPUTS * WIDTH + index) * 4);
        output[index] = rational_tanh_bits(affine16_bits(&row, &private, bias)?)?;
    }
    Ok(output)
}

/// Safe host byte adapter; no raw pointers, files, schema changes or dispatch.
/// On any rejection response bytes remain untouched.
pub fn run_bytes(parameters: &[u8], request: &[u8], response: &mut [u8]) -> Result<(), Error> {
    if parameters.len() != PARAMETER_BYTES
        || request.len() != REQUEST_BYTES
        || response.len() != RESPONSE_BYTES
    {
        return Err(Error::Shape);
    }
    if &request[..4] != b"HRF1" {
        return Err(Error::InvalidRequest);
    }
    let sigma = read_word(request, 4) as i32;
    let mut h = [0_u32; WIDTH];
    for (index, value) in h.iter_mut().enumerate() {
        *value = read_word(request, 8 + index * 4);
    }
    let output = image_head_bits(parameters, &h, sigma)?;
    response[..4].copy_from_slice(b"HRO1");
    for (index, value) in output.iter().enumerate() {
        response[4 + index * 4..8 + index * 4].copy_from_slice(&value.to_le_bytes());
    }
    Ok(())
}
