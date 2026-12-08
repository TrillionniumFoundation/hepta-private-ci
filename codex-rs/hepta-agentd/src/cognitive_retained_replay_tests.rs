//! Actual host / protected clock / Registry / CURRENT cut / SQLite, no U yet.
#[path="cognitive_retention_clock_tests.rs"]
mod clock_tests;
use super::*;
use pretty_assertions::assert_eq;

async fn original(c:&Context,owner:&HostCurrentCutMemoryV1,lifetime:i64) -> TestResult<SharedExperienceUseV1> {
    let citation=owner.append_source(&c.access(),&c.source("retention-original")?).await?;
    let now=i64::try_from(c.clock.now_unix_ms()?/1000)?;
    let memory=owner.create_memory(&c.access(),&MemoryDraft {stable_key:"retention-original-memory".into(),
        revision:MemoryRevisionDraft {scope:CognitiveScope::AgentPrivate,content:"authored conditional-state observation; no independent goal label".into(),
            verification:MemoryVerification::Verified,lifecycle:MemoryLifecycleState::Active,
            valid_from_unix_seconds:now,valid_to_unix_seconds:Some(now+lifetime),citations:vec![citation]}}).await?;
    Ok(owner.grant_shared_experience(&c.access(),&SharedExperienceGrantV1 {memory_id:memory.id.memory_id,memory_revision:1,
        consumer:FederationConsumerAccess::new(c.layout.agent_id().clone(),c.scope.consumer_workspace_sha256.clone()),
        purpose:SharedExperiencePurposeV1::Replay {parameter_scope:c.scope.replay_parameter_scope.clone(),artifact_consumer:c.layout.agent_id().clone()},
        expires_at_unix_seconds:now+lifetime},/*expected_revision*/0).await?)
}
fn issue_retention(c:&Context,owner:&HostCurrentCutMemoryV1,plan:&RetainedReplayPlanV1) -> TestResult<AuthorityLease> {
    let lease=AuthorityLease {schema_version:1,lease_id:"explicit-new-retention-permission".into(),authority_epoch:1,revision:1,
        binding:owner.retained_replay_binding_v1(plan)?,issued_at_unix_ms:c.clock.now_unix_ms()?,
        expires_at_unix_ms:u64::try_from(plan.retain_until_unix_seconds)?*1000};
    c.admin.put_lease(lease.clone(),/*expected_revision*/0)?;Ok(lease)
}

#[tokio::test]
async fn actual_retention_admission_survives_short_replay_expiry_as_history_and_keeps_withdrawal() -> TestResult {
    let c=Context::new()?;let owner=c.initialize().await?;let usage=original(&c,&owner,12).await?;
    let original_use=usage.clone();let originals=[usage];
    let plan=owner.prepare_retention_plan_v1(&originals,"retain-authored-source-once".into(),i64::try_from(c.clock.now_unix_ms()?/1000)?+60).await?;
    let lease=issue_retention(&c,&owner,&plan)?;
    let before=owner.current_anchor().await?;
    let capture=owner.retain_replay_history_v1(&c.access(),&originals,&plan,&lease.lease_id,1).await?;
    let record=capture.checked().map_err(|e|format!("{e}; original={}",capture.report()))?;
    let pin=record.pin()?;let history=record.history().clone();let report=capture.report();
    assert_ne!(owner.current_anchor().await?,before);
    assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(),"current");
    let authority=owner.authority.clone();owner.close().await;drop(owner);
    // Same original lease revision and external floor, not a reissue or new root.
    let reopened=HostCurrentCutMemoryV1::open_current(&c.layout,authority,c.cut.clone()).await?;
    let deadline=std::time::Instant::now()+Duration::from_secs(16);
    while i64::try_from(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_secs())?<original_use.expires_at_unix_seconds() {
        assert!(std::time::Instant::now()<deadline);tokio::time::sleep(Duration::from_millis(20)).await;
    }
    assert!(reopened.store.revalidate_shared_experience(&original_use).await.is_err());
    let retained=reopened.store.inspect_retained_replay_history_v1(&c.access(),&pin).await?;
    assert_eq!(retained.history(),&history);assert_eq!(retained.pin()?,pin);
    assert!(reopened.prepare_retention_plan_v1(&originals,"late-old-source".into(),plan.retain_until_unix_seconds).await.is_err());
    reopened.revoke_shared_experience(&c.access(),&original_use).await?;
    assert!(reopened.store.inspect_retained_replay_history_v1(&c.access(),&pin).await.is_err());
    assert_eq!(reopened.store.read_citation(&c.access(),&history.id).await?,history);
    assert_eq!(capture.report(),report);
    assert_eq!(report["current_use_granted"],false);
    reopened.close().await;Ok(())
}

#[tokio::test]
async fn actual_retention_refuses_old_seven_operations_and_revoked_new_permission_before_pending() -> TestResult {
    let c=Context::new()?;let owner=c.initialize().await?;let usage=original(&c,&owner,30).await?;let originals=[usage];
    let plan=owner.prepare_retention_plan_v1(&originals,"retention-needs-separate-grant".into(),i64::try_from(c.clock.now_unix_ms()?/1000)?+60).await?;
    let original_cut=c.cut.load(CUT_OWNER)?;
    assert!(owner.retain_replay_history_v1(&c.access(),&originals,&plan,LEASE,1).await.is_err());
    assert_eq!(c.cut.load(CUT_OWNER)?,original_cut);
    let lease=issue_retention(&c,&owner,&plan)?;c.admin.revoke(&lease.lease_id,1,[9;32])?;
    assert!(owner.retain_replay_history_v1(&c.access(),&originals,&plan,&lease.lease_id,1).await.is_err());
    assert_eq!(c.cut.load(CUT_OWNER)?,original_cut);
    assert_eq!(owner.current_anchor().await?,plan.original_cut);
    owner.close().await;Ok(())
}
