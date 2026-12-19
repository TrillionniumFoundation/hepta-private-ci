// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Full-network admission, compensated information gathering and exact recovery controls.

use super::*;

fn model_and_public() -> (Value, Value, Value) {
	let envelope = weight_semantic::weight_semantic_tests::fixture();
	let request: weight_semantic::core::ReplayParams =
		serde_json::from_str(&envelope.request_json).unwrap();
	let mut original: Value = serde_json::from_str(&request.checkpoint_json).unwrap();
	let matrix: Vec<Vec<f64>> = (0..33)
		.map(|i| (0..33).map(|j| if i == j { 1. } else { 0. }).collect())
		.collect();
	original["core"]["tables"] = json!([{"dt":1.,"drive":0,"matrix":matrix}]);
	original["confusion"] = json!([[0.75, 0.25], [0.25, 0.75]]);
	original["network"] = json!({"w1":vec![vec![0.;85];48],"b1":vec![0.;48],
		"w2":vec![vec![0.;48];4],"b2":[-1.,-1.,-1.,0.]});
	let mut candidate = original.clone();
	// The first body cell identifies tick zero. The second consumes the native
	// endpoint posterior; only the candidate's actual body/head forward uses it.
	candidate["network"]["w1"][0][0] = json!(6.);
	candidate["network"]["w1"][1][83] = json!(2.);
	candidate["network"]["b1"][1] = json!(-1.);
	candidate["network"]["w2"][1][0] = json!(-1.);
	candidate["network"]["b2"][1] = json!(0.1);
	candidate["network"]["w2"][3][1] = json!(1.);
	let mut public: Value = serde_json::from_str(&request.public_json).unwrap();
	public["duration"] = json!(vec![1.; 6]);
	public["drive"] = json!(vec![0; 6]);
	public["reliability"] = json!(vec![1.; 6]);
	public["read_delay"] = json!(vec![1; 6]);
	public["read_price"] = json!(vec![0.125; 6]);
	public["latency_price"] = json!(0.);
	public["repair_price"] = json!(0.125);
	public["failure_probability"] = json!(0.);
	public["prior_distance"] = json!(0.375);
	(original, candidate, public)
}

fn params(root: &Path, original: Value, candidate: Value, public: Value) -> Params {
	let checkpoint_json = original.to_string();
	let candidate_checkpoint_json = candidate.to_string();
	let program = policy::admit(original, candidate).unwrap();
	let body = payload(&program.before);
	let mut header = serde_json::to_vec(&json!({"__metadata__":{
		"schema":"hepta.fit53.lossless-network-overlay.v1","original_checkpoint_json":checkpoint_json,
		"original_checkpoint_sha256":sha(checkpoint_json.as_bytes())},
		TENSOR:{"dtype":"F64","shape":[4324],"data_offsets":[0,body.len()]}}))
	.unwrap();
	while !header.len().is_multiple_of(8) {
		header.push(b' ');
	}
	let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
	bytes.extend(header);
	bytes.extend(body);
	let path = root.join("network.safetensors");
	std::fs::write(&path, &bytes).unwrap();
	let public_json = public.to_string();
	Params {
		operation: Operation::Roundtrip,
		profile: policy::PROFILE.into(),
		expected_implementation_sha256: implementation_sha256(),
		path: path.display().to_string(),
		expected_sha256: sha(&bytes),
		expected_checkpoint_sha256: sha(checkpoint_json.as_bytes()),
		checkpoint_json,
		expected_candidate_checkpoint_sha256: sha(candidate_checkpoint_json.as_bytes()),
		candidate_checkpoint_json,
		worlds: vec![PublicSchedule {
			expected_public_sha256: sha(public_json.as_bytes()),
			public_json,
		}],
		maximum_update_l2_norm: 8.,
		declared_edit_cost: 0.,
		minimum_net_gain: 0.,
	}
}

fn fixture(root: &Path) -> Params {
	let (a, b, p) = model_and_public();
	params(root, a, b, p)
}

