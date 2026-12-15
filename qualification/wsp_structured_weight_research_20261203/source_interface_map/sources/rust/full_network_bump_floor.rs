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

//! Model-bound baseline-plus-bump sufficient actions for the stored dyadic DAG.
//! No supplied H, scores, baseline values, floor values or action margins.
//! This read-only profile does not solve shared Q147 realizability or accept edits.
use super::{budget, hidden, views, FullCheckpoint, FullImage};
use crate::{forward, json as encoding};
use anyhow::{ensure, Context, Result};
use hepta_exact_core::{validate_bump_words, ExactValue, Graph};
use hepta_wisa_typed_qualification::rounding::{self, NumericProfile};
use serde::Deserialize;
use serde_json::{json, Value};

const FEATURE_PROFILE: &str = "hepta.renewal.bound-supplied-x85.native-hidden.v1";
const HEAD_PROFILE: &str = "hepta.renewal.sum49-separated.native-exp.first-index.v1";
const FLOOR_PROFILE: &str = "hepta.renewal.exact-dyadic-baseline-plus-z.v1";
const BINDING_DOMAIN: &str = "hepta.weight.native-bump-floor.x85-models-z.v1";
const NUMERIC_DOMAIN: &str = "hepta.weight.native-bump-floor.numeric-profile.v1";

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MaskProfile {
	FixedBWholeQCoverV1,
}
impl MaskProfile {
	fn name(self) -> &'static str {
		match self {
			Self::FixedBWholeQCoverV1 => "fixed_b_whole_q_cover_v1",
		}
	}
}

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Evidence {
	pub graph_wire_hex: String,
	pub graph_sha256: String,
	pub feature_f64_le_hex: String,
	pub feature_sha256: String,
	pub state_ids: Vec<String>,
	pub state_order_sha256: String,
	pub numeric_profile_sha256: String,
	pub z_f64_le_hex: String,
	pub z_sha256: String,
	pub mask_profile: MaskProfile,
	pub feature_binding_sha256: String,
}

struct AdmittedEvidence {
	graph: Graph,
	baseline_policy: Vec<u8>,
	features: Vec<[f64; 85]>,
	z_words: Vec<u64>,
	state_sha256: String,
	binding_sha256: String,
}

fn numeric_digest(profile: &NumericProfile) -> String {
	encoding::framed_sha(
		NUMERIC_DOMAIN,
		&[
			&u64::from(profile.mxcsr_control).to_le_bytes(),
			&profile.separated_word.to_le_bytes(),
			&profile.fused_word.to_le_bytes(),
			&profile.underflow_word.to_le_bytes(),
			&profile.tiny_add_word.to_le_bytes(),
		],
	)
}

