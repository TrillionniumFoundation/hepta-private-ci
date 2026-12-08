use super::*;
use crate::cognitive_test_support::{agent_id,layout,memory_revision,source,workspace};
use pretty_assertions::assert_eq;
#[path="shared_retained_consumer_tests.rs"]
mod consumer_tests;

struct Fixture {
    directory:tempfile::TempDir,store:CognitiveStore,owner:CognitiveAccess,usage:SharedExperienceUseV1,
}
impl Fixture {
    async fn new(lifetime:i64) -> Self {
        let directory=tempfile::tempdir().unwrap();let agent=agent_id(11);
        let store=CognitiveStore::open(&layout(&directory,&agent)).await.unwrap();
        let owner=CognitiveAccess::agent_private(agent);
        let citation=store.append_source(&owner,&source(CognitiveScope::AgentPrivate,"retention.literal.source","complete original fixture bytes\n")).await.unwrap();
        let expiry=now().unwrap()+lifetime;
        let mut revision=memory_revision(CognitiveScope::AgentPrivate,"literal public observation, not a GoalError label",citation);
        revision.valid_to_unix_seconds=Some(expiry);
        let memory=store.remember_memory(&owner,&MemoryDraft {stable_key:"retention.original".into(),revision}).await.unwrap();
        let consumer=FederationConsumerAccess::new(agent_id(12),workspace("retention.consumer"));
        let usage=store.grant_shared_experience(&owner,&SharedExperienceGrantV1 {memory_id:memory.id.memory_id,
            memory_revision:memory.id.revision,purpose:SharedExperiencePurposeV1::Replay {parameter_scope:"literal-state-fixture".into(),
                artifact_consumer:consumer.agent_id().clone()},consumer,expires_at_unix_seconds:expiry},/*expected_revision*/0).await.unwrap();
        Self {directory,store,owner,usage}
    }
    fn request(&self) -> RetainedReplayRequestV1 {
        // This lower-layer fixture intentionally asserts no native permission.
        RetainedReplayRequestV1 {operation_key:"literal-retention-operation".into(),authorization_record:b"UNAUTHORIZED_STORAGE_FIXTURE_ONLY".to_vec(),
            retain_until_unix_seconds:now().unwrap()+60}
    }
    async fn retain(&self) -> RetainedReplayRecordV1 {
        let result=self.store.retain_current_replay_history_v1(&self.owner,std::slice::from_ref(&self.usage),&self.request()).await.unwrap();
        result.commit.unwrap();result.original_source_postcheck.unwrap();result.prepared
    }
}

#[tokio::test]
async fn retention_cold_history_keeps_expired_original_bytes_without_reanimating_replay() {
    let fixture=Fixture::new(3).await;let retained=fixture.retain().await;let pin=retained.pin().unwrap();
    let original=fixture.usage.clone();let history=retained.history().clone();
    let deadline=std::time::Instant::now()+std::time::Duration::from_secs(8);
    while now().unwrap()<original.expires_at_unix_seconds() {
        assert!(std::time::Instant::now()<deadline);
        tokio::time::sleep(std::time::Duration::from_millis(20)).await;
    }
    assert!(fixture.store.revalidate_shared_experience(&original).await.is_err());
    fixture.store.pool.close().await;
    let reopened=CognitiveStore::open(&layout(&fixture.directory,original.owner_id())).await.unwrap();
    let read=reopened.inspect_retained_replay_history_v1(&fixture.owner,&pin).await.unwrap();
    assert_eq!((read.history(),read.availability()),(retained.history(),retained.availability()));
    assert_eq!(reopened.latest_memory(&fixture.owner,&original.memory().id.memory_id).await.unwrap(),*original.memory());
    assert!(reopened.revalidate_shared_experience(&original).await.is_err());
    let held=reopened.with_retained_replay_history_v1(&fixture.owner,&pin,SharedReplayConsumerBudgetV1 {
        maximum_content_bytes:1024*1024,maximum_elapsed_micros:5_000_000},|entry| {
        entry.check_current().unwrap();let source=&entry.record().sources()[0];
        assert_eq!(source.identity(),&original.retention_identity_v1().unwrap());
        assert_eq!(source.memory(),original.memory());
        assert_eq!(source.consumer(),original.consumer());assert_eq!(source.purpose(),original.purpose());
        // Historical original expiry stays expired; A has a separate window.
        assert!(entry.recheck_time_at(entry.record().availability().valid_to_unix_seconds.unwrap()).is_err());
        Err::<(),_>("original retained-data callback return, no native U")
    }).await.unwrap();
    assert_eq!(held.outcome,Err("original retained-data callback return, no native U"));
    held.source_postcheck.unwrap();held.transaction_release.unwrap();
    let before:i64=sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger").fetch_one(&reopened.pool).await.unwrap();
    assert!(reopened.retain_current_replay_history_v1(&fixture.owner,std::slice::from_ref(&original),&fixture.request()).await.is_err());
    let after:i64=sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger").fetch_one(&reopened.pool).await.unwrap();
    assert_eq!(before,after);
    reopened.revoke_shared_experience(&fixture.owner,&original).await.unwrap();
    assert!(reopened.inspect_retained_replay_history_v1(&fixture.owner,&pin).await.is_err());
    let entered=std::cell::Cell::new(false);
    assert!(reopened.with_retained_replay_history_v1(&fixture.owner,&pin,SharedReplayConsumerBudgetV1 {
        maximum_content_bytes:1024*1024,maximum_elapsed_micros:5_000_000},|_|entered.set(true)).await.is_err());
    assert!(!entered.get());
    assert_eq!(reopened.read_citation(&fixture.owner,&history.id).await.unwrap(),history);
}

