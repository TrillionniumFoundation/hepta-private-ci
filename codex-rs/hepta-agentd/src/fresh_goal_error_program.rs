//! Content decoding only. Original Observer/ledger and current source rights
//! are separate mandatory checks; a self-consistent file grants none of them.
use super::*;
use crate::RegisteredSoftwareActionRequestV1;
use crate::cell_semantic_wire::{public_canonical_bytes, require_digest};
use crate::registered_software_result::TerminalReceipt;
use serde_json::Value;

pub(super) struct Program {
    pub request: RegisteredSoftwareActionRequestV1,
    pub request_digest: Digest32,
    pub goal_error: bool,
    pub operation: Digest32,
    pub completed_ms: u64,
    pub plan: Digest32,
}

pub(super) fn decode(bytes: &[u8]) -> Result<Program> {
    if bytes.len()>1024*1024 { return Err("bounded original program source required".into()); }
    let mut tail=bytes.strip_prefix(b"hepta.agentd.independently-verified-registered-program-observation.v1")
        .ok_or("new readout requires the explicit independent software producer" )?;
    let mut parts=Vec::new();
    for _ in 0..6 {
        let size=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("original program frame absent")?.try_into()?))?;
        tail=&tail[8..];
        parts.push(tail.get(..size).ok_or("original program frame incomplete")?);
        tail=&tail[size..];
    }
    if tail.len()!=64 { return Err("original plan and workload tail required".into()); }
    let plan=Digest32::from_array(tail[..32].try_into()?);
    let workload=Digest32::from_array(tail[32..].try_into()?);
    if plan.is_zero() || workload.is_zero() { return Err("original program plan or workload missing".into()); }
    let request:RegisteredSoftwareActionRequestV1=serde_json::from_slice(parts[0])?;
    let descriptor=serde_json::to_value(&request)?;
    let request_digest=Digest32::of_bytes(parts[0]);
    if request.schema!="hepta.registered-software-action.v1" || public_canonical_bytes(&descriptor)?!=parts[0]
        || request.candidate_id!="program.left" || [&request.run_id,&request.action_id,&request.episode_id].iter()
            .any(|value|!crate::cell_semantic_wire::identifier(value)) {
        return Err("original fixed-collection software action differs".into());
    }
    require_digest(&request.public_evidence_sha256)?;
    require_digest(&request.policy_receipt_sha256)?;
    let terminal:TerminalReceipt=serde_json::from_slice(parts[1])?;
    if terminal.schema!="hepta.agentd.registered-program-terminal.v1" || terminal.exit_code!=Some(0)
        || terminal.interrupted || terminal.elapsed_nanos==0 || terminal.completed_unix_ms==0
        || terminal.request_digest!=request_digest.to_string() || terminal.stdout_digest!=Digest32::of_bytes(parts[2]).to_string()
        || terminal.stderr_digest!=Digest32::of_bytes(parts[3]).to_string() || terminal.witness_digest!=Digest32::of_bytes(parts[4]).to_string()
        || terminal.grant_digest!=Digest32::of_bytes(parts[5]).to_string() {
        return Err("complete original program terminal and retained effect evidence required".into());
    }
    let result:Value=serde_json::from_slice(parts[2])?;
    for name in ["run_id","action_id","episode_id","candidate_id","public_evidence_sha256","policy_receipt_sha256"] {
        if result[name]!=descriptor[name] { return Err("original executable program identity differs".into()); }
    }
    let outcome=&result["outcome"];
    let goal_error=outcome["goal_error"].as_bool().ok_or("UNKNOWN or absent observation has no binary training target")?;
    if result["schema"]!="hepta.registered-software-action-result.v1" || result["status"]!="COMPLETED"
        || result["request_sha256"]!=request_digest.to_string() || result["workload_sha256"]!=workload.to_string()
        || result["child_attempts"]!=1 || result["completed_observations"]!=1
        || result["wall_ns"].as_u64().is_none_or(|v|v==0) || result["verdict"]!=if goal_error {"FAIL"} else {"PASS"}
        || outcome["schema"]!="hepta.software-outcome.v1" || outcome["task_id"]!=request.public_evidence_sha256
        || outcome["evidence_sha256"]!=request.public_evidence_sha256
        || outcome["checked_cases"].as_u64().is_none_or(|v|v==0 || v>128)
        || outcome["returncode"].as_i64().is_none() || (!goal_error && outcome["returncode"]!=0)
        || outcome["wall_ns"].as_u64().is_none_or(|v|v==0) {
        return Err("actual finite-suite selected-program failure target differs".into());
    }
    for name in ["tests_sha256","expected_sha256"] { require_digest(outcome[name].as_str().ok_or("original test evidence absent")?)?; }
    let operation=require_digest(outcome["operation_id"].as_str().ok_or("original program operation absent")?)?;
    Ok(Program {request,request_digest,goal_error,operation,completed_ms:terminal.completed_unix_ms,plan})
}

#[cfg(test)]
#[path="fresh_goal_error_program_tests.rs"]
mod tests;
