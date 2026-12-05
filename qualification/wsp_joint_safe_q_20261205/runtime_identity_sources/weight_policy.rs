// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Source-bound F64 full-policy plans and reversible native full-policy qualification.
//!
//! The existing artifact owner performs every exact patch and inverse. Neither
//! mode adopts a model. A detached waiter cannot cancel the retained task before
//! its compensation; a process crash is not claimed to complete compensation.
//! The unchanged input and the artifact's durable inverse remain authoritative.
//! The separate fixed-reference profile additionally uses same-request durable
//! recovery; its source-bound journal never adopts an incumbent.

use anyhow::{ensure, Context, Result};
use num_bigint::BigInt;
use rmcp::schemars;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use super::{
	rea_evidence::parse_unique_json,
	rea_files, rea_model, runtime, weight_artifact,
	weight_certificate::exact::units,
	weight_config, weight_forward, weight_semantic,
	weight_semantic::core::policy,
	weight_tensor::{ExactElementEdit, PatchTensorParams},
};

#[cfg(target_os = "linux")]
#[path = "weight_policy_reference_owner.rs"]
mod reference_owner;

const MAX_REQUEST_BYTES: usize = 3 * 1024 * 1024;
const MAX_CONTAINER_BYTES: u64 = 3 * 1024 * 1024;
const TENSOR: &str = "network.f64";

/// Not deserializable and not publicly constructible. This module mints the
/// single-use artifact capability only after full source-overlay authentication.
pub(super) struct AdmittedNetworkPatch {
	params: PatchTensorParams,
}

