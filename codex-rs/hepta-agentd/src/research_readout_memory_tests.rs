//! Real normal namespace and original Memory owners, with explicitly authored
//! mechanical text. This is not a program Outcome or model training dataset.
use super::*;
use crate::{FrozenSoftwareFeatureBasisV1,SemanticEncoderIdentityV1};
use codex_hepta_memory::{CognitiveScope,LedgerSourceKind,MemoryDraft,MemoryRevisionDraft,MemoryLifecycleState,MemoryVerification,SharedExperienceGrantV1,SharedExperiencePurposeV1,SharedReplayConsumerBudgetV1,SourceDraft};
use std::collections::BTreeMap;
use std::time::Duration;

#[path="research_tool_state_memory_tests.rs"]
mod tool_state;
#[path="research_retained_tool_history_tests.rs"]
mod retained_history;

// The pre-extraction flat wire is retained as an independent compatibility
// target. It is not inferred from the new closed-profile serializer.
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct OriginalReadoutIdentity {
    schema:String,namespace_pin:ResearchLearningNamespacePinV1,agent:AgentId,
    readout_root_sha256:String,scope:HostMemoryRecoveryScopeV1,lease_id:String,lease_revision:u64,
}

fn authored_root() -> Result<AuthoredGoalErrorRootV1> {
    let d=Digest32::of_bytes(b"mechanical text fixture; no actual pretrained model").to_string();
    AuthoredGoalErrorRootV1::initialize(FrozenSoftwareFeatureBasisV1::new(SemanticEncoderIdentityV1 {
        model_repository:"unit/mechanical-readout-source".into(),model_revision:"c".repeat(40),weight_files:BTreeMap::from([("model.safetensors".into(),d.clone())]),
        tokenizer_sha256:d.clone(),prompt_template_sha256:d.clone(),hidden_layer:-1,
        normalization:"none; final prompt token float32; no train/test shared whitening".into(),backend_sha256:d.clone(),
    },d.parse()?)?)
}

#[tokio::test]
async fn ordinary_research_memory_reopens_exact_original_source_and_fails_without_independent_cut() -> Result<()> {
    let temporary=tempfile::tempdir()?;
    let path=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 { data_directory:path.join("data"),custody_directory:path.join("custody") },
        namespace:"research:actual-memory-mechanism".into(),purpose_digest:Digest32::of_bytes(b"normal original Memory ownership"),objective_digest:Digest32::of_bytes(b"authored mechanism only"),
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 { maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5) },
    })?;
    let root=authored_root()?;
    let owner=namespace.create_readout_memory(&root,/*lifetime_ms*/120_000).await?;
    let raw=std::fs::read(namespace.paths.data_directory.join(DIRECTORY).join("IDENTITY.json"))?;
    let original:OriginalReadoutIdentity=serde_json::from_slice(&raw)?;
    assert_eq!(serde_json::to_vec(&original)?,raw);
    assert_eq!(serde_json::to_vec(&serde_json::from_slice::<MemoryIdentity>(&raw)?)?,raw);
    let tool_root=tool_state::tool_root()?;
    assert!(namespace.create_tool_state_memory(&tool_root,/*lifetime_ms*/120_000).await.is_err());
    assert!(!namespace.paths.data_directory.join(profile::Profile::ToolState(&tool_root).names().directory).exists());
    let now=(namespace.clock.now_unix_ms()?/1000) as i64;
    let bytes=b"original authored mechanism bytes; no executed program, native target, or learned parameter";
    let citation=owner.memory.append_source(&owner.access,&SourceDraft { scope:CognitiveScope::AgentPrivate,kind:LedgerSourceKind::AssistantConclusion,
        event_key:"authored-normal-entry-mechanism".into(),content:bytes.to_vec(),observed_at_unix_seconds:now }).await?;
    let record=owner.memory.create_memory(&owner.access,&MemoryDraft { stable_key:"source-mechanism-only".into(),revision:MemoryRevisionDraft {
        scope:CognitiveScope::AgentPrivate,content:"original authored text is available; this is not an Outcome or training label".into(),
        verification:MemoryVerification::Verified,lifecycle:MemoryLifecycleState::Active,valid_from_unix_seconds:now,valid_to_unix_seconds:Some(now+90),citations:vec![citation.clone()],
    }}).await?;
    let purpose=SharedExperiencePurposeV1::Replay { parameter_scope:owner.parameter_scope().into(),artifact_consumer:owner.consumer.agent_id().clone() };
    let grant=SharedExperienceGrantV1 { memory_id:record.id.memory_id.clone(),memory_revision:record.id.revision,consumer:owner.consumer.clone(),purpose:purpose.clone(),expires_at_unix_seconds:now+90 };
    let usage=owner.memory.grant_shared_experience(&owner.access,&grant,/*expected_revision*/0).await?;
    let anchor=owner.memory.current_anchor().await?;
    let agent=owner.memory.owner_agent_id().clone();
    owner.close().await?;
    let reopened=namespace.open_readout_memory(&root).await?;
    assert_eq!((reopened.memory.owner_agent_id(),reopened.memory.current_anchor().await?),(&agent,anchor));
    assert_eq!(reopened.memory.read_citation(&reopened.access,&citation).await?.content,bytes);
    let result=reopened.memory.with_current_replay_sources_v1(&reopened.consumer,&purpose,std::slice::from_ref(&usage),
        SharedReplayConsumerBudgetV1 { maximum_content_bytes:16384,maximum_elapsed_micros:15_000_000 },|entry| {
            entry.check_current()?; Ok::<_,crate::HostCurrentCutMemoryErrorV1>(entry.sources()[0].usage().memory().clone())
        }).await?;
    result.source_postcheck?;
    assert_eq!(result.outcome?,record);
    reopened.memory.revoke_shared_experience(&reopened.access,&usage).await?;
    assert!(reopened.memory.with_current_replay_sources_v1(&reopened.consumer,&purpose,&[usage],
        SharedReplayConsumerBudgetV1 { maximum_content_bytes:16384,maximum_elapsed_micros:15_000_000 },|_|()).await.is_err());
    reopened.close().await?;
    let cut=namespace.paths.custody_directory.join(DIRECTORY).join("memory-current-cut");
    std::fs::rename(&cut,cut.with_extension("retained-original"))?;
    assert!(namespace.open_readout_memory(&root).await.is_err());
    assert!(!cut.exists());
    Ok(())
}
