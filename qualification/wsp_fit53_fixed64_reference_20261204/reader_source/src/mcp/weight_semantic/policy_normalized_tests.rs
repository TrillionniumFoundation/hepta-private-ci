// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! A normalized probability must not inherit a raw upper-simplex clamp.
use super::*;

#[test]
fn raw_mass_above_one_is_not_clipped_before_the_change_of_law() {
	let row = 1. + 2_f64.powi(-40);
	let law = NormalizedLaw {
		a: row,
		b: row,
		cmin: 1.,
		cmax: 1.,
	};
	let raw = row.powi(6);
	assert!(raw > 1. + b49::POSTERIOR_ERROR);
	let normalized = law
		.enclose(raw, b49::POSTERIOR_ERROR, (0, 0), 6, 0, Band::point(1.))
		.unwrap();
	assert!(normalized.lo <= 1. && normalized.hi == 1., "{normalized:?}");
	let incorrectly_clipped = law
		.enclose(1., b49::POSTERIOR_ERROR, (0, 0), 6, 0, Band::point(1.))
		.unwrap();
	assert!(incorrectly_clipped.hi < 1.);
}
