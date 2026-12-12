// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Arithmetic edge controls for the fixed confidence-gauge expression.

use super::*;

fn prediction(head: [f64; 4]) -> EncodedPrediction {
	EncodedPrediction {
		public_features: vec![],
		mass: vec![],
		bank: vec![],
		hidden: vec![0.; 48],
		out: head.to_vec(),
	}
}

fn head(bias: f64) -> [f64; 49] {
	let mut values = [0.; 49];
	values[48] = bias;
	values
}

#[test]
fn old_stop_zero_confidence_and_first_index_ties_remain_explicit() {
	let result = scores(&prediction([-1., -1., -1., 0.]), &head(0.)).unwrap();
	assert_eq!(result.old_confidence.to_bits(), 0_f64.to_bits());
	assert_eq!(result.new_confidence.to_bits(), 0_f64.to_bits());
	assert_eq!(result.shift.to_bits(), 0_f64.to_bits());
	assert_eq!(b49::chosen(&result.scores, &[true; 6]), 0);
	let result = scores(&prediction([-1., -1., -1., 0.]), &head(0.25)).unwrap();
	assert_eq!(result.scores[0].to_bits(), result.new_confidence.to_bits());
	assert_eq!(result.scores[0].to_bits(), result.scores[5].to_bits());
	assert_eq!(b49::chosen(&result.scores, &[true; 6]), 0);
}

#[test]
fn zero_new_confidence_and_negative_zero_use_the_declared_expression() {
	let result = scores(&prediction([-0., -1., -1., 0.25]), &head(0.)).unwrap();
	assert_eq!(result.new_confidence.to_bits(), 0_f64.to_bits());
	assert_eq!(result.shift.to_bits(), (-result.old_confidence).to_bits());
	assert_eq!(
		result.scores[1].to_bits(),
		(-0_f64 + result.shift).to_bits()
	);
	assert_eq!(b49::chosen(&result.scores, &[true; 6]), 4);
	let neutral = scores(&prediction([-0., -1., -1., 0.]), &head(0.)).unwrap();
	assert_eq!(neutral.scores[1].to_bits(), 0_f64.to_bits());
	assert_eq!(b49::chosen(&neutral.scores, &[true; 6]), 0);
}

#[test]
fn cancellation_and_nonfinite_head_cannot_use_a_real_arithmetic_shortcut() {
	let source = prediction([0.04995837495787998, 0., -1., 0.1]);
	let result = scores(&source, &head(-0.1)).unwrap();
	assert_eq!(
		result.shift.to_bits(),
		(result.new_confidence - result.old_confidence).to_bits()
	);
	assert_eq!(
		result.scores[1].to_bits(),
		(source.out[0] + result.shift).to_bits()
	);
	assert_eq!(result.scores[0].to_bits(), (0. + result.shift).to_bits());
	assert!(scores(&source, &head(f64::INFINITY)).is_err());
	assert!(scores(&source, &head(f64::NAN)).is_err());
}
