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

//! Read-only, fixed-order evaluation of KEEP and eighteen frozen Q147 heads.
//!
//! This is a library interface, not a new MCP action or a weight-editing
//! transaction. The owner must supply authorization from a separately frozen
//! protocol, bind this compiled source/ELF, and retain every returned artifact.
//! It must not derive authorization from the request it is about to admit.
//!
//! One existing `gate::prepare` computes H and the KEEP readout. Eighteen calls
//! to the unchanged `head_readout` compute all four rows, including B, again.
//! Thus B is evaluated NINETEEN times, not cached once. Exactly nineteen calls
//! to the existing exact policy evaluator are made on a complete success.
//!
//! A failed observation is not a zero reward, a KEEP replacement, an omitted
//! seed, or permission to retain a successful prefix for population inference.
//! It invalidates the complete prespecified statistical batch under the frozen
//! observation contract. Partial outputs remain diagnostic evidence only.
//! The total potential estimand is defined separately from these observation
//! guards; in particular, an H<=1 admission failure is not a new value of f.

use super::{budget, gate, FullCheckpoint, FullGate, FullImage};
use crate::{forward, json as encoding};
use anyhow::{ensure, Context, Result};
use hepta_exact_core::{decode_word, integer::Integer, ExactValue, Graph};
use hepta_wisa_typed_qualification::rounding::{self, NumericProfile};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::cmp::Ordering;

