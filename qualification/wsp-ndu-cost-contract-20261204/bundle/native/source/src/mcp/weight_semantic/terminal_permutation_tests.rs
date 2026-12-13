// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Boundary controls for the word permutation and its closed sign proof.

use super::*;
use std::cell::Cell;

const LEGAL: [bool; 6] = [true; 6];

fn old_negative_terminal() -> [f64; 6] {
	[0., -0.5, -0.5, -0.5, 0.5, -0.5]
}

fn unit_gain() -> NonNegativeDeltaBand {
	let decision =
		permute_terminal_scores(old_negative_terminal(), LEGAL, || Ok(Band::point(0.75)))
			.expect("fixed positive direction");
	NonNegativeDeltaBand::from_decision(&decision).expect("terminal gain")
}

fn independent_first_max(scores: &[f64; 6], legal: &[bool; 6]) -> usize {
	let maximum = scores
		.iter()
		.zip(legal)
		.filter_map(|(score, enabled)| enabled.then_some(*score))
		.fold(f64::NEG_INFINITY, f64::max);
	(0..6)
		.find(|index| legal[*index] && scores[*index] == maximum)
		.expect("STOP is legal")
}

#[test]
fn stop_and_early_ties_never_call_the_policy_endpoint() {
	for scores in [
		[0., -1., -1., -1., -0., 0.],
		[-0., 0.5, -1., -1., 0.5, -0.5],
		[0., -1., -1., 0.5, -0.5, 0.5],
	] {
		let decision = permute_terminal_scores(scores, LEGAL, || {
			panic!("STOP or continuation must remain lazy")
		})
		.expect("unchanged earlier-index winner");
		assert_eq!(
			decision.scores().map(f64::to_bits),
			scores.map(f64::to_bits)
		);
		assert_eq!(decision.baseline_action(), decision.candidate_action());
		assert_eq!(decision.policy_gate_calls(), 0);
		assert!(decision.endpoint_band().is_none());
		assert_eq!(
			decision.keep_reason(),
			Some(KeepReason::StopOrContinuationWinner)
		);
	}
}

#[test]
fn equal_numeric_terminal_pair_is_kept_without_a_gate() {
	let scores = [0., -1., -1., -1., 0.25, 0.25];
	let decision = permute_terminal_scores(scores, LEGAL, || {
		panic!("a tied terminal pair cannot be changed by permutation")
	})
	.expect("equal terminal scores");
	assert_eq!(decision.baseline_action(), 4);
	assert_eq!(decision.candidate_action(), 4);
	assert_eq!(decision.policy_gate_calls(), 0);
	assert_eq!(
		decision.keep_reason(),
		Some(KeepReason::EqualTerminalScores)
	);
	assert_eq!(
		NonNegativeDeltaBand::from_decision(&decision)
			.expect("zero")
			.band()
			.hi,
		0.
	);
}

#[test]
fn both_certified_directions_move_only_the_existing_words() {
	for (scores, endpoint, expected_action) in [
		(
			old_negative_terminal(),
			Band {
				lo: 0.625,
				hi: 0.75,
			},
			5,
		),
		(
			[0., -0.5, -0.5, -0.5, -0.5, 0.5],
			Band {
				lo: 0.25,
				hi: 0.375,
			},
			4,
		),
	] {
		let calls = Cell::new(0);
		let decision = permute_terminal_scores(scores, LEGAL, || {
			calls.set(calls.get() + 1);
			Ok(endpoint)
		})
		.expect("certified opposite terminal");
		let after = decision.scores();
		assert_eq!(calls.get(), 1);
		assert_eq!(decision.policy_gate_calls(), 1);
		assert_eq!(decision.candidate_action(), expected_action);
		assert!(decision.swapped());
		assert_eq!(decision.keep_reason(), None);
		for (old, new) in scores[..4].iter().zip(&after[..4]) {
			assert_eq!(old.to_bits(), new.to_bits());
		}
		assert_eq!(after[4].to_bits(), scores[5].to_bits());
		assert_eq!(after[5].to_bits(), scores[4].to_bits());
		let gain = NonNegativeDeltaBand::from_decision(&decision)
			.expect("positive Delta")
			.band();
		assert!(gain.lo > 0. && gain.lo <= 0.5 && gain.hi >= 1.);
	}
}

