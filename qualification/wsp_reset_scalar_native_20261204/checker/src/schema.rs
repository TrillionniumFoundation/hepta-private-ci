// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Strict transport types: repeated or unknown fields are rejected by serde.

use crate::rational::Input;
use serde::{Deserialize, Serialize};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Envelope {
	pub(crate) plan_json: String,
	pub(crate) expected_plan_sha256: String,
	pub(crate) certificate_json: String,
	pub(crate) expected_certificate_sha256: String,
	pub(crate) expected_checker_source_sha256: String,
	pub(crate) candidate_f32_le_hex: String,
	pub(crate) baseline_f32_le_hex: String,
	pub(crate) source_files: Vec<SourceContent>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SourceContent {
	pub(crate) path: String,
	pub(crate) utf8_contents: String,
}

#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Prior {
	pub(crate) x: Input,
	pub(crate) mass: Input,
}

#[derive(Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Contract {
	pub(crate) drift: Input,
	pub(crate) sigma: Input,
	pub(crate) discount: Input,
	pub(crate) running_reward: String,
	pub(crate) reset_cost_constant: Input,
	pub(crate) reset_cost_quadratic: Input,
	pub(crate) reset_delay: Input,
	pub(crate) domain: [Input; 2],
	pub(crate) baseline: Input,
	pub(crate) prior: Vec<Prior>,
	pub(crate) edit_fee: Input,
	pub(crate) units: String,
	pub(crate) real_model_or_market_law_authenticated: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SourcePin {
	pub(crate) path: String,
	pub(crate) bytes: usize,
	pub(crate) sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Plan {
	pub(crate) schema: String,
	pub(crate) created_utc: String,
	pub(crate) profile: String,
	pub(crate) contract: Contract,
	pub(crate) epsilon: Input,
	pub(crate) taylor_order: u32,
	pub(crate) maximum_splits: usize,
	pub(crate) work_seconds: u32,
	pub(crate) external_hard_seconds: u32,
	pub(crate) cpu_quota_percent: u32,
	pub(crate) memory_max_bytes: u64,
	pub(crate) output_bytes: usize,
	pub(crate) sources: Vec<SourcePin>,
	pub(crate) prior_renewal_work_reused_not_claimed_new: bool,
	pub(crate) actual_model_or_market_experiment: bool,
	pub(crate) no_test_or_validation_labels_used: bool,
	pub(crate) new_model_forward: u32,
	pub(crate) new_backward: u32,
	pub(crate) gradient_steps: u32,
	pub(crate) scope: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Parameter {
	pub(crate) r: Input,
	pub(crate) f32_le_hex: String,
	pub(crate) sha256: String,
	pub(crate) objective_band: [Input; 2],
}

#[derive(Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub(crate) enum BoundKind {
	Increasing,
	Decreasing,
	Interval,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Leaf {
	pub(crate) left: Input,
	pub(crate) right: Input,
	pub(crate) bound_kind: BoundKind,
	pub(crate) upper: Input,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Statistics {
	pub(crate) partition_splits: usize,
	pub(crate) leaves: usize,
	pub(crate) distinct_f32_candidates: usize,
	pub(crate) wall_seconds_before_publication: f64,
	pub(crate) cpu_seconds_before_publication: f64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Certificate {
	pub(crate) schema: String,
	pub(crate) profile: String,
	pub(crate) contract: Contract,
	pub(crate) domain: [Input; 2],
	pub(crate) taylor_order: u32,
	pub(crate) epsilon: Input,
	pub(crate) candidate: Parameter,
	pub(crate) baseline: Parameter,
	pub(crate) leaves: Vec<Leaf>,
	pub(crate) global_upper: Input,
	pub(crate) global_gap_upper: Input,
	pub(crate) belief_h_band: [Input; 2],
	pub(crate) gross_value_gain_band: [Input; 2],
	pub(crate) assumed_edit_fee: Input,
	pub(crate) fixture_net_gain_band: [Input; 2],
	pub(crate) all_state_gross_improvement: bool,
	pub(crate) all_unbounded_states_net_improvement_with_positive_fee: bool,
	pub(crate) fixture_cost_units: String,
	pub(crate) production_cost_priced: bool,
	pub(crate) production_adoption_eligible: bool,
	pub(crate) source_semantics_authenticated_by_this_arithmetic: bool,
	pub(crate) model_forward: u32,
	pub(crate) backward: u32,
	pub(crate) gradient_steps: u32,
	pub(crate) statistics: Statistics,
	pub(crate) plan_sha256: String,
	pub(crate) sources_unchanged: bool,
}