fn change_candidate(params: &mut Params, update: impl FnOnce(&mut Value)) {
	let mut candidate: Value = serde_json::from_str(&params.candidate_checkpoint_json).unwrap();
	update(&mut candidate);
	params.candidate_checkpoint_json = candidate.to_string();
	params.expected_candidate_checkpoint_sha256 = sha(params.candidate_checkpoint_json.as_bytes());
}

#[test]
fn exact_full_network_budget_admits_body_and_protects_physics() {
	let temp = tempfile::tempdir().unwrap();
	let (original, _, public) = model_and_public();
	let mut candidate = original.clone();
	candidate["network"]["w1"][0][0] = json!(0.125);
	let mut request = params(temp.path(), original, candidate, public);
	request.maximum_update_l2_norm = 0.125;
	let (_, edits, budget) = prepare(&request).unwrap();
	assert_eq!(edits.len(), 1);
	assert_eq!(edits[0].index, 0);
	assert_eq!(budget["elements_checked"], 4324);
	request.maximum_update_l2_norm = 0.125_f64.next_down();
	assert!(prepare(&request)
		.err()
		.unwrap()
		.to_string()
		.contains("exceeds radius"));
	request.maximum_update_l2_norm = 8.;
	change_candidate(&mut request, |v| {
		v["core"]["tables"][0]["matrix"][0][0] = json!(0.9)
	});
	assert!(prepare(&request)
		.err()
		.unwrap()
		.to_string()
		.contains("outside the fixed network"));
	request.expected_implementation_sha256 = "0".repeat(64);
	assert!(prepare(&request)
		.err()
		.unwrap()
		.to_string()
		.contains("implementation identity"));
}

#[tokio::test]
async fn negative_one_step_advantage_is_compensated_by_full_policy_value_and_restored() {
	let temp = tempfile::tempdir().unwrap();
	let request = fixture(temp.path());
	let original = std::fs::read(&request.path).unwrap();
	let result = run_with_roots(
		request,
		&[temp.path().to_path_buf()],
		&temp.path().join("state"),
	)
	.await
	.unwrap();
	assert_eq!(result["accepted"], true, "{result}");
	let world = &result["quality"]["worlds"][0];
	assert!(world["root_one_step_advantage"]["hi"].as_f64().unwrap() < -0.124999);
	assert!(world["root_gross_gain"]["lo"].as_f64().unwrap() > 0.374999999);
	assert!(world["root_gross_gain"]["hi"].as_f64().unwrap() < 0.375000001);
	assert!(
		world["certified_negative_one_step_advantage_compensated_states"]
			.as_u64()
			.unwrap() >= 1
	);
	assert!(
		world["changed_stop_or_continuation_actions"]
			.as_u64()
			.unwrap() >= 1
	);
	assert!(world["states_enumerated"].as_u64().unwrap() > 100);
	assert_eq!(result["restored_original_bytes"], true);
	assert_eq!(result["candidate"]["reused"], false);
	assert_eq!(result["restoration"]["reused"], false);
	assert_eq!(
		tokio::fs::read(result["restoration"]["artifact_path"].as_str().unwrap())
			.await
			.unwrap(),
		original
	);
	assert_eq!(
		tokio::fs::read(temp.path().join("network.safetensors"))
			.await
			.unwrap(),
		original
	);
}

