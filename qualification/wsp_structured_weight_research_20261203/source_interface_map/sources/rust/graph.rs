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

//! Admitted finite dyadic DAGs, policy values and restricted Bellman maxima.

use crate::integer::Integer;
use crate::{Error, Result};
use std::cmp::Ordering;

#[path = "graph_bump_floor.rs"]
mod bump_floor;
pub use bump_floor::{validate_bump_words, BumpFloorCompilation, BumpFloorWork};

#[path = "graph_gpi.rs"]
mod gpi;
pub use gpi::{GpiCompilation, GpiPolicySource, GpiWork};

pub const MAX_STATES: usize = 20_000;
pub const MAX_POLICIES: usize = 8;
const MASS_DENOMINATOR: u64 = 50_000_000_000;
const TERMINAL_ACTIONS: [usize; 3] = [0, 4, 5];
const REQUIRED_TERMINAL_MASK: u8 = 0b11_0001;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Dyadic {
	negative: bool,
	mantissa: u64,
	exponent: i32,
}

impl Dyadic {
	pub fn mantissa(&self) -> u64 {
		self.mantissa
	}
	pub fn exponent(&self) -> i32 {
		self.exponent
	}
	pub fn negative(&self) -> bool {
		self.negative
	}

	fn at_scale(&self, scale: usize) -> Result<Integer> {
		if self.mantissa == 0 {
			return Ok(Integer::zero());
		}
		let shift = i32::try_from(scale)
			.map_err(|_| Error::Overflow)?
			.checked_add(self.exponent)
			.ok_or(Error::Overflow)?;
		let shift = usize::try_from(shift).map_err(|_| Error::Invalid("negative dyadic shift"))?;
		let value = Integer::from_u64(self.mantissa).checked_shl(shift)?;
		Ok(if self.negative {
			value.negated()
		} else {
			value
		})
	}
}

pub fn decode_word(word: u64) -> Result<Dyadic> {
	let exponent_field = (word >> 52) & 0x7ff;
	if exponent_field == 0x7ff {
		return Err(Error::Invalid("nonfinite binary64 word"));
	}
	let fraction = word & ((1u64 << 52) - 1);
	let (mantissa, exponent) = if exponent_field == 0 {
		(fraction, -1074)
	} else {
		((1u64 << 52) | fraction, exponent_field as i32 - 1023 - 52)
	};
	Ok(Dyadic {
		negative: word >> 63 != 0 && mantissa != 0,
		mantissa,
		exponent,
	})
}

fn scale(tick: u8) -> usize {
	1074 * (7 - usize::from(tick))
}

#[derive(Clone, Debug)]
pub struct Edge {
	pub probability_word: u64,
	pub after: usize,
	pub fee_word: u64,
}

#[derive(Clone, Debug)]
pub struct Node {
	pub tick: u8,
	pub mask: u8,
	pub terminal_words: [u64; 6],
	pub edges: [Vec<Edge>; 3],
}

#[derive(Clone, Debug)]
pub struct ExactValue {
	integer: Integer,
	scale: usize,
}

/// A certificate for the supplied action sets, not for an unspecified neural family.
/// Every allowed action is evaluated exactly; ties retain their complete mask and
/// the witness policy chooses the lowest action index.
#[derive(Clone, Debug)]
pub struct Maximum {
	pub values: Vec<ExactValue>,
	pub actions: Vec<u8>,
	pub optimal_masks: Vec<u8>,
}

impl ExactValue {
	pub fn canonical_parts(&self) -> Result<(String, i32)> {
		let (coefficient, trailing) = self.integer.normalized_hex()?;
		if coefficient == "0" {
			return Ok((coefficient, 0));
		}
		Ok((coefficient, trailing as i32 - self.scale as i32))
	}

	pub fn checked_difference(&self, parent: &Self) -> Result<Self> {
		if self.scale != parent.scale {
			return Err(Error::Invalid("different value scales"));
		}
		Ok(Self {
			integer: self.integer.checked_sub(&parent.integer)?,
			scale: self.scale,
		})
	}

