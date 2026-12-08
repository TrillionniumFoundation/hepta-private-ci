use super::*;
use crate::{CognitiveScope,MemoryDraft};
use crate::cognitive_test_support::{agent_id,layout,memory_revision,source,workspace};
use pretty_assertions::assert_eq;

struct Fixture {
    directory:tempfile::TempDir,store:CognitiveStore,access:CognitiveAccess,
    request:SharedExperienceGrantV1,original:SharedExperienceUseV1,
}
impl Fixture {
    async fn new(lifetime:i64) -> Self {
        let directory=tempfile::tempdir().unwrap();let owner=agent_id(1);
        let store=CognitiveStore::open(&layout(&directory,&owner)).await.unwrap();
        let access=CognitiveAccess::agent_private(owner);
        let citation=store.append_source(&access,&source(CognitiveScope::AgentPrivate,"original.successor.source","literal fixture observation")).await.unwrap();
        let memory=store.remember_memory(&access,&MemoryDraft {stable_key:"successor.memory".into(),
            revision:memory_revision(CognitiveScope::AgentPrivate,"unchanged authorized fixture body",citation)}).await.unwrap();
        let consumer=FederationConsumerAccess::new(agent_id(2),workspace("successor.consumer"));
        let request=SharedExperienceGrantV1 {memory_id:memory.id.memory_id,memory_revision:memory.id.revision,
            purpose:SharedExperiencePurposeV1::Replay {parameter_scope:"literal-fixture-head".into(),artifact_consumer:consumer.agent_id().clone()},
            consumer,expires_at_unix_seconds:now().unwrap()+lifetime};
        let original=store.grant_shared_experience(&access,&request,/*expected_revision*/0).await.unwrap();
        Self {directory,store,access,request,original}
    }
    fn next_request(&self) -> SharedExperienceGrantV1 {
        SharedExperienceGrantV1 {expires_at_unix_seconds:now().unwrap()+60,..self.request.clone()}
    }
}

#[tokio::test]
async fn new_owner_authorization_after_real_expiry_keeps_old_policy_bytes_and_rejects_replay() {
    let fixture=Fixture::new(2).await;let old=fixture.original.clone();
    let prior=SharedReplayPredecessorV1::describe(&old);
    let deadline=std::time::Instant::now()+std::time::Duration::from_secs(5);
    while now().unwrap()<old.expires_at_unix_seconds() {
        assert!(std::time::Instant::now()<deadline);
        tokio::time::sleep(std::time::Duration::from_millis(20)).await;
    }
    assert!(fixture.store.revalidate_shared_experience(&old).await.is_err());
    fixture.store.pool.close().await;
    let reopened=CognitiveStore::open(&layout(&fixture.directory,old.owner_id())).await.unwrap();
    let request=fixture.next_request();
    let next=reopened.append_shared_replay_successor_v1(&fixture.access,&prior,&request).await.unwrap();
    assert_eq!((next.policy_id(),next.policy_revision(),next.memory()),(old.policy_id(),2,old.memory()));
    assert_eq!(reopened.read_shared_experience(next.consumer(),next.policy_id(),next.purpose()).await.unwrap(),next);
    assert!(reopened.revalidate_shared_experience(&old).await.is_err());
    assert!(reopened.append_shared_replay_successor_v1(&fixture.access,&prior,&request).await.is_err());
    let rows:i64=sqlx::query_scalar("SELECT COUNT(*) FROM shared_experience_use_events WHERE policy_id=?")
        .bind(old.policy_id().as_str()).fetch_one(&reopened.pool).await.unwrap();
    let old_expiry:i64=sqlx::query_scalar("SELECT expires_at FROM shared_experience_use_events WHERE policy_id=? AND revision=1")
        .bind(old.policy_id().as_str()).fetch_one(&reopened.pool).await.unwrap();
    assert_eq!((rows,old_expiry),(2,old.expires_at_unix_seconds()));
    assert_eq!(SharedReplayPredecessorV1::describe(&old),prior);
}

