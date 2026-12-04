// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Arithmetic and exact F32 decoding controls independent of producer bounds.

use super::*;

fn q(n: i64, d: u64) -> Rational {
	Rational::ratio(n, d).unwrap()
}

#[test]
fn signed_arithmetic_and_reciprocal_preserve_exact_values() {
	assert_eq!(q(-7, 3).add(&q(5, 6)), q(-3, 2));
	assert_eq!(q(-7, 3).sub(&q(5, 6)), q(-19, 6));
	assert_eq!(q(-7, 3).mul(&q(-15, 14)), q(5, 2));
	assert_eq!(q(-7, 3).div_positive(&q(14, 9)).unwrap(), q(-3, 2));
	assert!(q(0, 1).reciprocal_positive().is_err());
	assert!(q(-1, 1).reciprocal_positive().is_err());
}

#[test]
fn canonical_fraction_and_allocation_inputs_fail_closed() {
	for pair in [
		["01", "2"],
		["+1", "2"],
		["-0", "1"],
		["1", "0"],
		["0", "2"],
		["2", "4"],
		["1", "-1"],
		[" 1", "2"],
	] {
		assert!(
			Rational::parse(&pair.map(str::to_owned)).is_err(),
			"{pair:?}"
		);
	}
	assert!(Rational::parse(&["1".repeat(4097), "1".to_owned()]).is_err());
	assert_eq!(
		Rational::parse(&["-3".to_owned(), "4".to_owned()]).unwrap(),
		q(-3, 4)
	);
}

#[test]
fn exact_f32_words_include_rounding_neighbors_and_reject_nonfinite_or_signed() {
	assert_eq!(
		Rational::from_positive_f32_bytes(0x3f00_0000_u32.to_le_bytes()).unwrap(),
		q(1, 2)
	);
	assert_eq!(
		Rational::from_positive_f32_bytes(0x3f80_0001_u32.to_le_bytes()).unwrap(),
		q(8_388_609, 8_388_608)
	);
	assert_eq!(
		Rational::from_positive_f32_bytes(0x3fff_ffff_u32.to_le_bytes()).unwrap(),
		q(16_777_215, 8_388_608)
	);
	for bits in [
		0_u32,
		0x8000_0000,
		0x7f80_0000,
		0x7fc0_0000,
		0xbf00_0000,
		0x0000_0001,
	] {
		assert!(Rational::from_positive_f32_bytes(bits.to_le_bytes()).is_err());
	}
}

#[test]
fn endpoint_admission_bounds_the_verifiers_work_domain() {
	assert!(q(1, 4).bounded_dyadic_endpoint());
	assert!(q(1, 1_u64 << 60).bounded_dyadic_endpoint());
	assert!(!q(1, 1_u64 << 61).bounded_dyadic_endpoint());
	assert!(!q(1, 3).bounded_dyadic_endpoint());
}

#[test]
fn signed_interval_product_checks_all_four_corners() {
	let a = Band {
		lo: q(-3, 1),
		hi: q(2, 1),
	};
	let b = Band {
		lo: q(-4, 1),
		hi: q(5, 1),
	};
	assert_eq!(
		a.mul(&b),
		Band {
			lo: q(-15, 1),
			hi: q(12, 1)
		}
	);
	assert!(a
		.div_positive(&Band {
			lo: q(0, 1),
			hi: q(2, 1)
		})
		.is_err());
}
