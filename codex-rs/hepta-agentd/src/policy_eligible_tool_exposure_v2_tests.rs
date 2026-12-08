use super::*;
use pretty_assertions::assert_eq;

const ORIGINALS: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json");

fn entries() -> Vec<Value> {
    serde_json::from_slice::<Value>(ORIGINALS).expect("original capsule")["entries"].as_array().expect("entries").clone()
}
fn value(index: usize) -> Value {
    serde_json::from_str(entries()[index]["body_utf8"].as_str().expect("complete body")).expect("public JSON")
}
fn encode(value: &Value) -> Vec<u8> {
    let mut bytes = canonical(value).unwrap_or_else(|_| serde_json::to_vec(value).expect("invalid-type fixture JSON"));
    bytes.push(b'\n'); bytes
}
fn parse(bytes: &[u8]) -> Result<PolicyEligibleToolExposureV2> {
    PolicyEligibleToolExposureV2::from_original_bytes(bytes, Digest32::of_bytes(bytes))
}

#[test]
fn every_actual_historical_body_keeps_bytes_and_typed_observation_without_goal_labels() -> Result<()> {
    assert_eq!(Digest32::of_bytes(ORIGINALS).to_string(), "3441e4771820f3eb1174d2ae0e3c1631840f28d870566f64783a08996e084e88");
    let mut counts = [0; 5];
    for entry in entries() {
        let bytes = entry["body_utf8"].as_str().ok_or("body absent")?.as_bytes();
        let exposure = PolicyEligibleToolExposureV2::from_original_bytes(bytes, entry["body_sha256"].as_str().ok_or("pin absent")?.parse()?)?;
        assert_eq!(exposure.original_bytes(), bytes);
        assert_eq!(exposure.resolution(), PolicyToolResolutionV2::New);
        let index = match exposure.operation() {
            PolicyToolOperationV2::Probe { .. } => 0, PolicyToolOperationV2::Read { .. } => 1,
            PolicyToolOperationV2::Stage { .. } => 2, PolicyToolOperationV2::Commit { .. } => 3,
            PolicyToolOperationV2::Discard { .. } => 4,
        };
        counts[index] += 1;
    }
    assert_eq!(counts, [4, 6, 2, 2, 0]);
    assert_eq!(parse(&encode(&value(13)))?.observation(), &PolicyToolObservationV2::Read {
        value: 27, version: 2, stage_revision: 4, staged_value: None, staged_base: None });
    Ok(())
}

#[test]
fn private_fields_goals_and_older_profiles_do_not_enter_public_source() {
    for key in ["environment_commitment", "native_authority", "goal", "calibration", "owner_mapping"] {
        let mut changed = value(0); changed[key] = serde_json::json!("forbidden");
        assert!(parse(&encode(&changed)).is_err());
    }
    let mut changed = value(0); changed["schema"] = serde_json::json!("hepta.policy-eligible-tool-exposure.v1");
    assert!(parse(&encode(&changed)).is_err());
    changed = value(0); changed["context"]["tokens"][0] = serde_json::json!("k1");
    assert!(parse(&encode(&changed)).is_err());
}

#[test]
fn exact_counters_optional_zero_and_all_required_stage_fields_are_retained() -> Result<()> {
    for bad in [serde_json::json!(true), serde_json::json!(1.0), serde_json::json!(-1), serde_json::json!(i64::MAX as u64 + 1)] {
        let mut changed = value(4); changed["observation"]["outcome"]["stage_revision"] = bad;
        assert!(parse(&encode(&changed)).is_err());
    }
    let mut changed = value(6); changed["observation"]["outcome"]["staged_value"] = serde_json::json!(0);
    assert!(matches!(parse(&encode(&changed))?.observation(), PolicyToolObservationV2::Read { staged_value: Some(0), staged_base: Some(0), .. }));
    changed["observation"]["outcome"]["staged_base"] = Value::Null;
    assert!(parse(&encode(&changed)).is_err());
    changed = value(5); changed["request"]["arguments"].as_object_mut().unwrap().remove("expected_stage_revision");
    assert!(parse(&encode(&changed)).is_err());
    changed = value(4); changed["observation"]["outcome"].as_object_mut().unwrap().remove("stage_revision");
    assert!(parse(&encode(&changed)).is_err());
    Ok(())
}

#[test]
fn wrong_scope_and_unresolved_remain_typed_exposure_not_functional_or_goal_credit() -> Result<()> {
    let mut changed = value(0); changed["request"]["revision"] = serde_json::json!("other");
    changed["observation"] = serde_json::json!({"resolution":"scope_rejected","outcome":{"status":"REJECTED","reason":"environment_identity_mismatch"}});
    let rejected = parse(&encode(&changed))?;
    assert_eq!(rejected.resolution(), PolicyToolResolutionV2::ScopeRejected);
    assert_eq!(rejected.request_scope().1, "other");
    changed["observation"]["resolution"] = serde_json::json!("new");
    assert!(parse(&encode(&changed)).is_err());
    changed = value(0);
    changed["observation"] = serde_json::json!({"resolution":"unresolved","outcome":{"status":"UNKNOWN","reason":"missing_response"}});
    assert_eq!(parse(&encode(&changed))?.observation(), &PolicyToolObservationV2::Unknown { reason: "missing_response".into() });
    changed["observation"]["outcome"]["status"] = serde_json::json!("OBSERVED");
    assert!(parse(&encode(&changed)).is_err());
    Ok(())
}

#[test]
fn old_replay_retains_its_resolution_and_self_rehashed_noncanonical_bytes_are_refused() -> Result<()> {
    let mut changed = value(0); changed["observation"]["resolution"] = serde_json::json!("replayed");
    assert_eq!(parse(&encode(&changed))?.resolution(), PolicyToolResolutionV2::Replayed);
    let bytes = encode(&value(0));
    assert!(PolicyEligibleToolExposureV2::from_original_bytes(&bytes, Digest32::of_bytes(b"other")).is_err());
    let mut spaced = bytes.clone(); spaced.insert(spaced.len()-1, b' ');
    assert!(parse(&spaced).is_err());
    let duplicated = [b"{\"schema\":\"hepta.policy-eligible-tool-exposure.v2\",".as_slice(), &bytes[1..]].concat();
    assert!(parse(&duplicated).is_err());
    assert!(parse(&bytes[..bytes.len()-1]).is_err());
    Ok(())
}
