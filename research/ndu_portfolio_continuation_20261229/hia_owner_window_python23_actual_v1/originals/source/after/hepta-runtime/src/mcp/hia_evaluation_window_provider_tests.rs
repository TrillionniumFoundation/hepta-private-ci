// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Explicit Linux evaluation-window selection; no process or provider execution.

use super::*;

fn fixture() -> RuntimeConfig {
	serde_json::from_value(json!({
		"state_dir":"/controller/state", "hosts":{"worker":{
			"ssh_target":"configured-worker", "remote_state_dir":"/srv/jobs", "platform":"linux",
			"allow_execute":true, "allow_write":true,
			"allowed_read_path_prefixes":["/srv", "/usr/bin"],
			"allowed_write_path_prefixes":["/srv/hia-state"],
			"allowed_cwd_prefixes":["/srv/hepta"]
		}},
		"hia_worker":{
			"host":"worker", "python_executable":"/usr/bin/python3", "working_directory":"/srv/hepta",
			"state_root":"/srv/hia-state", "artifact_roots":["/srv/inputs"],
			"worker_sha256":"a".repeat(64), "backend_sha256":"b".repeat(64),
			"catalog_sha256":hia_contract::catalog_sha256(),
			"timeout_seconds":120, "memory_max_bytes":1073741824_u64
		}
	}))
	.unwrap()
}

fn params(config: &RuntimeConfig, tool: &str) -> ProcessStartParams {
	validate_profile(config).unwrap();
	let profile = config.hia_worker.as_ref().unwrap();
	let worker = WorkerRequest {
		schema: "hia-agent-worker-request-v1".into(),
		tool: tool.into(),
		arguments: json!({}),
		request_sha256: "1".repeat(64),
		profile_sha256: sha256(&canonical(&serde_json::to_value(profile).unwrap()).unwrap()),
		catalog_sha256: hia_contract::catalog_sha256(),
	};
	process_params(profile, &worker, &"2".repeat(64), "original-key").unwrap()
}

#[test]
fn omitted_selection_preserves_profile_shape_and_evaluate_argv() {
	let config = fixture();
	let profile = config.hia_worker.as_ref().unwrap();
	let before = serde_json::to_value(profile).unwrap();
	assert!(before.get("evaluation_window_profile").is_none());
	let restored: HiaWorkerProfile = serde_json::from_value(before.clone()).unwrap();
	assert_eq!(serde_json::to_value(&restored).unwrap(), before);
	assert!(!params(&config, "hia_evaluate")
		.args
		.contains(&"--hia-evaluate-window-v1".into()));
}

#[test]
fn explicit_linux_selection_changes_profile_but_not_owner_key_or_resources() {
	let mut config = fixture();
	let old = params(&config, "hia_evaluate");
	let old_profile = serde_json::to_value(config.hia_worker.as_ref().unwrap()).unwrap();
	config.hia_worker.as_mut().unwrap().evaluation_window_profile =
		Some(EvaluationWindowProfile::LinuxOriginalOwnerV1);
	let selected = params(&config, "hia_evaluate");
	assert_eq!(selected.args.iter().filter(|v| v.as_str() == "--hia-evaluate-window-v1").count(), 1);
	assert_ne!(serde_json::to_value(config.hia_worker.as_ref().unwrap()).unwrap(), old_profile);
	assert_eq!(selected.idempotency_key, old.idempotency_key);
	assert_eq!(selected.timeout_seconds, old.timeout_seconds);
	assert_eq!(selected.memory_max_bytes, old.memory_max_bytes);
	assert_eq!(selected.cpu_quota_percent, old.cpu_quota_percent);
	assert!(!params(&config, "hia_describe")
		.args
		.contains(&"--hia-evaluate-window-v1".into()));
}

#[test]
fn non_linux_and_selected_worker_release_are_not_admitted() {
	let mut config = fixture();
	config.hia_worker.as_mut().unwrap().evaluation_window_profile =
		Some(EvaluationWindowProfile::LinuxOriginalOwnerV1);
	let mut value = serde_json::to_value(&config).unwrap();
	value["hosts"]["worker"]["platform"] = json!("macos");
	let mac: RuntimeConfig = serde_json::from_value(value).unwrap();
	assert!(validate_profile(&mac).is_err());
	let profile = config.hia_worker.as_mut().unwrap();
	profile.worker_release_manifest = Some("/srv/release.json".into());
	profile.worker_release_sha256 = Some("3".repeat(64));
	assert!(validate_profile(&config).unwrap_err().to_string().contains("evaluation window v1"));
}

#[test]
fn unknown_profile_spelling_cannot_silently_select_a_fallback() {
	let config = fixture();
	let mut value = serde_json::to_value(config.hia_worker.as_ref().unwrap()).unwrap();
	value["evaluation_window_profile"] = json!("larger-budget-or-other-host");
	assert!(serde_json::from_value::<HiaWorkerProfile>(value).is_err());
}
