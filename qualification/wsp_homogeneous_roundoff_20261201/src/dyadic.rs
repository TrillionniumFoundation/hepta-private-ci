//! Bounded exact signed dyadics. No floating-point operation occurs in this module.
use crate::Error;
use crate::Result;
use crate::Work;
use std::cmp::Ordering;

pub const MAX_BITS: usize = 16_384;
pub const MAX_ABS_EXPONENT: i32 = 32_768;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Dyadic {
    negative: bool,
    // Little-endian base-2^32 magnitude, canonical odd low word for nonzero values.
    magnitude: Vec<u32>,
    exponent: i32,
}

fn bits(a: &[u32]) -> usize {
    a.last().map_or(0, |x| {
        32 * (a.len() - 1) + (32 - x.leading_zeros() as usize)
    })
}
fn trim(a: &mut Vec<u32>) {
    while a.last() == Some(&0) {
        a.pop();
    }
}
fn cmp_nat(a: &[u32], b: &[u32]) -> Ordering {
    a.len()
        .cmp(&b.len())
        .then_with(|| a.iter().rev().cmp(b.iter().rev()))
}
fn shift_left(a: &[u32], n: usize, w: &mut Work) -> Result<Vec<u32>> {
    if a.is_empty() {
        return Ok(Vec::new());
    }
    if bits(a).checked_add(n).ok_or(Error::Capacity)? > MAX_BITS {
        return Err(Error::Capacity);
    }
    let whole = n / 32;
    let rem = n % 32;
    w.charge("integer_shift_limbs", (a.len() + whole + 1) as u64)?;
    let mut out = vec![0; a.len() + whole + usize::from(rem != 0)];
    let mut carry = 0u64;
    for (i, x) in a.iter().enumerate() {
        let value = ((*x as u64) << rem) | carry;
        out[i + whole] = value as u32;
        carry = value >> 32;
    }
    if rem != 0 {
        out[a.len() + whole] = carry as u32;
    }
    trim(&mut out);
    Ok(out)
}
fn add_nat(a: &[u32], b: &[u32], w: &mut Work) -> Result<Vec<u32>> {
    let n = a.len().max(b.len());
    w.charge("integer_add_limbs", (n + 1) as u64)?;
    let mut out = Vec::with_capacity(n + 1);
    let mut carry = 0u64;
    for i in 0..n {
        let value =
            a.get(i).copied().unwrap_or(0) as u64 + b.get(i).copied().unwrap_or(0) as u64 + carry;
        out.push(value as u32);
        carry = value >> 32;
    }
    if carry != 0 {
        out.push(carry as u32);
    }
    if bits(&out) > MAX_BITS {
        return Err(Error::Capacity);
    }
    Ok(out)
}
fn sub_nat(a: &[u32], b: &[u32], w: &mut Work) -> Result<Vec<u32>> {
    if cmp_nat(a, b) == Ordering::Less {
        return Err(Error::Invalid("unsigned subtraction"));
    }
    w.charge("integer_subtract_limbs", a.len() as u64)?;
    let mut out = Vec::with_capacity(a.len());
    let mut borrow = 0u64;
    for (i, x) in a.iter().enumerate() {
        let sub = b.get(i).copied().unwrap_or(0) as u64 + borrow;
        let value = (*x as u64).wrapping_sub(sub);
        out.push(value as u32);
        borrow = u64::from((*x as u64) < sub);
    }
    if borrow != 0 {
        return Err(Error::Invalid("unsigned borrow"));
    }
    trim(&mut out);
    Ok(out)
}
fn mul_nat(a: &[u32], b: &[u32], w: &mut Work) -> Result<Vec<u32>> {
    if a.is_empty() || b.is_empty() {
        return Ok(Vec::new());
    }
    if bits(a) + bits(b) > MAX_BITS + 1 {
        return Err(Error::Capacity);
    }
    w.charge("integer_multiply_limb_pairs", (a.len() * b.len()) as u64)?;
    let mut out = vec![0u32; a.len() + b.len()];
    for (i, x) in a.iter().enumerate() {
        let mut carry = 0u64;
        for (j, y) in b.iter().enumerate() {
            // (2^32-1)^2+2*(2^32-1)=2^64-1, within u64.
            let value = (*x as u64) * (*y as u64) + out[i + j] as u64 + carry;
            out[i + j] = value as u32;
            carry = value >> 32;
        }
        out[i + b.len()] = carry as u32;
    }
    trim(&mut out);
    if bits(&out) > MAX_BITS {
        return Err(Error::Capacity);
    }
    Ok(out)
}

