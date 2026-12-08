//! Exact archived bytes are descriptive fixtures, not new process executions.
use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

const REQUEST: &[u8] = include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json");
const CURRENT: &[u8] = include_bytes!("../tests/fixtures/policy_tool_state_process/artifact-worker-02.json");

#[test]
fn original_full_legacy_and_current_state_survive_exact_codec() -> Result<()> {
    let request: Value = serde_json::from_slice(REQUEST)?;
    let expected = &request["expected_identity"];
    let prior = canonical_line(&request["prior_artifact"])?;
    let legacy = artifact(&prior, expected, LEGACY)?;
    let current = artifact(CURRENT, expected, STATE)?;
    assert_eq!(canonical_line(&legacy)?, prior);
    assert_eq!(canonical_line(&current)?, CURRENT);
    assert_eq!(Digest32::of_bytes(CURRENT).to_string(), "f16c44fec0c5e3e29f904ed36f866059b0824e384dcab36b48d087082bf35cae");
    assert!(artifact(&prior, expected, STATE).is_err());
    assert!(artifact(CURRENT, expected, LEGACY).is_err());
    Ok(())
}

#[test]
fn nested_private_fields_and_rebound_public_support_cannot_enter_prior() -> Result<()> {
    let request: Value = serde_json::from_slice(REQUEST)?;
    let expected = &request["expected_identity"];
    let original: Value = serde_json::from_slice(CURRENT)?;
    for pointer in ["", "/checkpoint", "/checkpoint/derived", "/checkpoint/derived/contexts/0",
        "/checkpoint/derived/contexts/0/context", "/checkpoint/derived/contexts/0/support/0",
        "/checkpoint/stage_windows/0"] {
        let mut value = original.clone();
        value.pointer_mut(pointer).ok_or("original public object")?.as_object_mut().ok_or("object")?.insert("private_owner".into(), json!("must not reach child"));
        assert!(artifact(&canonical_line(&value)?, expected, STATE).is_err(), "{pointer}");
    }
    for (pointer, replacement) in [
        ("/checkpoint/derived/native_authority", json!(true)),
        ("/checkpoint/derived/qualified_risk", json!(0)),
        ("/checkpoint/derived/contexts/0/possibilities/k0", json!(["private_mapping"])),
        ("/checkpoint/derived/contexts/0/support/0/input", json!(999)),
        ("/checkpoint/derived/contexts/0/support/0/actual_value", json!(999)),
        ("/checkpoint/derived/contexts/0/support/0/request_id", json!("unobserved-request")),
        ("/checkpoint/derived/contexts/0/support/4/window_public_body_sha256/0", json!("f".repeat(64))),
    ] {
        let mut value = original.clone();
        *value.pointer_mut(pointer).ok_or("original summary slot")? = replacement;
        assert!(artifact(&canonical_line(&value)?, expected, STATE).is_err(), "{pointer}");
    }
    Ok(())
}

#[test]
fn complete_sources_cannot_be_replaced_by_digest_order_or_duplicate_keys() -> Result<()> {
    let request: Value = serde_json::from_slice(REQUEST)?;
    let expected = &request["expected_identity"];
    let original: Value = serde_json::from_slice(CURRENT)?;
    let mut shortened = original.clone();
    shortened["checkpoint"]["sources"].as_array_mut().ok_or("sources")?.remove(0);
    assert!(artifact(&canonical_line(&shortened)?, expected, STATE).is_err());
    let mut reordered = original.clone();
    reordered["checkpoint"]["sources"].as_array_mut().ok_or("sources")?.swap(0, 1);
    assert!(artifact(&canonical_line(&reordered)?, expected, STATE).is_err());
    let mut identity = expected.clone();
    identity["runtime"]["private_configuration"] = json!("hidden");
    assert!(artifact(CURRENT, &identity, STATE).is_err());
    let raw = std::str::from_utf8(CURRENT)?.replacen("\"adoption_status\":\"NO_ADOPTION\"", "\"adoption_status\":\"NO_ADOPTION\",\"adoption_status\":\"NO_ADOPTION\"", 1);
    assert!(artifact(raw.as_bytes(), expected, STATE).is_err());
    let mut newline = CURRENT.to_vec(); newline.pop();
    assert!(artifact(&newline, expected, STATE).is_err());
    Ok(())
}

#[test]
fn summary_codec_is_not_an_independent_recomputation_or_semantic_proof() -> Result<()> {
    let request: Value = serde_json::from_slice(REQUEST)?;
    let mut authored: Value = serde_json::from_slice(CURRENT)?;
    // A registered nonnegative statistic can pass this data-shape layer. The
    // actual fixed child must reject its mismatch by full checkpoint recompute.
    authored["checkpoint"]["derived"]["enumeration_nodes"] = json!(999);
    artifact(&canonical_line(&authored)?, &request["expected_identity"], STATE)?;
    assert_eq!(canonical(&json!(["\u{7f}", true, -1, null]))?, br#"["\u007f",true,-1,null]"#);
    assert!(canonical(&json!(0.5)).is_err());
    Ok(())
}
