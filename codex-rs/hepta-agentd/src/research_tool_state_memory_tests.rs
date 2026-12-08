//! Real shared factory, distinct Tool profile, no tool execution or learning.
use super::*;
use crate::policy_tool_state_codec::{self as codec,PolicyToolStateIdentityV1};
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::EventMemoryProcessConfigV1;
use pretty_assertions::assert_eq;

pub(super) fn tool_root() -> Result<AuthoredToolStateRootV1> {
    let raw:serde_json::Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"))?;
    let expected=raw["expected_identity"].clone();
    let config=PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:"/mechanism-no-python".into(),project_root:"/mechanism-no-worker".into(),
        python_sha256:codec::text(&expected["runtime"]["executable_sha256"])?.parse()?,runtime_sha256:Digest32::of_bytes(&codec::canonical(&expected["runtime"])?),
        source_pins:expected["project_module_sha256"].as_object().ok_or("exact fixture identity")?.iter()
            .map(|(p,h)|Ok((PathBuf::from(p),codec::text(h)?.parse()?))).collect::<Result<_>>()?,maximum_elapsed:Duration::from_secs(5),
    })?;
    AuthoredToolStateRootV1::initialize(&PolicyToolStateIdentityV1::from_process(&config,expected)?)
}

#[tokio::test]
async fn ordinary_tool_memory_reopens_full_source_and_retains_profile_and_real_withdrawal() -> Result<()> {
    let temporary=tempfile::tempdir()?;let path=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:path.join("data"),custody_directory:path.join("custody")},namespace:"research:actual-tool-memory-mechanism".into(),
        purpose_digest:Digest32::of_bytes(b"ordinary Tool Memory ownership; no execution or labels"),objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let root=tool_root()?;let owner=namespace.create_tool_state_memory(&root,/*lifetime_ms*/120_000).await?;
    assert_eq!(owner.parameter_scope(),root.parameter_scope());
    let directory=profile::Profile::ToolState(&root).names().directory;
    let raw=std::fs::read(namespace.paths.data_directory.join(directory).join("IDENTITY.json"))?;
    assert!(namespace.create_tool_state_memory(&root,/*lifetime_ms*/120_000).await.is_err());
    assert_eq!(std::fs::read(namespace.paths.data_directory.join(directory).join("IDENTITY.json"))?,raw);
    assert!(serde_json::from_slice::<OriginalReadoutIdentity>(&raw).is_err());
    let wire:serde_json::Value=serde_json::from_slice(&raw)?;
    assert_eq!(wire["tool_state_root_sha256"],root.digest().to_string());
    assert!(wire.get("readout_root_sha256").is_none());
    assert!(namespace.open_readout_memory(&authored_root()?).await.is_err());
    assert!(!namespace.paths.data_directory.join(DIRECTORY).exists());
    let now=(namespace.clock.now_unix_ms()?/1000) as i64;
    let bytes=b"authored public mechanism bytes; not a fresh tool receipt, independent label, or training result";
    let citation=owner.memory.append_source(&owner.access,&SourceDraft {scope:CognitiveScope::AgentPrivate,kind:LedgerSourceKind::AssistantConclusion,
        event_key:"authored-tool-memory-mechanism".into(),content:bytes.to_vec(),observed_at_unix_seconds:now}).await?;
    let record=owner.memory.create_memory(&owner.access,&MemoryDraft {stable_key:"tool-memory-mechanism".into(),revision:MemoryRevisionDraft {
        scope:CognitiveScope::AgentPrivate,content:std::str::from_utf8(bytes)?.into(),verification:MemoryVerification::Verified,lifecycle:MemoryLifecycleState::Active,
        valid_from_unix_seconds:now,valid_to_unix_seconds:Some(now+90),citations:vec![citation.clone()]}}).await?;
    let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:root.parameter_scope().into(),artifact_consumer:owner.consumer.agent_id().clone()};
    let usage=owner.memory.grant_shared_experience(&owner.access,&SharedExperienceGrantV1 {memory_id:record.id.memory_id.clone(),memory_revision:record.id.revision,
        consumer:owner.consumer.clone(),purpose:purpose.clone(),expires_at_unix_seconds:now+90},/*expected_revision*/0).await?;
    let anchor=owner.memory.current_anchor().await?;owner.close().await?;
    let reopened=namespace.open_tool_state_memory(&root).await?;
    assert_eq!(reopened.memory.current_anchor().await?,anchor);
    assert_eq!(reopened.memory.read_citation(&reopened.access,&citation).await?.content,bytes);
    let result=reopened.memory.with_current_replay_sources_v1(&reopened.consumer,&purpose,std::slice::from_ref(&usage),
        SharedReplayConsumerBudgetV1 {maximum_content_bytes:16384,maximum_elapsed_micros:15_000_000},|entry| {
            entry.check_current()?;Ok::<_,crate::HostCurrentCutMemoryErrorV1>(entry.sources()[0].usage().memory().clone())
        }).await?;
    result.source_postcheck?;assert_eq!(result.outcome?,record);
    reopened.memory.revoke_shared_experience(&reopened.access,&usage).await?;
    assert!(reopened.memory.with_current_replay_sources_v1(&reopened.consumer,&purpose,&[usage],
        SharedReplayConsumerBudgetV1 {maximum_content_bytes:16384,maximum_elapsed_micros:15_000_000},|_|()).await.is_err());
    reopened.close().await?;
    let cut=namespace.paths.custody_directory.join(directory).join("memory-current-cut");
    std::fs::rename(&cut,cut.with_extension("retained-original"))?;
    assert!(namespace.open_tool_state_memory(&root).await.is_err());assert!(!cut.exists());
    Ok(())
}
