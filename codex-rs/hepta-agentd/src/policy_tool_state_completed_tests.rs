//! Read-only validation of all three original cold-process result pairs.
//! These data tests do not fabricate a native capture, current grant or lease.
use super::*;
use pretty_assertions::assert_eq;

const MIGRATE: (&[u8], &[u8]) = (
    include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"),
    include_bytes!("../tests/fixtures/policy_tool_state_process/response-migrate-v1.json"));
const CONTINUE: (&[u8], &[u8]) = (
    include_bytes!("../tests/fixtures/policy_tool_state_process/request-continue-v1.json"),
    include_bytes!("../tests/fixtures/policy_tool_state_process/response-continue-v1.json"));
const RESTORE: (&[u8], &[u8]) = (
    include_bytes!("../tests/fixtures/policy_tool_state_process/request-restore-v1.json"),
    include_bytes!("../tests/fixtures/policy_tool_state_process/response-restore-v1.json"));

#[test]
fn three_original_pairs_bind_complete_artifacts_and_exact_prior_restore() -> Result<()> {
    let first = result_data(MIGRATE.0, MIGRATE.1)?;
    let second = result_data(CONTINUE.0, CONTINUE.1)?;
    let third = result_data(RESTORE.0, RESTORE.1)?;
    assert_eq!(first.artifact_digest().to_string(), "d6c66ee70e582a0cdaaf50f22539571d5843c13dcfce9d918da63037a2e04b13");
    assert_eq!(second.artifact(), third.artifact());
    assert_eq!(third.artifact_digest().to_string(), "f16c44fec0c5e3e29f904ed36f866059b0824e384dcab36b48d087082bf35cae");
    assert_eq!(third.request_digest(), Digest32::of_bytes(RESTORE.0));
    assert!(result_data(CONTINUE.0, MIGRATE.1).is_err());
    Ok(())
}

#[test]
fn changed_execution_claims_read_denominators_costs_or_authority_are_rejected() -> Result<()> {
    let original: Value = serde_json::from_slice(CONTINUE.1)?;
    for (field, value) in [
        ("request_sha256", json!("f".repeat(64))), ("prior_artifact_sha256", json!("f".repeat(64))),
        ("request_bytes", json!(0)), ("prior_source_copies", json!(0)), ("prior_window_records", json!(0)),
        ("checkpoint_recomputations", json!(1)), ("arithmetic_function_evaluations", json!(0)),
        ("enumeration_nodes", json!(0)), ("source_set_changed", json!(false)), ("window_set_changed", json!(false)),
        ("native_authority", json!(true)), ("qualified_risk", json!(0)), ("independent_science_n", json!(14)),
        ("additional_tool_calls", json!(1)), ("neural_forwards", json!(1)), ("adoption_status", json!("ADOPT")),
        ("wall_seconds", json!(-1)), ("cost_scope", json!("whole process including imports")),
        ("source_authorization", json!("self-certified native Dataset")), ("status", json!("FAILED")),
    ] {
        let mut changed = original.clone(); changed[field] = value;
        assert!(result_data(CONTINUE.0, &serde_json::to_vec(&changed)?).is_err(), "{field}");
    }
    for field in ["actual_source_read_manifest", "actual_window_read_manifest"] {
        let mut changed = original.clone();
        changed[field].as_array_mut().ok_or("original manifest")?.remove(0);
        assert!(result_data(CONTINUE.0, &serde_json::to_vec(&changed)?).is_err(), "{field}");
    }
    let mut reordered = original;
    reordered["actual_source_read_manifest"].as_array_mut().ok_or("original manifest")?.swap(0, 1);
    assert!(result_data(CONTINUE.0, &serde_json::to_vec(&reordered)?).is_err());
    Ok(())
}

#[test]
fn rehashing_shortened_output_does_not_replace_complete_request_source_state() -> Result<()> {
    let mut changed: Value = serde_json::from_slice(RESTORE.1)?;
    changed["artifact"]["checkpoint"]["sources"].as_array_mut().ok_or("complete originals")?.remove(0);
    let raw = codec::canonical_line(&changed["artifact"])?;
    changed["artifact_sha256"] = json!(Digest32::of_bytes(&raw).to_string());
    changed["artifact_bytes"] = json!(raw.len());
    assert!(result_data(RESTORE.0, &serde_json::to_vec(&changed)?).is_err());
    let mut request: Value = serde_json::from_slice(RESTORE.0)?;
    request["prior_artifact"]["checkpoint"]["derived"]["native_authority"] = json!(true);
    assert!(result_data(&codec::canonical_line(&request)?, RESTORE.1).is_err());
    Ok(())
}