#[test]
fn uncertain_and_already_correct_directions_still_record_one_actual_gate() {
	for (endpoint, reason) in [
		(Band { lo: 0.25, hi: 0.75 }, KeepReason::UnresolvedPosterior),
		(Band::point(0.25), KeepReason::CertifiedBaselineDirection),
	] {
		let scores = old_negative_terminal();
		let decision =
			permute_terminal_scores(scores, LEGAL, || Ok(endpoint)).expect("legitimate KEEP");
		assert_eq!(
			decision.scores().map(f64::to_bits),
			scores.map(f64::to_bits)
		);
		assert_eq!(decision.policy_gate_calls(), 1);
		assert_eq!(decision.keep_reason(), Some(reason));
		assert!(!decision.swapped());
		let zero = NonNegativeDeltaBand::from_decision(&decision)
			.expect("identical terminal")
			.band();
		assert_eq!(zero.lo.to_bits(), 0.0_f64.to_bits());
		assert_eq!(zero.hi.to_bits(), 0.0_f64.to_bits());
	}
}

#[test]
fn adjacent_half_boundaries_retain_a_strict_local_gain() {
	for (scores, p) in [
		(old_negative_terminal(), 0.5_f64.next_up()),
		([0., -0.5, -0.5, -0.5, -0.5, 0.5], 0.5_f64.next_down()),
	] {
		let decision = permute_terminal_scores(scores, LEGAL, || Ok(Band::point(p)))
			.expect("strict adjacent direction");
		let stable = NonNegativeDeltaBand::from_decision(&decision)
			.expect("stable gain")
			.band();
		let exact = 4. * (p - 0.5).abs();
		assert!(stable.lo > 0. && stable.lo <= exact && stable.hi >= exact);
	}
	let legacy = Band::point(0.5_f64.next_up())
		.scale(2.)
		.expect("legacy scale")
		.sub(Band::point(1.))
		.expect("legacy subtraction")
		.scale(2.)
		.expect("legacy final scale");
	assert_eq!(legacy.lo, 0.);
}

#[test]
fn score_and_probability_admission_fail_closed() {
	let mut nonfinite = old_negative_terminal();
	nonfinite[2] = f64::NAN;
	assert!(permute_terminal_scores(nonfinite, LEGAL, || panic!("invalid scores")).is_err());
	let mut illegal = LEGAL;
	illegal[5] = false;
	assert!(
		permute_terminal_scores(old_negative_terminal(), illegal, || panic!("invalid mask"))
			.is_err()
	);
	illegal = LEGAL;
	illegal[0] = false;
	assert!(
		permute_terminal_scores(old_negative_terminal(), illegal, || panic!("invalid STOP"))
			.is_err()
	);
	for endpoint in [
		Band {
			lo: f64::NAN,
			hi: 1.,
		},
		Band { lo: 0.75, hi: 0.25 },
		Band {
			lo: -0.25,
			hi: 0.75,
		},
		Band { lo: 0.75, hi: 1.25 },
	] {
		assert!(permute_terminal_scores(old_negative_terminal(), LEGAL, || Ok(endpoint)).is_err());
	}
	let error: Result<PermutationDecision> =
		permute_terminal_scores(old_negative_terminal(), LEGAL, || {
			anyhow::bail!("actual endpoint failure")
		});
	assert!(error.is_err());
}

#[test]
fn an_unchanged_continuation_cannot_create_an_immediate_zero_delta() {
	let decision = permute_terminal_scores([0., 1., -1., -1., 0.5, -0.5], LEGAL, || {
		panic!("continuation gate must remain lazy")
	})
	.expect("continuation");
	assert_eq!(decision.baseline_action(), 1);
	assert!(NonNegativeDeltaBand::from_decision(&decision).is_err());
}

