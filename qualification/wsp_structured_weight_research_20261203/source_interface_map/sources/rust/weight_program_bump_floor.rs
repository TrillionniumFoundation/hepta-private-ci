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

//! Owner consistency checks for the native baseline-plus-z sufficient actions.
//! This is not a second graph evaluator, feature generator, or Q147 solver.
//! Empty masks are retained as unavailable in this sufficient family only.

use super::{core_json, diagnostic_budget, diagnostic_exact, diagnostic_word, digest};
use anyhow::{ensure, Context, Result};
use hepta_weight_program_native::{exact, request};
use serde_json::{json, Value};
use std::collections::BTreeSet;

pub(super) const SCHEMA: &str = "hepta.weight.native-bump-floor-certificate.v1";
const MAX_STATES: usize = 4096;
const COMMON_SCALE: usize = 1074 * 7;
const BINDING_DOMAIN: &str = "hepta.weight.native-bump-floor.x85-models-z.v1";
const NUMERIC_DOMAIN: &str = "hepta.weight.native-bump-floor.numeric-profile.v1";
const CLI_FIELDS: &[&str] = &[
	"request_sha256",
	"implementation",
	"named_source_binding_sha256",
	"named_source_binding_is_complete_execution_closure",
	"complete_result_payload_sha256",
];
const REPORT_FIELDS: &str = "accepted action_margins action_values all_state_floor_abstract_policy_certified arithmetic_scope automatic_rollback_executed baseline_actions baseline_budget baseline_checkpoint_sha256 baseline_complete_trunk_f64_le_sha256 baseline_head_f64_le_sha256 baseline_logit_score_trace_sha256 baseline_values belief_logit_words candidate_quality_verified durable_receipt feature_binding_domain feature_binding_sha256 feature_origin_authenticated_here feature_profile feature_sha256 fixed_b49_f64_le_sha256 fixed_b_cover_scope fixed_b_empty_state_indices fixed_b_whole_q_action_cover fixed_noneditable_model_semantics_sha256 fixed_original_anchor_B49_verified fixed_terminal_winners floor_profile floor_values full_value_floor_family_no_go graph_generation_or_law_proved_here graph_sha256 head_profile independent_new_world_evidence initial_state_index legal_action_masks live_pointer_changed mask_profile native_hidden_f64_le_hex native_hidden_f64_le_sha256 native_score_tie_rule numeric_profile numeric_profile_sha256 original_anchor_checkpoint_sha256 original_anchor_head_f64_le_sha256 production_eligible raw_empty_state_indices safe_action_masks safe_family_scope safe_fixed_b_action_masks schema shared_q147_realizability_proved signed_zero_rule source_modified source_parameter_writes state_ids state_order_sha256 states status sufficient_action_witness_exists terminal_score_words_order_0_4_5 value_units witness_action_by_state witness_tie_rule work z_f64_le_hex z_sha256 z_upper_bound_scope z_upper_bound_word";
const FALSE_FLAGS: &[&str] = &[
	"shared_q147_realizability_proved",
	"full_value_floor_family_no_go",
	"feature_origin_authenticated_here",
	"graph_generation_or_law_proved_here",
	"independent_new_world_evidence",
	"candidate_quality_verified",
	"accepted",
	"source_modified",
	"automatic_rollback_executed",
	"durable_receipt",
	"live_pointer_changed",
	"production_eligible",
];
const SCOPES: &[(&str, &str)] = &[
    ("feature_binding_domain", BINDING_DOMAIN),
    ("feature_profile", "hepta.renewal.bound-supplied-x85.native-hidden.v1"),
    ("head_profile", "hepta.renewal.sum49-separated.native-exp.first-index.v1"),
    ("floor_profile", "hepta.renewal.exact-dyadic-baseline-plus-z.v1"),
    ("mask_profile", "fixed_b_whole_q_cover_v1"),
    ("z_upper_bound_word", "4010000000000000"),
    ("z_upper_bound_scope", "interface constraint, not a proved value bound"),
    ("signed_zero_rule", "exact zero for arithmetic; original z, X, model and graph bytes remain bound"),
    ("native_score_tie_rule", "first_legal_index"),
    ("witness_tie_rule", "first_safe_fixed_b_index; null at empty rows; not neural realizability"),
    ("fixed_b_cover_scope", "all legal Q1..3 plus exactly the native first-index terminal winner; no additional STOP"),
    ("safe_family_scope", "Q_L >= L is sufficient, not necessary, for all-state V >= L; an empty row is only unavailable in this sufficient action family"),
    ("value_units", "the supplied graph terminal-payoff and edge-fee units; z uses the same units"),
    ("arithmetic_scope", "exact stored binary64 dyadics on admitted six-tick DAG; no probability renormalization, Q32 rounding, cyclic reset or general NDU aggregation"),
];

