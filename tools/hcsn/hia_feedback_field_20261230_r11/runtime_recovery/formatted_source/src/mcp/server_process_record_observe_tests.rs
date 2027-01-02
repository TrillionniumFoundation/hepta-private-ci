// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! In-process MCP delivery retains runtime gating and ordinary owner auditing.
use super::*;

#[tokio::test]
async fn observer_is_hidden_and_refused_without_runtime_configuration() {
	let (client, _server, _) = connect().await;
	let tools = client.list_tools(None).await.unwrap();
	assert!(!tools
		.tools
		.iter()
		.any(|tool| tool.name == "process_record_observe"));
	let request = CallToolRequestParams::new("process_record_observe").with_arguments(
		json!({"host":"fixture","job_id":"original"})
			.as_object()
			.unwrap()
			.clone(),
	);
	assert!(client.call_tool(request).await.is_err());
}

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread")]
async fn selected_record_roundtrip_works_with_remote_execution_disabled() {
	let (owner, state, original) = tokio::task::spawn_blocking(|| {
		use std::os::unix::fs::PermissionsExt;
		let owner = tempfile::tempdir().unwrap();
		let state = owner.path().canonicalize().unwrap().join("state");
		std::fs::create_dir(&state).unwrap();
		std::fs::set_permissions(&state, std::fs::Permissions::from_mode(0o700)).unwrap();
		std::fs::create_dir(state.join("jobs")).unwrap();
		std::fs::set_permissions(state.join("jobs"), std::fs::Permissions::from_mode(0o700)).unwrap();
		let config = serde_json::from_value(json!({"state_dir":state,"hosts":{"fixture":{
			"ssh_target":"never-connect.invalid", "remote_state_dir":"/PRIVATE_ROOT",
			"execution_mode":"operator", "allow_execute":false,"allow_pty":false,"allow_write":false
		}}})).unwrap();
		crate::mcp::runtime::init_runtime(config).unwrap();
		let original = serde_json::to_vec(&json!({"id":"original","host":"fixture",
			"created_unix_ms":1,"execution_mode":"operator","ssh_target":"never-connect.invalid",
			"remote_job_dir":"/PRIVATE_ROOT/jobs/original","unit":"PRIVATE_UNIT","executable":"/PRIVATE_COMMAND",
			"args":["PRIVATE_ARG"],"cwd":null,"env_keys":["PRIVATE_ENV"],"idempotency_key":"PRIVATE_KEY",
			"request_fingerprint":0,"request_digest":"b".repeat(64),"launch_state":"launch_unknown",
			"launch_error":"PRIVATE_ERROR"})).unwrap();
		std::fs::write(state.join("jobs/original.json"), &original).unwrap();
		std::fs::set_permissions(state.join("jobs/original.json"), std::fs::Permissions::from_mode(0o600)).unwrap();
		(owner, state, original)
	}).await.unwrap();
	let (client, _server, _) = connect().await;
	let tools = client.list_tools(None).await.unwrap();
	let tool = tools
		.tools
		.iter()
		.find(|tool| tool.name == "process_record_observe")
		.unwrap();
	assert_eq!(
		tool.annotations.as_ref().unwrap().read_only_hint,
		Some(true)
	);
	assert_eq!(tool.input_schema["additionalProperties"], false);
	let properties = tool.input_schema["properties"].as_object().unwrap();
	assert_eq!(properties.len(), 2);
	assert!(properties.contains_key("host") && properties.contains_key("job_id"));
	let (failed, text) = call_runtime_tool_text(
		&client,
		"process_record_observe",
		json!({"host":"fixture","job_id":"original"}),
	)
	.await;
	assert!(!failed, "{text}");
	assert!(!text.contains("PRIVATE") && !text.contains("never-connect.invalid"));
	let result: serde_json::Value = serde_json::from_str(&text).unwrap();
	assert_eq!(result["record"]["request_digest"], "b".repeat(64));
	assert_eq!(result["historical_execution_outcome"], "unknown");
	assert_eq!(result["status_authoritative"], false);
	let (failed, error) = call_runtime_tool_text(
		&client,
		"process_record_observe",
		json!({"host":"unknown","job_id":"original"}),
	)
	.await;
	assert!(failed && error.contains("PROCESS_RECORD_HOST_UNAVAILABLE"));
	assert_eq!(
		tokio::fs::read(state.join("jobs/original.json"))
			.await
			.unwrap(),
		original
	);
	let mut jobs = tokio::fs::read_dir(state.join("jobs")).await.unwrap();
	assert!(jobs.next_entry().await.unwrap().is_some());
	assert!(jobs.next_entry().await.unwrap().is_none());
	// The ordinary dispatch audit is retained; zero-write claims concern job records.
	assert!(owner.path().exists());
}