#[test]
fn nonnegative_products_handle_zero_lower_end_and_subnormal_rounding() {
	let gain = unit_gain();
	let first = gain
		.weighted(Band { lo: 0., hi: 0.5 })
		.expect("nonnegative first product");
	let probability = Band { lo: 0.25, hi: 0.75 };
	let generic = first
		.band()
		.multiply(probability)
		.expect("generic outward interval");
	assert!(
		generic.lo < 0.,
		"generic next_down zero exposes the regression"
	);
	let closed = first
		.weighted(probability)
		.expect("proved nonnegative product")
		.band();
	assert_eq!(closed.lo, 0.);
	assert!(closed.hi >= 0.375);

	let smallest = f64::from_bits(1);
	let tiny = gain
		.weighted(Band::point(smallest))
		.expect("underflow enclosure")
		.band();
	assert_eq!(tiny.lo, 0.);
	assert!(tiny.hi >= smallest);
	let zero = gain.weighted(Band::point(0.)).expect("exact zero").band();
	assert_eq!(zero.lo.to_bits(), 0.0_f64.to_bits());
	assert_eq!(zero.hi.to_bits(), 0.0_f64.to_bits());
	let identity = gain
		.weighted(Band::point(1.))
		.expect("exact identity")
		.band();
	assert_eq!(identity.lo.to_bits(), gain.band().lo.to_bits());
	assert_eq!(identity.hi.to_bits(), gain.band().hi.to_bits());
}

#[test]
fn negative_probability_and_inconsistent_independent_intervals_are_rejected() {
	let gain = unit_gain();
	for probability in [
		Band { lo: -0.1, hi: 0.5 },
		Band { lo: 0.5, hi: 1.1 },
		Band { lo: 0.75, hi: 0.25 },
		Band {
			lo: 0.,
			hi: f64::INFINITY,
		},
	] {
		assert!(gain.weighted(probability).is_err());
	}
	assert!(gain
		.intersect_independent(Band { lo: -2., hi: -1. })
		.is_err());
	assert!(gain.intersect_independent(Band::point(0.)).is_err());
	assert!(gain
		.intersect_independent(Band {
			lo: f64::NAN,
			hi: 2.
		})
		.is_err());
	let exact = gain
		.intersect_independent(Band::point(1.))
		.expect("consistent same Delta")
		.band();
	assert_eq!(exact.lo, 1.);
	assert_eq!(exact.hi, 1.);
	let sum = gain.add(gain).expect("positive sum").band();
	assert!(sum.lo > 0. && sum.lo <= 2. && sum.hi >= 2.);
	let unchanged = gain
		.add(NonNegativeDeltaBand::zero())
		.expect("zero sum")
		.band();
	assert_eq!(unchanged.lo.to_bits(), gain.band().lo.to_bits());
	assert_eq!(unchanged.hi.to_bits(), gain.band().hi.to_bits());
}

#[test]
fn finite_grid_masks_ties_and_directions_match_the_independent_argmax_contract() {
	let levels = [-0.5, 0., 0.5];
	for encoded in 0..243 {
		let mut digits = encoded;
		let mut scores = [0.; 6];
		for score in &mut scores[1..] {
			*score = levels[digits % 3];
			digits /= 3;
		}
		for mask in 0_u8..8 {
			let legal = [
				true,
				mask & 1 != 0,
				mask & 2 != 0,
				mask & 4 != 0,
				true,
				true,
			];
			let old = independent_first_max(&scores, &legal);
			let eligible = matches!(old, 4 | 5) && scores[4] != scores[5];
			for p in [0.25, 0.5, 0.75] {
				let decision = permute_terminal_scores(scores, legal, || Ok(Band::point(p)))
					.expect("finite admitted grid");
				let expected = if !eligible || p == 0.5 {
					old
				} else if p < 0.5 {
					4
				} else {
					5
				};
				assert_eq!(decision.baseline_action(), old);
				assert_eq!(decision.candidate_action(), expected);
				assert_eq!(independent_first_max(&decision.scores(), &legal), expected);
				assert_eq!(decision.policy_gate_calls(), usize::from(eligible));
				let after = decision.scores();
				for (old, new) in scores[..4].iter().zip(&after[..4]) {
					assert_eq!(old.to_bits(), new.to_bits());
				}
				assert!(
					(after[4].to_bits() == scores[4].to_bits()
						&& after[5].to_bits() == scores[5].to_bits())
						|| (after[4].to_bits() == scores[5].to_bits()
							&& after[5].to_bits() == scores[4].to_bits())
				);
				if matches!(old, 0 | 4 | 5) {
					let delta = NonNegativeDeltaBand::from_decision(&decision)
						.expect("terminal proof")
						.band();
					assert!(delta.lo >= 0.);
				}
			}
		}
	}
}