	/// Compare exact gain with a finite nonnegative binary64 margin at most four.
	/// Greater means a strict improvement; Equal is explicitly not Greater.
	pub fn compare_gain(&self, parent: &Self, margin_word: u64) -> Result<Ordering> {
		let margin = decode_word(margin_word)?;
		if margin.negative || margin_word & !(1u64 << 63) > 4f64.to_bits() {
			return Err(Error::Invalid("margin outside zero through four"));
		}
		let difference = self.checked_difference(parent)?;
		Ok(difference.integer.cmp(&margin.at_scale(self.scale)?))
	}
}

#[derive(Clone, Debug)]
pub struct Graph {
	nodes: Vec<Node>,
	order: Vec<usize>,
	initial: usize,
}

impl Graph {
	pub fn new(nodes: Vec<Node>, order: Vec<usize>, initial: usize) -> Result<Self> {
		let n = nodes.len();
		if n == 0 || n > MAX_STATES || initial >= n || order.len() != n {
			return Err(Error::Invalid("graph dimensions or initial state"));
		}
		if nodes[initial].tick != 0 {
			return Err(Error::Invalid("initial tick must be zero"));
		}
		let mut positions = vec![usize::MAX; n];
		for (position, &node) in order.iter().enumerate() {
			if node >= n || positions[node] != usize::MAX {
				return Err(Error::Invalid("complete unique order"));
			}
			positions[node] = position;
		}
		let one_mass = Integer::from_u64(1).checked_shl(1074)?;
		for (index, node) in nodes.iter().enumerate() {
			if node.tick > 6
				|| node.mask & !0x3f != 0
				|| node.mask & REQUIRED_TERMINAL_MASK != REQUIRED_TERMINAL_MASK
			{
				return Err(Error::Invalid("tick or terminal action mask"));
			}
			for word in node.terminal_words {
				decode_word(word)?;
			}
			for action in TERMINAL_ACTIONS {
				if node.terminal_words[action] & !(1u64 << 63) > 1f64.to_bits() {
					return Err(Error::Invalid(
						"terminal payoff outside minus one through one",
					));
				}
			}
			for (offset, outgoing) in node.edges.iter().enumerate() {
				let legal = node.mask & (1 << (offset + 1)) != 0;
				if outgoing.len() > 3
					|| (!legal && !outgoing.is_empty())
					|| (legal && (outgoing.is_empty() || node.tick == 6))
				{
					return Err(Error::Invalid("continuing action branch contract"));
				}
				let mut mass = Integer::zero();
				for edge in outgoing {
					if edge.after >= n
						|| nodes[edge.after].tick != node.tick + 1
						|| positions[edge.after] <= positions[index]
					{
						return Err(Error::Invalid("one-tick acyclic destination"));
					}
					let probability = decode_word(edge.probability_word)?;
					let fee = decode_word(edge.fee_word)?;
					if probability.negative
						|| edge.probability_word & !(1u64 << 63) >= 2f64.to_bits()
					{
						return Err(Error::Invalid("probability outside nonnegative below two"));
					}
					if fee.negative || edge.fee_word & !(1u64 << 63) >= 0.25f64.to_bits() {
						return Err(Error::Invalid("fee outside nonnegative below quarter"));
					}
					mass = mass.checked_add(&probability.at_scale(1074)?)?;
				}
				if legal
					&& mass
						.checked_sub(&one_mass)?
						.abs()
						.checked_mul_u64(MASS_DENOMINATOR)?
						> one_mass
				{
					return Err(Error::Invalid("exact probability mass discrepancy"));
				}
			}
		}
		Ok(Self {
			nodes,
			order,
			initial,
		})
	}

	pub fn node_count(&self) -> usize {
		self.nodes.len()
	}
	pub fn initial(&self) -> usize {
		self.initial
	}
	/// Expose only the already-admitted legal-action mask, without mutable graph access.
	pub fn action_mask(&self, index: usize) -> Result<u8> {
		self.nodes
			.get(index)
			.map(|node| node.mask)
			.ok_or(Error::Invalid("state index"))
	}