fn admit_evidence(
	baseline: &FullImage,
	anchor: &FullImage,
	input: &Evidence,
	profile: &NumericProfile,
) -> Result<AdmittedEvidence> {
	let wire = encoding::unhex(
		&input.graph_wire_hex,
		hepta_exact_core::wire::MAX_INPUT_BYTES,
	)?;
	encoding::bind(&wire, &input.graph_sha256)?;
	let (graph, mut policies) = hepta_exact_core::wire::decode(&wire)?;
	let n = graph.node_count();
	ensure!(
		n <= forward::MAX_STATES && policies.len() == 1,
		"one baseline policy and at most 4096 complete graph states required"
	);
	ensure!(
		input.state_ids.len() == n && input.state_ids.iter().all(|id| encoding::valid_sha(id)),
		"complete ordered state identities required"
	);
	let mut unique = input.state_ids.clone();
	unique.sort();
	ensure!(
		!unique.windows(2).any(|pair| pair[0] == pair[1]),
		"duplicate state identity"
	);
	let parts: Vec<_> = input.state_ids.iter().map(|id| id.as_bytes()).collect();
	let state_sha256 = encoding::framed_sha("hepta.weight.state-sequence.v1", &parts);
	ensure!(
		state_sha256 == input.state_order_sha256,
		"ordered state identity mismatch"
	);
	let profile_sha = numeric_digest(profile);
	ensure!(
		profile_sha == input.numeric_profile_sha256,
		"native numerical profile binding mismatch"
	);
	let z_raw = encoding::unhex(&input.z_f64_le_hex, forward::MAX_STATES * 8)?;
	encoding::bind(&z_raw, &input.z_sha256)?;
	ensure!(z_raw.len() == n * 8, "complete bound z words required");
	let z_words: Vec<_> = z_raw
		.as_chunks::<8>()
		.0
		.iter()
		.map(|w| u64::from_le_bytes(*w))
		.collect();
	// Check all bump words before hidden/head/DP work. The exact kernel checks
	// them again so direct library callers receive the same admission boundary.
	validate_bump_words(&z_words, n)?;
	let raw = encoding::unhex(&input.feature_f64_le_hex, forward::MAX_STATES * 85 * 8)?;
	encoding::bind(&raw, &input.feature_sha256)?;
	ensure!(raw.len() == n * 85 * 8, "complete bound X85 rows required");
	let binding_sha256 = encoding::framed_sha(
		BINDING_DOMAIN,
		&[
			FEATURE_PROFILE.as_bytes(),
			HEAD_PROFILE.as_bytes(),
			FLOOR_PROFILE.as_bytes(),
			input.mask_profile.name().as_bytes(),
			baseline.model.sha().as_bytes(),
			anchor.model.sha().as_bytes(),
			baseline.fixed_identity.as_bytes(),
			input.graph_sha256.as_bytes(),
			state_sha256.as_bytes(),
			input.feature_sha256.as_bytes(),
			input.z_sha256.as_bytes(),
			profile_sha.as_bytes(),
			&(n as u64).to_le_bytes(),
		],
	);
	ensure!(
		binding_sha256 == input.feature_binding_sha256,
		"model graph feature bump and mask-profile binding mismatch"
	);
	let mut features = Vec::with_capacity(n);
	for bytes in raw.chunks_exact(85 * 8) {
		let mut row = [0.; 85];
		for (index, word) in bytes.as_chunks::<8>().0.iter().enumerate() {
			row[index] = f64::from_le_bytes(*word);
		}
		ensure!(
			row.iter().all(|v| v.is_finite() && v.abs() <= 8192.),
			"finite bounded X85 rows required"
		);
		features.push(row);
	}
	Ok(AdmittedEvidence {
		graph,
		baseline_policy: policies.remove(0),
		features,
		z_words,
		state_sha256,
		binding_sha256,
	})
}

fn exact_value(value: &ExactValue) -> Result<Value> {
	let (coefficient_hex, exponent) = value.canonical_parts()?;
	Ok(json!({"coefficient_hex":coefficient_hex,"exponent":exponent}))
}
fn exact_vector(values: &[ExactValue]) -> Result<Vec<Value>> {
	values.iter().map(exact_value).collect()
}
fn exact_rows(values: &[[Option<ExactValue>; 6]]) -> Result<Vec<Vec<Value>>> {
	values
		.iter()
		.map(|row| {
			row.iter()
				.map(|value| {
					value
						.as_ref()
						.map(exact_value)
						.transpose()
						.map(|v| v.unwrap_or(Value::Null))
				})
				.collect()
		})
		.collect()
}
fn words_sha(words: &[u64]) -> String {
	let raw: Vec<_> = words.iter().flat_map(|word| word.to_le_bytes()).collect();
	encoding::sha(&raw)
}

