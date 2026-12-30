//! Outward binary64 enclosures. Ordinary IEEE operations, no fast math.
use crate::MomentNduError;
use crate::WorkControlV1;
use crate::moment_ndu::tick;

#[derive(Clone, Copy, Debug)]
pub(super) struct Interval {
    pub lo: f64,
    pub hi: f64,
}

impl Interval {
    pub fn point(x: f64) -> Self {
        Self { lo: x, hi: x }
    }
    pub fn add(self, b: Self) -> Self {
        Self {
            lo: (self.lo + b.lo).next_down(),
            hi: (self.hi + b.hi).next_up(),
        }
    }
    pub fn sub(self, b: Self) -> Self {
        Self {
            lo: (self.lo - b.hi).next_down(),
            hi: (self.hi - b.lo).next_up(),
        }
    }
    pub fn mul(self, b: Self) -> Self {
        let v = [
            self.lo * b.lo,
            self.lo * b.hi,
            self.hi * b.lo,
            self.hi * b.hi,
        ];
        Self {
            lo: v.into_iter().fold(f64::INFINITY, f64::min).next_down(),
            hi: v.into_iter().fold(f64::NEG_INFINITY, f64::max).next_up(),
        }
    }
    /// Callers ensure a strictly positive denominator enclosure.
    pub fn div(self, b: Self) -> Self {
        let v = [
            self.lo / b.lo,
            self.lo / b.hi,
            self.hi / b.lo,
            self.hi / b.hi,
        ];
        Self {
            lo: v.into_iter().fold(f64::INFINITY, f64::min).next_down(),
            hi: v.into_iter().fold(f64::NEG_INFINITY, f64::max).next_up(),
        }
    }
    pub fn square(self) -> Self {
        let a = self.lo * self.lo;
        let b = self.hi * self.hi;
        Self {
            lo: if self.lo <= 0.0 && self.hi >= 0.0 {
                0.0
            } else {
                a.min(b).next_down().max(0.0)
            },
            hi: a.max(b).next_up(),
        }
    }
    /// Rust sqrt has the correctly rounded IEEE squareRoot contract.
    pub fn sqrt_nonnegative(self) -> Self {
        Self {
            lo: self.lo.max(0.0).sqrt().next_down().max(0.0),
            hi: self.hi.sqrt().next_up(),
        }
    }
    pub fn checked(self) -> Result<Self, MomentNduError> {
        if !self.lo.is_finite() || !self.hi.is_finite() || self.lo > self.hi {
            Err(MomentNduError::NumericalFailure("invalid enclosure"))
        } else {
            Ok(self)
        }
    }
    pub fn array(self) -> [f64; 2] {
        [self.lo, self.hi]
    }
}

pub(super) fn log_cosh_enclosure(
    x: f64,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<Interval, MomentNduError> {
    if !x.is_finite() || x.abs() > 4.0 {
        return Err(MomentNduError::NumericalFailure(
            "log-cosh enclosure domain",
        ));
    }
    if x == 0.0 {
        return Ok(Interval::point(/*x*/ 0.0));
    }
    let one = Interval::point(/*x*/ 1.0);
    let square = Interval::point(x).square();
    let (mut term, mut sum) = (one, one);
    for k in 1_u32..=32 {
        tick(control, completed)?;
        term = term
            .mul(square)
            .div(Interval::point(f64::from((2 * k - 1) * (2 * k))));
        sum = sum.add(term);
    }
    // First omitted cosh term k=33; following ratios <=x^2/(67*68)<1.
    let next = term.mul(square).div(Interval::point(65.0 * 66.0));
    let denominator = one
        .sub(square.div(Interval::point(67.0 * 68.0)))
        .checked()?;
    if denominator.lo <= 0.0 {
        return Err(MomentNduError::NumericalFailure("cosh tail denominator"));
    }
    let cosh = Interval {
        lo: sum.lo.max(1.0),
        hi: sum.add(next.div(denominator)).hi,
    }
    .checked()?;
    let t = cosh.sub(one).div(cosh.add(one));
    let t = Interval {
        lo: t.lo.max(0.0),
        hi: t.hi,
    }
    .checked()?;
    if t.hi >= 1.0 {
        return Err(MomentNduError::NumericalFailure("log series domain"));
    }
    let squared = t.square();
    let mut power = t;
    let mut logarithm = Interval::point(/*x*/ 0.0);
    for k in 0_u32..256 {
        tick(control, completed)?;
        logarithm = logarithm.add(power.div(Interval::point(f64::from(2 * k + 1))));
        power = power.mul(squared);
    }
    // ln(cosh x)=2 sum t^(2k+1)/(2k+1). Tail <=2*t^513/[513*(1-t^2)].
    let denominator = Interval::point(/*x*/ 513.0)
        .mul(one.sub(squared))
        .checked()?;
    if denominator.lo <= 0.0 {
        return Err(MomentNduError::NumericalFailure("log tail denominator"));
    }
    let two = Interval::point(/*x*/ 2.0);
    Interval {
        lo: logarithm.mul(two).lo.max(0.0),
        hi: logarithm.add(power.div(denominator)).mul(two).hi,
    }
    .checked()
}