pub const PROFILE: &str = "hepta.renewal.frozen-q147-batch19.native-observation.v1";
pub const MODEL_COUNT: usize = 19;
const ROOT_SCALE: usize = 1074 * 7;
const DYADIC_MAGIC: &[u8; 8] = b"HNDYAD01";
const MIN_EXPONENT: i32 = -7518;
const MAX_EXPONENT: i32 = 7179;
const MAX_MAGNITUDE_BITS: usize = 14698;
const MAX_MAGNITUDE_BYTES: usize = 1838;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BatchCheckpoint {
	pub id: String,
	pub bytes: u64,
	pub checkpoint: FullCheckpoint,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BatchRequest {
	pub protocol_sha256: String,
	pub estimand_sha256: String,
	pub model_manifest_sha256: String,
	pub models: Vec<BatchCheckpoint>,
	pub evidence: FullGate,
}

/// Trusted caller configuration, loaded from an independently frozen protocol.
/// This type is deliberately not Deserialize: a wire request cannot supply its
/// own authority through this interface. Code and ELF binding remain owner work.
#[derive(Clone)]
pub struct BatchAuthorization {
	pub protocol_sha256: String,
	pub estimand_sha256: String,
	pub model_manifest_sha256: String,
	pub maximum_states: usize,
}

/// The library never writes a filesystem path. Names are fixed relative labels;
/// the external owner persists these immutable bytes and hashes the full output.
pub struct BatchArtifact {
	pub relative_name: String,
	pub bytes: Vec<u8>,
}

pub struct BatchOutcome {
	pub complete: bool,
	pub report: Value,
	pub artifacts: Vec<BatchArtifact>,
}

#[derive(Default, Serialize)]
struct Work {
	checkpoint_admissions_started: usize,
	checkpoint_admissions_completed: usize,
	exact_budget_checks_completed: usize,
	numeric_profile_observations_started: usize,
	numeric_profile_observations_completed: usize,
	shared_prepare_calls_started: usize,
	shared_prepare_calls_completed: usize,
	hidden_rows_confirmed_complete: usize,
	hidden_neuron_calls_confirmed_complete: usize,
	hidden_affine_products_confirmed_complete: usize,
	hidden_affine_additions_confirmed_complete: usize,
	head_readout_calls_confirmed_complete: usize,
	head_readout_rows_confirmed_complete: usize,
	q49_rows_confirmed_complete: usize,
	b49_rows_confirmed_complete: usize,
	dot49_products_confirmed_complete: usize,
	dot49_additions_confirmed_complete: usize,
	additional_head_readout_calls_started: usize,
	policy_dp_calls_started: usize,
	policy_dp_calls_completed: usize,
	policy_dp_states_completed: usize,
	policy_dp_selected_edges_completed: usize,
	root_path_weight_passes_started: usize,
	root_path_weight_passes_completed: usize,
	root_path_weight_states_inspected: usize,
	root_path_weight_nonzero_states: usize,
	root_path_weight_selected_edges_processed: usize,
	complete_value_arrays_encoded: usize,
	complete_models_retained: usize,
}

#[derive(Default)]
struct State {
	phase: String,
	model_index: Option<usize>,
	function_inflight: Option<&'static str>,
	profile_before: Option<NumericProfile>,
	profile_after: Option<NumericProfile>,
	work: Work,
	bindings: Option<Value>,
	shared: Option<Value>,
	budgets: Vec<Value>,
	models: Vec<Value>,
	artifacts: Vec<BatchArtifact>,
	artifact_manifest: Vec<Value>,
}

impl State {
	fn artifact(&mut self, name: String, bytes: Vec<u8>) -> Result<Value> {
		ensure!(
			!self.artifacts.iter().any(|item| item.relative_name == name),
			"duplicate batch artifact name"
		);
		let identity = json!({
			"name": name,
			"bytes": bytes.len(),
			"sha256": encoding::sha(&bytes),
		});
		self.artifact_manifest.push(identity.clone());
		self.artifacts.push(BatchArtifact { relative_name: name, bytes });
		Ok(identity)
	}

	fn count_readout(&mut self, n: usize) {
		self.work.head_readout_calls_confirmed_complete += 1;
		self.work.head_readout_rows_confirmed_complete += n;
		self.work.q49_rows_confirmed_complete += 3 * n;
		self.work.b49_rows_confirmed_complete += n;
		self.work.dot49_products_confirmed_complete += 4 * 49 * n;
		self.work.dot49_additions_confirmed_complete += 4 * 49 * n;
	}
}

fn profile_json(profile: NumericProfile) -> Value {
	json!({
		"mxcsr_control": profile.mxcsr_control,
		"separated_word": format!("{:016x}", profile.separated_word),
		"fused_word": format!("{:016x}", profile.fused_word),
		"underflow_word": format!("{:016x}", profile.underflow_word),
		"tiny_add_word": format!("{:016x}", profile.tiny_add_word),
	})
}

/// The ordered manifest binds complete original artifact bytes, not only Q147.
/// Repeated checkpoint hashes are permitted (distinct prespecified arms can
/// coincide), but arm IDs and their order must be unique and frozen externally.
pub fn model_manifest_sha256(models: &[BatchCheckpoint]) -> Result<String> {
	ensure!(models.len() == MODEL_COUNT, "exactly KEEP plus eighteen models required");
	ensure!(models[0].id == "KEEP", "the first frozen model must be KEEP");
	let mut ids = std::collections::BTreeSet::new();
	let mut entries = Vec::with_capacity(MODEL_COUNT);
	for model in models {
		ensure!(
			!model.id.is_empty()
				&& model.id.len() <= 96
				&& model.id.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
				&& ids.insert(model.id.clone()),
			"unique bounded ASCII model IDs required"
		);
		ensure!(encoding::valid_sha(&model.checkpoint.sha256), "complete model SHA required");
		ensure!(
			model.bytes > 0 && model.bytes <= crate::admission::MAX_CHECKPOINT_BYTES as u64,
			"bounded complete checkpoint byte count required"
		);
		entries.push(encoding::framed_sha(
			"hepta.weight.frozen-batch19.model.v1",
			&[model.id.as_bytes(), model.checkpoint.sha256.as_bytes(), &model.bytes.to_le_bytes()],
		));
	}
	let parts: Vec<_> = entries.iter().map(|entry| entry.as_bytes()).collect();
	Ok(encoding::framed_sha("hepta.weight.frozen-batch19.models.v1", &parts))
}

fn canonical_integer(value: &Integer, scale: usize) -> Result<(String, i32)> {
	let (coefficient, trailing) = value.normalized_hex()?;
	if coefficient == "0" {
		return Ok((coefficient, 0));
	}
	let exponent = i32::try_from(trailing)?.checked_sub(i32::try_from(scale)?)
		.context("exact scalar exponent overflow")?;
	Ok((coefficient, exponent))
}

fn scalar_json(parts: &(String, i32)) -> Value {
	json!({"coefficient_hex": parts.0, "exponent": parts.1})
}

/// Exact counterpart of the already frozen dyadic_transport.py scalar record.
/// No binary64 conversion, probability grid, quantization, or truncation occurs.
fn append_scalar(output: &mut Vec<u8>, coefficient: &str, exponent: i32) -> Result<()> {
	ensure!((MIN_EXPONENT..=MAX_EXPONENT).contains(&exponent), "dyadic exponent theorem");
	let (negative, magnitude) = match coefficient.strip_prefix('-') {
		Some(rest) => (true, rest),
		None => (false, coefficient),
	};
	if magnitude == "0" {
		ensure!(!negative && exponent == 0, "canonical exact zero required");
		output.push(0);
		output.extend(0i32.to_le_bytes());
		output.extend(0u32.to_le_bytes());
		return Ok(());
	}
	ensure!(
		!magnitude.is_empty()
			&& !magnitude.starts_with('0')
			&& magnitude.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
		"canonical lowercase nonzero exact coefficient required"
	);
	let low = magnitude.as_bytes()[magnitude.len() - 1];
	let low = (low as char).to_digit(16).context("exact low nibble")?;
	ensure!(low & 1 == 1, "canonical coefficient must be odd");
	let high = (magnitude.as_bytes()[0] as char).to_digit(16).context("exact high nibble")?;
	let bits = 4 * (magnitude.len() - 1) + (u32::BITS - high.leading_zeros()) as usize;
	ensure!(bits <= MAX_MAGNITUDE_BITS, "universal exact coefficient bit bound");
	let padded = if magnitude.len() % 2 == 1 { format!("0{magnitude}") } else { magnitude.to_owned() };
	let raw = encoding::unhex(&padded, MAX_MAGNITUDE_BYTES)?;
	ensure!(raw.first().is_some_and(|b| *b != 0), "no coefficient leading zero byte");
	output.push(u8::from(negative));
	output.extend(exponent.to_le_bytes());
	output.extend(u32::try_from(raw.len())?.to_le_bytes());
	output.extend(raw);
	Ok(())
}

fn encode_values(values: &[ExactValue], state_ids: &[String]) -> Result<(Vec<u8>, String)> {
	ensure!(values.len() == state_ids.len(), "complete exact values and state IDs required");
	ensure!(values.len() <= 19 * 1317, "registered lossless packet extent");
	let mut raw = Vec::new();
	raw.extend(DYADIC_MAGIC);
	raw.extend(u32::try_from(values.len())?.to_le_bytes());
	raw.extend(0u32.to_le_bytes());
	let mut state_hashes = Vec::with_capacity(values.len());
	for (index, (value, state_id)) in values.iter().zip(state_ids).enumerate() {
		let (coefficient, exponent) = value.canonical_parts()?;
		append_scalar(&mut raw, &coefficient, exponent)?;
		state_hashes.push(encoding::framed_sha(
			"hepta.weight.exact-policy-value-state.v1",
			&[
				&(index as u64).to_le_bytes(),
				state_id.as_bytes(),
				coefficient.as_bytes(),
				&i64::from(exponent).to_le_bytes(),
			],
		));
	}
	let parts: Vec<_> = state_hashes.iter().map(|hash| hash.as_bytes()).collect();
	Ok((raw, encoding::framed_sha("hepta.weight.exact-policy-values.v1", &parts)))
}

fn selected_edges(graph: &Graph, actions: &[u8]) -> usize {
	graph.admitted_nodes().iter().zip(actions).map(|(node, action)| {
		if (1..=3).contains(action) { node.edges[usize::from(*action - 1)].len() } else { 0 }
	}).sum()
}

struct RootDecomposition {
	gross: (String, i32),
	fees: (String, i32),
	net: (String, i32),
	states_inspected: usize,
	nonzero_states: usize,
	edges_processed: usize,
}

/// Exact forward path weights, without renormalizing stored positive masses.
/// This is not a second policy DP. d_i has grid 2^(-1074*tick_i), while gross
/// and fees share grid 2^-7518. Six ticks ensure every shift is nonnegative.
fn root_decomposition(graph: &Graph, actions: &[u8], root_value: &ExactValue) -> Result<RootDecomposition> {
	graph.validate_actions(actions)?;
	let nodes = graph.admitted_nodes();
	let mut order: Vec<_> = (0..nodes.len()).collect();
	order.sort_unstable_by_key(|&index| (nodes[index].tick, index));
	let mut occupancy = vec![Integer::zero(); nodes.len()];
	occupancy[graph.initial()] = Integer::from_u64(1);
	let mut gross = Integer::zero();
	let mut fees = Integer::zero();
	let mut nonzero_states = 0;
	let mut edges_processed = 0;
	for index in order {
		if occupancy[index].is_zero() { continue; }
		nonzero_states += 1;
		let node = &nodes[index];
		let action = usize::from(actions[index]);
		let residual_scale = i32::try_from(ROOT_SCALE - 1074 * usize::from(node.tick))?;
		if [0, 4, 5].contains(&action) {
			let payoff = decode_word(node.terminal_words[action])?;
			let shift = usize::try_from(residual_scale + payoff.exponent())?;
			let term = occupancy[index].checked_mul_u64(payoff.mantissa())?.checked_shl(shift)?;
			gross = gross.checked_add(&if payoff.negative() { term.negated() } else { term })?;
			continue;
		}
		ensure!((1..=3).contains(&action) && node.tick < 6, "admitted continuation required");
		for edge in &node.edges[action - 1] {
			edges_processed += 1;
			let p = decode_word(edge.probability_word)?;
			let fee = decode_word(edge.fee_word)?;
			ensure!(!p.negative() && !fee.negative(), "nonnegative stored weights and fees required");
			let weighted = occupancy[index].checked_mul_u64(p.mantissa())?;
			let next_shift = usize::try_from(p.exponent() + 1074)?;
			occupancy[edge.after] = occupancy[edge.after].checked_add(&weighted.checked_shl(next_shift)?)?;
			let fee_shift = usize::try_from(residual_scale + p.exponent() + fee.exponent())?;
			fees = fees.checked_add(&weighted.checked_mul_u64(fee.mantissa())?.checked_shl(fee_shift)?)?;
		}
	}
	let net = gross.checked_sub(&fees)?;
	let net_parts = canonical_integer(&net, ROOT_SCALE)?;
	ensure!(net_parts == root_value.canonical_parts()?, "exact root gross minus fees differs from policy value");
	Ok(RootDecomposition {
		gross: canonical_integer(&gross, ROOT_SCALE)?,
		fees: canonical_integer(&fees, ROOT_SCALE)?,
		net: net_parts,
		states_inspected: nodes.len(),
		nonzero_states,
		edges_processed,
	})
}

fn evaluate_inner(request: &BatchRequest, authority: &BatchAuthorization, state: &mut State) -> Result<()> {
	state.phase = "authority_and_complete_model_admission".into();
	for pin in [&authority.protocol_sha256, &authority.estimand_sha256, &authority.model_manifest_sha256] {
		ensure!(encoding::valid_sha(pin), "independently frozen authority SHA required");
	}
	ensure!(
		request.protocol_sha256 == authority.protocol_sha256
			&& request.estimand_sha256 == authority.estimand_sha256
			&& request.model_manifest_sha256 == authority.model_manifest_sha256,
		"request differs from independent frozen authorization"
	);
	ensure!(
		(1..=forward::MAX_STATES).contains(&authority.maximum_states)
			&& !request.evidence.state_ids.is_empty()
			&& request.evidence.state_ids.len() <= authority.maximum_states,
		"frozen complete graph size bound"
	);
	ensure!(
		request.evidence.minimum_gain_word == "0000000000000000"
			&& !request.evidence.require_all_states_nondecreasing,
		"observation-only request cannot select by a policy gain gate"
	);
	let manifest = model_manifest_sha256(&request.models)?;
	ensure!(manifest == authority.model_manifest_sha256, "frozen complete model manifest differs");
	// Establish the same calling-thread profile before JSON-to-F64 admission,
	// budget decoding, hidden evaluation, or readout arithmetic.
	state.phase = "numeric_profile_before".into();
	state.work.numeric_profile_observations_started += 1;
	state.function_inflight = Some("rounding::check_numeric_profile");
	state.profile_before = Some(rounding::check_numeric_profile()?);
	state.function_inflight = None;
	state.work.numeric_profile_observations_completed += 1;
	state.phase = "complete_model_admission".into();
	let mut images = Vec::with_capacity(MODEL_COUNT);
	for (index, item) in request.models.iter().enumerate() {
		state.model_index = Some(index);
		state.work.checkpoint_admissions_started += 1;
		state.function_inflight = Some("FullImage::admit");
		let image = FullImage::admit(&item.checkpoint)?;
		state.function_inflight = None;
		ensure!(image.model.bytes().len() as u64 == item.bytes, "full artifact byte count differs");
		state.work.checkpoint_admissions_completed += 1;
		images.push(image);
	}
	let original = &images[0];
	for (index, image) in images.iter().enumerate() {
		state.model_index = Some(index);
		// This is stronger than FullImage::same_family, which permits a W1 column.
		original.model.same_fixed_family(&image.model)?;
		ensure!(
			original.parameters[0].words() == image.parameters[0].words()
				&& original.parameters[1].words()[147..] == image.parameters[1].words()[147..],
			"all non-Q147 parameter words, including B49 and W1, must be identical"
		);
		state.function_inflight = Some("exact original-anchor budget");
		let (budget_report, pass) = budget(&image.parameters, &original.parameters)?;
		state.function_inflight = None;
		state.work.exact_budget_checks_completed += 1;
		state.budgets.push(json!({"index": index, "id": request.models[index].id, "budget": budget_report}));
		ensure!(pass, "frozen candidate is outside the original anchor radius");
	}
	let evidence_sha = encoding::sha(&serde_json::to_vec(&request.evidence)?);
	let request_binding = encoding::framed_sha("hepta.weight.frozen-batch19.request.v1", &[
		authority.protocol_sha256.as_bytes(), authority.estimand_sha256.as_bytes(), manifest.as_bytes(),
		evidence_sha.as_bytes(), &(authority.maximum_states as u64).to_le_bytes(),
	]);
	state.bindings = Some(json!({
		"protocol_sha256": authority.protocol_sha256,
		"estimand_sha256": authority.estimand_sha256,
		"model_manifest_sha256": manifest,
		"request_binding_sha256": request_binding,
		"serialized_evidence_sha256": evidence_sha,
		"graph_sha256": request.evidence.graph_sha256,
		"feature_sha256": request.evidence.feature_sha256,
		"state_order_sha256": request.evidence.state_order_sha256,
		"feature_binding_sha256": request.evidence.feature_binding_sha256,
		"original_checkpoint_sha256": original.model.sha(),
		"full_nonhead_fixed_identity_sha256": original.model.fixed_identity()?,
		"maximum_states": authority.maximum_states,
		"all_non_q147_words_identical": true,
		"all_original_anchor_radius_checks_passed": true,
	}));

	state.phase = "one_shared_hidden_and_keep_readout".into();
	state.model_index = Some(0);
	state.work.shared_prepare_calls_started += 1;
	state.function_inflight = Some("gate::prepare (H plus KEEP readout plus wire-policy equality)");
	let prepared = gate::prepare(original, original, &request.evidence)?;
	state.function_inflight = None;
	state.work.shared_prepare_calls_completed += 1;
	let n = prepared.graph().node_count();
	ensure!(n == request.evidence.state_ids.len(), "bound graph extent");
	state.work.hidden_rows_confirmed_complete = n;
	state.work.hidden_neuron_calls_confirmed_complete = 48 * n;
	state.work.hidden_affine_products_confirmed_complete = 48 * 85 * n;
	state.work.hidden_affine_additions_confirmed_complete = 48 * 86 * n;
	state.count_readout(n);
	let mut h_bytes = Vec::with_capacity(n * 49 * 8);
	for row in &prepared.hidden { for value in row { h_bytes.extend(value.to_le_bytes()); } }
	let h_identity = state.artifact("shared/H49.f64le".into(), h_bytes)?;
	let terminal_identity = state.artifact("shared/TERMINAL_ACTIONS.u8".into(), prepared.readout.terminal_actions.clone())?;
	let mut b_bytes = Vec::with_capacity(n * 4 * 8);
	for (logit, scores) in prepared.readout.belief_logit_words.iter().zip(&prepared.readout.terminal_score_words) {
		b_bytes.extend(logit.to_le_bytes());
		for word in scores { b_bytes.extend(word.to_le_bytes()); }
	}
	let b_identity = state.artifact("shared/B_LOGIT_STOP_SCORE4_SCORE5.f64le".into(), b_bytes)?;
	state.shared = Some(json!({
		"states": n, "initial": prepared.graph().initial(),
		"hidden_profile": super::hidden::PROFILE,
		"hidden": h_identity, "terminal_actions": terminal_identity, "belief_and_terminal_scores": b_identity,
		"shared_hidden_evaluations": 1,
		"B_readouts_planned": MODEL_COUNT,
		"B_cache_reuse_claimed": false,
		"source49_order_unchanged": true,
		"supplied_H_or_candidate_actions_accepted": false,
	}));

	let graph = prepared.graph();
	let mut baseline_values: Option<Vec<ExactValue>> = None;
	for (index, image) in images.iter().enumerate() {
		state.model_index = Some(index);
		state.phase = "readout".into();
		let fresh_readout;
		let readout = if index == 0 {
			&prepared.readout
		} else {
			state.work.additional_head_readout_calls_started += 1;
			state.function_inflight = Some("forward::head_readout");
			fresh_readout = forward::head_readout(&image.parameters[1], &prepared.hidden, graph)?;
			state.function_inflight = None;
			state.count_readout(n);
			&fresh_readout
		};
		ensure!(
			readout.terminal_actions == prepared.readout.terminal_actions
				&& readout.terminal_score_words == prepared.readout.terminal_score_words
				&& readout.belief_logit_words == prepared.readout.belief_logit_words,
			"identical B49 must reproduce every terminal score and first-tie winner"
		);
		let actions_identity = state.artifact(format!("models/{index:02}/ACTIONS.u8"), readout.actions.clone())?;
		ensure!(readout.continuation_logit_words.len() == n, "complete existing Q3 words required");
		let mut q_bytes = Vec::with_capacity(n * 3 * 8);
		for row in &readout.continuation_logit_words {
			for word in row { q_bytes.extend(word.to_le_bytes()); }
		}
		let q_identity = state.artifact(format!("models/{index:02}/Q3.f64le"), q_bytes)?;

		state.phase = "exact_policy_values".into();
		state.work.policy_dp_calls_started += 1;
		state.function_inflight = Some("Graph::evaluate");
		let values = graph.evaluate(&readout.actions)?;
		state.function_inflight = None;
		state.work.policy_dp_calls_completed += 1;
		state.work.policy_dp_states_completed += n;
		state.work.policy_dp_selected_edges_completed += selected_edges(graph, &readout.actions);
		let (value_bytes, value_trace) = encode_values(&values, &request.evidence.state_ids)?;
		let values_identity = state.artifact(format!("models/{index:02}/VALUES.hndyad01"), value_bytes)?;
		state.work.complete_value_arrays_encoded += 1;

		state.phase = "exact_root_gross_and_fees".into();
		state.work.root_path_weight_passes_started += 1;
		state.function_inflight = Some("exact forward root path weights");
		let gc = root_decomposition(graph, &readout.actions, &values[graph.initial()])?;
		state.function_inflight = None;
		state.work.root_path_weight_passes_completed += 1;
		state.work.root_path_weight_states_inspected += gc.states_inspected;
		state.work.root_path_weight_nonzero_states += gc.nonzero_states;
		state.work.root_path_weight_selected_edges_processed += gc.edges_processed;
		if index == 0 { baseline_values = Some(values.clone()); }
		let baseline = baseline_values.as_ref().context("KEEP exact values must be first")?;
		let mut signs = [0usize; 3];
		for (value, keep) in values.iter().zip(baseline) {
			let position = match value.compare_gain(keep, 0)? { Ordering::Less => 0, Ordering::Equal => 1, Ordering::Greater => 2 };
			signs[position] += 1;
		}
		let root_gain = values[graph.initial()].checked_difference(&baseline[graph.initial()])?.canonical_parts()?;
		let action_changes = readout.actions.iter().zip(&prepared.readout.actions).filter(|(a, b)| a != b).count();
		state.models.push(json!({
			"index": index, "id": request.models[index].id,
			"checkpoint_sha256": image.model.sha(), "checkpoint_bytes": image.model.bytes().len(),
			"q3_words": q_identity, "actions": actions_identity, "values": values_identity,
			"source49_logits4_scores6_trace_sha256": readout.trace_sha256,
			"exact_policy_values_trace_sha256": value_trace,
			"root_value": scalar_json(&gc.net), "root_gross": scalar_json(&gc.gross), "root_fees": scalar_json(&gc.fees),
			"root_gain_vs_KEEP": scalar_json(&root_gain),
			"gross_minus_fees_equals_root_value_exact": true,
			"all_state_comparison_vs_KEEP": {"negative": signs[0], "equal": signs[1], "positive": signs[2]},
			"action_changes_vs_KEEP": action_changes,
			"terminal_outputs_and_terminal_policy_byte_equal": true,
			"model_selected_or_replaced_by_reference_gate": false,
		}));
		state.work.complete_models_retained += 1;
	}
	ensure!(
		state.models.len() == MODEL_COUNT
			&& state.work.head_readout_calls_confirmed_complete == MODEL_COUNT
			&& state.work.policy_dp_calls_completed == MODEL_COUNT
			&& state.work.root_path_weight_passes_completed == MODEL_COUNT
			&& state.work.complete_value_arrays_encoded == MODEL_COUNT,
		"all nineteen frozen models must complete; a prefix is not a batch"
	);
	state.phase = "scientific_body_complete_awaiting_profile_recheck".into();
	state.model_index = None;
	Ok(())
}

/// No filesystem, subprocess, random seed, gradient, fit, optimizer, or weight
/// mutation occurs. CPU/wall/deadline and complete persistence are external-owner
/// responsibilities; no zero time or successful-prefix inference is reported.
pub fn evaluate(request: BatchRequest, authority: &BatchAuthorization) -> BatchOutcome {
	let mut state = State::default();
	let body = evaluate_inner(&request, authority, &mut state);
	let failed_phase = body.as_ref().err().map(|_| state.phase.clone());
	let failed_index = if body.is_err() { state.model_index } else { None };
	let unreturned_subcall = if body.is_err() { state.function_inflight } else { None };
	let mut errors = Vec::new();
	if let Err(error) = body { errors.push(format!("{error:#}")); }
	if let Some(before) = state.profile_before {
		state.work.numeric_profile_observations_started += 1;
		match rounding::check_numeric_profile() {
			Ok(after) => {
				state.profile_after = Some(after);
				state.work.numeric_profile_observations_completed += 1;
				if after != before { errors.push("calling-thread numerical profile changed".into()); }
			}
			Err(error) => errors.push(format!("final numerical profile observation failed: {error}")),
		}
	}
	let complete = errors.is_empty()
		&& state.work.complete_models_retained == MODEL_COUNT
		&& state.profile_before.is_some()
		&& state.profile_after == state.profile_before;
	let report = json!({
		"schema": 1, "profile": PROFILE,
		"status": if complete { "COMPLETE_ALL19_OBSERVATIONS" } else { "FAILED_PARTIAL_EVIDENCE_RETAINED" },
		"complete": complete,
		"declared_request_pins_not_self_authorization": {
			"protocol_sha256": request.protocol_sha256,
			"estimand_sha256": request.estimand_sha256,
			"model_manifest_sha256": request.model_manifest_sha256,
		},
		"independent_authority_pins": {
			"protocol_sha256": authority.protocol_sha256,
			"estimand_sha256": authority.estimand_sha256,
			"model_manifest_sha256": authority.model_manifest_sha256,
			"maximum_states": authority.maximum_states,
		},
		"bindings": state.bindings,
		"shared": state.shared,
		"numeric_profile_before": state.profile_before.map(profile_json),
		"numeric_profile_after": state.profile_after.map(profile_json),
		"budgets": state.budgets,
		"models": state.models,
		"artifacts": state.artifact_manifest,
		"work_confirmed_completed": state.work,
		"errors": errors,
		"failed_phase": failed_phase, "failed_model_index": failed_index,
		"unreturned_subcall": unreturned_subcall,
		"unreturned_subcall_work_is_unknown_not_zero": unreturned_subcall.is_some(),
		"successful_prefix_may_enter_population_inference": false,
		"failure_assigns_zero_or_KEEP_reward": false,
		"failure_contract": "any technical failure in the precommitted batch yields the full parameter domain or no inferential claim; no replacement seeds",
		"produces_confidence_intervals": false,
		"prespecified_total_estimand_proved_by_this_observation_alone": false,
		"whole_process_CPU_wall_and_artifact_persistence": "external owner required, not measured by this pure library call",
		"cost_of_failed_or_unreturned_kernel": "included by external owner; completed-call counters are only a lower bound after failure",
		"full_checkpoint_outputs_modified": false,
		"new_seed_or_world_generation": false,
		"gradient_optimizer_or_planner_calls": 0,
	});
	BatchOutcome { complete, report, artifacts: state.artifacts }
}
