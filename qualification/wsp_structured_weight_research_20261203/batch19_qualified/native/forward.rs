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

//! Family-specific native predictions derive actions from candidate weights.
//! Frozen hidden caches remain externally authenticated inputs, not hidden forward proofs.
use crate::{
	admission::{Family, Model},
	exact, json as encoding,
	request::{Gate, Preserve},
};
use anyhow::{ensure, Context, Result};
use hepta_exact_core::Graph;
use hepta_wisa_typed_qualification::{Parameter, Storage};
use serde_json::{json, Value};

pub const MAX_STATES: usize = 4096;

fn separated_product(x: f64, y: f64) -> Result<f64> {
	let result = hepta_wisa_typed_qualification::rounding::multiply(x, y)?;
	ensure!(result.is_finite(), "nonfinite product");
	Ok(result)
}
fn sum49(products: &[f64; 49]) -> f64 {
	let mut lanes = [0.; 8];
	lanes.copy_from_slice(&products[..8]);
	for chunk in products[8..48].chunks_exact(8) {
		for (sum, value) in lanes.iter_mut().zip(chunk) {
			*sum += value;
		}
	}
	let mut result = ((lanes[0] + lanes[1]) + (lanes[2] + lanes[3]))
		+ ((lanes[4] + lanes[5]) + (lanes[6] + lanes[7]));
	result += products[48];
	0. + result
}
/// Only internally computed readouts may supply terminal winners to diagnostics.
pub(crate) struct NativeReadout {
	pub(crate) actions: Vec<u8>,
	pub(crate) continuation_logit_words: Vec<[u64; 3]>,
	pub(crate) terminal_actions: Vec<u8>,
	pub(crate) terminal_score_words: Vec<[u64; 3]>,
	pub(crate) belief_logit_words: Vec<u64>,
	pub(crate) trace_sha256: String,
}

pub fn head_actions(
	head: &Parameter,
	hidden: &[[f64; 49]],
	graph: &Graph,
) -> Result<(Vec<u8>, String)> {
	let readout = head_readout(head, hidden, graph)?;
	Ok((readout.actions, readout.trace_sha256))
}

