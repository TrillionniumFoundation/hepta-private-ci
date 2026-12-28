//! Normal-only outward binary64 operations. These are enclosures, not libm AD.
//! Basic IEEE operations must round to a neighboring representable value, with
//! no fast-math reassociation. Subnormal operands/results/adjacency, a nonzero
//! result flushed to zero, and finite overflow are conservatively unresolved.

use super::TaskHeadPullbackErrorV1 as Error;
use super::TaskHeadPullbackIntervalV1 as Interval;

fn normal_or_zero(value: f64) -> bool {
    let magnitude = value.to_bits() & 0x7fff_ffff_ffff_ffff;
    magnitude == 0 || (0x0010_0000_0000_0000..0x7ff0_0000_0000_0000).contains(&magnitude)
}
fn rounded(value: f64, exact_zero: bool) -> Result<Interval, Error> {
    if !normal_or_zero(value) || (value == 0.0 && !exact_zero) {
        return Err(Error::UnresolvedArithmetic);
    }
    if value == 0.0 {
        return Ok(Interval::zero());
    }
    let lower = value.next_down();
    let upper = value.next_up();
    Interval::checked(lower, upper)
}
fn add_point(a: f64, b: f64) -> Result<Interval, Error> {
    if a == 0.0 {
        return Interval::point(b);
    }
    if b == 0.0 {
        return Interval::point(a);
    }
    rounded(a + b, a == -b)
}
fn multiply_point(a: f64, b: f64) -> Result<Interval, Error> {
    if a == 0.0 || b == 0.0 {
        return Ok(Interval::zero());
    }
    rounded(a * b, false)
}
fn divide_point(a: f64, b: f64) -> Result<Interval, Error> {
    if b == 0.0 {
        return Err(Error::UnresolvedArithmetic);
    }
    if a == 0.0 {
        return Ok(Interval::zero());
    }
    if a == b {
        return Interval::point(1.0);
    }
    rounded(a / b, false)
}

impl Interval {
    pub fn checked(lower: f64, upper: f64) -> Result<Self, Error> {
        if !normal_or_zero(lower) || !normal_or_zero(upper) || lower > upper {
            return Err(Error::UnresolvedArithmetic);
        }
        Ok(Self { lower, upper })
    }
    pub fn point(value: f64) -> Result<Self, Error> {
        Self::checked(value, value)
    }
    pub const fn zero() -> Self {
        Self {
            lower: 0.0,
            upper: 0.0,
        }
    }
    pub(super) fn one() -> Self {
        Self {
            lower: 1.0,
            upper: 1.0,
        }
    }
    pub(super) fn add(self, other: Self) -> Result<Self, Error> {
        Self::checked(
            add_point(self.lower, other.lower)?.lower,
            add_point(self.upper, other.upper)?.upper,
        )
    }
    pub(super) fn neg(self) -> Self {
        Self {
            lower: -self.upper,
            upper: -self.lower,
        }
    }
    pub(super) fn sub(self, other: Self) -> Result<Self, Error> {
        self.add(other.neg())
    }
    pub(super) fn mul(self, other: Self) -> Result<Self, Error> {
        let products = [
            multiply_point(self.lower, other.lower)?,
            multiply_point(self.lower, other.upper)?,
            multiply_point(self.upper, other.lower)?,
            multiply_point(self.upper, other.upper)?,
        ];
        let lower = products
            .iter()
            .map(|p| p.lower)
            .fold(f64::INFINITY, f64::min);
        let upper = products
            .iter()
            .map(|p| p.upper)
            .fold(f64::NEG_INFINITY, f64::max);
        Self::checked(lower, upper)
    }
    pub(super) fn div(self, other: Self) -> Result<Self, Error> {
        if other.lower <= 0.0 && other.upper >= 0.0 {
            return Err(Error::UnresolvedArithmetic);
        }
        let values = [
            divide_point(self.lower, other.lower)?,
            divide_point(self.lower, other.upper)?,
            divide_point(self.upper, other.lower)?,
            divide_point(self.upper, other.upper)?,
        ];
        Self::checked(
            values.iter().map(|p| p.lower).fold(f64::INFINITY, f64::min),
            values
                .iter()
                .map(|p| p.upper)
                .fold(f64::NEG_INFINITY, f64::max),
        )
    }
    pub(super) fn scale(self, value: f64) -> Result<Self, Error> {
        self.mul(Self::point(value)?)
    }
    pub(super) fn square(self) -> Result<Self, Error> {
        let mut value = self.mul(self)?;
        value.lower = value.lower.max(0.0);
        Ok(value)
    }
    pub(super) fn max_abs(self) -> f64 {
        self.lower.abs().max(self.upper.abs())
    }
}

// For x in [0, 1/2], the positive Taylor terms after t_n have total <= t_n
// for n>=1. Stop only after a computed upper bound is tiny, or after term 40.
// This bounds the exact exponential; it never relies on std::exp accuracy.
fn exp_small_positive(x: f64) -> Result<Interval, Error> {
    if !(0.0..=0.5).contains(&x) {
        return Err(Error::UnresolvedArithmetic);
    }
    if x == 0.0 {
        return Ok(Interval::one());
    }
    let x = Interval::point(x)?;
    let tiny = f64::from_bits(953_u64 << 52); // Exactly 2^-70.
    let mut term = Interval::one();
    let mut sum = Interval::one();
    for n in 1..=40 {
        term = term.mul(x)?.div(Interval::point(f64::from(n))?)?;
        sum = sum.add(term)?;
        if term.upper <= tiny || n == 40 {
            let mut bound = sum.add(Interval::checked(0.0, term.upper)?)?;
            bound.lower = bound.lower.max(1.0);
            return Ok(bound);
        }
    }
    Err(Error::UnresolvedArithmetic)
}

fn exp_point_nonpositive(x: f64) -> Result<Interval, Error> {
    Interval::point(x)?;
    if x > 0.0 {
        return Err(Error::UnresolvedArithmetic);
    }
    if x == 0.0 {
        return Ok(Interval::one());
    }
    if x <= -64.0 {
        // e > 2 gives exp(x) <= exp(-64) < 2^-64.
        return Interval::checked(0.0, f64::from_bits(959_u64 << 52));
    }
    // Scaling by 2^-7 is exact if the result remains normal.
    let reduced = -x / 128.0;
    if reduced == 0.0 || !reduced.is_normal() {
        return Err(Error::UnresolvedArithmetic);
    }
    let mut value = Interval::one().div(exp_small_positive(reduced)?)?;
    for _ in 0..7 {
        value = value.square()?;
    }
    Interval::checked(value.lower.max(0.0), value.upper.min(1.0))
}

pub(super) fn exp_nonpositive(x: Interval) -> Result<Interval, Error> {
    Interval::checked(x.lower, x.upper)?;
    if x.upper > 0.0 {
        return Err(Error::UnresolvedArithmetic);
    }
    let lower = exp_point_nonpositive(x.lower)?;
    let upper = exp_point_nonpositive(x.upper)?;
    Interval::checked(lower.lower, upper.upper)
}
