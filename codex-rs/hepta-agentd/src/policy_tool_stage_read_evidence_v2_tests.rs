use super::*;
use pretty_assertions::assert_eq;

const PUBLIC: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json");
const AUDIT: &[u8] = include_bytes!("../tests/fixtures/policy_tool_exposure_v2/historical-stage-window-originals.json");
const PLAN: &str = "afc1b8b40af4902945938fc8b851f4f10622ea8b638a5913f4a54b7aee7a7f21";

fn capsule() -> Value { serde_json::from_slice(AUDIT).expect("existing original-byte capsule") }
fn bytes(value: &Value) -> Vec<u8> { let mut result=canonical(value).expect("test canonical data"); result.push(b'\n'); result }
fn values(start: usize) -> [Value; 3] {
    let all: Value=serde_json::from_slice(PUBLIC).expect("actual14 capsule");
    std::array::from_fn(|i|serde_json::from_str(all["entries"][start+i]["body_utf8"].as_str().expect("original public")).expect("public JSON"))
}
fn sources(values: &[Value; 3]) -> [PolicyEligibleToolExposureV2; 3] {
    std::array::from_fn(|i|{ let b=bytes(&values[i]); PolicyEligibleToolExposureV2::from_original_bytes(&b,Digest32::of_bytes(&b)).expect("valid public syntax") })
}
fn originals(start: usize) -> [Vec<u8>; 3] {
    let all=capsule();std::array::from_fn(|i|all["loop_attempts"][start+i]["utf8"].as_str().expect("complete original attempt").as_bytes().to_vec())
}
fn input<'a>(sources: &'a [PolicyEligibleToolExposureV2; 3], attempts: &'a [Vec<u8>; 3]) -> PolicyToolStageReadInputsV2<'a> {
    PolicyToolStageReadInputsV2 { sources:[&sources[0],&sources[1],&sources[2]], attempts:[&attempts[0],&attempts[1],&attempts[2]],
        attempt_sha256:std::array::from_fn(|i|Digest32::of_bytes(&attempts[i])),expected_plan_sha256:PLAN.parse().expect("original plan SHA") }
}

#[test]
fn two_actual_windows_keep_all_original_bytes_and_only_two_conditional_function_relations() -> Result<()> {
    assert_eq!(Digest32::of_bytes(AUDIT).to_string(),"95c26bb0e64e9482cb2a8ae36965043c058c50a2db27df1def781aa8e4fbb98a");
    let all=capsule();
    for group in ["loop_attempts","old23_attempts","old23_response_examples"] {
        for entry in all[group].as_array().ok_or("original group absent")? {
            let raw=entry["utf8"].as_str().ok_or("original bytes absent")?.as_bytes();
            assert_eq!(Digest32::of_bytes(raw).to_string(),entry["sha256"].as_str().ok_or("original pin absent")?);
        }
    }
    let mut observed=Vec::new();
    for (public_index,attempt_index) in [(4,0),(9,3)] {
        let s=sources(&values(public_index));let a=originals(attempt_index);
        let evidence=PolicyToolStageReadEvidenceV2::from_historical_originals(input(&s,&a))?;
        assert_eq!(evidence.original_attempt_bytes_for_owner_audit(),&a);
        let original_public: [Vec<u8>; 3]=std::array::from_fn(|i|s[i].original_bytes().to_vec());
        assert_eq!(evidence.original_public_bytes(),&original_public);
        let fact=evidence.fact();
        observed.push((fact.token().to_owned(),fact.input(),fact.staged_value(),fact.version(),fact.before_stage_revision(),fact.after_stage_revision()));
    }
    assert_eq!(observed,vec![("k2".to_owned(),13,26,0,0,1),("k0".to_owned(),26,27,1,2,3)]);
    Ok(())
}

#[test]
fn all_old23_original_attempts_without_public_ids_or_read_intents_are_rejected_without_backfill() -> Result<()> {
    let all=capsule();let s=sources(&values(4));let old_plan=all["old23_plan_sha256"].as_str().ok_or("old plan")?.parse()?;
    let original=all["old23_attempts"].as_array().ok_or("old originals")?;
    assert_eq!(original.len(),23);
    for entry in original {
        let raw=entry["utf8"].as_str().ok_or("old raw")?.as_bytes();
        let value: Value=serde_json::from_slice(raw)?;
        assert!(value.get("read_intent").is_none());assert!(value.get("public_ids").is_none());
        assert!(attempt(raw,Digest32::of_bytes(raw),old_plan,&s[0]).is_err());
    }
    Ok(())
}