#[tokio::test]
async fn wrong_terminal_control_or_excessive_edit_cost_refuses_and_restores() {
	for wrong_sign in [true, false] {
		let temp = tempfile::tempdir().unwrap();
		let mut request = fixture(temp.path());
		if wrong_sign {
			change_candidate(&mut request, |v| v["network"]["w2"][3][1] = json!(-1.));
		} else {
			request.declared_edit_cost = 1.;
		}
		let original = std::fs::read(&request.path).unwrap();
		let result = run_with_roots(
			request,
			&[temp.path().to_path_buf()],
			&temp.path().join("state"),
		)
		.await
		.unwrap();
		assert_eq!(result["accepted"], false, "{result}");
		assert_eq!(result["restored_original_bytes"], true);
		assert_eq!(
			result["quality"]["verdict"],
			if wrong_sign {
				"POLICY_VALUE_NOT_QUALIFIED"
			} else {
				"NO_STRICT_VALUE_GAIN"
			}
		);
		if wrong_sign {
			assert_eq!(
				result["quality"]["worlds"][0]["reason"],
				"CERTIFIED_NEGATIVE_POLICY_VALUE"
			);
			assert!(
				result["quality"]["worlds"][0]["root_gross_gain"]["hi"]
					.as_f64()
					.unwrap() < 0.
			);
		}
		assert_eq!(
			tokio::fs::read(result["restoration"]["artifact_path"].as_str().unwrap())
				.await
				.unwrap(),
			original
		);
	}
}

#[tokio::test]
async fn exact_zero_but_unresolved_terminal_change_is_not_clamped_to_acceptance() {
	let temp = tempfile::tempdir().unwrap();
	let (mut original, _, public) = model_and_public();
	original["confusion"] = json!([[0.5, 0.5], [0.5, 0.5]]);
	let mut candidate = original.clone();
	candidate["network"]["b2"][3] = json!(1e-13);
	let request = params(temp.path(), original, candidate, public);
	let source = std::fs::read(&request.path).unwrap();
	let result = run_with_roots(
		request,
		&[temp.path().to_path_buf()],
		&temp.path().join("state"),
	)
	.await
	.unwrap();
	assert_eq!(result["accepted"], false, "{result}");
	assert_eq!(
		result["quality"]["worlds"][0]["reason"],
		"UNRESOLVED_POLICY_VALUE"
	);
	assert_eq!(
		result["quality"]["worlds"][0]["certified_negative_states"],
		0
	);
	assert!(
		result["quality"]["worlds"][0]["unresolved_states"]
			.as_u64()
			.unwrap() > 0
	);
	assert_eq!(result["restored_original_bytes"], true);
	assert_eq!(
		tokio::fs::read(result["restoration"]["artifact_path"].as_str().unwrap())
			.await
			.unwrap(),
		source
	);
}

#[tokio::test]
async fn read_only_plan_and_forged_words_preserve_artifact_boundary() {
	let temp = tempfile::tempdir().unwrap();
	let mut request = fixture(temp.path());
	request.operation = Operation::Plan;
	let state = temp.path().join("state");
	let result = run_with_roots(request.clone(), &[temp.path().to_path_buf()], &state)
		.await
		.unwrap();
	assert_eq!(result["accepted"], true);
	assert_eq!(result["artifacts_published"], false);
	assert!(!state.exists());
	let mut bytes = std::fs::read(&request.path).unwrap();
	let end = bytes.len();
	bytes[end - 8..].copy_from_slice(&1_f64.to_le_bytes());
	std::fs::write(&request.path, &bytes).unwrap();
	request.expected_sha256 = sha(&bytes);
	assert!(
		run_with_roots(request, &[temp.path().to_path_buf()], &state)
			.await
			.err()
			.unwrap()
			.to_string()
			.contains("network payload differs")
	);
	assert!(!state.exists());
}

#[tokio::test]
async fn incomplete_numerical_admission_still_recovers_published_candidate() {
	let temp = tempfile::tempdir().unwrap();
	let (mut original, mut candidate, public) = model_and_public();
	original["confusion"] = json!([[0.999, 0.001], [0.001, 0.999]]);
	candidate["confusion"] = original["confusion"].clone();
	let request = params(temp.path(), original, candidate, public);
	let source = std::fs::read(&request.path).unwrap();
	let result = run_with_roots(
		request,
		&[temp.path().to_path_buf()],
		&temp.path().join("state"),
	)
	.await
	.unwrap();
	assert_eq!(result["accepted"], false);
	assert_eq!(
		result["quality"]["verdict"],
		"INCOMPLETE_OR_INVALID_EVALUATION"
	);
	assert_eq!(result["restored_original_bytes"], true);
	assert_eq!(
		tokio::fs::read(result["restoration"]["artifact_path"].as_str().unwrap())
			.await
			.unwrap(),
		source
	);
}

