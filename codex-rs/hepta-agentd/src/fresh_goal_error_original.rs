//! Complete live-Memory originals, before any training authorization. The
//! historical Observer proof and exact native Dataset join follow separately.
use super::*;
use crate::{FrozenSoftwareFeaturesV1, NativeTerminalSignedOutcomeWireV1, SignedNativeTerminalOutcomeV1};
use codex_hepta_learning_ledger::{OutcomeTerminalityV1, outcome_signing_payload_v2};
use codex_hepta_memory::{MemoryRevisionRecord, MemoryLifecycleState, MemoryVerification, SourceCitationRecord};
use codex_hepta_types::FixedQ32;
use serde_json::Value;
use sha2::{Digest,Sha256};

pub(super) struct Original {
    pub index:Value,
    pub relation:Value,
    pub relation_payload:Vec<u8>,
    pub signed:SignedNativeTerminalOutcomeV1,
    pub program:super::program::Program,
    pub row:FreshGoalErrorRowV1,
    pub memory:MemoryRevisionRecord,
    pub citations_digest:String,
    pub complete_source:Vec<u8>,
}

pub(super) fn decode(root:&AuthoredGoalErrorRootV1,memory:MemoryRevisionRecord,sources:Vec<SourceCitationRecord>) -> Result<Original> {
    if sources.len()!=3 || memory.citations.len()!=3 || memory.lifecycle!=MemoryLifecycleState::Active
        || memory.verification!=MemoryVerification::Verified || sources.iter().zip(&memory.citations)
            .any(|(source,id)|source.id!=*id || source.scope!=memory.scope || source.content.len()>1024*1024) {
        return Err("exact active native feedback index and complete three citations required".into());
    }
    let index:Value=serde_json::from_str(&memory.content)?;
    if index["schema"]!="hepta.registered-program.observed-feedback-index.v1" || index["authority"]!="descriptive-original-source-only" {
        return Err("native original feedback index required".into());
    }
    let mut metadata=Sha256::new();
    let mut metadata_frame=|bytes:&[u8]| { metadata.update((bytes.len() as u64).to_be_bytes());metadata.update(bytes); };
    metadata_frame(b"hepta.shared-replay.citations.v1");
    let mut complete_source=b"hepta.fresh-readout.complete-native-source.v1".to_vec();
    let memory_bytes=serde_json::to_vec(&memory)?;
    complete_source.extend_from_slice(&(memory_bytes.len() as u64).to_le_bytes());complete_source.extend_from_slice(&memory_bytes);
    for (name,source) in ["semantic_source_sha256","outcome_source_sha256","signed_source_sha256"].into_iter().zip(&sources) {
        let digest=Digest32::of_bytes(&source.content).to_string();
        if index[name]!=digest || source.content_sha256.as_str()!=digest { return Err("complete original source digest changed".into()); }
        metadata_frame(&serde_json::to_vec(&(&source.id,&source.scope,source.kind,&source.content_sha256,source.content.len() as u64,source.observed_at_unix_seconds))?);
        let bytes=serde_json::to_vec(source)?;
        complete_source.extend_from_slice(&(bytes.len() as u64).to_le_bytes());complete_source.extend_from_slice(&bytes);
    }
    let citations_digest=Digest32::from_array(metadata.finalize().into()).to_string();
    let features=FrozenSoftwareFeaturesV1::from_original_source(&sources[0].content,root.basis())?;
    let program=super::program::decode(&sources[1].content)?;
    let envelope:Value=serde_json::from_slice(&sources[2].content)?;
    if envelope["schema"]!="hepta.registered-program.original-signed-outcome.v1" { return Err("original signed Observer envelope required".into()); }
    let signed=serde_json::from_value::<NativeTerminalSignedOutcomeWireV1>(envelope["signed"].clone())?.into_signed()?;
    let relation=envelope["relation"].clone();
    let relation_bytes=serde_json::to_vec(&relation)?;
    let relation_digest=Digest32::of_bytes(&relation_bytes);
    let descriptor=serde_json::to_value(&program.request)?;
    for name in ["run_id","action_id","candidate_id","public_evidence_sha256"] {
        if relation[name]!=descriptor[name] { return Err("Observer relation names another selected software action".into()); }
    }
    if relation["schema"]!="hepta.actual-selected-program-outcome-relation.v1" || relation["counterfactual"]!=false
        || relation["controller_source"]!="explicit-independent-registered-verification" || !relation["canonical_observation_sha256"].is_null()
        || relation["semantic_source_sha256"]!=index["semantic_source_sha256"] || relation["outcome_source_sha256"]!=index["outcome_source_sha256"]
        || relation["memory_citations"]!=serde_json::to_value(&memory.citations[..2])? || relation["decision_event_sha256"]!=index["decision_event_sha256"]
        || relation["decision_event_sha256"]!=program.request.policy_receipt_sha256 || index["request_sha256"]!=program.request_digest.to_string()
        || index["relation_sha256"]!=relation_digest.to_string() || signed.outcome.support_digest!=relation_digest
        || relation["goal_error"]!=program.goal_error || relation["operation_id"]!=program.operation.to_string()
        || relation["observed_at_ms"].as_u64()!=Some(program.completed_ms) || signed.outcome.observed_at!=Some(program.completed_ms)
        || signed.outcome.episode_id.as_str()!=program.request.run_id || features.request().request_id!=program.request.run_id
        || signed.outcome.value!=Some(if program.goal_error {FixedQ32::ZERO} else {FixedQ32::ONE})
        || signed.outcome.unit_profile_digest!=Digest32::of_bytes(b"hepta.registered-program.actual-selected-reference-success.v1:1-goal_error")
        || signed.outcome.watermark.terminality!=OutcomeTerminalityV1::Terminal || signed.outcome.watermark.correction_predecessor.is_some()
        || signed.outcome.watermark.censoring_reason.is_some() || signed.outcome.watermark.finalized_at!=Some(program.completed_ms)
        || signed.outcome.watermark.latest_observable_at!=program.completed_ms {
        return Err("actual binary software fact and complete native source join differ".into());
    }
    let mut relation_payload=b"hepta.agentd.registered-program.signed-outcome-join.v1".to_vec();
    relation_payload.extend_from_slice(&(relation_bytes.len() as u64).to_le_bytes());relation_payload.extend_from_slice(&relation_bytes);
    relation_payload.extend_from_slice(&outcome_signing_payload_v2(&signed.outcome));
    if envelope["relation_payload_sha256"]!=Digest32::of_bytes(&relation_payload).to_string() { return Err("original Observer relation payload differs".into()); }
    let activation=features.activations().iter().find(|a|a.candidate_id()==program.request.candidate_id).ok_or("selected software feature absent")?;
    if activation.evidence_digest().to_string()!=program.request.public_evidence_sha256 { return Err("selected feature belongs to another program".into()); }
    let row=FreshGoalErrorRowV1 {relation:relation_digest.to_string(),decision_event:program.request.policy_receipt_sha256.clone(),
        outcome_event:index["outcome_event_sha256"].as_str().ok_or("original Outcome event absent")?.into(),
        selected_candidate:program.request.candidate_id.clone(),feature_operation:activation.feature_operation_id().into(),
        outcome_operation:program.operation.to_string(),feature_f32le_sha256:activation.tensor_digest().to_string(),
        semantic_source:features.source_digest().to_string(),outcome_source:Digest32::of_bytes(&sources[1].content).to_string(),
        signed_source:Digest32::of_bytes(&sources[2].content).to_string(),features:activation.values().to_vec(),goal_error:program.goal_error};
    Ok(Original {index,relation,relation_payload,signed,program,row,memory,citations_digest,complete_source})
}
