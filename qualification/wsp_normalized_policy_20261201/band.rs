// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Outward-rounded finite intervals; zero shortcuts are exact identities.
#[derive(Clone, Copy, Debug)]
pub struct Band {
    pub lo: f64,
    pub hi: f64,
}
impl Band {
    pub fn point(x: f64) -> Self {
        Self { lo: x, hi: x }
    }
    pub fn checked(lo: f64, hi: f64) -> Result<Self, String> {
        if lo.is_finite() && hi.is_finite() && lo <= hi {
            Ok(Self { lo, hi })
        } else {
            Err("invalid finite interval".into())
        }
    }
    pub fn add(self, b: Self) -> Result<Self, String> {
        fn lower(a: f64, b: f64) -> f64 {
            if a == 0.0 {
                b
            } else if b == 0.0 {
                a
            } else if a == -b {
                0.0
            } else {
                (a + b).next_down()
            }
        }
        fn upper(a: f64, b: f64) -> f64 {
            if a == 0.0 {
                b
            } else if b == 0.0 {
                a
            } else if a == -b {
                0.0
            } else {
                (a + b).next_up()
            }
        }
        Self::checked(lower(self.lo, b.lo), upper(self.hi, b.hi))
    }
    pub fn sub(self, b: Self) -> Result<Self, String> {
        self.add(Self {
            lo: -b.hi,
            hi: -b.lo,
        })
    }
    pub fn mul(self, b: Self) -> Result<Self, String> {
        if (self.lo == 0.0 && self.hi == 0.0) || (b.lo == 0.0 && b.hi == 0.0) {
            return Ok(Self::point(0.0));
        }
        if b.lo == 1.0 && b.hi == 1.0 {
            return Ok(self);
        }
        if self.lo == 1.0 && self.hi == 1.0 {
            return Ok(b);
        }
        let p = [
            self.lo * b.lo,
            self.lo * b.hi,
            self.hi * b.lo,
            self.hi * b.hi,
        ];
        let lo = p.into_iter().fold(f64::INFINITY, f64::min).next_down();
        let hi = p.into_iter().fold(f64::NEG_INFINITY, f64::max).next_up();
        Self::checked(lo, hi)
    }
    pub fn positive_div(self, d: f64) -> Result<Self, String> {
        if !d.is_finite() || d <= 0.0 {
            return Err("positive divisor required".into());
        }
        if d == 1.0 {
            return Ok(self);
        }
        let lo = if self.lo == 0.0 {
            0.0
        } else {
            (self.lo / d).next_down()
        };
        let hi = if self.hi == 0.0 {
            0.0
        } else {
            (self.hi / d).next_up()
        };
        Self::checked(lo, hi)
    }
    pub fn intersect(self, b: Self) -> Result<Self, String> {
        Self::checked(self.lo.max(b.lo), self.hi.min(b.hi))
    }
}
