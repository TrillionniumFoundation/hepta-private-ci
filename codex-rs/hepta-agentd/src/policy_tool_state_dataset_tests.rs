use super::*;
use crate::PolicyToolStageReadInputsV2;
use pretty_assertions::assert_eq;

const PUBLIC: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json");
const AUDIT: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/historical-stage-window-originals.json");

fn originals() -> Result<(Vec<Vec<u8>>, Vec<PolicyToolStageReadEvidenceV2>)> {
    let public: Value = serde_json::from_slice(PUBLIC)?;
    let audit: Value = serde_json::from_slice(AUDIT)?;
    let rows = public["entries"].as_array().ok_or("original capsule")?.iter()
        .map(|entry| entry["body_utf8"].as_str().map(|s| s.as_bytes().to_vec()).ok_or_else(|| "complete original body".into()))
        .collect::<Result<Vec<_>>>()?;
    let mut windows = Vec::new();
    for (public_index, attempt_index) in [(4, 0), (9, 3)] {
        let sources = rows[public_index..public_index+3].iter().map(|b|
            PolicyEligibleToolExposureV2::from_original_bytes(b, Digest32::of_bytes(b))).collect::<Result<Vec<_>>>()?;
        let attempts: [&[u8]; 3] = std::array::from_fn(|i| audit["loop_attempts"][attempt_index+i]["utf8"].as_str().unwrap().as_bytes());
        windows.push(PolicyToolStageReadEvidenceV2::from_historical_originals(PolicyToolStageReadInputsV2 {
            sources: [&sources[0], &sources[1], &sources[2]], attempts,
            attempt_sha256: attempts.map(Digest32::of_bytes),
            expected_plan_sha256: "afc1b8b40af4902945938fc8b851f4f10622ea8b638a5913f4a54b7aee7a7f21".parse()?,
        })?);
    }
    Ok((rows, windows))
}

#[test]
fn complete_fourteen_original_bodies_and_two_windows_remain_public_and_unchanged() -> Result<()> {
    let (rows, windows) = originals()?;
    let encoded = public_material(&rows, &windows.iter().collect::<Vec<_>>())?;
    let value: Value = serde_json::from_slice(&encoded)?;
    let actual = value["sources"].as_array().ok_or("source list")?.iter().map(|e|
        (e["body_sha256"].as_str().unwrap().to_owned(), e["body_utf8"].as_str().unwrap().as_bytes().to_vec())).collect::<BTreeMap<_, _>>();
    assert_eq!(actual, rows.iter().map(|b| (Digest32::of_bytes(b).to_string(), b.clone())).collect());
    assert_eq!(value["stage_windows"].as_array().unwrap().len(), 2);
    assert!(!std::str::from_utf8(&encoded)?.contains("environment_commitment"));
    assert!(!std::str::from_utf8(&encoded)?.contains("owner_attempts"));
    for window in windows {
        let private: Value = serde_json::from_slice(&window.original_attempt_bytes_for_owner_audit()[0])?;
        let request: Value = serde_json::from_str(private["raw_request_utf8"].as_str().unwrap())?;
        assert!(!std::str::from_utf8(&encoded)?.contains(request["environment_commitment"].as_str().unwrap()));
    }
    Ok(())
}

#[test]
fn missing_current_body_and_duplicate_window_do_not_enter_the_proposal() -> Result<()> {
    let (rows, windows) = originals()?;
    assert!(public_material(&rows[..4], &[&windows[0]]).is_err());
    assert!(public_material(&rows, &[&windows[0], &windows[0]]).is_err());
    Ok(())
}

#[test]
fn byte_identical_grants_deduplicate_but_conflicting_source_variants_remain() -> Result<()> {
    let (rows, _) = originals()?;
    let mut other: Value = serde_json::from_slice(&rows[0])?;
    other["observation"]["outcome"]["staged_value"] = json!(999);
    let changed = format!("{}\n", serde_json::to_string(&other)?).into_bytes();
    let value: Value = serde_json::from_slice(&public_material(&[rows[0].clone(), rows[0].clone(), changed.clone()], &[])?)?;
    let originals = value["sources"].as_array().unwrap().iter().map(|e| e["body_utf8"].as_str().unwrap().as_bytes().to_vec()).collect::<BTreeSet<_>>();
    assert_eq!(originals, BTreeSet::from([rows[0].clone(), changed]));
    Ok(())
}

#[test]
fn unknown_exposure_is_retained_and_private_extra_body_field_is_rejected() -> Result<()> {
    let (rows, _) = originals()?;
    let mut unknown: Value = serde_json::from_slice(&rows[0])?;
    unknown["observation"] = json!({"outcome":{"reason":"process_failure","status":"UNKNOWN"},"resolution":"unresolved"});
    let raw = format!("{}\n", serde_json::to_string(&unknown)?).into_bytes();
    let value: Value = serde_json::from_slice(&public_material(std::slice::from_ref(&raw), &[])?)?;
    assert_eq!(value["sources"][0]["body_utf8"], std::str::from_utf8(&raw)?);
    unknown["private_owner_config"] = json!("not policy-visible");
    let forbidden = format!("{}\n", serde_json::to_string(&unknown)?).into_bytes();
    assert!(public_material(&[forbidden], &[]).is_err());
    Ok(())
}
