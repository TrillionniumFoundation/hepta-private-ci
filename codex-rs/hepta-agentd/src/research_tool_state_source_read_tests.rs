//! Actual owner reads after dropping all retained use values. The inputs are
//! existing public originals; this fixture executes no tool or learning child.
use super::*;
use crate::policy_tool_state_codec::{self as codec,PolicyToolStateIdentityV1};
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::{EventMemoryProcessConfigV1,PolicyEligibleToolExposureV2};
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_memory::{CognitiveScope,LedgerSourceKind,MemoryDraft,MemoryLifecycleState,MemoryRevisionDraft,
    MemoryVerification,SharedExperienceGrantV1,SourceDraft};
use pretty_assertions::assert_eq;
use std::time::Duration;

fn identity() -> Result<PolicyToolStateIdentityV1> {
    let request:Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"))?;
    let expected=request["expected_identity"].clone();
    let config=PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:"/no-source-read-worker".into(),project_root:"/no-source-read-child".into(),
        python_sha256:codec::text(&expected["runtime"]["executable_sha256"])?.parse()?,
        runtime_sha256:Digest32::of_bytes(&codec::canonical(&expected["runtime"])?),
        source_pins:expected["project_module_sha256"].as_object().ok_or("original complete producer identity")?.iter()
            .map(|(path,hash)|Ok((PathBuf::from(path),codec::text(hash)?.parse()?))).collect::<Result<_>>()?,
        maximum_elapsed:Duration::from_secs(25),
    })?;PolicyToolStateIdentityV1::from_process(&config,expected)
}
fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {maximum_content_bytes:1024*1024,maximum_elapsed_micros:30_000_000}
}

#[tokio::test]
async fn cold_store_reconstructs_only_actual_exact_grants_and_retains_original_reads_on_metadata_refusal() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:base.join("data"),custody_directory:base.join("custody")},
        namespace:"research:tool-cold-source-read-mechanism".into(),purpose_digest:Digest32::of_bytes(b"exact owner read and no receipt reconstruction"),
        objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),authority_lifetime_ms:300_000,
        clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let root=AuthoredToolStateRootV1::initialize(&identity()?)?;
    let memory=namespace.create_tool_state_memory(&root,/*lifetime_ms*/120_000).await?;
    let value:Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json"))?;
    let bodies=value["entries"].as_array().ok_or("complete original public capsule")?.iter().take(3).map(|entry| {
        let raw=codec::text(&entry["body_utf8"])?.as_bytes();
        PolicyEligibleToolExposureV2::from_original_bytes(raw,codec::text(&entry["body_sha256"])?.parse()?)
    }).collect::<Result<Vec<_>>>()?;
    let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:memory.parameter_scope().into(),artifact_consumer:memory.consumer.agent_id().clone()};
    let now=i64::try_from(namespace.clock.now_unix_ms()?/1000)?;let expires=now.checked_add(90).ok_or("expiry overflow")?;
    let mut uses=Vec::new();
    for (index,members) in [&bodies[..2],&bodies[2..]].into_iter().enumerate() {
        let content=PolicyToolMemoryContentV1::batch(members)?;let mut citations=Vec::new();
        for (member,body) in members.iter().enumerate() {
            citations.push(memory.memory.append_source(&memory.access,&SourceDraft {scope:CognitiveScope::AgentPrivate,
                kind:LedgerSourceKind::FileObservation,event_key:format!("cold-source-{index}-{member}"),
                content:body.original_bytes().to_vec(),observed_at_unix_seconds:now}).await?);
        }
        let created=memory.memory.create_memory(&memory.access,&MemoryDraft {stable_key:format!("cold-source-batch-{index}"),
            revision:MemoryRevisionDraft {scope:CognitiveScope::AgentPrivate,content:std::str::from_utf8(content.original_bytes())?.into(),
                verification:MemoryVerification::Verified,lifecycle:MemoryLifecycleState::Active,
                valid_from_unix_seconds:now,valid_to_unix_seconds:Some(expires),citations}}).await?;
        uses.push(memory.memory.grant_shared_experience(&memory.access,&SharedExperienceGrantV1 {memory_id:created.id.memory_id,
            memory_revision:created.id.revision,consumer:memory.consumer.clone(),purpose:purpose.clone(),expires_at_unix_seconds:expires},/*expected_revision*/0).await?);
    }
    let observed=memory.memory.with_current_replay_sources_v1(&memory.consumer,&purpose,&uses,budget(),|entry| -> Result<_> {
        entry.check_current()?;entry.sources().iter().map(|source|original_source_row(source,/*include_citations*/true)).collect::<Result<Vec<_>>>()
    }).await?;
    observed.source_postcheck?;let expected=observed.outcome?;let retained=serde_json::to_vec(&expected)?;
    let cut=memory.memory.current_anchor().await?;drop(uses);memory.close().await?;
    let cold=namespace.open_tool_state_memory(&root).await?;assert_eq!(cold.memory.current_anchor().await?,cut);
    let read=read_original_rows(&cold,serde_json::from_slice(&retained)?,/*batched*/true,budget()).await;
    let (actual_purpose,actual_uses)=read.checked()?;assert_eq!(actual_purpose,&purpose);assert_eq!(actual_uses.len(),2);
    assert_eq!(read.observed_rows.as_ref(),Some(&expected));assert_eq!(read.complete_owner_returns,Some(2));
    let mut changed=expected.clone();changed[0]["citations_sha256"]=json!("0".repeat(64));
    let refused=read_original_rows(&cold,changed,/*batched*/true,budget()).await;
    assert!(refused.checked().is_err());assert_eq!(refused.complete_owner_returns,Some(2));assert_eq!(refused.observed_rows,Some(expected.clone()));
    cold.memory.revoke_shared_experience(&cold.access,&actual_uses[0]).await?;
    let withdrawn=read_original_rows(&cold,expected.clone(),/*batched*/true,budget()).await;
    assert!(withdrawn.checked().is_err());assert!(withdrawn.owner_read_attempted);assert!(!withdrawn.scope_attempted);
    assert_eq!(withdrawn.complete_owner_returns,None); // Partial internal policy reads are not exposed by the original batch API.
    let remaining=expected.into_iter().filter(|row|row["policy_id"]==actual_uses[1].policy_id().as_str()).collect();
    let unaffected=read_original_rows(&cold,remaining,/*batched*/true,budget()).await;
    assert_eq!(unaffected.checked()?.1.len(),1);cold.close().await?;Ok(())
}
