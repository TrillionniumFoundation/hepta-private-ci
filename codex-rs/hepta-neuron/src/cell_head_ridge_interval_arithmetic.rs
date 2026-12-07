//! Outward binary64 operations: ordinary IEEE gradual underflow, no fast-math.
#[derive(Clone, Copy, Debug)]
pub(super) struct Interval {
    pub(super) lo: f64,
    pub(super) hi: f64,
}
impl Interval {
    pub(super) fn point(v: f64) -> Self {
        Self { lo: v, hi: v }
    }
    pub(super) fn q48(v: i128) -> Self {
        // Private builder gives |v| <= 2^62, far below i128 conversion saturation.
        let n = v as f64;
        let back = n as i128;
        let (lo, hi) = if back == v {
            (n, n)
        } else if back < v {
            (n, n.next_up())
        } else {
            (n.next_down(), n)
        };
        Self {
            lo: lo / 281474976710656.0,
            hi: hi / 281474976710656.0,
        }
    }
    pub(super) fn add(self, b: Self) -> Self {
        Self {
            lo: (self.lo + b.lo).next_down(),
            hi: (self.hi + b.hi).next_up(),
        }
    }
    pub(super) fn sub(self, b: Self) -> Self {
        Self {
            lo: (self.lo - b.hi).next_down(),
            hi: (self.hi - b.lo).next_up(),
        }
    }
    pub(super) fn mul(self, b: f64) -> Self {
        if b == 0.0 {
            return Self::point(/*v*/ 0.0);
        }
        let (lo, hi) = if b > 0.0 {
            (self.lo * b, self.hi * b)
        } else {
            (self.hi * b, self.lo * b)
        };
        Self {
            lo: lo.next_down(),
            hi: hi.next_up(),
        }
    }
    pub(super) fn div_positive(self, b: f64) -> Self {
        assert!(b.is_finite() && b > 0.0);
        Self {
            lo: (self.lo / b).next_down(),
            hi: (self.hi / b).next_up(),
        }
    }
    pub(super) fn abs_upper(self) -> f64 {
        self.lo.abs().max(self.hi.abs())
    }
    pub(super) fn finite(self) -> bool {
        self.lo.is_finite() && self.hi.is_finite() && self.lo <= self.hi
    }
}
pub(super) fn matrix_norm(a: &[f64], p: usize) -> Interval {
    let mut norm = Interval::point(/*v*/ 0.0);
    for row in a.chunks_exact(p) {
        let mut sum = Interval::point(/*v*/ 0.0);
        for v in row {
            sum = sum.add(Interval::point(v.abs()));
        }
        norm.lo = norm.lo.max(sum.lo);
        norm.hi = norm.hi.max(sum.hi);
    }
    norm
}