#[test]
fn actual_old_competing_and_aba_successor_counters_cannot_confirm_the_first_stage() -> Result<()> {
    let all=capsule();let examples=all["old23_response_examples"].as_array().ok_or("old response examples")?;
    let mut seen=Vec::new();
    for entry in examples {
        let old: Value=serde_json::from_str(entry["utf8"].as_str().ok_or("old complete response")?)?;
        let mut candidate=values(4);
        if old["index"]==19 { candidate[0]["observation"]["resolution"]=old["response"]["resolution"].clone(); }
        else { candidate[2]["observation"]["outcome"]=old["response"]["receipt"]["outcome"].clone(); }
        // Explicit boundary mutation, not a newly admitted historical source.
        let s=sources(&candidate);
        assert!(relation([&s[0],&s[1],&s[2]]).is_err());
        seen.push(old["index"].as_u64().ok_or("old index")?);
    }
    seen.sort();assert_eq!(seen,vec![6,9,19]);Ok(())
}

#[test]
fn rehashed_attempts_cannot_change_intent_scope_window_source_or_private_world() {
    let s=sources(&values(4));
    for kind in ["intent","source","index","world","raw","plan"] {
        let mut a=originals(0);let mut changed:Value=serde_json::from_slice(&a[2]).unwrap();
        match kind {
            "intent"=>changed["read_intent"]["request_id"]=serde_json::json!("different_read"),
            "source"=>changed["public_ids"]["source_id"]=serde_json::json!("0".repeat(64)),
            "index"=>changed["index"]=serde_json::json!(9),
            "plan"=>changed["plan_sha256"]=serde_json::json!("0".repeat(64)),
            "world"|"raw"=> {
                let mut request:Value=serde_json::from_str(changed["raw_request_utf8"].as_str().unwrap()).unwrap();
                if kind=="world" { request["environment_commitment"]=serde_json::json!("1".repeat(64)); }
                else { request["arguments"]["object_key"]=serde_json::json!("other_object"); }
                let raw=bytes(&request);changed["raw_request_utf8"]=serde_json::json!(String::from_utf8(raw.clone()).unwrap());
                changed["raw_request_sha256"]=serde_json::json!(Digest32::of_bytes(&raw).to_string());
            }
            _=>unreachable!("declared boundary case"),
        }
        a[2]=bytes(&changed);assert!(PolicyToolStageReadEvidenceV2::from_historical_originals(input(&s,&a)).is_err());
    }
    let a=originals(0);let mut wrong=input(&s,&a);wrong.attempt_sha256[0]=Digest32::of_bytes(b"wrong bytes");
    assert!(PolicyToolStageReadEvidenceV2::from_historical_originals(wrong).is_err());
}

#[test]
fn both_cas_counters_value_and_same_episode_are_required_even_with_valid_public_syntax() {
    for kind in ["version","revision","ack","input","episode","identity","token"] {
        let mut v=values(4);
        match kind {
            "version"=>v[1]["request"]["arguments"]["expected_version"]=serde_json::json!(1),
            "revision"=>v[1]["request"]["arguments"]["expected_stage_revision"]=serde_json::json!(1),
            "ack"=>v[1]["observation"]["outcome"]["stage_revision"]=serde_json::json!(2),
            "input"=>v[2]["observation"]["outcome"]["value"]=serde_json::json!(14),
            "episode"=>v[2]["episode_id"]=serde_json::json!("1".repeat(64)),
            "identity"=>v[2]["source_id"]=v[0]["source_id"].clone(),
            "token"=>v[1]["request"]["arguments"]["token"]=serde_json::json!("outside_context"),
            _=>unreachable!("declared boundary case"),
        }
        let s=sources(&v);assert!(relation([&s[0],&s[1],&s[2]]).is_err());
    }
}

#[test]
fn staged_zero_is_a_value_and_pending_initial_stage_or_ack_only_is_not_a_window() -> Result<()> {
    let mut v=values(4);v[0]["observation"]["outcome"]["value"]=serde_json::json!(0);
    v[2]["observation"]["outcome"]["value"]=serde_json::json!(0);v[2]["observation"]["outcome"]["staged_value"]=serde_json::json!(0);
    let s=sources(&v);let a=originals(0);
    assert_eq!(PolicyToolStageReadEvidenceV2::from_historical_originals(input(&s,&a))?.fact().staged_value(),0);
    v[0]["observation"]["outcome"]["staged_value"]=serde_json::json!(0);v[0]["observation"]["outcome"]["staged_base"]=serde_json::json!(0);
    let s=sources(&v);assert!(relation([&s[0],&s[1],&s[2]]).is_err());
    let s=sources(&values(4));assert!(relation([&s[0],&s[1],&s[1]]).is_err());Ok(())
}

#[test]
fn observed_value_is_not_selected_by_goal_or_prior_and_unknown_cannot_replace_an_ack() -> Result<()> {
    let mut v=values(4);v[2]["observation"]["outcome"]["staged_value"]=serde_json::json!(999);
    let s=sources(&v);let a=originals(0);
    assert_eq!(PolicyToolStageReadEvidenceV2::from_historical_originals(input(&s,&a))?.fact().staged_value(),999);
    v[1]["observation"]=serde_json::json!({"resolution":"unresolved","outcome":{"status":"UNKNOWN","reason":"missing_response"}});
    let s=sources(&v);assert!(relation([&s[0],&s[1],&s[2]]).is_err());Ok(())
}