fn count(value: &Value) -> Result<u64> {
	value
		.as_u64()
		.context("bump-floor unsigned integer missing")
}
fn mask(value: &Value) -> Result<u8> {
	let n = count(value)?;
	ensure!(n < 64, "bump-floor mask outside six actions");
	Ok(n as u8)
}
fn action(value: &Value) -> Result<u8> {
	let n = count(value)?;
	ensure!(n < 6, "bump-floor action outside six actions");
	Ok(n as u8)
}
fn text<'a>(r: &'a Value, field: &str) -> Result<&'a str> {
	r[field]
		.as_str()
		.with_context(|| format!("bump-floor string missing: {field}"))
}
fn bound_bytes(r: &Value, hex: &str, sha: &str, limit: usize) -> Result<Vec<u8>> {
	let bytes = core_json::unhex(text(r, hex)?, limit)?;
	ensure!(
		r[sha] == core_json::sha(&bytes),
		"bump-floor raw binding differs: {sha}"
	);
	Ok(bytes)
}

fn shape_and_scope(r: &Value, request_sha: &str, core_sha: &str) -> Result<()> {
	let object = r.as_object().context("bump-floor report object")?;
	let present_cli = CLI_FIELDS
		.iter()
		.filter(|f| object.contains_key(**f))
		.count();
	ensure!(
		present_cli == 0 || present_cli == CLI_FIELDS.len(),
		"partial CLI commitment envelope"
	);
	let mut expected: BTreeSet<_> = REPORT_FIELDS.split_whitespace().collect();
	if present_cli != 0 {
		expected.extend(CLI_FIELDS.iter().copied());
	}
	ensure!(
		object.keys().map(String::as_str).collect::<BTreeSet<_>>() == expected,
		"bump-floor missing or unsupported report field (including teacher/candidate)"
	);
	ensure!(
		r["schema"] == SCHEMA
			&& r["fixed_original_anchor_B49_verified"] == true
			&& r["source_parameter_writes"] == 0,
		"bump-floor scope differs"
	);
	for flag in FALSE_FLAGS {
		ensure!(
			r[*flag] == false,
			"bump-floor unsupported authority: {flag}"
		);
	}
	for (field, value) in SCOPES {
		ensure!(
			r[*field] == *value,
			"bump-floor scope or profile differs: {field}"
		);
	}
	if present_cli != 0 {
		ensure!(
			r["request_sha256"] == request_sha
				&& r["named_source_binding_sha256"] == core_sha
				&& r["named_source_binding_is_complete_execution_closure"] == false
				&& r["implementation"]
					== "rust_native_owned_parameters_and_same_candidate_verifier",
			"retained CLI request or source identity differs"
		);
		let mut unsigned = r.clone();
		unsigned
			.as_object_mut()
			.context("CLI object")?
			.remove("complete_result_payload_sha256");
		ensure!(
			r["complete_result_payload_sha256"] == core_json::sha(&serde_json::to_vec(&unsigned)?),
			"retained CLI complete payload differs"
		);
	}
	Ok(())
}

fn numeric_profile(r: &Value) -> Result<()> {
	let p = &r["numeric_profile"];
	ensure!(
		p.as_object().is_some_and(|v| v.len() == 5) && p["mxcsr_control"] == 8064,
		"bump-floor round-to-nearest gradual-underflow controls differ"
	);
	let mut words = vec![8064_u64.to_le_bytes()];
	for (field, expected) in [
		("separated_word", "0000000000000000"),
		("fused_word", "bc90000000000000"),
		("underflow_word", "0008000000000000"),
		("tiny_add_word", "0000000000000002"),
	] {
		ensure!(
			p[field] == expected,
			"bump-floor primitive probe differs: {field}"
		);
		words.push(u64::from_str_radix(expected, 16)?.to_le_bytes());
	}
	let parts: Vec<_> = words.iter().map(|w| w.as_slice()).collect();
	ensure!(
		r["numeric_profile_sha256"] == core_json::framed_sha(NUMERIC_DOMAIN, &parts),
		"bump-floor numerical profile digest differs"
	);
	Ok(())
}

