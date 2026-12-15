// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Outward binary64 bands for the internally generated finite policy DAG.

use anyhow::{ensure, Result};
use serde::Serialize;

#[derive(Clone, Copy, Debug, Serialize)]
pub(super) struct Band {
    pub lo: f64,
    pub hi: f64,
}

impl Band {
    pub fn point(value: f64) -> Self {
        Self {
            lo: value,
            hi: value,
        }
    }

    pub fn checked(lo: f64, hi: f64) -> Result<Self> {
        ensure!(
            lo.is_finite() && hi.is_finite() && lo <= hi,
            "invalid policy arithmetic interval"
        );
        Ok(Self { lo, hi })
    }

    pub fn add(self, other: Self) -> Result<Self> {
        let lower = if self.lo == 0. {
            other.lo
        } else if other.lo == 0. {
            self.lo
        } else if self.lo == -other.lo {
            0.
        } else {
            (self.lo + other.lo).next_down()
        };
        let upper = if self.hi == 0. {
            other.hi
        } else if other.hi == 0. {
            self.hi
        } else if self.hi == -other.hi {
            0.
        } else {
            (self.hi + other.hi).next_up()
        };
        Self::checked(lower, upper)
    }

    pub fn neg(self) -> Self {
        Self {
            lo: -self.hi,
            hi: -self.lo,
        }
    }

    pub fn sub(self, other: Self) -> Result<Self> {
        self.add(other.neg())
    }

    pub fn scale(self, mass: f64) -> Result<Self> {
        ensure!(mass.is_finite() && mass >= 0., "invalid policy edge mass");
        if mass == 0. {
            return Ok(Self::point(0.));
        }
        if mass == 1. {
            return Ok(self);
        }
        Self::checked(
            if self.lo == 0. {
                0.
            } else {
                (mass * self.lo).next_down()
            },
            if self.hi == 0. {
                0.
            } else {
                (mass * self.hi).next_up()
            },
        )
    }

    /// Interval multiplication; retain the original point-mass arithmetic exactly.
    pub fn multiply(self, other: Self) -> Result<Self> {
        if other.lo == other.hi && other.lo >= 0. {
            return self.scale(other.lo);
        }
        if self.lo == self.hi && self.lo >= 0. {
            return other.scale(self.lo);
        }
        let products = [
            self.lo * other.lo,
            self.lo * other.hi,
            self.hi * other.lo,
            self.hi * other.hi,
        ];
        Self::checked(
            products
                .into_iter()
                .fold(f64::INFINITY, f64::min)
                .next_down(),
            products
                .into_iter()
                .fold(f64::NEG_INFINITY, f64::max)
                .next_up(),
        )
    }

    pub fn divide(self, denominator: f64) -> Result<Self> {
        ensure!(
            denominator.is_finite() && denominator > 0.,
            "invalid policy divisor"
        );
        if denominator == 1. {
            return Ok(self);
        }
        Self::checked(
            if self.lo == 0. {
                0.
            } else {
                (self.lo / denominator).next_down()
            },
            if self.hi == 0. {
                0.
            } else {
                (self.hi / denominator).next_up()
            },
        )
    }

    pub fn intersect(self, other: Self) -> Result<Self> {
        Self::checked(self.lo.max(other.lo), self.hi.min(other.hi))
    }
}