#[tokio::test]
async fn retention_rejects_changed_original_and_changed_index_without_rewriting_history() {
    let fixture=Fixture::new(30).await;let retained=fixture.retain().await;let pin=retained.pin().unwrap();
    let mut wrong=pin.clone();wrong.history_sha256=workspace("foreign.history");
    assert!(fixture.store.inspect_retained_replay_history_v1(&fixture.owner,&wrong).await.is_err());
    let duplicate=[fixture.usage.clone(),fixture.usage.clone()];
    assert!(fixture.store.retain_current_replay_history_v1(&fixture.owner,&duplicate,&fixture.request()).await.is_err());
    let foreign=CognitiveAccess::agent_private(agent_id(13));
    assert!(fixture.store.inspect_retained_replay_history_v1(&foreign,&pin).await.is_err());
    let citation=fixture.store.append_source(&fixture.owner,&source(CognitiveScope::AgentPrivate,"retention.correction","actual correction")).await.unwrap();
    fixture.store.correct_memory(&fixture.owner,&fixture.usage.memory().id.memory_id,1,
        &memory_revision(CognitiveScope::AgentPrivate,"changed original memory",citation)).await.unwrap();
    assert!(fixture.store.inspect_retained_replay_history_v1(&fixture.owner,&pin).await.is_err());
    assert_eq!(fixture.store.read_citation(&fixture.owner,&retained.history().id).await.unwrap(),*retained.history());
}

#[tokio::test]
async fn retention_availability_tombstone_is_terminal_and_cannot_be_used_as_replay_history() {
    let fixture=Fixture::new(30).await;let retained=fixture.retain().await;let pin=retained.pin().unwrap();
    let draft=crate::ForgetMemoryDraft {scope:CognitiveScope::AgentPrivate,reason:"explicit fixture withdrawal".into(),
        valid_from_unix_seconds:now().unwrap(),citations:retained.availability().citations.clone()};
    fixture.store.forget_memory(&fixture.owner,&retained.availability().id.memory_id,1,&draft).await.unwrap();
    assert!(fixture.store.inspect_retained_replay_history_v1(&fixture.owner,&pin).await.is_err());
    let resurrect=MemoryRevisionDraft {scope:CognitiveScope::AgentPrivate,content:retained.availability().content.clone(),
        verification:MemoryVerification::Verified,lifecycle:MemoryLifecycleState::Active,valid_from_unix_seconds:now().unwrap(),
        valid_to_unix_seconds:Some(now().unwrap()+60),citations:retained.availability().citations.clone()};
    assert!(fixture.store.correct_memory(&fixture.owner,&retained.availability().id.memory_id,2,&resurrect).await.is_err());
    assert_eq!(fixture.store.read_citation(&fixture.owner,&retained.history().id).await.unwrap(),*retained.history());
}