#[tokio::test]
async fn successor_requires_exact_original_policy_current_memory_and_no_revocation_tombstone() {
    let fixture=Fixture::new(30).await;let prior=SharedReplayPredecessorV1::describe(&fixture.original);
    let request=fixture.next_request();
    let mut wrong=prior.clone();wrong.original_request.expires_at_unix_seconds+=1;
    assert!(fixture.store.append_shared_replay_successor_v1(&fixture.access,&wrong,&request).await.is_err());
    wrong=prior.clone();wrong.content_sha256=workspace("different.original.content");
    assert!(fixture.store.append_shared_replay_successor_v1(&fixture.access,&wrong,&request).await.is_err());
    let foreign=CognitiveAccess::agent_private(agent_id(3));
    assert!(fixture.store.append_shared_replay_successor_v1(&foreign,&prior,&request).await.is_err());
    let too_long=SharedExperienceGrantV1 {expires_at_unix_seconds:now().unwrap()+150,..request.clone()};
    assert!(fixture.store.append_shared_replay_successor_v1(&fixture.access,&prior,&too_long).await.is_err());
    fixture.store.revoke_shared_experience(&fixture.access,&fixture.original).await.unwrap();
    assert!(fixture.store.append_shared_replay_successor_v1(&fixture.access,&prior,&request).await.is_err());
    wrong=prior.clone();wrong.policy_revision=2;
    assert!(fixture.store.append_shared_replay_successor_v1(&fixture.access,&wrong,&request).await.is_err());
    let rows:i64=sqlx::query_scalar("SELECT COUNT(*) FROM shared_experience_use_events WHERE policy_id=?")
        .bind(prior.policy_id.as_str()).fetch_one(&fixture.store.pool).await.unwrap();
    assert_eq!(rows,2);

    let changed=Fixture::new(30).await;let prior=SharedReplayPredecessorV1::describe(&changed.original);
    let citation=changed.store.append_source(&changed.access,&source(CognitiveScope::AgentPrivate,"corrected.source","revised applicability")).await.unwrap();
    changed.store.correct_memory(&changed.access,&changed.request.memory_id,1,
        &memory_revision(CognitiveScope::AgentPrivate,"corrected original body",citation)).await.unwrap();
    assert!(changed.store.append_shared_replay_successor_v1(&changed.access,&prior,&changed.next_request()).await.is_err());
}

#[tokio::test]
async fn cold_second_successor_requires_exact_revision_two_and_keeps_both_expired_originals() {
    let fixture=Fixture::new(1).await;
    let first=SharedReplayPredecessorV1::describe(&fixture.original);
    let second_request=SharedExperienceGrantV1 {expires_at_unix_seconds:now().unwrap()+5,..fixture.request.clone()};
    let second=fixture.store.append_shared_replay_successor_v1(&fixture.access,&first,&second_request).await.unwrap();
    let predecessor=SharedReplayPredecessorV1::describe(&second);
    let deadline=std::time::Instant::now()+std::time::Duration::from_secs(8);
    while now().unwrap()<second.expires_at_unix_seconds() {
        assert!(std::time::Instant::now()<deadline);
        tokio::time::sleep(std::time::Duration::from_millis(20)).await;
    }
    assert!(fixture.store.revalidate_shared_experience(&second).await.is_err());
    fixture.store.pool.close().await;
    let reopened=CognitiveStore::open(&layout(&fixture.directory,second.owner_id())).await.unwrap();
    let request=fixture.next_request();
    assert!(reopened.append_shared_replay_successor_v1(&fixture.access,&first,&request).await.is_err());
    let mut changed=predecessor.clone();changed.original_request.expires_at_unix_seconds+=1;
    assert!(reopened.append_shared_replay_successor_v1(&fixture.access,&changed,&request).await.is_err());
    let third=reopened.append_shared_replay_successor_v1(&fixture.access,&predecessor,&request).await.unwrap();
    assert_eq!((third.policy_id(),third.policy_revision(),third.memory()),(second.policy_id(),3,second.memory()));
    assert_eq!(reopened.read_shared_experience(third.consumer(),third.policy_id(),third.purpose()).await.unwrap(),third);
    assert!(reopened.revalidate_shared_experience(&second).await.is_err());
    assert!(reopened.append_shared_replay_successor_v1(&fixture.access,&predecessor,&request).await.is_err());
    let rows:Vec<(i64,i64)>=sqlx::query_as("SELECT revision,expires_at FROM shared_experience_use_events WHERE policy_id=? ORDER BY revision")
        .bind(third.policy_id().as_str()).fetch_all(&reopened.pool).await.unwrap();
    assert_eq!(rows,vec![(1,first.original_request.expires_at_unix_seconds),(2,predecessor.original_request.expires_at_unix_seconds),(3,request.expires_at_unix_seconds)]);
}