#[tokio::test]
async fn dense_parameter_program_has_bounded_preview_and_complete_typed_inverse() {
	let temp = tempfile::tempdir().unwrap();
	let (original, _, public) = model_and_public();
	let mut candidate = original.clone();
	candidate["network"]["w1"] = json!(vec![vec![1e-20; 85]; 48]);
	candidate["network"]["b1"] = json!(vec![1e-20; 48]);
	candidate["network"]["w2"] = json!(vec![vec![1e-20; 48]; 4]);
	candidate["network"]["b2"] = json!([-2., -2., -2., 1e-20]);
	let mut request = params(temp.path(), original, candidate, public);
	let source = tokio::fs::read(&request.path).await.unwrap();
	let (program, edits, _) = prepare(&request).unwrap();
	assert_eq!(edits.len(), 4324);
	let mut expected = source.clone();
	let offset = expected.len() - 4324 * 8;
	expected[offset..].copy_from_slice(&payload(&program.after));
	// The public generic route still refuses 1025 even for the same valid file.
	let generic_state = temp.path().join("generic-state");
	let generic = weight_artifact::apply_with_roots(
		PatchTensorParams {
			path: request.path.clone(),
			expected_sha256: request.expected_sha256.clone(),
			tensor_name: TENSOR.into(),
			edits: edits[..1025].to_vec(),
		},
		&[temp.path().to_path_buf()],
		&generic_state,
		None,
		None,
	)
	.await;
	assert!(generic
		.unwrap_err()
		.to_string()
		.contains("bounded edit count"));
	assert!(!generic_state.exists());
	assert_eq!(tokio::fs::read(&request.path).await.unwrap(), source);
	let state = temp.path().join("state");
	request.operation = Operation::Plan;
	let result = run_with_roots(request.clone(), &[temp.path().to_path_buf()], &state)
		.await
		.unwrap();
	assert_eq!(result["accepted"], false);
	assert_eq!(result["quality"]["all_state_gross_noninferiority"], true);
	assert_eq!(result["quality"]["verdict"], "NO_STRICT_VALUE_GAIN");
	assert_eq!(result["derived_patch"]["changed_words"], 4324);
	assert_eq!(
		result["derived_patch"]["exact_edit_preview"]
			.as_array()
			.unwrap()
			.len(),
		16
	);
	assert_eq!(result["derived_patch"]["preview_truncated"], true);
	assert!(weight_semantic::encode_result(&result).unwrap().len() < 65536);
	assert!(!state.exists());
	// Actually publish every word, refuse zero strict gain, and restore every byte.
	request.operation = Operation::Roundtrip;
	let roundtrip = run_with_roots(request.clone(), &[temp.path().to_path_buf()], &state)
		.await
		.unwrap();
	assert_eq!(roundtrip["accepted"], false);
	assert_eq!(roundtrip["quality"], result["quality"]);
	assert_eq!(roundtrip["restored_original_bytes"], true);
	assert_eq!(roundtrip["candidate"]["kind"], "fixed_network_patch");
	assert_eq!(roundtrip["restoration"]["kind"], "fixed_network_restore");
	assert_eq!(roundtrip["candidate"]["reused"], false);
	assert_eq!(roundtrip["restoration"]["reused"], false);
	assert_eq!(
		tokio::fs::read(roundtrip["candidate"]["artifact_path"].as_str().unwrap())
			.await
			.unwrap(),
		expected
	);
	assert_eq!(
		tokio::fs::read(roundtrip["restoration"]["artifact_path"].as_str().unwrap())
			.await
			.unwrap(),
		source
	);
	assert_eq!(tokio::fs::read(&request.path).await.unwrap(), source);
	for receipt in ["candidate", "restoration"] {
		let manifest = tokio::fs::read(roundtrip[receipt]["manifest_path"].as_str().unwrap())
			.await
			.unwrap();
		assert!(manifest.len() <= 512 * 1024);
		let value: Value = serde_json::from_slice(&manifest).unwrap();
		assert_eq!(value["patch"]["changes"].as_array().unwrap().len(), 4324);
	}
	assert!(weight_semantic::encode_result(&roundtrip).unwrap().len() < 65536);
}