impl AdmittedNetworkPatch {
	pub(super) fn into_params(self) -> PatchTensorParams {
		self.params
	}
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum Operation {
	/// Read-only native value plan; publishes no artifact.
	Plan,
	/// Publish, evaluate and always restore, including a passing isolated candidate.
	Roundtrip,
}

#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct PublicSchedule {
	pub public_json: String,
	pub expected_public_sha256: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct ReferenceInput {
	/// Exactly the compiled historical benchmark packet; no replacement law is admitted.
	pub packet_json: String,
	pub expected_packet_sha256: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct Params {
	pub operation: Operation,
	/// Exactly hepta.joint-renewal.full-policy-delta-guard.v1 (raw) or
	/// hepta.joint-renewal.normalized-policy-delta-guard.v1 (row-normalized law), or
	/// hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1, or
	/// hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1.
	/// NDU fixes unit discount, [-1,1] Q32 utility, nonnegative per-edge fees and
	/// complete cumulative-cost closure; it is not a general production NDU gate.
	/// The reference profile separates environment T/C from both policy encoders.
	pub profile: String,
	/// Required for either fixed-reference profile, forbidden for both older profiles.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub environment_reference: Option<ReferenceInput>,
	/// SHA256 of the fixed ordered compiled-source identity described in POLICY_DELTA_GUARD.md.
	pub expected_implementation_sha256: String,
	/// Workspace-local lossless F64 network overlay with its original full JSON in metadata.
	pub path: String,
	pub expected_sha256: String,
	pub checkpoint_json: String,
	pub expected_checkpoint_sha256: String,
	/// Full candidate JSON. Only the 4324 network parameter words may differ.
	pub candidate_checkpoint_json: String,
	pub expected_candidate_checkpoint_sha256: String,
	/// All positive-support full causal states are enumerated for these 1..128 schedules.
	pub worlds: Vec<PublicSchedule>,
	/// Exact binary64 Euclidean radius for this full-network displacement.
	pub maximum_update_l2_norm: f64,
	/// Explicit research cost in task-utility units; not independently calibrated.
	pub declared_edit_cost: f64,
	/// Require strict uniform-cohort mean net lower gain above this nonnegative value.
	pub minimum_net_gain: f64,
}

const SOURCES: &[(&str, &[u8])] = &[
	(
		"src/mcp/weight_semantic/policy_ndu.rs",
		include_bytes!("weight_semantic/policy_ndu.rs"),
	),
	(
		"src/mcp/weight_semantic/policy_ndu_exact.rs",
		include_bytes!("weight_semantic/policy_ndu_exact.rs"),
	),
	(
		"src/mcp/weight_semantic/policy_ndu_graph.rs",
		include_bytes!("weight_semantic/policy_ndu_graph.rs"),
	),
	(
		"src/mcp/weight_semantic/policy_reference.rs",
		include_bytes!("weight_semantic/policy_reference.rs"),
	),
	(
		"src/mcp/weight_semantic/policy_reference_replay.rs",
		include_bytes!("weight_semantic/policy_reference_replay.rs"),
	),
	(
		"src/mcp/weight_policy_reference_owner.rs",
		include_bytes!("weight_policy_reference_owner.rs"),
	),
	(
		"src/mcp/weight_policy_reference_records.rs",
		include_bytes!("weight_policy_reference_records.rs"),
	),
	(
		"src/mcp/weight_artifact_policy_reference.rs",
		include_bytes!("weight_artifact_policy_reference.rs"),
	),
	(
		"src/mcp/weight_guard_journal.rs",
		include_bytes!("weight_guard_journal.rs"),
	),
	("src/mcp/server.rs", include_bytes!("server.rs")),
	(
		"qualification/fit53-fixed-reference-20261204/ENVIRONMENT_REFERENCE.json",
		include_bytes!(
			"../../qualification/fit53-fixed-reference-20261204/ENVIRONMENT_REFERENCE.json"
		),
	),
	(
		"src/mcp/weight_semantic/confidence_gauge.rs",
		include_bytes!("weight_semantic/confidence_gauge.rs"),
	),
	(
		"src/mcp/weight_semantic/b49.rs",
		include_bytes!("weight_semantic/b49.rs"),
	),
	(
		"src/mcp/weight_semantic/policy_interval.rs",
		include_bytes!("weight_semantic/policy_interval.rs"),
	),
	(
		"src/mcp/weight_semantic/policy_normalized.rs",
		include_bytes!("weight_semantic/policy_normalized.rs"),
	),
	(
		"src/mcp/weight_policy.rs",
		include_bytes!("weight_policy.rs"),
	),
	(
		"src/mcp/weight_semantic/policy.rs",
		include_bytes!("weight_semantic/policy.rs"),
	),
	(
		"src/mcp/weight_semantic/lib.rs",
		include_bytes!("weight_semantic/lib.rs"),
	),
	(
		"src/mcp/weight_semantic.rs",
		include_bytes!("weight_semantic.rs"),
	),
	(
		"src/mcp/weight_semantic/target_contract.json",
		include_bytes!("weight_semantic/target_contract.json"),
	),
	(
		"src/mcp/weight_certificate_exact.rs",
		include_bytes!("weight_certificate_exact.rs"),
	),
	(
		"src/mcp/weight_tensor.rs",
		include_bytes!("weight_tensor.rs"),
	),
	(
		"src/mcp/weight_artifact.rs",
		include_bytes!("weight_artifact.rs"),
	),
	(
		"src/mcp/weight_forward.rs",
		include_bytes!("weight_forward.rs"),
	),
	("src/mcp/rea_files.rs", include_bytes!("rea_files.rs")),
	("src/mcp/rea_model.rs", include_bytes!("rea_model.rs")),
	("Cargo.lock", include_bytes!("../../Cargo.lock")),
];

fn sha(bytes: &[u8]) -> String {
	Sha256::digest(bytes)
		.iter()
		.map(|b| format!("{b:02x}"))
		.collect()
}

pub(super) fn implementation_sha256() -> String {
	let mut hash = Sha256::new();
	hash.update(b"hepta.policy-delta-guard-source.v1\0");
	for (path, bytes) in SOURCES {
		hash.update((path.len() as u64).to_le_bytes());
		hash.update(path.as_bytes());
		hash.update((bytes.len() as u64).to_le_bytes());
		hash.update(bytes);
	}
	hash.finalize().iter().map(|b| format!("{b:02x}")).collect()
}

fn payload(values: &[f64]) -> Vec<u8> {
	values
		.iter()
		.flat_map(|value| value.to_le_bytes())
		.collect()
}

fn prepare(params: &Params) -> Result<(policy::Program, Vec<ExactElementEdit>, Value)> {
	ensure!(
		serde_json::to_vec(params)?.len() <= MAX_REQUEST_BYTES,
		"full-policy request exceeds 3 MiB"
	);
	ensure!(
		matches!(
			params.profile.as_str(),
			policy::PROFILE
				| policy::NORMALIZED_PROFILE
				| weight_semantic::core::policy_reference::PROFILE
				| policy::NDU_PROFILE
		),
		"unsupported full-policy semantic profile"
	);
	let _reference = admit_reference(params)?;
	for value in [
		&params.expected_implementation_sha256,
		&params.expected_sha256,
		&params.expected_checkpoint_sha256,
		&params.expected_candidate_checkpoint_sha256,
	] {
		ensure!(
			weight_config::valid_sha256(value),
			"full-policy requires full lowercase SHA256 identities"
		);
	}
	ensure!(
		params.expected_implementation_sha256 == implementation_sha256(),
		"full-policy compiled implementation identity differs"
	);
	ensure!(
		params.checkpoint_json.len() <= 1024 * 1024
			&& params.candidate_checkpoint_json.len() <= 1024 * 1024,
		"full-policy checkpoint exceeds 1 MiB"
	);
	ensure!(
		sha(params.checkpoint_json.as_bytes()) == params.expected_checkpoint_sha256
			&& sha(params.candidate_checkpoint_json.as_bytes())
				== params.expected_candidate_checkpoint_sha256,
		"full-policy checkpoint identity differs"
	);
	ensure!(
		!params.worlds.is_empty() && params.worlds.len() <= 128,
		"full-policy cohort size outside 1..128"
	);
	for world in &params.worlds {
		ensure!(
			world.public_json.len() <= 16 * 1024
				&& weight_config::valid_sha256(&world.expected_public_sha256)
				&& sha(world.public_json.as_bytes()) == world.expected_public_sha256,
			"full-policy public schedule identity differs"
		);
		parse_unique_json(world.public_json.as_bytes())
			.context("duplicate or invalid public schedule fields")?;
	}
	ensure!(
		params.maximum_update_l2_norm.is_finite() && params.maximum_update_l2_norm >= 0.,
		"invalid exact F64 update radius"
	);
	ensure!(
		params.declared_edit_cost.is_finite()
			&& params.declared_edit_cost >= 0.
			&& params.minimum_net_gain.is_finite()
			&& params.minimum_net_gain >= 0.,
		"invalid value cost or threshold"
	);
	let program = policy::admit(
		parse_unique_json(params.checkpoint_json.as_bytes())?,
		parse_unique_json(params.candidate_checkpoint_json.as_bytes())?,
	)?;
	let mut square = BigInt::from(0_u8);
	let mut edits = Vec::new();
	for (index, (before, after)) in program.before.iter().zip(&program.after).enumerate() {
		let difference = units(after.to_bits())? - units(before.to_bits())?;
		square += &difference * &difference;
		if before.to_bits() != after.to_bits() {
			edits.push(ExactElementEdit {
				index: index as u64,
				expected_hex: before
					.to_le_bytes()
					.iter()
					.map(|b| format!("{b:02x}"))
					.collect(),
				replacement_hex: after
					.to_le_bytes()
					.iter()
					.map(|b| format!("{b:02x}"))
					.collect(),
			});
		}
	}
	let radius = units(params.maximum_update_l2_norm.to_bits())?;
	ensure!(
		square <= &radius * &radius,
		"exact F64 full-policy displacement exceeds radius"
	);
	ensure!(
		!edits.is_empty(),
		"full-policy candidate contains no changed parameter words"
	);
	let layout = [
		("network.w1", 0, 4080),
		("network.b1", 4080, 4128),
		("network.w2.Q_WAIT", 4128, 4176),
		("network.w2.Q_READ", 4176, 4224),
		("network.w2.Q_REPAIR", 4224, 4272),
		("network.w2.Belief", 4272, 4320),
		("network.b2", 4320, 4324),
	];
	let changed_layout: Vec<_> = layout.iter().map(|(name,start,end)| json!({"parameter_region":name,
		"changed_words":edits.iter().filter(|edit| (*start..*end).contains(&(edit.index as usize))).count()})).collect();
	let norm_display = program
		.before
		.iter()
		.zip(&program.after)
		.fold(0_f64, |norm, (a, b)| norm.hypot(b - a));
	let budget = json!({"within_budget":true,"elements_checked":policy::NETWORK_WORDS,
		"changed_parameter_regions":changed_layout,"update_l2_norm_display_only":norm_display,
		"squared_displacement_integer_hex":square.to_str_radix(16),"unit_binary_exponent":-2148,
		"maximum_update_l2_norm":params.maximum_update_l2_norm,
		"radius_f64_bits":format!("{:016x}",params.maximum_update_l2_norm.to_bits()),
		"arithmetic":"exact integer interpretation of binary64 pairs and exact radius square"});
	Ok((program, edits, budget))
}

pub(super) async fn authenticate(
	file: &mut tokio::fs::File,
	expected_sha: &str,
	original_json: &str,
	expected_words: &[f64],
) -> Result<()> {
	let before = file.metadata().await?;
	ensure!(
		before.is_file() && (9..=MAX_CONTAINER_BYTES).contains(&before.len()),
		"full-policy container is not a bounded regular file"
	);
	let report = rea_model::inspect_tensor_descriptor(file, TENSOR).await?;
	let tensor = &report["result"]["tensor"];
	let length = policy::NETWORK_WORDS * 8;
	ensure!(
		tensor["dtype"] == "F64"
			&& tensor["shape"] == json!([policy::NETWORK_WORDS.to_string()])
			&& tensor["byte_length"].as_u64() == Some(length as u64),
		"full-policy requires the complete fixed F64 network vector"
	);
	let offset = tensor["file_offset"]
		.as_u64()
		.context("network extent missing")? as usize;
	let (full_sha, bytes) =
		weight_forward::capture(file, before.len(), 0, before.len() as usize).await?;
	#[cfg(unix)]
	rea_files::ensure_unchanged(&before, &file.metadata().await?)?;
	ensure!(
		full_sha == expected_sha,
		"full-policy complete container SHA256 differs"
	);
	let header = u64::from_le_bytes(bytes[..8].try_into()?) as usize;
	ensure!(
		header <= bytes.len() - 8 && 8 + header == offset && offset + length == bytes.len(),
		"full-policy fixed container extent differs"
	);
	let value = parse_unique_json(&bytes[8..offset])?;
	let map = value
		.as_object()
		.context("full-policy container header must be an object")?;
	ensure!(
		map.len() == 2 && map.contains_key("__metadata__") && map.contains_key(TENSOR),
		"full-policy container has an unbound tensor"
	);
	let metadata = &value["__metadata__"];
	ensure!(
		metadata["schema"] == "hepta.fit53.lossless-network-overlay.v1"
			&& metadata["original_checkpoint_json"] == original_json
			&& metadata["original_checkpoint_sha256"] == sha(original_json.as_bytes()),
		"F64 overlay is not bound to the complete immutable source checkpoint"
	);
	ensure!(
		bytes[offset..] == payload(expected_words),
		"F64 network payload differs from the bound checkpoint program"
	);
	Ok(())
}

fn admit_reference(
	params: &Params,
) -> Result<Option<weight_semantic::core::policy_reference::ReferenceLaw>> {
	use weight_semantic::core::policy_reference::{ReferenceLaw, PROFILE};
	if matches!(params.profile.as_str(), PROFILE | policy::NDU_PROFILE) {
		let reference = params
			.environment_reference
			.as_ref()
			.context("fixed-reference profile requires its typed environment packet")?;
		Ok(Some(ReferenceLaw::admit(
			&reference.packet_json,
			&reference.expected_packet_sha256,
		)?))
	} else {
		ensure!(
			params.environment_reference.is_none(),
			"older policy profiles forbid a reference packet"
		);
		Ok(None)
	}
}

async fn compare(program: policy::Program, params: &Params, deadline: Instant) -> Result<Value> {
	let worlds: Vec<_> = params
		.worlds
		.iter()
		.map(|w| (w.public_json.clone(), w.expected_public_sha256.clone()))
		.collect();
	let cost = params.declared_edit_cost;
	let minimum = params.minimum_net_gain;
	let normalized = params.profile == policy::NORMALIZED_PROFILE;
	let ndu = params.profile == policy::NDU_PROFILE;
	let reference = admit_reference(params)?;
	tokio::task::spawn_blocking(move || {
		if let Some(reference) = reference {
			if ndu {
				policy::compare_reference_cost_only(
					&program, &reference, &worlds, cost, minimum, deadline,
				)
			} else {
				policy::compare_reference(&program, &reference, &worlds, cost, minimum, deadline)
			}
		} else if normalized {
			policy::compare_normalized(&program, &worlds, cost, minimum, deadline)
		} else {
			policy::compare(&program, &worlds, cost, minimum, deadline)
		}
	})
	.await
	.context("full-policy numerical worker failed")?
}

async fn run_with_roots(params: Params, roots: &[PathBuf], state: &Path) -> Result<Value> {
	let start = Instant::now();
	let deadline = start + Duration::from_secs(30);
	let (program, edits, budget) = prepare(&params)?;
	ensure!(
		!Path::new(&params.path).starts_with(state),
		"full-policy source must be a workspace input, not an artifact path"
	);
	let (mut file, _) = rea_files::open_confined(Path::new(&params.path), roots).await?;
	tokio::time::timeout(
		Duration::from_secs(60),
		authenticate(
			&mut file,
			&params.expected_sha256,
			&params.checkpoint_json,
			&program.before,
		),
	)
	.await
	.context("full-policy source authentication exceeded 60 seconds")??;
	drop(file);
	let patch = PatchTensorParams {
		path: params.path.clone(),
		expected_sha256: params.expected_sha256.clone(),
		tensor_name: TENSOR.into(),
		edits,
	};
	let plan = json!({"tensor":TENSOR,"changed_words":patch.edits.len(),
		"canonical_patch_sha256":sha(&serde_json::to_vec(&patch)?),
		"exact_edit_preview":patch.edits.iter().take(16).collect::<Vec<_>>(),
		"preview_truncated":patch.edits.len()>16});
	let mut result = json!({"schema":"hepta.weight.policy-semantic-guard.v1","profile":params.profile,
		"implementation_sha256":implementation_sha256(),"request_sha256":sha(&serde_json::to_vec(&params)?),
		"checkpoint_sha256":params.expected_checkpoint_sha256,"candidate_checkpoint_sha256":params.expected_candidate_checkpoint_sha256,
		"source_sha256":params.expected_sha256,"budget":budget,"derived_patch":plan,
		"source_modified":false,"production_eligible":false,"external_environment_authenticated":false,
		"declared_edit_cost":params.declared_edit_cost,"minimum_net_gain":params.minimum_net_gain,
		"observed_timing_scope":"server elapsed wall seconds; no monetary or task-utility cost calibration",
		"process_crash_compensation_claimed":false,"independent_holdout_verified":false});
	if matches!(params.operation, Operation::Plan) {
		result["operation"] = json!("plan");
		result["quality"] = compare(program, &params, deadline).await?;
		result["accepted"] = result["quality"]["accepted"].clone();
		result["artifacts_published"] = json!(false);
		result["wall_seconds"] = json!(start.elapsed().as_secs_f64());
		return Ok(result);
	}
	if matches!(
		params.profile.as_str(),
		weight_semantic::core::policy_reference::PROFILE | policy::NDU_PROFILE
	) {
		#[cfg(target_os = "linux")]
		return reference_owner::execute(params, roots, state, program, patch, result, deadline)
			.await;
		#[cfg(not(target_os = "linux"))]
		anyhow::bail!("fixed-reference durable policy owner requires qualified Linux publication");
	}
	let before = program.before.clone();
	let after = program.after.clone();
	let candidate = weight_artifact::apply_policy_network_with_roots(
		AdmittedNetworkPatch { params: patch },
		roots,
		state,
	)
	.await?;
	let id = candidate["artifact_id"]
		.as_str()
		.context("candidate identity missing")?
		.to_string();
	// Once publication completes, every ordinary error is converted into a refused
	// evaluation followed by the same canonical inverse. No ? escapes this region.
	let quality = async {
		let (mut candidate_file, _, candidate_sha) =
			weight_artifact::open_pinned_artifact(&id, state).await?;
		authenticate(
			&mut candidate_file,
			&candidate_sha,
			&params.checkpoint_json,
			&after,
		)
		.await?;
		compare(program, &params, deadline).await
	}
	.await;
	let restoration = async {
		let receipt = weight_artifact::restore_with_state(&id, state).await?;
		let restored_id = receipt["artifact_id"]
			.as_str()
			.context("inverse identity missing")?;
		let (mut restored, _, restored_sha) =
			weight_artifact::open_pinned_artifact(restored_id, state).await?;
		ensure!(
			restored_sha == params.expected_sha256,
			"inverse did not reproduce the complete original source hash"
		);
		authenticate(
			&mut restored,
			&restored_sha,
			&params.checkpoint_json,
			&before,
		)
		.await?;
		Ok::<_, anyhow::Error>(receipt)
	}
	.await;
	result["operation"] = json!("roundtrip");
	result["artifacts_published"] = json!(true);
	result["candidate"] = candidate;
	result["quality"] = match quality {
		Ok(value) => value,
		Err(error) => {
			json!({"accepted":false,"verdict":"INCOMPLETE_OR_INVALID_EVALUATION","error":format!("{error:#}"),"full_requested_cohort_qualified":false})
		}
	};
	match restoration {
		Ok(receipt) => {
			result["restoration"] = receipt;
			result["restored_original_bytes"] = json!(true);
		}
		Err(error) => {
			result["restored_original_bytes"] = json!(false);
			result["restoration_error"] = json!(format!("{error:#}"));
		}
	}
	result["accepted"] =
		json!(result["quality"]["accepted"] == true && result["restored_original_bytes"] == true);
	result["wall_seconds"] = json!(start.elapsed().as_secs_f64());
	Ok(result)
}

pub async fn evaluate(params: Params) -> Result<String> {
	let worker = weight_semantic::acquire_shared_worker()?;
	let config = runtime::runtime_config()?;
	let roots = config.controller_workspace_roots.clone();
	let state = config.state_dir.clone();
	let admission = if matches!(params.operation, Operation::Roundtrip) {
		Some(runtime::effect_owner_fence::admit_new_effect().await?)
	} else {
		None
	};
	run_retained(params, roots, state, worker, admission).await
}

async fn run_retained<G: Send + 'static>(
	params: Params,
	roots: Vec<PathBuf>,
	state: PathBuf,
	worker: tokio::sync::OwnedSemaphorePermit,
	admission: G,
) -> Result<String> {
	// This owner continues through compensation if its caller drops the waiter.
	tokio::spawn(async move {
		let _worker = worker;
		let _admission = admission;
		let value = run_with_roots(params, &roots, &state).await?;
		weight_semantic::encode_result(&value)
	})
	.await
	.context("full-policy retained roundtrip owner failed")?
}

#[cfg(all(test, target_os = "linux"))]
#[path = "weight_policy_tests.rs"]
mod tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "weight_policy_reference_tests.rs"]
mod reference_tests;