pub(crate) fn head_readout(
	head: &Parameter,
	hidden: &[[f64; 49]],
	graph: &Graph,
) -> Result<NativeReadout> {
	ensure!(
		head.storage() == Storage::F64
			&& head.shape() == (4, 49)
			&& hidden.len() == graph.node_count(),
		"complete F64 readout contract"
	);
	let mut actions = Vec::with_capacity(hidden.len());
	let mut continuation_logit_words = Vec::with_capacity(hidden.len());
	let mut terminal_actions = Vec::with_capacity(hidden.len());
	let mut terminal_score_words = Vec::with_capacity(hidden.len());
	let mut belief_logit_words = Vec::with_capacity(hidden.len());
	let mut trace = Vec::with_capacity(hidden.len() * 10 * 8);
	for (index, row) in hidden.iter().enumerate() {
		let mut logits = [0.; 4];
		for (out, result) in logits.iter_mut().enumerate() {
			let mut products = [0.; 49];
			for (i, x) in products.iter_mut().enumerate() {
				*x = separated_product(f64::from_bits(head.words()[out * 49 + i]), row[i])?;
			}
			*result = sum49(&products);
			ensure!(result.is_finite(), "nonfinite fixed-hidden readout");
		}
		let record =
			hepta_numpy_exp_compat::evaluate_logit(logits[3]).map_err(anyhow::Error::msg)?;
		let scores = [
			0.,
			logits[0],
			logits[1],
			logits[2],
			f64::from_bits(record.score4),
			f64::from_bits(record.score5),
		];
		let mask = graph.action_mask(index)?;
		ensure!(
			scores.iter().all(|s| s.is_finite()),
			"finite native action scores required"
		);
		let mut selected = 0usize;
		ensure!(mask & 1 != 0, "STOP is required");
		for action in 1..6 {
			if mask & (1 << action) != 0 && scores[action] > scores[selected] {
				selected = action;
			}
		}
		actions.push(selected as u8);
		continuation_logit_words.push([logits[0].to_bits(), logits[1].to_bits(), logits[2].to_bits()]);
		let mut terminal = 0usize;
		for action in [4, 5] {
			if mask & (1 << action) != 0 && scores[action] > scores[terminal] {
				terminal = action;
			}
		}
		terminal_actions.push(terminal as u8);
		terminal_score_words.push([
			scores[0].to_bits(),
			scores[4].to_bits(),
			scores[5].to_bits(),
		]);
		belief_logit_words.push(logits[3].to_bits());
		for value in logits.iter().chain(scores.iter()) {
			trace.extend(value.to_le_bytes());
		}
	}
	Ok(NativeReadout {
		actions,
		continuation_logit_words,
		terminal_actions,
		terminal_score_words,
		belief_logit_words,
		trace_sha256: encoding::framed_sha(
			"hepta.weight.frozen-hidden.logits4-scores6.f64-le.v1",
			&[&trace],
		),
	})
}
fn floats32(rows: &[Vec<String>]) -> Result<Vec<Vec<f32>>> {
	rows.iter()
		.map(|row| row.iter().map(|x| encoding::f32_word(x)).collect())
		.collect()
}
pub fn linear(
	weights: &Parameter,
	inputs: &[Vec<f32>],
	bias: Option<&[f32]>,
) -> Result<Vec<Vec<f32>>> {
	ensure!(
		weights.storage() == Storage::F32,
		"F32 linear storage required"
	);
	let (outputs, columns) = weights.shape();
	ensure!(
		!inputs.is_empty()
			&& inputs.len() <= 64
			&& outputs * columns <= 1_048_576
			&& inputs.len() * outputs <= 16_384
			&& inputs.len() * outputs * columns <= 16_777_216,
		"linear operation bounds"
	);
	ensure!(
		inputs
			.iter()
			.all(|r| r.len() == columns && r.iter().all(|x| x.is_finite())),
		"complete finite input rows"
	);
	ensure!(
		bias.is_none_or(|b| b.len() == outputs && b.iter().all(|x| x.is_finite())),
		"bias shape"
	);
	let mut predictions = Vec::with_capacity(inputs.len());
	for input in inputs {
		let mut row = Vec::with_capacity(outputs);
		for output in 0..outputs {
			let mut sum = 0f32;
			for (i, x) in input.iter().enumerate() {
				let weight = f32::from_bits(u32::try_from(weights.words()[output * columns + i])?);
				// Ordinary Rust mul/add are separate under the fixed non-fastmath profile.
				let product = weight * x;
				sum += product;
			}
			if let Some(bias) = bias {
				sum += bias[output];
			}
			ensure!(sum.is_finite(), "F32 linear overflow");
			row.push(sum);
		}
		predictions.push(row);
	}
	Ok(predictions)
}
fn preserved(
	constraints: &[Preserve],
	parent: &[Vec<f32>],
	candidate: &[Vec<f32>],
) -> Result<Vec<usize>> {
	ensure!(constraints.len() <= 32, "preservation constraints bound");
	let mut failures = Vec::new();
	for (i, c) in constraints.iter().enumerate() {
		ensure!(c.column < parent[0].len(), "preservation column");
		let tolerance = encoding::f64_word(&c.tolerance_word)?;
		ensure!(tolerance >= 0., "nonnegative preservation tolerance");
		let allowed = exact::scaled(tolerance)?;
		let mut failed = false;
		for (p, q) in parent.iter().zip(candidate) {
			let difference = exact::scaled(f64::from(q[c.column]))?
				.checked_sub(&exact::scaled(f64::from(p[c.column]))?)?;
			if difference.abs() > allowed {
				failed = true;
			}
		}
		if failed {
			failures.push(i);
		}
	}
	Ok(failures)
}
pub fn verify(parent: &Model, candidate: &Model, gate: &Gate) -> Result<Value> {
	parent.same_fixed_family(candidate)?;
	match gate {
		Gate::F32LinearMse {
			tensor,
			input_words,
			target_words,
			bias_words,
			minimum_gain_word,
			preserve,
		} => {
			ensure!(
				parent.family() == Family::SafetensorsF32,
				"F32 gate family mismatch"
			);
			let index = parent
				.parameters()
				.iter()
				.position(|p| p.name() == tensor)
				.context("linear tensor missing")?;
			for (i, (p, q)) in parent
				.parameters()
				.iter()
				.zip(candidate.parameters())
				.enumerate()
			{
				ensure!(i == index || p == q, "unobserved F32 tensor changed");
			}
			let inputs = floats32(input_words)?;
			let targets = floats32(target_words)?;
			let bias = bias_words
				.as_ref()
				.map(|w| {
					w.iter()
						.map(|s| encoding::f32_word(s))
						.collect::<Result<Vec<_>>>()
				})
				.transpose()?;
			let before = linear(&parent.parameters()[index], &inputs, bias.as_deref())?;
			let after = linear(&candidate.parameters()[index], &inputs, bias.as_deref())?;
			let before_sum = exact::squared_errors(&before, &targets)?;
			let after_sum = exact::squared_errors(&after, &targets)?;
			let count = inputs.len() * parent.parameters()[index].shape().0;
			let strict = exact::mean_gain_gate(
				&before_sum,
				&after_sum,
				count,
				encoding::f64_word(minimum_gain_word)?,
			)?;
			let failures = preserved(preserve, &before, &after)?;
			let before_words: Vec<Vec<String>> = before
				.iter()
				.map(|r| r.iter().map(|x| format!("{:08x}", x.to_bits())).collect())
				.collect();
			let after_words: Vec<Vec<String>> = after
				.iter()
				.map(|r| r.iter().map(|x| format!("{:08x}", x.to_bits())).collect())
				.collect();
			Ok(
				json!({"kind":"f32_linear_exact_mse","accepted":strict&&failures.is_empty(),"strict_mean_gain":strict,"preservation_failures":failures,
    "before_squared_error_sum":exact::scalar(&before_sum,2148)?,"after_squared_error_sum":exact::scalar(&after_sum,2148)?,
    "mean_denominator":count,"before_prediction_words":before_words,"candidate_prediction_words":after_words,
    "full_adapter_forward":false,"independent_holdout_verified":false}),
			)
		}
		Gate::F64FrozenHiddenNdu {
			graph_wire_hex,
			graph_sha256,
			hidden_f64_le_hex,
			hidden_sha256,
			state_ids,
			state_order_sha256,
			cache_binding_sha256,
			trunk_sha256,
			minimum_gain_word,
			require_all_states_nondecreasing,
		} => {
			ensure!(
				parent.family() == Family::HeptaNeuronF64FrozenHidden,
				"F64 gate family mismatch"
			);
			ensure!(
				parent.trunk_sha() == Some(trunk_sha256.as_str())
					&& candidate.trunk_sha() == Some(trunk_sha256.as_str()),
				"native trunk/cache binding mismatch"
			);
			let wire = encoding::unhex(graph_wire_hex, hepta_exact_core::wire::MAX_INPUT_BYTES)?;
			encoding::bind(&wire, graph_sha256)?;
			let (graph, policies) = hepta_exact_core::wire::decode(&wire)?;
			ensure!(
				graph.node_count() <= MAX_STATES && policies.len() == 1,
				"one parent policy and bounded full DAG required"
			);
			let n = graph.node_count();
			ensure!(
				state_ids.len() == n && state_ids.iter().all(|s| encoding::valid_sha(s)),
				"complete ordered state IDs"
			);
			let mut unique = state_ids.clone();
			unique.sort();
			ensure!(
				!unique.windows(2).any(|p| p[0] == p[1]),
				"duplicate state IDs"
			);
			let id_parts: Vec<_> = state_ids.iter().map(|s| s.as_bytes()).collect();
			let state_sha = encoding::framed_sha("hepta.weight.state-sequence.v1", &id_parts);
			ensure!(
				&state_sha == state_order_sha256,
				"ordered state identity mismatch"
			);
			let raw = encoding::unhex(hidden_f64_le_hex, MAX_STATES * 49 * 8)?;
			encoding::bind(&raw, hidden_sha256)?;
			ensure!(raw.len() == n * 49 * 8, "complete hidden rows");
			let count = (n as u64).to_le_bytes();
			let fixed_identity = parent.fixed_identity()?;
			let binding = encoding::framed_sha(
				"hepta.weight.frozen-hidden-cache.v2",
				&[
					parent.sha().as_bytes(),
					fixed_identity.as_bytes(),
					trunk_sha256.as_bytes(),
					graph_sha256.as_bytes(),
					state_sha.as_bytes(),
					hidden_sha256.as_bytes(),
					&count,
				],
			);
			ensure!(&binding == cache_binding_sha256, "cache identity mismatch");
			let mut hidden = Vec::with_capacity(n);
			for bytes in raw.chunks_exact(49 * 8) {
				let mut row = [0.; 49];
				for (i, word) in bytes.as_chunks::<8>().0.iter().enumerate() {
					row[i] = f64::from_le_bytes(*word);
				}
				ensure!(
					row.iter().all(|v| v.is_finite() && v.abs() <= 1.)
						&& row[48].to_bits() == 1f64.to_bits(),
					"bounded hidden row and exact bias-one required"
				);
				hidden.push(row);
			}
			let (parent_actions, parent_trace) =
				head_actions(&parent.parameters()[0], &hidden, &graph)?;
			ensure!(
				parent_actions == policies[0],
				"supplied graph parent policy differs from native parent readout"
			);
			let (candidate_actions, candidate_trace) =
				head_actions(&candidate.parameters()[0], &hidden, &graph)?;
			let before = graph.evaluate(&parent_actions)?;
			let after = graph.evaluate(&candidate_actions)?;
			let margin = encoding::f64_word(minimum_gain_word)?;
			let root = graph.initial();
			let strict = after[root].compare_gain(&before[root], margin.to_bits())?
				== std::cmp::Ordering::Greater;
			let mut negative = Vec::new();
			let mut equal = 0usize;
			let mut positive = 0usize;
			for (i, (p, q)) in before.iter().zip(&after).enumerate() {
				match q.compare_gain(p, 0)? {
					std::cmp::Ordering::Less => {
						let (c, e) = q.checked_difference(p)?.canonical_parts()?;
						negative.push(
							json!({"state_index":i,"state_id":state_ids[i],"coefficient_hex":c,"exponent":e}),
						);
					}
					std::cmp::Ordering::Equal => equal += 1,
					std::cmp::Ordering::Greater => positive += 1,
				}
			}
			let (rcoef, rexp) = after[root]
				.checked_difference(&before[root])?
				.canonical_parts()?;
			let all = negative.is_empty();
			let root_relation = match after[root].compare_gain(&before[root], 0)? {
				std::cmp::Ordering::Less => "negative",
				std::cmp::Ordering::Equal => "equal",
				std::cmp::Ordering::Greater => "positive",
			};
			Ok(
				json!({"kind":"f64_frozen_hidden_exact_ndu","accepted":strict&&(!require_all_states_nondecreasing||all),
    "strict_root_gain":strict,"root_relation":root_relation,"all_states_nondecreasing":all,"require_all_states_nondecreasing":require_all_states_nondecreasing,
    "root_gain":{"coefficient_hex":rcoef,"exponent":rexp},"positive_states":positive,"equal_states":equal,"negative_states":negative,
    "parent_actions":parent_actions,"candidate_actions":candidate_actions,"parent_logit_score_trace_sha256":parent_trace,"candidate_logit_score_trace_sha256":candidate_trace,
    "graph_sha256":graph_sha256,"hidden_sha256":hidden_sha256,"cache_session_parent_sha256":parent.sha(),"fixed_nonhead_semantics_sha256":fixed_identity,"state_order_sha256":state_sha,"cache_binding_sha256":binding,
    "hidden_forward_verified_here":false,"candidate_actions_from_native_candidate_head":true,
    "head_forwards":2*n,"exact_policy_evaluations":2,"independent_holdout_verified":false}),
			)
		}
	}
}
