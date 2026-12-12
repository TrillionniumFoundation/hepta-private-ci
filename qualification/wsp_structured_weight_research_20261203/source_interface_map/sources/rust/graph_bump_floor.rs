// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! Caller bump words only; all values and sufficient actions are computed here.
//! Empty safe masks are a normal unavailable certificate, not a family no-go.
use super::{decode_word, ExactValue, Graph, TERMINAL_ACTIONS};
use crate::{Error, Result};

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BumpFloorWork {
	pub policy_evaluations: usize,
	pub policy_selected_action_rows: usize,
	pub policy_selected_edge_terms: usize,
	pub exact_bump_additions: usize,
	pub safe_action_rows: usize,
	pub safe_edge_terms: usize,
}

#[derive(Clone, Debug)]
pub struct BumpFloorCompilation {
	pub baseline_values: Vec<ExactValue>,
	pub floor_values: Vec<ExactValue>,
	pub action_values: Vec<[Option<ExactValue>; 6]>,
	pub action_margins: Vec<[Option<ExactValue>; 6]>,
	pub safe_masks: Vec<u8>,
	pub work: BumpFloorWork,
}

/// Four is an interface resource/units bound, not a bound proved about value.
/// Signed zeros are the same exact number; their input bytes stay separately bound.
pub fn validate_bump_words(words: &[u64], states: usize) -> Result<()> {
	if words.len() != states {
		return Err(Error::Invalid("complete bump words required"));
	}
	for &word in words {
		let bump = decode_word(word)?;
		if bump.negative() || word & !(1u64 << 63) > 4f64.to_bits() {
			return Err(Error::Invalid("bump outside interface zero through four"));
		}
	}
	Ok(())
}

impl Graph {
	/// L = V_baseline + z at the original exact scale 1074*(7-tick).
	/// Every finite binary64 z fits that scale, including at tick six. Neither
	/// caller value arrays nor new denominator conventions enter this operation.
	pub fn compile_bump_floor(
		&self,
		baseline_policy: &[u8],
		bump_words: &[u64],
	) -> Result<BumpFloorCompilation> {
		self.validate_actions(baseline_policy)?;
		let n = self.nodes.len();
		validate_bump_words(bump_words, n)?;
		let baseline_values = self.evaluate(baseline_policy)?;
		let mut floor_values = baseline_values.clone();
		for (floor, &word) in floor_values.iter_mut().zip(bump_words) {
			floor.integer = floor
				.integer
				.checked_add(&decode_word(word)?.at_scale(floor.scale)?)?;
		}
		let mut work = BumpFloorWork {
			policy_evaluations: 1,
			policy_selected_action_rows: n,
			policy_selected_edge_terms: 0,
			exact_bump_additions: n,
			safe_action_rows: 0,
			safe_edge_terms: 0,
		};
		for (index, &action) in baseline_policy.iter().enumerate() {
			if !TERMINAL_ACTIONS.contains(&usize::from(action)) {
				work.policy_selected_edge_terms +=
					self.nodes[index].edges[usize::from(action) - 1].len();
			}
		}
		let mut action_values = Vec::with_capacity(n);
		let mut action_margins = Vec::with_capacity(n);
		let mut safe_masks = Vec::with_capacity(n);
		for index in 0..n {
			let mut row = std::array::from_fn(|_| None);
			let mut margins = std::array::from_fn(|_| None);
			let mut mask = 0u8;
			for (action, slot) in row.iter_mut().enumerate() {
				if self.nodes[index].mask & (1 << action) == 0 {
					continue;
				}
				let value = self.action_integer(index, action, &floor_values)?;
				work.safe_action_rows += 1;
				if !TERMINAL_ACTIONS.contains(&action) {
					work.safe_edge_terms += self.nodes[index].edges[action - 1].len();
				}
				if value >= floor_values[index].integer {
					mask |= 1 << action;
				}
				let value = ExactValue {
					integer: value,
					scale: floor_values[index].scale,
				};
				margins[action] = Some(value.checked_difference(&floor_values[index])?);
				*slot = Some(value);
			}
			// Unlike a max-of-policy GPI floor, arbitrary z has no pre-existing
			// winning-policy witness. Empty is reported, never asserted away.
			action_values.push(row);
			action_margins.push(margins);
			safe_masks.push(mask);
		}
		Ok(BumpFloorCompilation {
			baseline_values,
			floor_values,
			action_values,
			action_margins,
			safe_masks,
			work,
		})
	}
}

#[cfg(test)]
#[path = "graph_bump_floor_tests.rs"]
mod graph_bump_floor_tests;