pub fn compile(
	baseline: FullCheckpoint,
	anchor: FullCheckpoint,
	evidence: Evidence,
) -> Result<Value> {
	let profile = rounding::check_numeric_profile()?;
	let baseline = FullImage::admit(&baseline)?;
	let anchor = FullImage::admit(&anchor)?;
	baseline.same_family(&anchor)?;
	ensure!(
		baseline.parameters[1].words()[147..] == anchor.parameters[1].words()[147..],
		"bump-floor v1 requires fixed original-anchor B49 words including signed zero"
	);
	let (baseline_budget, baseline_pass) = budget(&baseline.parameters, &anchor.parameters)?;
	ensure!(
		baseline_pass,
		"bump-floor baseline exceeds original anchor budgets"
	);
	let admitted = admit_evidence(&baseline, &anchor, &evidence, &profile)?;
	let graph = &admitted.graph;
	let n = graph.node_count();
	let words = views::views(&baseline.value)?;
	let hidden = hidden::evaluate_hidden(&words.w1, &words.b1, &admitted.features)?;
	let readout = forward::head_readout(&baseline.parameters[1], &hidden, graph)?;
	ensure!(
		readout.actions == admitted.baseline_policy,
		"bump-floor graph baseline policy differs from native complete-model readout"
	);
	let floor = graph.compile_bump_floor(&readout.actions, &admitted.z_words)?;
	let mut fixed_b_cover = Vec::with_capacity(n);
	let mut safe_fixed_b = Vec::with_capacity(n);
	let mut raw_empty = Vec::new();
	let mut cover_empty = Vec::new();
	let mut witness = Vec::with_capacity(n);
	let mut legal_masks = Vec::with_capacity(n);
	for (index, &terminal) in readout.terminal_actions.iter().enumerate() {
		ensure!(
			[0, 4, 5].contains(&terminal),
			"native fixed terminal winner required"
		);
		let legal = graph.action_mask(index)?;
		let cover = (legal & 0x0e) | (1 << terminal);
		ensure!(
			cover & !legal == 0 && cover & (1 << readout.actions[index]) != 0,
			"native baseline policy outside fixed-B whole-Q cover"
		);
		let raw = floor.safe_masks[index];
		let safe = cover & raw;
		if raw == 0 {
			raw_empty.push(index);
		}
		if safe == 0 {
			cover_empty.push(index);
		}
		witness.push(if safe == 0 {
			None
		} else {
			Some(safe.trailing_zeros() as u8)
		});
		legal_masks.push(legal);
		fixed_b_cover.push(cover);
		safe_fixed_b.push(safe);
	}
	let available = cover_empty.is_empty();
	let after = rounding::check_numeric_profile()?;
	ensure!(
		after == profile,
		"bump-floor numerical control or primitive probe drift"
	);
	let hidden_raw: Vec<_> = hidden
		.iter()
		.flatten()
		.flat_map(|v| v.to_le_bytes())
		.collect();
	let trunk_words: Vec<_> = words
		.w1
		.iter()
		.flatten()
		.chain(&words.b1)
		.map(|v| v.to_bits())
		.collect();
	let terminal_words: Vec<_> = readout
		.terminal_score_words
		.iter()
		.map(|row| {
			row.iter()
				.map(|word| format!("{word:016x}"))
				.collect::<Vec<_>>()
		})
		.collect();
	let mut report = json!({
		"schema":"hepta.weight.native-bump-floor-certificate.v1",
		"status":if available { "SUFFICIENT_ACTION_CERTIFICATE_COMPUTED" } else { "UNAVAILABLE_IN_THIS_SUFFICIENT_ACTION_FAMILY" },
		"baseline_checkpoint_sha256":baseline.model.sha(),"original_anchor_checkpoint_sha256":anchor.model.sha(),
		"fixed_noneditable_model_semantics_sha256":baseline.fixed_identity,
		"fixed_original_anchor_B49_verified":true,"baseline_budget":baseline_budget,
		"baseline_complete_trunk_f64_le_sha256":words_sha(&trunk_words),
		"baseline_head_f64_le_sha256":words_sha(baseline.parameters[1].words()),
		"original_anchor_head_f64_le_sha256":words_sha(anchor.parameters[1].words()),
		"fixed_b49_f64_le_sha256":words_sha(&baseline.parameters[1].words()[147..]),
		"graph_sha256":evidence.graph_sha256,"feature_sha256":evidence.feature_sha256,
		"state_ids":evidence.state_ids,"state_order_sha256":admitted.state_sha256,
		"z_f64_le_hex":evidence.z_f64_le_hex,"z_sha256":evidence.z_sha256,
		"z_upper_bound_word":"4010000000000000","z_upper_bound_scope":"interface constraint, not a proved value bound",
		"signed_zero_rule":"exact zero for arithmetic; original z, X, model and graph bytes remain bound",
		"mask_profile":evidence.mask_profile.name(),"feature_binding_sha256":admitted.binding_sha256,
		"feature_binding_domain":BINDING_DOMAIN,"feature_profile":FEATURE_PROFILE,"head_profile":HEAD_PROFILE,"floor_profile":FLOOR_PROFILE,
		"numeric_profile_sha256":numeric_digest(&after),"native_hidden_f64_le_sha256":encoding::sha(&hidden_raw),
		"native_hidden_f64_le_hex":encoding::hex(&hidden_raw),"states":n,"initial_state_index":graph.initial(),
		"baseline_actions":readout.actions,"baseline_logit_score_trace_sha256":readout.trace_sha256,
	});
	let certificate = json!({
		"baseline_values":exact_vector(&floor.baseline_values)?,"floor_values":exact_vector(&floor.floor_values)?,
		"action_values":exact_rows(&floor.action_values)?,"action_margins":exact_rows(&floor.action_margins)?,
		"legal_action_masks":legal_masks,"safe_action_masks":floor.safe_masks,
		"fixed_b_whole_q_action_cover":fixed_b_cover,"safe_fixed_b_action_masks":safe_fixed_b,
		"raw_empty_state_indices":raw_empty,"fixed_b_empty_state_indices":cover_empty,
		"sufficient_action_witness_exists":available,"witness_action_by_state":witness,
		"all_state_floor_abstract_policy_certified":available,"shared_q147_realizability_proved":false,
		"full_value_floor_family_no_go":false,"native_score_tie_rule":"first_legal_index",
		"witness_tie_rule":"first_safe_fixed_b_index; null at empty rows; not neural realizability",
		"fixed_terminal_winners":readout.terminal_actions,"terminal_score_words_order_0_4_5":terminal_words,
		"belief_logit_words":readout.belief_logit_words.iter().map(|w|format!("{w:016x}")).collect::<Vec<_>>(),
		"fixed_b_cover_scope":"all legal Q1..3 plus exactly the native first-index terminal winner; no additional STOP",
		"safe_family_scope":"Q_L >= L is sufficient, not necessary, for all-state V >= L; an empty row is only unavailable in this sufficient action family",
		"value_units":"the supplied graph terminal-payoff and edge-fee units; z uses the same units",
		"arithmetic_scope":"exact stored binary64 dyadics on admitted six-tick DAG; no probability renormalization, Q32 rounding, cyclic reset or general NDU aggregation",
	});
	let scope = json!({
		"work":{"hidden_forward_rows":n,"head_forward_rows":n,
			"exact_policy_evaluations":floor.work.policy_evaluations,"policy_selected_action_rows":floor.work.policy_selected_action_rows,
			"policy_selected_edge_terms":floor.work.policy_selected_edge_terms,"exact_bump_additions":floor.work.exact_bump_additions,
			"safe_action_rows":floor.work.safe_action_rows,"safe_edge_terms":floor.work.safe_edge_terms,
			"gradient_steps":0,"optimizer_steps":0,"new_worlds":0,"candidate_materializations":0},
		"numeric_profile":{"mxcsr_control":after.mxcsr_control,
			"separated_word":format!("{:016x}",after.separated_word),"fused_word":format!("{:016x}",after.fused_word),
			"underflow_word":format!("{:016x}",after.underflow_word),"tiny_add_word":format!("{:016x}",after.tiny_add_word)},
		"feature_origin_authenticated_here":false,"graph_generation_or_law_proved_here":false,
		"independent_new_world_evidence":false,"candidate_quality_verified":false,"accepted":false,
		"source_modified":false,"source_parameter_writes":0,"automatic_rollback_executed":false,
		"durable_receipt":false,"live_pointer_changed":false,"production_eligible":false,
	});
	let object = report.as_object_mut().context("bump-floor report object")?;
	for section in [certificate, scope] {
		object.extend(
			section
				.as_object()
				.context("bump-floor report section")?
				.clone(),
		);
	}
	ensure!(
		serde_json::to_vec(&report)?.len() <= crate::MAX_OUTPUT_BYTES,
		"complete bump-floor report exceeds native output bound"
	);
	Ok(report)
}

#[cfg(test)]
#[path = "full_network_bump_floor_tests.rs"]
mod full_network_bump_floor_tests;
