// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Read-only native qualification of the complete cost-only Q32 policy gate.

use anyhow::{ensure, Result};
use serde::Deserialize;
use serde_json::json;
use sha2::{Digest, Sha256};
use std::io::{Read, Write};
use std::time::{Duration, Instant};

// The pinned core includes other policy APIs that this qualification does not call.
#[allow(dead_code, unused_imports)]
#[path = "../../../../src/mcp/weight_semantic/lib.rs"]
mod core;
mod source_identity;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct World {
	public_json: String,
	expected_public_sha256: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Law {
	StoredNormalized,
	FixedReference,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
	profile: String,
	expected_implementation_sha256: String,
	original_json: String,
	expected_original_sha256: String,
	candidate_json: String,
	expected_candidate_sha256: String,
	environment_law: Law,
	environment_reference_json: String,
	expected_environment_reference_sha256: String,
	declared_edit_cost: f64,
	minimum_net_gain: f64,
	worlds: Vec<World>,
}

fn sha(bytes: &[u8]) -> String {
	Sha256::digest(bytes)
		.iter()
		.map(|v| format!("{v:02x}"))
		.collect()
}

fn main() -> Result<()> {
	let start = Instant::now();
	let deadline = start + Duration::from_secs(30);
	let mut bytes = Vec::new();
	std::io::stdin()
		.lock()
		.take(4 * 1024 * 1024 + 1)
		.read_to_end(&mut bytes)?;
	ensure!(
		bytes.len() <= 4 * 1024 * 1024,
		"cost-only reader request budget"
	);
	let request: Request = serde_json::from_slice(&bytes)?;
	let source = source_identity::identity();
	ensure!(
		request.profile == core::policy::COST_ONLY_NDU_PROFILE
			&& request.expected_implementation_sha256 == source["implementation_sha256"],
		"cost-only reader profile or source identity"
	);
	ensure!(
		request.original_json.len() <= 1024 * 1024
			&& request.candidate_json.len() <= 1024 * 1024
			&& sha(request.original_json.as_bytes()) == request.expected_original_sha256
			&& sha(request.candidate_json.as_bytes()) == request.expected_candidate_sha256,
		"cost-only reader checkpoint identity or size"
	);
	ensure!(
		request.worlds.len() == 2,
		"fixed two-schedule qualification reader"
	);
	let reference = core::policy_reference::ReferenceLaw::admit(
		&request.environment_reference_json,
		&request.expected_environment_reference_sha256,
	)?;
	let program = core::policy::admit(
		serde_json::from_str(&request.original_json)?,
		serde_json::from_str(&request.candidate_json)?,
	)?;
	let schedules: Vec<_> = request
		.worlds
		.iter()
		.map(|world| {
			(
				world.public_json.clone(),
				world.expected_public_sha256.clone(),
			)
		})
		.collect();
	let quality = match request.environment_law {
		Law::StoredNormalized => core::policy::compare_cost_only_normalized(
			&program,
			&schedules,
			request.declared_edit_cost,
			request.minimum_net_gain,
			deadline,
			core::policy::NduOutput::Audit,
		)?,
		Law::FixedReference => core::policy::compare_cost_only_reference(
			&program,
			&reference,
			&schedules,
			request.declared_edit_cost,
			request.minimum_net_gain,
			deadline,
			core::policy::NduOutput::Audit,
		)?,
	};
	let result = json!({"schema":"hepta.fit53-cost-only-ndu-native-reader.v1",
		"profile":request.profile,"source_identity":source,"request_sha256":sha(&bytes),
		"original_sha256":request.expected_original_sha256,"candidate_sha256":request.expected_candidate_sha256,
		"environment_reference_sha256":request.expected_environment_reference_sha256,"quality":quality,
		"new_worlds_drawn":0,"optimizer_calls":0,"artifacts_published":false,"production_eligible":false,
		"effect_authorized":false,"incumbent_adoption":false,"actual_priced_net_claimed":false,
		"wall_seconds":start.elapsed().as_secs_f64()});
	let output = serde_json::to_vec(&result)?;
	ensure!(
		output.len() <= 8 * 1024 * 1024,
		"cost-only reader output budget"
	);
	std::io::stdout().lock().write_all(&output)?;
	std::io::stdout().write_all(b"\n")?;
	Ok(())
}
