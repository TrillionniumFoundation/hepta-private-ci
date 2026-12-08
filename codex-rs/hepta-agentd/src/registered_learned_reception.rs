//! Descriptive join to the actual ledger's learned research Decision. This
//! does not admit old fixed-profile training, OPE, risk or a current policy.
use crate::{RegisteredSoftwareActionRequestV1,SemanticPredictionResultV1};
use codex_hepta_learning_ledger::AuthenticatedDecisionRecordV2;
use codex_hepta_types::Digest32;
use serde_json::Value;

const DOMAIN:&[u8]=b"hepta.agentd.learned-software-research-semantic-source.v1\0";
const NAMES:[&str;6]=["frozen-plan","pre-feature-entry","complete-features","complete-ModelUse-source","original-scores","original-selection"];
fn frame<'a>(input:&mut &'a [u8]) -> SemanticPredictionResultV1<&'a [u8]> {
    let length=usize::try_from(u64::from_le_bytes(input.get(..8).ok_or("learned source frame length missing")?.try_into()?))?;
    let end=8_usize.checked_add(length).ok_or("learned source frame overflow")?;
    let part=input.get(8..end).ok_or("learned source frame truncated")?;*input=&input[end..];Ok(part)
}
fn originals(raw:&[u8]) -> SemanticPredictionResultV1<[&[u8];6]> {
    if raw.len()>1024*1024 {return Err("bounded complete learned source required".into());}
    let mut input=raw.strip_prefix(DOMAIN).ok_or("exact learned semantic source domain required")?;
    if input.get(..8)!=Some(6_u64.to_le_bytes().as_slice()) {return Err("exact six learned source originals required".into());}
    input=&input[8..];let mut values=[&[][..];6];
    for (i,name) in NAMES.iter().enumerate() {
        if frame(&mut input)?!=name.as_bytes() {return Err("learned source original names/order differ".into());}
        values[i]=frame(&mut input)?;if values[i].is_empty() {return Err("complete original source frame absent".into());}
    }
    if !input.is_empty() {return Err("trailing learned source bytes".into());}Ok(values)
}
pub(super) fn authenticate(raw:&[u8],request:&RegisteredSoftwareActionRequestV1,decision:&AuthenticatedDecisionRecordV2) -> SemanticPredictionResultV1<()> {
    let parts=originals(raw)?;
    let plan:Value=serde_json::from_slice(parts[0])?;let choice:Value=serde_json::from_slice(parts[5])?;
    let sample:Value=serde_json::from_str(choice["sample_interpretation_utf8"].as_str().ok_or("original sample interpretation missing")?)?;
    let masses:[u64;3]=serde_json::from_value(sample["behavior_q32_masses"].clone())?;
    let word:[u8;4]=serde_json::from_value(choice["actual_OS_returned_word"].clone())?;
    let value=u32::from_le_bytes(word);let selected=if u64::from(value)<masses[0] {0}else{1};
    let actions=["program.left","program.right","abstain"];
    let plan_digest=Digest32::of_bytes(parts[0]);let semantic=Digest32::of_bytes(raw);
    let support=Digest32::of_bytes(&serde_json::to_vec(&("hepta.learned-research-decision-support.v1",
        plan_digest.to_string(),semantic.to_string(),decision.policy_digest.to_string(),masses))?);
    let mut complete=decision.candidate_ids.iter().map(|id|id.as_str()).collect::<Vec<_>>();complete.sort_unstable();
    if plan["schema"]!="hepta.frozen-readout.research-decision-plan.v1" || plan["run_id"]!=request.run_id || plan["episode_id"]!=request.episode_id
        || choice["schema"]!="hepta.research-readout.original-unqualified-behavior-choice.v1"
        || choice["complete_plan_sha256"]!=plan_digest.to_string() || choice["feature_source_sha256"]!=Digest32::of_bytes(parts[2]).to_string()
        || choice["actual_entropy_words"]!=1 || choice["selection_qualified"]!=false || choice["effect_authority"]!=false
        || sample["schema"]!="hepta.descriptive-readout-sample-interpretation.v2" || sample["supplied_bytes"]!=serde_json::to_value(word)?
        || sample["u32_le"].as_u64()!=Some(u64::from(value)) || sample["complete_actions"]!=serde_json::to_value(actions)?
        || ![[3_u64<<30,1_u64<<30,0],[1_u64<<30,3_u64<<30,0]].contains(&masses)
        || sample["chosen_candidate"]!=actions[selected] || sample["behavior_probability_q32"].as_u64()!=Some(masses[selected])
        || request.candidate_id!=actions[selected] || decision.selected_candidate_id.as_str()!=actions[selected]
        || decision.selected_propensity.raw()!=masses[selected] || complete!=["abstain","program.left","program.right"]
        || decision.run_snapshot_digest!=plan_digest || decision.support_digest!=support
        || decision.episode_id.as_str()!=request.run_id || decision.record_id.as_str()!=request.action_id {
        return Err("learned semantic source, original word/actual mu and real ledger Decision differ".into());
    }
    Ok(())
}

#[cfg(test)]
#[path="registered_learned_reception_tests.rs"]
mod tests;
