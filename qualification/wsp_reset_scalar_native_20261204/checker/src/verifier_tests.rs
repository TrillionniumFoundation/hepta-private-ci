// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Fixed-law numerical controls; full certificate mutations run through the CLI.

use super::*;

fn arithmetic() -> Arithmetic {
	Arithmetic::new(Instant::now() + Duration::from_secs(30))
}
fn q(n: i64, d: u64) -> R {
	R::ratio(n, d).unwrap()
}

#[test]
fn exponential_zero_is_exact_and_known_elementary_bounds_are_strict() {
	let mut a = arithmetic();
	assert_eq!(
		a.exponential(&R::integer(0)).unwrap(),
		Band::point(R::integer(1))
	);
	let one = a.exponential(&R::integer(1)).unwrap();
	assert!(one.lo > q(5, 14) && one.hi < q(10, 27));
	let two = a.exponential(&R::integer(2)).unwrap();
	assert!(two.hi < one.lo);
	assert!(a.exponential(&q(-1, 1)).is_err());
	assert!(a.exponential(&q(3001, 1000)).is_err());
}

#[test]
fn concave_numerator_includes_its_interior_vertex() {
	assert_eq!(Arithmetic::numerator(&q(2, 1)).unwrap(), q(19, 20));
	assert!(Arithmetic::numerator(&q(1, 4)).unwrap() > q(0, 1));
	assert!(Arithmetic::numerator(&q(3, 1)).unwrap() > q(0, 1));
	let mut a = arithmetic();
	let (upper, kind) = a.leaf(&q(1, 4), &q(3, 1)).unwrap();
	assert_eq!(kind, BoundKind::Interval);
	for x in [q(1, 4), q(1, 2), q(1, 1), q(3, 2), q(2, 1), q(3, 1)] {
		assert!(a.point(&x).unwrap().hi <= upper);
	}
}

#[test]
fn certified_derivative_signs_use_the_correct_endpoint() {
	let mut a = arithmetic();
	let (upper, kind) = a.leaf(&q(1, 4), &q(9, 32)).unwrap();
	assert_eq!(kind, BoundKind::Increasing);
	assert_eq!(upper, a.point(&q(9, 32)).unwrap().hi);
	let (upper, kind) = a.leaf(&q(5, 2), &q(3, 1)).unwrap();
	assert_eq!(kind, BoundKind::Decreasing);
	assert_eq!(upper, a.point(&q(5, 2)).unwrap().hi);
}

#[test]
fn deadlines_and_unsupported_serialized_words_are_not_silently_relaxed() {
	let mut expired = Arithmetic::new(Instant::now() - Duration::from_secs(1));
	assert!(expired.exponential(&q(1, 2)).is_err());
	for value in ["000000", "0000000000", "000000FG", "00 00000", "FFFFFFFF"] {
		assert!(word(value).is_err());
	}
	assert_eq!(word("0000003f").unwrap(), 0x3f00_0000_u32.to_le_bytes());
}

#[test]
fn strict_typed_transport_rejects_duplicates_and_unknown_fields() {
	assert!(serde_json::from_str::<crate::schema::SourceContent>(
		r#"{"path":"generate.py","path":"THEOREM.md","utf8_contents":""}"#
	)
	.is_err());
	assert!(serde_json::from_str::<crate::schema::SourceContent>(
		r#"{"path":"generate.py","utf8_contents":"","PASS":true}"#
	)
	.is_err());
	assert!(verify_json("{}").is_err());
}
