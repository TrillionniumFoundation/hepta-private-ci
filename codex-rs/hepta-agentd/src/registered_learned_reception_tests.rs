//! Authored descriptive rows only: no fake native owner/source admission and
//! no feature/model/program/entropy execution in these content-join checks.
use super::*;
use codex_hepta_types::{StableId,ProbabilityQ32};
use pretty_assertions::assert_eq;
type Result<T>=SemanticPredictionResultV1<T>;

fn fixture() -> Result<(Vec<u8>,RegisteredSoftwareActionRequestV1,AuthenticatedDecisionRecordV2)> {
    let h=Digest32::of_bytes(b"authored content-join fixture only");let features=b"authored features, not an encoder return";
    let plan=serde_json::to_vec(&serde_json::json!({"schema":"hepta.frozen-readout.research-decision-plan.v1","run_id":"fixture-run","episode_id":"fixture-task"}))?;
    let masses=[1_u64<<30,3_u64<<30,0];let word=u32::MAX.to_le_bytes();let plan_digest=Digest32::of_bytes(&plan);
    let sample=serde_json::to_string(&serde_json::json!({"schema":"hepta.descriptive-readout-sample-interpretation.v2","supplied_bytes":word,
        "u32_le":u32::MAX,"complete_actions":["program.left","program.right","abstain"],"behavior_q32_masses":masses,
        "chosen_candidate":"program.right","behavior_probability_q32":masses[1]}))?;
    let choice=serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-readout.original-unqualified-behavior-choice.v1",
        "complete_plan_sha256":plan_digest.to_string(),"feature_source_sha256":Digest32::of_bytes(features).to_string(),"actual_OS_returned_word":word,
        "actual_entropy_words":1,"selection_qualified":false,"effect_authority":false,"sample_interpretation_utf8":sample}))?;
    let parts:[&[u8];6]=[&plan,b"authored entry",features,b"authored scope",b"authored scores",&choice];
    let mut raw=DOMAIN.to_vec();raw.extend_from_slice(&6_u64.to_le_bytes());
    for (name,value) in NAMES.into_iter().zip(parts) {for part in [name.as_bytes(),value] {raw.extend_from_slice(&(part.len() as u64).to_le_bytes());raw.extend_from_slice(part);}}
    let request=RegisteredSoftwareActionRequestV1 {schema:"hepta.registered-software-action.v1".into(),run_id:"fixture-run".into(),action_id:"fixture-action".into(),
        episode_id:"fixture-task".into(),candidate_id:"program.right".into(),public_evidence_sha256:h.to_string(),policy_receipt_sha256:h.to_string()};
    let support=Digest32::of_bytes(&serde_json::to_vec(&("hepta.learned-research-decision-support.v1",plan_digest.to_string(),Digest32::of_bytes(&raw).to_string(),h.to_string(),masses))?);
    let decision=AuthenticatedDecisionRecordV2 {record_id:StableId::new("fixture-action")?,episode_id:StableId::new("fixture-run")?,run_snapshot_digest:plan_digest,
        objective_digest:h,policy_digest:h,generator_id:StableId::new("fixture-generator")?,generator_controller_id:StableId::new("fixture-controller")?,
        generator_credential_chain_digest:h,generator_signing_key_digest:h,generator_scope_digest:h,generator_authority_epoch:1,
        candidate_ids:["abstain","program.left","program.right"].map(StableId::new).into_iter().collect::<std::result::Result<Vec<_>,_>>()?,
        selected_candidate_id:StableId::new("program.right")?,selected_propensity:ProbabilityQ32::from_raw(masses[1])?,candidate_completeness_digest:h,support_digest:support,authentication_digest:h};
    Ok((raw,request,decision))
}
#[test]
fn learned_reception_requires_original_full_support_mu_word_and_semantic_bytes() -> Result<()> {
    let (raw,request,decision)=fixture()?;authenticate(&raw,&request,&decision)?;
    assert_eq!(originals(&raw)?[2],b"authored features, not an encoder return");
    let mut wrong=decision.clone();wrong.selected_propensity=ProbabilityQ32::ONE;assert!(authenticate(&raw,&request,&wrong).is_err());
    wrong=decision.clone();wrong.candidate_ids.retain(|id|id.as_str()!="abstain");assert!(authenticate(&raw,&request,&wrong).is_err());
    let mut changed=raw.clone();let index=changed.windows(b"authored scores".len()).position(|v|v==b"authored scores").ok_or("fixture source absent")?;
    changed[index]=b'X';assert!(authenticate(&changed,&request,&decision).is_err());
    changed=raw.clone();changed.push(0);assert!(authenticate(&changed,&request,&decision).is_err());
    changed=raw;changed[DOMAIN.len()]=5;assert!(authenticate(&changed,&request,&decision).is_err());Ok(())
}