impl Dyadic {
    fn canonical(negative: bool, mut magnitude: Vec<u32>, mut exponent: i32) -> Result<Self> {
        trim(&mut magnitude);
        if magnitude.is_empty() {
            return Ok(Self::zero());
        }
        if bits(&magnitude) > MAX_BITS {
            return Err(Error::Capacity);
        }
        let whole = magnitude.iter().take_while(|x| **x == 0).count();
        if whole != 0 {
            magnitude.drain(..whole);
        }
        let small = magnitude[0].trailing_zeros();
        let removed = (whole as i32)
            .checked_mul(32)
            .and_then(|x| x.checked_add(small as i32))
            .ok_or(Error::Capacity)?;
        exponent = exponent.checked_add(removed).ok_or(Error::Capacity)?;
        if small != 0 {
            let mut carry = 0u32;
            for x in magnitude.iter_mut().rev() {
                let prior = *x;
                *x = (prior >> small) | carry;
                carry = prior << (32 - small);
            }
            trim(&mut magnitude);
        }
        if !(-MAX_ABS_EXPONENT..=MAX_ABS_EXPONENT).contains(&exponent) {
            return Err(Error::Capacity);
        }
        Ok(Self {
            negative,
            magnitude,
            exponent,
        })
    }
    pub fn zero() -> Self {
        Self {
            negative: false,
            magnitude: Vec::new(),
            exponent: 0,
        }
    }
    pub fn one() -> Self {
        Self {
            negative: false,
            magnitude: vec![1],
            exponent: 0,
        }
    }
    pub fn from_i64(value: i64) -> Self {
        let n = value.unsigned_abs();
        Self::canonical(value < 0, vec![n as u32, (n >> 32) as u32], 0).expect("bounded i64")
    }
    pub fn from_parts(negative: bool, significand: u64, exponent: i32) -> Result<Self> {
        Self::canonical(
            negative,
            vec![significand as u32, (significand >> 32) as u32],
            exponent,
        )
    }
    /// Restricted exact import; never round an unsupported rational through a float.
    pub fn from_ratio_i128(num: i128, den: i128) -> Result<Self> {
        if den <= 0 || !(den as u128).is_power_of_two() {
            return Err(Error::Invalid("dyadic rational denominator required"));
        }
        let n = num.unsigned_abs();
        Self::canonical(
            num < 0,
            vec![
                n as u32,
                (n >> 32) as u32,
                (n >> 64) as u32,
                (n >> 96) as u32,
            ],
            -((den as u128).trailing_zeros() as i32),
        )
    }
    pub fn pow2(exponent: i32) -> Result<Self> {
        Self::canonical(false, vec![1], exponent)
    }
    pub fn is_zero(&self) -> bool {
        self.magnitude.is_empty()
    }
    pub fn is_negative(&self) -> bool {
        self.negative
    }
    pub fn abs(&self) -> Self {
        let mut x = self.clone();
        x.negative = false;
        x
    }
    pub fn neg(&self) -> Self {
        let mut x = self.clone();
        if !x.is_zero() {
            x.negative = !x.negative;
        }
        x
    }
    pub fn scale_pow2(&self, exponent: i32) -> Result<Self> {
        if self.is_zero() {
            return Ok(Self::zero());
        }
        Self::canonical(
            self.negative,
            self.magnitude.clone(),
            self.exponent.checked_add(exponent).ok_or(Error::Capacity)?,
        )
    }
    pub fn add(&self, other: &Self, w: &mut Work) -> Result<Self> {
        w.charge("dyadic_add", 1)?;
        if self.is_zero() {
            return Ok(other.clone());
        }
        if other.is_zero() {
            return Ok(self.clone());
        }
        let e = self.exponent.min(other.exponent);
        let a = shift_left(&self.magnitude, (self.exponent - e) as usize, w)?;
        let b = shift_left(&other.magnitude, (other.exponent - e) as usize, w)?;
        if self.negative == other.negative {
            return Self::canonical(self.negative, add_nat(&a, &b, w)?, e);
        }
        match cmp_nat(&a, &b) {
            Ordering::Equal => Ok(Self::zero()),
            Ordering::Greater => Self::canonical(self.negative, sub_nat(&a, &b, w)?, e),
            Ordering::Less => Self::canonical(other.negative, sub_nat(&b, &a, w)?, e),
        }
    }
    pub fn sub(&self, other: &Self, w: &mut Work) -> Result<Self> {
        self.add(&other.neg(), w)
    }
    pub fn mul(&self, other: &Self, w: &mut Work) -> Result<Self> {
        w.charge("dyadic_multiply", 1)?;
        if self.is_zero() || other.is_zero() {
            return Ok(Self::zero());
        }
        let exponent = self
            .exponent
            .checked_add(other.exponent)
            .ok_or(Error::Capacity)?;
        Self::canonical(
            self.negative ^ other.negative,
            mul_nat(&self.magnitude, &other.magnitude, w)?,
            exponent,
        )
    }
    pub fn cmp(&self, other: &Self, w: &mut Work) -> Result<Ordering> {
        w.charge("dyadic_compare", 1)?;
        if self.negative != other.negative {
            return Ok(if self.negative {
                Ordering::Less
            } else {
                Ordering::Greater
            });
        }
        let e = self.exponent.min(other.exponent);
        let a = shift_left(&self.magnitude, (self.exponent - e) as usize, w)?;
        let b = shift_left(&other.magnitude, (other.exponent - e) as usize, w)?;
        let c = cmp_nat(&a, &b);
        Ok(if self.negative { c.reverse() } else { c })
    }
    pub fn maximum(&self, other: &Self, w: &mut Work) -> Result<Self> {
        Ok(if self.cmp(other, w)? == Ordering::Less {
            other.clone()
        } else {
            self.clone()
        })
    }
    pub fn relu(&self) -> Self {
        if self.negative {
            Self::zero()
        } else {
            self.clone()
        }
    }
    /// Exact for powers of two. Otherwise a conservative power-of-two upper bound,
    /// less than twice the positive exact ratio; no unchecked floating division.
    pub fn upper_ratio(&self, denominator: &Self, w: &mut Work) -> Result<Self> {
        w.charge("upper_ratio", 1)?;
        if self.negative || denominator.negative || denominator.is_zero() {
            return Err(Error::Invalid("nonnegative ratio and positive denominator"));
        }
        if self.is_zero() {
            return Ok(Self::zero());
        }
        if denominator.magnitude.len() == 1 && denominator.magnitude[0] == 1 {
            return self.scale_pow2(-denominator.exponent);
        }
        let a = self
            .exponent
            .checked_add(bits(&self.magnitude) as i32 - 1)
            .ok_or(Error::Capacity)?;
        let b = denominator
            .exponent
            .checked_add(bits(&denominator.magnitude) as i32 - 1)
            .ok_or(Error::Capacity)?;
        let k = a.checked_sub(b).ok_or(Error::Capacity)?;
        let candidate = Self::pow2(k)?;
        let threshold = denominator.mul(&candidate, w)?;
        if self.cmp(&threshold, w)? != Ordering::Greater {
            return Ok(candidate);
        }
        Self::pow2(k.checked_add(1).ok_or(Error::Capacity)?)
    }
}