// No FP subtraction, comparison epsilon, new bigint implementation or extra
// dependency. Inference keeps the checked native Integer type at this boundary.
fn checked_row(r: &Value, i: usize, z_word: u64) -> Result<u8> {
	let parse_exact = |v: &Value| -> Result<_> {
		diagnostic_exact(v)?;
		let coefficient = text(v, "coefficient_hex")?;
		let exponent = v["exponent"]
			.as_i64()
			.context("bump-floor exact exponent")?;
		// Six-tick stored-dyadic profile uses at most 1074*7 fractional bits.
		// Admitted |payoff|<=1, fee<1/4, near-unit mass, z<=4 fit well below 2^16.
		ensure!(
			(-7518..=16).contains(&exponent),
			"bump-floor exact exponent outside profile"
		);
		let magnitude = coefficient.strip_prefix('-').unwrap_or(coefficient);
		let mut integer = exact::scaled(0.)?;
		// This function decodes bits, so the minimum subnormal gives integer 1
		// without a subnormal floating-point arithmetic operation or FTZ risk.
		let one = exact::scaled(f64::from_bits(1))?;
		for chunk in magnitude.as_bytes().chunks(16) {
			let word = u64::from_str_radix(std::str::from_utf8(chunk)?, 16)?;
			integer = integer
				.checked_shl(chunk.len() * 4)?
				.checked_add(&one.checked_mul_u64(word)?)?;
		}
		integer = integer.checked_shl(usize::try_from(COMMON_SCALE as i64 + exponent)?)?;
		Ok(if coefficient.starts_with('-') {
			integer.negated()
		} else {
			integer
		})
	};
	let baseline = parse_exact(&r["baseline_values"][i])?;
	let floor = parse_exact(&r["floor_values"][i])?;
	let z = exact::scaled(f64::from_bits(z_word))?.checked_shl(COMMON_SCALE - exact::SCALE)?;
	ensure!(
		floor.checked_sub(&baseline)? == z,
		"bump-floor L minus baseline is not bound z"
	);
	let values = r["action_values"][i]
		.as_array()
		.context("bump-floor action values")?;
	let margins = r["action_margins"][i]
		.as_array()
		.context("bump-floor action margins")?;
	ensure!(
		values.len() == 6 && margins.len() == 6,
		"bump-floor six action columns required"
	);
	let legal = mask(&r["legal_action_masks"][i])?;
	ensure!(legal & 0x31 == 0x31, "bump-floor terminal actions missing");
	let mut safe = 0_u8;
	for a in 0..6 {
		if legal & (1 << a) == 0 {
			ensure!(
				values[a].is_null() && margins[a].is_null(),
				"bump-floor illegal action has a value"
			);
			continue;
		}
		let margin = parse_exact(&margins[a])?;
		ensure!(
			parse_exact(&values[a])?.checked_sub(&floor)? == margin,
			"bump-floor reported margin is not Q_L minus L"
		);
		if margin >= exact::scaled(0.)? {
			safe |= 1 << a;
		}
	}
	Ok(safe)
}