	pub fn validate_actions(&self, actions: &[u8]) -> Result<()> {
		if actions.len() != self.nodes.len() {
			return Err(Error::Invalid("complete policy required"));
		}
		for (node, &action) in self.nodes.iter().zip(actions) {
			if action >= 6 || node.mask & (1 << action) == 0 {
				return Err(Error::Invalid("illegal policy action"));
			}
		}
		Ok(())
	}

	fn zero_values(&self) -> Vec<ExactValue> {
		self.nodes
			.iter()
			.map(|node| ExactValue {
				integer: Integer::zero(),
				scale: scale(node.tick),
			})
			.collect()
	}

	// Both callers have already admitted the complete legal action selection.
	// Sharing this operation preserves the original policy evaluation arithmetic.
	fn action_integer(
		&self,
		index: usize,
		action: usize,
		values: &[ExactValue],
	) -> Result<Integer> {
		let node = &self.nodes[index];
		if TERMINAL_ACTIONS.contains(&action) {
			return decode_word(node.terminal_words[action])?.at_scale(scale(node.tick));
		}
		let mut sum = Integer::zero();
		for edge in &node.edges[action - 1] {
			let probability = decode_word(edge.probability_word)?;
			let fee = decode_word(edge.fee_word)?.at_scale(scale(node.tick + 1))?;
			let child_less_fee = values[edge.after].integer.checked_sub(&fee)?;
			let shift = usize::try_from(probability.exponent + 1074)
				.map_err(|_| Error::Invalid("probability shift"))?;
			if shift > 1022 {
				return Err(Error::Invalid("unreduced probability exponent"));
			}
			let term = child_less_fee
				.checked_mul_u64(probability.mantissa)?
				.checked_shl(shift)?;
			sum = sum.checked_add(&term)?;
		}
		Ok(sum)
	}

	pub fn evaluate(&self, actions: &[u8]) -> Result<Vec<ExactValue>> {
		self.validate_actions(actions)?;
		let mut values = self.zero_values();
		for &index in self.order.iter().rev() {
			values[index].integer =
				self.action_integer(index, usize::from(actions[index]), &values)?;
		}
		Ok(values)
	}

	/// Maximize over nonempty subsets of each node's admitted legal actions.
	/// Nonnegative stored edge weights make this an upper bound for every policy
	/// whose actions belong to these sets, including randomized mixtures. The
	/// caller must separately prove that its neural family is contained in them.
	pub fn maximize(&self, allowed_masks: &[u8]) -> Result<Maximum> {
		if allowed_masks.len() != self.nodes.len() {
			return Err(Error::Invalid("complete restricted action masks required"));
		}
		for (node, &mask) in self.nodes.iter().zip(allowed_masks) {
			if mask == 0 || mask & !node.mask != 0 {
				return Err(Error::Invalid(
					"nonempty legal restricted action mask required",
				));
			}
		}
		let mut values = self.zero_values();
		let mut actions = vec![0; self.nodes.len()];
		let mut optimal_masks = vec![0; self.nodes.len()];
		for &index in self.order.iter().rev() {
			let allowed = allowed_masks[index];
			let first = allowed.trailing_zeros() as usize;
			let mut best = self.action_integer(index, first, &values)?;
			let mut selected = first;
			let mut ties = 1u8 << first;
			for action in first + 1..6 {
				if allowed & (1 << action) == 0 {
					continue;
				}
				let candidate = self.action_integer(index, action, &values)?;
				match candidate.cmp(&best) {
					Ordering::Greater => {
						best = candidate;
						selected = action;
						ties = 1 << action;
					}
					Ordering::Equal => ties |= 1 << action,
					Ordering::Less => {}
				}
			}
			values[index].integer = best;
			actions[index] = selected as u8;
			optimal_masks[index] = ties;
		}
		Ok(Maximum {
			values,
			actions,
			optimal_masks,
		})
	}
}

#[cfg(test)]
#[path = "graph_tests.rs"]
mod graph_tests;
