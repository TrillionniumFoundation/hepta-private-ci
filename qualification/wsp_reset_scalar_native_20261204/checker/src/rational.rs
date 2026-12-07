// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Small exact-rational arithmetic with canonical, allocation-bounded inputs.

use anyhow::{anyhow, bail, Result};
use num_bigint::{BigInt, BigUint, Sign};
use std::cmp::Ordering;

pub(crate) type Input = [String; 2];
const MAX_DIGITS: usize = 4096;

#[derive(Debug, Clone, Eq, PartialEq)]
pub(crate) struct Rational {
	n: BigInt,
	d: BigUint,
}

fn gcd(mut a: BigUint, mut b: BigUint) -> BigUint {
	while b != BigUint::from(0_u8) {
		let next = &a % &b;
		a = b;
		b = next;
	}
	a
}

impl Rational {
	// All callers have established d > 0; fractions are reduced at construction.
	fn normalized(n: BigInt, d: BigUint) -> Self {
		debug_assert!(d != BigUint::from(0_u8));
		if n.sign() == Sign::NoSign {
			return Self { n, d: 1_u8.into() };
		}
		let common = gcd(n.magnitude().clone(), d.clone());
		Self {
			n: n / BigInt::from(common.clone()),
			d: d / common,
		}
	}

	pub(crate) fn integer(value: i64) -> Self {
		Self {
			n: value.into(),
			d: 1_u8.into(),
		}
	}

	pub(crate) fn ratio(n: i64, d: u64) -> Result<Self> {
		if d == 0 {
			bail!("zero rational denominator");
		}
		Ok(Self::normalized(n.into(), d.into()))
	}

	pub(crate) fn parse(value: &Input) -> Result<Self> {
		fn decimal(text: &str, signed: bool) -> bool {
			let digits = if signed {
				text.strip_prefix('-').unwrap_or(text)
			} else {
				text
			};
			!digits.is_empty()
				&& digits.len() <= MAX_DIGITS
				&& digits.bytes().all(|c| c.is_ascii_digit())
				&& (digits == "0" || !digits.starts_with('0'))
				&& text != "-0"
		}
		if !decimal(&value[0], true) || !decimal(&value[1], false) || value[1] == "0" {
			bail!("rational requires bounded canonical signed numerator and positive denominator");
		}
		let n = BigInt::parse_bytes(value[0].as_bytes(), 10)
			.ok_or_else(|| anyhow!("invalid numerator"))?;
		let d = BigUint::parse_bytes(value[1].as_bytes(), 10)
			.ok_or_else(|| anyhow!("invalid denominator"))?;
		let result = Self::normalized(n, d);
		if result.encoded() != *value {
			bail!("rational must already be reduced; zero has denominator one");
		}
		Ok(result)
	}

	pub(crate) fn encoded(&self) -> Input {
		[self.n.to_str_radix(10), self.d.to_str_radix(10)]
	}

	pub(crate) fn add(&self, rhs: &Self) -> Self {
		let common = gcd(self.d.clone(), rhs.d.clone());
		let left = &rhs.d / &common;
		let right = &self.d / common;
		Self::normalized(
			&self.n * BigInt::from(left.clone()) + &rhs.n * BigInt::from(right),
			&self.d * left,
		)
	}

	pub(crate) fn neg(&self) -> Self {
		Self {
			n: -&self.n,
			d: self.d.clone(),
		}
	}

	pub(crate) fn sub(&self, rhs: &Self) -> Self {
		self.add(&rhs.neg())
	}

	pub(crate) fn mul(&self, rhs: &Self) -> Self {
		let a = gcd(self.n.magnitude().clone(), rhs.d.clone());
		let b = gcd(rhs.n.magnitude().clone(), self.d.clone());
		Self::normalized(
			(&self.n / BigInt::from(a.clone())) * (&rhs.n / BigInt::from(b.clone())),
			(&self.d / b) * (&rhs.d / a),
		)
	}

	pub(crate) fn reciprocal_positive(&self) -> Result<Self> {
		if self.n.sign() != Sign::Plus {
			bail!("reciprocal requires a strictly positive denominator value");
		}
		Ok(Self {
			n: BigInt::from(self.d.clone()),
			d: self.n.magnitude().clone(),
		})
	}

	pub(crate) fn div_positive(&self, rhs: &Self) -> Result<Self> {
		Ok(self.mul(&rhs.reciprocal_positive()?))
	}

	pub(crate) fn bounded_dyadic_endpoint(&self) -> bool {
		self.n.sign() != Sign::Minus
			&& self.n.bits() <= 64
			&& self.d.bits() <= 61
			&& (&self.d & (&self.d - BigUint::from(1_u8))) == BigUint::from(0_u8)
	}

	pub(crate) fn from_positive_f32_bytes(bytes: [u8; 4]) -> Result<Self> {
		let bits = u32::from_le_bytes(bytes);
		let exponent = (bits >> 23) & 255;
		if bits >> 31 != 0 || exponent == 0 || exponent == 255 {
			bail!("admitted parameter must be a positive normal finite F32 word");
		}
		let mantissa = (bits & 0x7f_ffff) | 0x80_0000;
		let power = exponent as i32 - 127 - 23;
		if power >= 0 {
			Ok(Self::normalized(
				BigInt::from(mantissa) << power as usize,
				1_u8.into(),
			))
		} else {
			Ok(Self::normalized(
				mantissa.into(),
				BigUint::from(1_u8) << (-power) as usize,
			))
		}
	}
}

impl Ord for Rational {
	fn cmp(&self, rhs: &Self) -> Ordering {
		(&self.n * BigInt::from(rhs.d.clone())).cmp(&(&rhs.n * BigInt::from(self.d.clone())))
	}
}

impl PartialOrd for Rational {
	fn partial_cmp(&self, rhs: &Self) -> Option<Ordering> {
		Some(self.cmp(rhs))
	}
}

#[derive(Debug, Clone, Eq, PartialEq)]
pub(crate) struct Band {
	pub(crate) lo: Rational,
	pub(crate) hi: Rational,
}

impl Band {
	pub(crate) fn point(value: Rational) -> Self {
		Self {
			lo: value.clone(),
			hi: value,
		}
	}

	pub(crate) fn mul(&self, rhs: &Self) -> Self {
		let products = [
			self.lo.mul(&rhs.lo),
			self.lo.mul(&rhs.hi),
			self.hi.mul(&rhs.lo),
			self.hi.mul(&rhs.hi),
		];
		let mut lo = products[0].clone();
		let mut hi = products[0].clone();
		for value in &products[1..] {
			lo = lo.min(value.clone());
			hi = hi.max(value.clone());
		}
		Self { lo, hi }
	}

	pub(crate) fn sub(&self, rhs: &Self) -> Self {
		Self {
			lo: self.lo.sub(&rhs.hi),
			hi: self.hi.sub(&rhs.lo),
		}
	}

	pub(crate) fn div_positive(&self, rhs: &Self) -> Result<Self> {
		if rhs.lo > rhs.hi {
			bail!("reversed denominator interval");
		}
		Ok(self.mul(&Self {
			lo: rhs.hi.reciprocal_positive()?,
			hi: rhs.lo.reciprocal_positive()?,
		}))
	}

	pub(crate) fn encoded(&self) -> [Input; 2] {
		[self.lo.encoded(), self.hi.encoded()]
	}
}

#[cfg(test)]
#[path = "rational_tests.rs"]
mod tests;