pub(super) fn checked(
	r: &Value,
	limits: &Value,
	request_sha: &str,
	core_sha: &str,
) -> Result<(String, Value, Option<Vec<u8>>)> {
	shape_and_scope(r, request_sha, core_sha)?;
	for field in [
		"baseline_checkpoint_sha256",
		"original_anchor_checkpoint_sha256",
		"fixed_noneditable_model_semantics_sha256",
		"baseline_complete_trunk_f64_le_sha256",
		"baseline_head_f64_le_sha256",
		"original_anchor_head_f64_le_sha256",
		"fixed_b49_f64_le_sha256",
		"graph_sha256",
		"feature_sha256",
		"state_order_sha256",
		"feature_binding_sha256",
		"z_sha256",
		"numeric_profile_sha256",
		"native_hidden_f64_le_sha256",
		"baseline_logit_score_trace_sha256",
	] {
		digest(text(r, field)?)?;
	}
	numeric_profile(r)?;
	ensure!(
		diagnostic_budget(&r["baseline_budget"])?,
		"bump-floor baseline exceeds original-anchor budget"
	);
	let n = usize::try_from(count(&r["states"])?)?;
	let root = usize::try_from(count(&r["initial_state_index"])?)?;
	ensure!(
		n > 0 && n <= MAX_STATES && root < n,
		"bump-floor complete state extent"
	);
	for field in [
		"state_ids",
		"baseline_actions",
		"baseline_values",
		"floor_values",
		"action_values",
		"action_margins",
		"legal_action_masks",
		"safe_action_masks",
		"fixed_b_whole_q_action_cover",
		"safe_fixed_b_action_masks",
		"witness_action_by_state",
		"fixed_terminal_winners",
		"terminal_score_words_order_0_4_5",
		"belief_logit_words",
	] {
		ensure!(
			r[field].as_array().is_some_and(|v| v.len() == n),
			"bump-floor complete array extent: {field}"
		);
	}
	let mut ids = Vec::with_capacity(n);
	for id in r["state_ids"].as_array().context("bump-floor state IDs")? {
		let id = id.as_str().context("bump-floor state ID")?;
		digest(id)?;
		ids.push(id);
	}
	ensure!(
		ids.iter().copied().collect::<BTreeSet<_>>().len() == n,
		"bump-floor duplicate state ID"
	);
	let parts: Vec<_> = ids.iter().map(|id| id.as_bytes()).collect();
	ensure!(
		r["state_order_sha256"] == core_json::framed_sha("hepta.weight.state-sequence.v1", &parts),
		"bump-floor state sequence binding differs"
	);
	let z = bound_bytes(r, "z_f64_le_hex", "z_sha256", MAX_STATES * 8)?;
	ensure!(z.len() == n * 8, "bump-floor complete z extent");
	let hidden = bound_bytes(
		r,
		"native_hidden_f64_le_hex",
		"native_hidden_f64_le_sha256",
		MAX_STATES * 49 * 8,
	)?;
	ensure!(hidden.len() == n * 49 * 8, "bump-floor complete H extent");
	for row in hidden.chunks_exact(49 * 8) {
		for (j, word) in row.as_chunks::<8>().0.iter().enumerate() {
			let value = f64::from_le_bytes(*word);
			ensure!(
				value.is_finite()
					&& value.abs() <= 1.
					&& (j != 48 || value.to_bits() == 1f64.to_bits()),
				"bump-floor hidden bound or bias word differs"
			);
		}
	}
	let mut binding = Vec::new();
	for field in [
		"feature_profile",
		"head_profile",
		"floor_profile",
		"mask_profile",
		"baseline_checkpoint_sha256",
		"original_anchor_checkpoint_sha256",
		"fixed_noneditable_model_semantics_sha256",
		"graph_sha256",
		"state_order_sha256",
		"feature_sha256",
		"z_sha256",
		"numeric_profile_sha256",
	] {
		binding.push(text(r, field)?.as_bytes());
	}
	let size = (n as u64).to_le_bytes();
	binding.push(&size);
	ensure!(
		r["feature_binding_sha256"] == core_json::framed_sha(BINDING_DOMAIN, &binding),
		"bump-floor model graph feature z and profile binding differs"
	);
	let mut raw_empty = Vec::new();
	let mut fixed_empty = Vec::new();
	let mut legal_rows = 0_u64;
	for (i, bytes) in z.as_chunks::<8>().0.iter().enumerate() {
		let z_word = u64::from_le_bytes(*bytes);
		let magnitude = z_word & 0x7fff_ffff_ffff_ffff;
		ensure!(
			(z_word >> 63 == 0 || magnitude == 0) && magnitude <= 4f64.to_bits(),
			"bump-floor z outside finite nonnegative interface range"
		);
		let legal = mask(&r["legal_action_masks"][i])?;
		let raw = checked_row(r, i, z_word)?;
		ensure!(
			mask(&r["safe_action_masks"][i])? == raw,
			"bump-floor raw-safe sign differs"
		);
		let terminal = action(&r["fixed_terminal_winners"][i])?;
		ensure!(
			[0, 4, 5].contains(&terminal),
			"bump-floor terminal winner outside terminal set"
		);
		let terminal_words = r["terminal_score_words_order_0_4_5"][i]
			.as_array()
			.context("bump-floor terminal words")?;
		ensure!(
			terminal_words.len() == 3,
			"bump-floor complete terminal words"
		);
		let mut best: Option<(u8, u64)> = None;
		for (a, word) in [0_u8, 4, 5].into_iter().zip(terminal_words) {
			diagnostic_word(word)?;
			let bits = u64::from_str_radix(word.as_str().context("bump-floor score word")?, 16)?;
			// Exact numeric order from finite IEEE bits, independent of the
			// owner's floating-point environment. Both zeros compare equal.
			let ordered = if bits & 0x7fff_ffff_ffff_ffff == 0 {
				1_u64 << 63
			} else if bits >> 63 != 0 {
				!bits
			} else {
				bits | (1_u64 << 63)
			};
			if best.is_none_or(|(_, old)| ordered > old) {
				best = Some((a, ordered));
			}
		}
		ensure!(
			best.is_some_and(|(a, _)| a == terminal),
			"bump-floor terminal first-index tie differs"
		);
		diagnostic_word(&r["belief_logit_words"][i])?;
		let cover = (legal & 0x0e) | (1 << terminal);
		let safe = raw & cover;
		ensure!(
			mask(&r["fixed_b_whole_q_action_cover"][i])? == cover
				&& mask(&r["safe_fixed_b_action_masks"][i])? == safe
				&& cover & (1 << action(&r["baseline_actions"][i])?) != 0,
			"bump-floor fixed-B cover or intersection differs"
		);
		if raw == 0 {
			raw_empty.push(i);
		}
		if safe == 0 {
			fixed_empty.push(i);
		}
		let witness = if safe == 0 {
			Value::Null
		} else {
			json!(safe.trailing_zeros())
		};
		ensure!(
			r["witness_action_by_state"][i] == witness,
			"bump-floor first witness or empty null differs"
		);
		legal_rows += u64::from(legal.count_ones());
	}
	let available = fixed_empty.is_empty();
	ensure!(
		r["raw_empty_state_indices"] == json!(raw_empty)
			&& r["fixed_b_empty_state_indices"] == json!(fixed_empty),
		"bump-floor complete empty-index coverage differs"
	);
	ensure!(
		r["sufficient_action_witness_exists"] == available
			&& r["all_state_floor_abstract_policy_certified"] == available
			&& r["status"]
				== if available {
					"SUFFICIENT_ACTION_CERTIFICATE_COMPUTED"
				} else {
					"UNAVAILABLE_IN_THIS_SUFFICIENT_ACTION_FAMILY"
				},
		"bump-floor availability or status differs"
	);
	let work = &r["work"];
	ensure!(
		work.as_object().is_some_and(|v| v.len() == 12),
		"bump-floor work fields differ"
	);
	for (field, expected) in [
		("hidden_forward_rows", n as u64),
		("head_forward_rows", n as u64),
		("exact_policy_evaluations", 1),
		("policy_selected_action_rows", n as u64),
		("exact_bump_additions", n as u64),
		("safe_action_rows", legal_rows),
		("gradient_steps", 0),
		("optimizer_steps", 0),
		("new_worlds", 0),
		("candidate_materializations", 0),
	] {
		ensure!(
			count(&work[field])? == expected,
			"bump-floor work extent differs: {field}"
		);
	}
	ensure!(
		count(&work["policy_selected_edge_terms"])? <= 3 * n as u64
			&& count(&work["safe_edge_terms"])? <= 9 * n as u64,
		"bump-floor edge work exceeds admitted graph extent"
	);
	Ok((
		"COMPLETED_CERTIFICATE".into(),
		json!({
			"worker_report_validated":true,"program_accepted":false,"certificate_kind":"fixed_b_baseline_plus_z_sufficient_actions",
			"certificate_status":r["status"],"sufficient_action_witness_exists":available,
			"baseline_checkpoint_sha256":r["baseline_checkpoint_sha256"],"original_anchor_checkpoint_sha256":r["original_anchor_checkpoint_sha256"],
			"fixed_b49_f64_le_sha256":r["fixed_b49_f64_le_sha256"],"graph_sha256":r["graph_sha256"],"state_order_sha256":r["state_order_sha256"],
			"feature_binding_sha256":r["feature_binding_sha256"],"z_sha256":r["z_sha256"],"numeric_profile_sha256":r["numeric_profile_sha256"],
			"native_hidden_f64_le_sha256":r["native_hidden_f64_le_sha256"],"states":n,"initial_state_index":root,
			"baseline_root_value":r["baseline_values"][root],"floor_root_value":r["floor_values"][root],
			"raw_empty_states":raw_empty.len(),"fixed_b_empty_states":fixed_empty.len(),"all_state_floor_abstract_policy_certified":available,
			"shared_q147_realizability_proved":false,"full_value_floor_family_no_go":false,"candidate_quality_verified":false,
			"feature_origin_authenticated_here":false,"graph_generation_or_law_proved_here":false,"independent_new_world_evidence":false,
			"captured_request_binding_verified":false,"owner_independently_recomputed_graph_dp":false,
			"owner_exact_bump_and_margin_relations_checked":true,"requires_separate_shared_Q_proposal_and_actual_quality_gate":true,
			"automatic_rollback_executed":false,"work":work,"post_read_guard_applied":true,"reported_limits":limits
		}),
		None,
	))
}

