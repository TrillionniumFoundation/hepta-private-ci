//! Bounded exact arithmetic. Overflow refuses; it never rounds or saturates.
use std::cmp::Ordering;
use std::collections::BTreeMap;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    Invalid(&'static str),
    Overflow,
    Budget,
}
pub type Result<T> = std::result::Result<T, Error>;

#[derive(Clone, Debug)]
pub struct Work {
    pub limit: u64,
    pub attempts: u64,
    pub counts: BTreeMap<&'static str, u64>,
}
impl Work {
    pub fn new(limit: u64) -> Self {
        Self {
            limit,
            attempts: 0,
            counts: BTreeMap::new(),
        }
    }
    pub fn charge(&mut self, name: &'static str) -> Result<()> {
        self.attempts = self.attempts.checked_add(1).ok_or(Error::Overflow)?;
        let old = self.counts.get(name).copied().unwrap_or(0);
        self.counts
            .insert(name, old.checked_add(1).ok_or(Error::Overflow)?);
        if self.attempts > self.limit {
            return Err(Error::Budget);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Hash)]
pub struct Rat {
    num: i128,
    den: i128,
}
fn gcd(mut a: i128, mut b: i128) -> i128 {
    while b != 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    a
}
impl Rat {
    pub const ZERO: Self = Self { num: 0, den: 1 };
    pub const ONE: Self = Self { num: 1, den: 1 };
    pub fn new(num: i128, den: i128) -> Result<Self> {
        if den <= 0 {
            return Err(Error::Invalid("positive denominator required"));
        }
        let abs = num.checked_abs().ok_or(Error::Overflow)?;
        if num == 0 {
            return Ok(Self::ZERO);
        }
        let g = gcd(abs, den);
        Ok(Self {
            num: num / g,
            den: den / g,
        })
    }
    pub fn numerator(self) -> i128 {
        self.num
    }
    pub fn denominator(self) -> i128 {
        self.den
    }
    pub fn nonnegative(self) -> bool {
        self.num >= 0
    }
    pub fn positive(self) -> bool {
        self.num > 0
    }
    pub fn zero(self) -> bool {
        self.num == 0
    }
    pub fn add(self, other: Self, work: &mut Work) -> Result<Self> {
        work.charge("rational_add_attempts")?;
        let g = gcd(self.den, other.den);
        let l = other.den / g;
        let r = self.den / g;
        let n = self
            .num
            .checked_mul(l)
            .ok_or(Error::Overflow)?
            .checked_add(other.num.checked_mul(r).ok_or(Error::Overflow)?)
            .ok_or(Error::Overflow)?;
        Self::new(n, self.den.checked_mul(l).ok_or(Error::Overflow)?)
    }
    pub fn neg(self, work: &mut Work) -> Result<Self> {
        work.charge("rational_negate_attempts")?;
        Self::new(self.num.checked_neg().ok_or(Error::Overflow)?, self.den)
    }
    pub fn sub(self, other: Self, work: &mut Work) -> Result<Self> {
        self.add(other.neg(work)?, work)
    }
    pub fn mul(self, other: Self, work: &mut Work) -> Result<Self> {
        work.charge("rational_multiply_attempts")?;
        let g1 = gcd(self.num.checked_abs().ok_or(Error::Overflow)?, other.den);
        let g2 = gcd(other.num.checked_abs().ok_or(Error::Overflow)?, self.den);
        Self::new(
            (self.num / g1)
                .checked_mul(other.num / g2)
                .ok_or(Error::Overflow)?,
            (self.den / g2)
                .checked_mul(other.den / g1)
                .ok_or(Error::Overflow)?,
        )
    }
    pub fn div(self, other: Self, work: &mut Work) -> Result<Self> {
        work.charge("rational_divide_attempts")?;
        if other.zero() {
            return Err(Error::Invalid("division by zero"));
        }
        let reciprocal = Self::new(
            if other.num < 0 { -other.den } else { other.den },
            other.num.checked_abs().ok_or(Error::Overflow)?,
        )?;
        self.mul(reciprocal, work)
    }
    pub fn cmp(self, other: Self, work: &mut Work) -> Result<Ordering> {
        work.charge("rational_compare_attempts")?;
        let g = gcd(self.den, other.den);
        let left = self.num.checked_mul(other.den / g).ok_or(Error::Overflow)?;
        let right = other.num.checked_mul(self.den / g).ok_or(Error::Overflow)?;
        Ok(left.cmp(&right))
    }
}
