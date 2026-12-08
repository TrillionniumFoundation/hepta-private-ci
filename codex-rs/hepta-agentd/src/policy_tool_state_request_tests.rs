//! Archived requests only; these tests do not execute a learner or tool.
use super::*;
use pretty_assertions::assert_eq;

const MIGRATE: &[u8] = include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json");
const CONTINUE: &[u8] = include_bytes!("../tests/fixtures/policy_tool_state_process/request-continue-v1.json");
const RESTORE: &[u8] = include_bytes!("../tests/fixtures/policy_tool_state_process/request-restore-v1.json");

fn projection(request: &Value) -> Result<Vec<u8>> {
    Ok(serde_json::to_vec(&json!({"schema":"hepta.conditional-tool-state-public-inputs.v1",
        "sources":request["sources"],"stage_windows":request["stage_windows"]}))?)
}

#[test]
fn complete_archived_migrate_continue_restore_requests_are_byte_exact() -> Result<()> {
    for (bytes, mode) in [(MIGRATE, PolicyToolStateModeV1::Migrate), (CONTINUE, PolicyToolStateModeV1::Continue), (RESTORE, PolicyToolStateModeV1::Restore)] {
        let request: Value = serde_json::from_slice(bytes)?;
        let actual = compose(&projection(&request)?, &codec::canonical_line(&request["prior_artifact"])?,
            &StableId::new(codec::text(&request["operation_id"])?)?, &request["expected_identity"], mode)?;
        assert_eq!(actual, bytes);
    }
    Ok(())
}

#[test]
fn prior_sources_and_windows_cannot_bypass_actual_complete_current_input() -> Result<()> {
    let request: Value = serde_json::from_slice(CONTINUE)?;
    let prior = codec::canonical_line(&request["prior_artifact"])?;
    let operation = StableId::new("authored_retention_boundary")?;
    let mut missing: Value = serde_json::from_slice(&projection(&request)?)?;
    missing["sources"].as_array_mut().ok_or("original current sources")?.remove(0);
    assert!(compose(&serde_json::to_vec(&missing)?, &prior, &operation, &request["expected_identity"], PolicyToolStateModeV1::Continue).is_err());
    missing = serde_json::from_slice(&projection(&request)?)?;
    missing["stage_windows"] = json!([]);
    assert!(compose(&serde_json::to_vec(&missing)?, &prior, &operation, &request["expected_identity"], PolicyToolStateModeV1::Continue).is_err());
    let restore: Value = serde_json::from_slice(RESTORE)?;
    missing = serde_json::from_slice(&projection(&restore)?)?;
    missing["stage_windows"].as_array_mut().ok_or("original windows")?.reverse();
    assert!(compose(&serde_json::to_vec(&missing)?, &codec::canonical_line(&restore["prior_artifact"])?,
        &operation, &restore["expected_identity"], PolicyToolStateModeV1::Restore).is_err());
    Ok(())
}

#[test]
fn distinct_bytes_under_one_source_id_are_preserved_for_child_quarantine() -> Result<()> {
    let request: Value = serde_json::from_slice(CONTINUE)?;
    let mut input: Value = serde_json::from_slice(&projection(&request)?)?;
    let mut changed: Value = serde_json::from_str(codec::text(&input["sources"][0]["body_utf8"])?)?;
    changed["request"]["request_id"] = json!("authored_variant");
    let raw = codec::canonical_line(&changed)?;
    input["sources"].as_array_mut().ok_or("source set")?.push(json!({"body_utf8":std::str::from_utf8(&raw)?,"body_sha256":Digest32::of_bytes(&raw).to_string()}));
    let bytes = compose(&serde_json::to_vec(&input)?, &codec::canonical_line(&request["prior_artifact"])?,
        &StableId::new("authored_conflict_boundary")?, &request["expected_identity"], PolicyToolStateModeV1::Continue)?;
    let actual: Value = serde_json::from_slice(&bytes)?;
    assert_eq!(actual["sources"], input["sources"]);
    assert_eq!(actual["sources"].as_array().ok_or("sources")?.len(), 15);
    Ok(())
}

#[test]
fn opaque_identity_binds_actual_source_runtime_and_executable_before_scope() -> Result<()> {
    use crate::EventMemoryProcessConfigV1;
    use std::path::PathBuf;
    let request: Value = serde_json::from_slice(MIGRATE)?;
    let identity = &request["expected_identity"];
    let config = PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:PathBuf::from("/qualification-only/no-execution/python"),
        python_sha256:codec::text(&identity["runtime"]["executable_sha256"])?.parse()?,
        project_root:PathBuf::from("/qualification-only/no-execution/project"),
        source_pins:identity["project_module_sha256"].as_object().ok_or("pins")?.iter()
            .map(|(key, value)| Ok((PathBuf::from(key), codec::text(value)?.parse()?))).collect::<Result<_>>()?,
        runtime_sha256:Digest32::of_bytes(&codec::canonical(&identity["runtime"])?),
        maximum_elapsed:std::time::Duration::from_secs(2),
    })?;
    let parsed = codec::PolicyToolStateIdentityV1::from_process(&config, identity.clone())?;
    assert_eq!(parsed.value(), identity);
    assert!(parsed.parameter_scope().starts_with("tool-state:"));
    for pointer in ["/runtime/executable_sha256", "/project_module_sha256/stage_child.py"] {
        let mut changed = identity.clone();
        *changed.pointer_mut(pointer).ok_or("identity slot")? = json!("f".repeat(64));
        assert!(codec::PolicyToolStateIdentityV1::from_process(&config, changed).is_err());
    }
    Ok(())
}
