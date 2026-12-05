// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Native exact cost-only NDU guard under the independent fixed reference law.
//!
//! The original NDU path recursion reduces to max(-S, terminal - sum(fees))
//! only in this unit-discount, nonnegative-cost domain. Terminal uncertainty
//! remains a distribution before clipping. No general NDU or optimum is claimed.

use super::*;

#[path = "policy_ndu_exact.rs"]
mod exact;
#[path = "policy_ndu_graph.rs"]
mod graph;
use exact::{Exact, Interval};

pub const NDU_PROFILE: &str = "hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1";
const MAX_TOTAL_AUGMENTED: usize = 131_072;
const NATIVE_PATH_SOURCE: &str = "8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb";

fn label(result: &mut Value) {
	ReferenceLaw::label(result);
	result["profile"] = json!(NDU_PROFILE);
	result["objective"] = json!({
		"name":"unit-discount nonnegative-cost Q32 path utility", "utility_scale_raw":graph::S,
		"discount_raw":graph::S,"lower_raw":-(graph::S as i64),"upper_raw":graph::S,
		"terminal_realized_raw":[-(graph::S as i64),0,graph::S as i64],
		"fee":"each actual successor.charges-state.charges F64 word separately exact RN-even to Q32; each fee in [0,1]",
		"cumulative_cost":"checked integer sum of individual Q32 fees; at most six strict tick edges",
		"terminal_law":"expand CALL/PUT realized endpoint atoms before clipping; STOP atom zero",
		"path_identity":"max(-S, realized_terminal_raw - cumulative_cost_raw)",
		"utility_units":"dimensionless declared benchmark utility; not USD",
		"one_time_edit_cost":"declared external cost after expected clipped utility; not inside the recursive clipping",
		"original_native_path_source_sha256":NATIVE_PATH_SOURCE,
		"general_production_ndu":false,"native_path_library_invoked_by_this_guard":false,
		"unrestricted_augmented_policy_optimized":false,"weight_space_global_optimum":false
	});
	result["coverage"] = json!("all internally generated positive-support complete causal States, each seeded at cost zero, and their closure under every legal continuation with exact cumulative Q32 cost");
	result["proof"] = json!("exact dyadic box/simplex fixed-policy DP; shared-row and shared-terminal coupled Delta intersected with independent values; no epsilon or sign clamp");
	result["same_law_permutation_proof_used"] = json!(false);
	result["probability_midpoints_used"] = json!(false);
	result["all_state_net_noninferiority_claimed"] = json!(false);
	result["global_optimum_claimed"] = json!(false);
	result["production_eligible"] = json!(false);
}

/// The graph, probabilities, features, scores and actions are reconstructed
/// internally. No caller-provided graph, intermediate value or label is trusted.
pub fn compare_reference_cost_only(
	program: &Program,
	reference: &ReferenceLaw,
	worlds: &[(String, String)],
	edit_cost: f64,
	minimum_gain: f64,
	deadline: Instant,
) -> Result<Value> {
	ensure!(
		matches!(program.candidate, Candidate::Network(_)),
		"cost-only NDU admits network policies only"
	);
	ensure!(
		!worlds.is_empty() && worlds.len() <= 128,
		"NDU cohort must contain 1..128 schedules"
	);
	ensure!(
		edit_cost.is_finite() && edit_cost >= 0. && minimum_gain.is_finite() && minimum_gain >= 0.,
		"NDU invalid declared thresholds"
	);
	let mut seen = HashSet::new();
	let mut native_count = 0;
	let mut augmented_count = 0;
	let mut rows = Vec::new();
	let mut total = Interval::zero();
	let mut all_state = true;
	for (public_json, pin) in worlds {
		ensure!(
			Instant::now() < deadline,
			"NDU shared cohort deadline exceeded"
		);
		ensure!(
			public_json.len() <= 16 * 1024
				&& sha(public_json.as_bytes()) == *pin
				&& seen.insert(pin),
			"NDU public schedule identity or duplicate"
		);
		let public: Public =
			serde_json::from_str(public_json).context("NDU public schedule schema")?;
		let id = public.id.clone();
		let remaining = b49::MAX_TOTAL_STATES
			.checked_sub(native_count)
			.context("NDU native coverage budget")?;
		let (nodes, law) = nodes(
			program,
			public,
			deadline,
			remaining,
			true,
			Some(reference),
			AuditRetention::Omit,
		)?;
		let graph_sha = reference_graph_sha256(&nodes)?;
		let remaining = MAX_TOTAL_AUGMENTED
			.checked_sub(augmented_count)
			.context("NDU augmented cohort budget")?;
		let evaluated = graph::evaluate(&nodes, remaining, deadline)?;
		native_count += evaluated.native_states;
		augmented_count += evaluated.augmented_states;
		all_state &= evaluated.accepted;
		total = total.add(&evaluated.root)?;
		let mut row = evaluated.report;
		row["world_id"] = json!(id);
		row["public_sha256"] = json!(pin);
		row["environment_graph_sha256"] = json!(graph_sha);
		row["evaluated_law"] = json!(law);
		label(&mut row);
		rows.push(row);
	}
	let count = Exact::integer(worlds.len() as i64);
	let cost = Exact::from_f64(edit_cost)?.mul(&count)?;
	let net = total.sub(&Interval::point(cost))?;
	let threshold = Exact::from_f64(minimum_gain)?.mul(&count)?;
	let accepted = all_state && net.lo > threshold;
	let mut result = json!({"accepted":accepted,"verdict":if !all_state {"COST_ONLY_NDU_NOT_QUALIFIED"} else if accepted {"FIXED_COHORT_COST_ONLY_NDU_GAIN_QUALIFIED"} else {"NO_STRICT_NDU_GAIN"},
		"worlds_requested":worlds.len(),"worlds_checked":rows.len(),"complete_requested_cohort_evaluated":true,
		"states_enumerated":native_count,"augmented_states_checked":augmented_count,
		"all_augmented_state_cost_only_ndu_noninferiority":all_state,"full_requested_cohort_qualified":accepted,
		"uniform_cohort_mean_cost_only_ndu_gain":total.report(worlds.len() as u64),
		"uniform_cohort_mean_net_gain":net.report(worlds.len() as u64),
		"declared_edit_cost":edit_cost,"minimum_net_gain":minimum_gain,"cost_independently_calibrated":false,
		"exact_sign_and_threshold_arithmetic":true,"display_values_used_for_decisions":false,
		"max_total_augmented_states":MAX_TOTAL_AUGMENTED,"max_world_augmented_states":graph::MAX_WORLD_AUGMENTED,
		"worlds":rows});
	label(&mut result);
	Ok(result)
}

#[cfg(test)]
#[path = "policy_ndu_tests.rs"]
mod tests;
