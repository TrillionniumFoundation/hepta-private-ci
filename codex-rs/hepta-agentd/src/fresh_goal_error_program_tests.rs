//! Authored content fixture only: no program, signature or native permission.
use super::*;

fn source(status:&str,goal_error:Value,returncode:i64) -> Result<Vec<u8>> {
    let d=Digest32::of_bytes(b"artificial complete program material").to_string();
    let request=RegisteredSoftwareActionRequestV1 {schema:"hepta.registered-software-action.v1".into(),run_id:"unit-fresh".into(),
        action_id:"unit-action".into(),episode_id:"unit-episode".into(),candidate_id:"program.left".into(),public_evidence_sha256:d.clone(),policy_receipt_sha256:d.clone()};
    let descriptor=serde_json::to_value(&request)?;
    let request=public_canonical_bytes(&descriptor)?;
    let workload=Digest32::of_bytes(b"unit workload");
    let mut result=descriptor;
    for (key,value) in serde_json::json!({"schema":"hepta.registered-software-action-result.v1","status":status,
        "request_sha256":Digest32::of_bytes(&request).to_string(),"workload_sha256":workload.to_string(),"child_attempts":1,
        "completed_observations":1,"wall_ns":1,"verdict":if goal_error==Value::Bool(false) {"PASS"} else {"FAIL"},"outcome":{"schema":"hepta.software-outcome.v1",
        "goal_error":goal_error,"task_id":d,"evidence_sha256":d,"checked_cases":1,"returncode":returncode,"wall_ns":1,
        "tests_sha256":d,"expected_sha256":d,"operation_id":d}}).as_object().ok_or("fixture object")? { result[key]=value.clone(); }
    let stdout=serde_json::to_vec(&result)?;
    let opaque=b"authored fixture; not an effect permission".to_vec();
    let terminal=serde_json::to_vec(&TerminalReceipt {schema:"hepta.agentd.registered-program-terminal.v1".into(),
        request_digest:Digest32::of_bytes(&request).to_string(),stdout_digest:Digest32::of_bytes(&stdout).to_string(),
        stderr_digest:Digest32::of_bytes(&opaque).to_string(),witness_digest:Digest32::of_bytes(&opaque).to_string(),
        grant_digest:Digest32::of_bytes(&opaque).to_string(),exit_code:Some(0),elapsed_nanos:1,completed_unix_ms:1,interrupted:false})?;
    let mut bytes=b"hepta.agentd.independently-verified-registered-program-observation.v1".to_vec();
    for part in [&request,&terminal,&stdout,&opaque,&opaque,&opaque] { bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());bytes.extend_from_slice(part); }
    bytes.extend_from_slice(Digest32::of_bytes(b"unit plan").as_array());bytes.extend_from_slice(workload.as_array());Ok(bytes)
}

#[test]
fn unknown_and_absent_targets_or_wrong_profile_never_become_training_rows() -> Result<()> {
    let good=source("COMPLETED",Value::Bool(true),0)?;
    assert!(decode(&good)?.goal_error);
    assert!(!decode(&source("COMPLETED",Value::Bool(false),0)?)?.goal_error);
    assert!(decode(&source("COMPLETED",Value::Bool(false),1)?).is_err());
    assert!(decode(&source("UNKNOWN",Value::Bool(true),0)?).is_err());
    assert!(decode(&source("COMPLETED",Value::Null,0)?).is_err());
    let mut truncated=good.clone();truncated.pop();assert!(decode(&truncated).is_err());
    let mut corrupt=good.clone();corrupt[0]=0;assert!(decode(&corrupt).is_err());
    let mut wrong_workload=good;let last=wrong_workload.len()-1;wrong_workload[last]^=1;
    assert!(decode(&wrong_workload).is_err());
    Ok(())
}
