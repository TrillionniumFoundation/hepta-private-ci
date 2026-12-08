//! Actual ordinary custody/Registry/Memory floors; authored mechanism bytes,
//! no tool execution, worker or GoalError label. The separate child tests U.
use super::*;
use codex_hepta_memory::SharedExperienceUseV1;

async fn fixture(label:&str) -> Result<(tempfile::TempDir,ResearchLearningNamespaceV1,AuthoredToolStateRootV1,ResearchToolStateMemoryV1,SharedExperienceUseV1)> {
    fixture_with_lifetime(label,60).await
}
async fn fixture_with_lifetime(label:&str,lifetime:i64) -> Result<(tempfile::TempDir,ResearchLearningNamespaceV1,AuthoredToolStateRootV1,ResearchToolStateMemoryV1,SharedExperienceUseV1)> {
    let temporary=tempfile::tempdir()?;let path=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:path.join("data"),custody_directory:path.join("custody")},namespace:format!("research:retained-{label}"),
        purpose_digest:Digest32::of_bytes(b"actual retention custody; no training label"),objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let root=tool_state::tool_root()?;let memory=namespace.create_tool_state_memory(&root,/*lifetime_ms*/120_000).await?;
    let now=i64::try_from(namespace.clock.now_unix_ms()?/1000)?;
    let bytes=b"authored retention mechanism; not an executed Tool observation or independent outcome";
    let citation=memory.memory.append_source(&memory.access,&SourceDraft {scope:CognitiveScope::AgentPrivate,kind:LedgerSourceKind::AssistantConclusion,
        event_key:"ordinary-retention-original".into(),content:bytes.to_vec(),observed_at_unix_seconds:now}).await?;
    let record=memory.memory.create_memory(&memory.access,&MemoryDraft {stable_key:"ordinary-retention-original".into(),revision:MemoryRevisionDraft {
        scope:CognitiveScope::AgentPrivate,content:std::str::from_utf8(bytes)?.into(),verification:MemoryVerification::Verified,lifecycle:MemoryLifecycleState::Active,
        valid_from_unix_seconds:now,valid_to_unix_seconds:Some(now+lifetime),citations:vec![citation]}}).await?;
    let usage=memory.memory.grant_shared_experience(&memory.access,&SharedExperienceGrantV1 {memory_id:record.id.memory_id,memory_revision:record.id.revision,
        consumer:memory.consumer.clone(),purpose:SharedExperiencePurposeV1::Replay {parameter_scope:memory.parameter_scope().into(),artifact_consumer:memory.consumer.agent_id().clone()},
        expires_at_unix_seconds:now+lifetime},/*expected_revision*/0).await?;
    Ok((temporary,namespace,root,memory,usage))
}

#[path="research_retained_use_tests.rs"]
mod retained_use;

#[tokio::test]
async fn ordinary_retention_available_floor_reopens_exact_ack_and_rejects_data_or_missing_custody() -> Result<()> {
    let (_temporary,namespace,root,memory,usage)=fixture("cold-floor").await?;
    let original=usage.memory().clone();let expected=[usage];
    let captured=namespace.prepare_retained_tool_history_v1(&memory,&expected,"once",i64::try_from(namespace.clock.now_unix_ms()?/1000)?+90).await?;
    let (prepared,preparation)=captured.into_parts();let mut retained=prepared?;
    assert_eq!(preparation["current_use_granted"],false);
    let report=retained.retain(&namespace,&memory,&expected).await?;
    assert_eq!(report["host"]["schema"],"hepta.host.retained-replay-attempt.v1","{report}");
    assert_eq!(report["availability"]["returned"]["phase"]["phase"],"available","{report}");
    assert!(report["host_archive_error"].is_null() && report["availability_archive_error"].is_null(),"{report}");
    assert!(report["availability"]["source_postcheck_error"].is_null() && report["availability"]["authority_postcheck_error"].is_null(),"{report}");
    assert_eq!(report["current_use_granted"],false);
    let pin=retained.historical_pin()?.clone();let anchor=memory.memory.current_anchor().await?;
    assert_eq!(expected[0].memory(),&original);drop(retained);memory.close().await?;
    let reopened=namespace.open_tool_state_memory(&root).await?;
    let retained=namespace.open_retained_tool_history_v1(&reopened,"once").await?;
    assert_eq!(retained.historical_pin()?,&pin);assert_eq!(reopened.memory.current_anchor().await?,anchor);
    let directory=profile::Profile::ToolState(&root).names().directory;
    let data=namespace.paths.data_directory.join(directory).join("retained-once");
    let complete=std::fs::read(data.join("HOST-RETURN.json"))?;
    drop(retained);
    std::fs::write(data.join("HOST-RETURN.json"),b"{\"fake\":true}")?;
    assert!(namespace.open_retained_tool_history_v1(&reopened,"once").await.is_err());
    // Restore only exact fixture data; never recreate independent authority.
    std::fs::write(data.join("HOST-RETURN.json"),complete)?;
    let custody=namespace.paths.custody_directory.join(directory).join("retained-once");
    std::fs::rename(&custody,custody.with_extension("retained-original"))?;
    assert!(namespace.open_retained_tool_history_v1(&reopened,"once").await.is_err());assert!(!custody.exists());
    reopened.close().await?;Ok(())
}

#[tokio::test]
async fn ordinary_retention_revoked_explicit_permission_never_advances_prepared_floor() -> Result<()> {
    let (_temporary,namespace,_root,memory,usage)=fixture("revoked-plan").await?;let expected=[usage];
    let captured=namespace.prepare_retained_tool_history_v1(&memory,&expected,"revoked",i64::try_from(namespace.clock.now_unix_ms()?/1000)?+90).await?;
    let (prepared,preparation)=captured.into_parts();let mut retained=prepared?;
    let lease:AuthorityLease=serde_json::from_value(preparation["original_lease_return"]["lease"].clone())?;
    let before=memory.memory.current_anchor().await?;
    memory.admin.revoke(&lease.lease_id,lease.revision,[71;32])?;
    assert!(retained.retain(&namespace,&memory,&expected).await.is_err());
    assert!(retained.historical_pin().is_err());assert_eq!(memory.memory.current_anchor().await?,before);
    drop(retained);
    assert!(namespace.open_retained_tool_history_v1(&memory,"revoked").await.is_err());
    memory.close().await?;Ok(())
}