#[tokio::test]
async fn normalized_profile_uses_internal_law_and_recovers_across_failure_boundaries() {
	// These stored row masses differ. Exact row normalization restores the
	// identity transition and 3/4 decoder; no empirical error fit is used.
	for failure in [0., 0.125, 1.] {
		let temp = tempfile::tempdir().unwrap();
		let (mut original, mut candidate, mut public) = model_and_public();
		let epsilon = 2_f64.powi(-42);
		for row in 0..33 {
			original["core"]["tables"][0]["matrix"][row][row] = json!(1. + epsilon);
		}
		original["confusion"] = json!([
			[0.75 * (1. + epsilon), 0.25 * (1. + epsilon)],
			[0.25 * (1. - epsilon), 0.75 * (1. - epsilon)]
		]);
		candidate["core"] = original["core"].clone();
		candidate["confusion"] = original["confusion"].clone();
		// Discrete tied posteriors stay a bitwise STOP under the raw encoder.
		// Non-tied histories still select the same correct terminal direction.
		candidate["network"]["w2"][3][1] = json!(2_f64.powi(-20));
		public["failure_probability"] = json!(failure);
		let mut request = params(temp.path(), original, candidate, public);
		request.profile = policy::NORMALIZED_PROFILE.into();
		let source = tokio::fs::read(&request.path).await.unwrap();
		let result = run_with_roots(
			request,
			&[temp.path().to_path_buf()],
			&temp.path().join("state"),
		)
		.await
		.unwrap();
		assert_eq!(result["profile"], policy::NORMALIZED_PROFILE);
		assert_eq!(result["accepted"], failure < 1., "{result}");
		let world = &result["quality"]["worlds"][0];
		let expected = (1. - failure) * 0.5 - 0.125;
		assert!(
			world["root_gross_gain"]["lo"].as_f64().unwrap() <= expected,
			"{world}"
		);
		assert!(
			world["root_gross_gain"]["hi"].as_f64().unwrap() >= expected,
			"{world}"
		);
		assert!(world["root_one_step_advantage"]["hi"].as_f64().unwrap() < 0.);
		assert!(world["evaluated_law"]["C_min_lower"].as_f64().unwrap() < 1.);
		assert!(world["evaluated_law"]["C_max_upper"].as_f64().unwrap() > 1.);
		assert_eq!(world["evaluated_law"]["zero_support_extended"], false);
		if failure < 1. {
			assert_eq!(result["quality"]["all_state_gross_noninferiority"], true);
		} else {
			assert_eq!(world["reason"], "CERTIFIED_NEGATIVE_POLICY_VALUE");
		}
		assert_eq!(result["restored_original_bytes"], true);
		assert_eq!(
			tokio::fs::read(result["restoration"]["artifact_path"].as_str().unwrap())
				.await
				.unwrap(),
			source
		);
		assert_eq!(
			tokio::fs::read(temp.path().join("network.safetensors"))
				.await
				.unwrap(),
			source
		);
	}
}

#[test]
fn numerical_certificates_and_unknown_laws_are_not_caller_parameters() {
	let temp = tempfile::tempdir().unwrap();
	let mut request = fixture(temp.path());
	request.profile = "hepta.joint-renewal.caller-supplied-law".into();
	assert!(prepare(&request).is_err());
	request.profile = policy::NORMALIZED_PROFILE.into();
	let mut supplied = serde_json::to_value(&request).unwrap();
	supplied["branch_absolute_error_bound"] = json!(0.);
	assert!(serde_json::from_value::<Params>(supplied).is_err());
}