// Called only after the original worker frame, resource/scope checks, and row
// consistency checks. Typed parsing binds the reply to the captured request;
// it deliberately does not rerun FullImage, hidden/head evaluation or graph DP.
pub(super) fn check_request(r: &Value, bytes: &[u8], expected_sha: &str) -> Result<()> {
	ensure!(
		core_json::sha(bytes) == expected_sha,
		"bump-floor captured request identity differs"
	);
	let request::Request::CompileNeuronCharge244BumpFloor {
		baseline,
		anchor,
		evidence,
	} = request::parse(bytes)?
	else {
		anyhow::bail!("bump-floor reply does not belong to this request operation");
	};
	for (checkpoint, field) in [
		(&baseline, "baseline_checkpoint_sha256"),
		(&anchor, "original_anchor_checkpoint_sha256"),
	] {
		let raw = core_json::unhex(
			&checkpoint.bytes_hex,
			hepta_weight_program_native::MAX_INPUT_BYTES,
		)?;
		ensure!(
			checkpoint.sha256 == core_json::sha(&raw) && r[field] == checkpoint.sha256,
			"bump-floor original request checkpoint differs: {field}"
		);
	}
	for (field, sha, raw, maximum) in [
		(
			"graph_sha256",
			evidence.graph_sha256.as_str(),
			evidence.graph_wire_hex.as_str(),
			8 * 1024 * 1024,
		),
		(
			"feature_sha256",
			evidence.feature_sha256.as_str(),
			evidence.feature_f64_le_hex.as_str(),
			MAX_STATES * 85 * 8,
		),
		(
			"z_sha256",
			evidence.z_sha256.as_str(),
			evidence.z_f64_le_hex.as_str(),
			MAX_STATES * 8,
		),
	] {
		let raw = core_json::unhex(raw, maximum)?;
		ensure!(
			core_json::sha(&raw) == sha && r[field] == sha,
			"bump-floor captured evidence differs: {field}"
		);
		if field == "feature_sha256" {
			ensure!(
				raw.len() == count(&r["states"])? as usize * 85 * 8,
				"bump-floor captured X85 extent"
			);
		}
	}
	ensure!(
		r["state_ids"] == json!(evidence.state_ids)
			&& r["state_order_sha256"] == evidence.state_order_sha256
			&& r["numeric_profile_sha256"] == evidence.numeric_profile_sha256
			&& r["z_f64_le_hex"] == evidence.z_f64_le_hex
			&& r["feature_binding_sha256"] == evidence.feature_binding_sha256,
		"bump-floor original request state/profile/z/combined binding differs"
	);
	ensure!(
		matches!(
			evidence.mask_profile,
			hepta_weight_program_native::full_network::bump_floor::MaskProfile::FixedBWholeQCoverV1
		),
		"bump-floor original request mask profile differs"
	);
	Ok(())
}
