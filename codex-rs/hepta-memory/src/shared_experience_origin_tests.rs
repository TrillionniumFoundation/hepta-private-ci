//! Metadata controls independently exercise unchanged policy and Memory heads.
use super::*;
use pretty_assertions::assert_eq;
use crate::MemoryDraft;
use crate::MemoryRevisionDraft;
use crate::SharedExperienceGrantV1;
use crate::SharedExperienceUseV1;
use crate::SharedReplayOwnerV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use crate::with_shared_replay_sources_v1;

struct Fixture {
    _temp: tempfile::TempDir,
    store: CognitiveStore,
    access: CognitiveAccess,
    request: SharedExperienceGrantV1,
    usage: SharedExperienceUseV1,
    origin: SharedReplayOriginV1,
}

fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4096,
        maximum_elapsed_micros: 1_000_000,
    }
}

impl Fixture {
    async fn new() -> Self {
        let temp = tempfile::tempdir().unwrap();
        let owner = agent_id(77);
        let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
        let access = CognitiveAccess::agent_private(owner.clone());
        let citation = store
            .append_source(
                &access,
                &source(
                    CognitiveScope::AgentPrivate,
                    "parent-origin-source",
                    "authored source body",
                ),
            )
            .await
            .unwrap();
        let memory = store
            .create_memory(
                &access,
                &MemoryDraft {
                    stable_key: "parent-origin-memory".into(),
                    revision: memory_revision(CognitiveScope::AgentPrivate, "frozen row", citation),
                },
            )
            .await
            .unwrap();
        let request = SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id.clone(),
            memory_revision: 1,
            consumer: crate::FederationConsumerAccess::new(
                owner.clone(),
                workspace("parent-origin"),
            ),
            purpose: SharedExperiencePurposeV1::Replay {
                parameter_scope: "fixed-parent-origin-scope".into(),
                artifact_consumer: owner,
            },
            expires_at_unix_seconds: super::super::now().unwrap() + 60,
        };
        let usage = store
            .grant_shared_experience(&access, &request, 0)
            .await
            .unwrap();
        let expected = [usage.clone()];
        let owners = [SharedReplayOwnerV1 {
            store: &store,
            expected: &expected,
        }];
        let result = with_shared_replay_sources_v1(
            &request.consumer,
            &request.purpose,
            &owners,
            budget(),
            super::super::consumer::SharedReplayConsumerEntryV1::snapshot_origin,
        )
        .await
        .unwrap();
        result.source_postcheck.unwrap();
        Self {
            _temp: temp,
            store,
            access,
            request,
            usage,
            origin: result.outcome.unwrap(),
        }
    }
}

#[tokio::test]
async fn current_metadata_rejects_real_successor_policy_revision() {
    let mut f = Fixture::new().await;
    f.request.expires_at_unix_seconds += 1;
    let new = f
        .store
        .grant_shared_experience(&f.access, &f.request, 1)
        .await
        .unwrap();
    assert_eq!(new.policy_revision(), 2);
    let result = with_current_shared_origin_metadata_v1::<()>(
        &f.store,
        &f.access,
        &f.origin,
        budget(),
        |_| panic!("changed original policy admitted"),
    )
    .await;
    assert!(
        matches!(result,Err(E::AccessDenied(message)) if message=="derived origin policy revoked or changed")
    );
    f.store.close().await;
}

#[tokio::test]
async fn current_metadata_rejects_real_memory_revision_and_tombstone() {
    for tombstone in [false, true] {
        let f = Fixture::new().await;
        let old = f.usage.memory();
        f.store
            .revise_memory(
                &f.access,
                &old.id.memory_id,
                old.id.revision,
                &MemoryRevisionDraft {
                    scope: old.scope.clone(),
                    content: if tombstone {
                        old.content.clone()
                    } else {
                        "corrected current row".into()
                    },
                    verification: old.verification,
                    lifecycle: if tombstone {
                        MemoryLifecycleState::Tombstoned {
                            reason: "explicit source withdrawal".into(),
                        }
                    } else {
                        MemoryLifecycleState::Active
                    },
                    valid_from_unix_seconds: old.valid_from_unix_seconds,
                    valid_to_unix_seconds: old.valid_to_unix_seconds,
                    citations: old.citations.clone(),
                },
            )
            .await
            .unwrap();
        let result = with_current_shared_origin_metadata_v1::<()>(
            &f.store,
            &f.access,
            &f.origin,
            budget(),
            |_| panic!("changed Memory head admitted"),
        )
        .await;
        assert!(
            matches!(result,Err(E::Conflict(message)) if message=="derived origin Memory head changed")
        );
        f.store.close().await;
    }
}

#[tokio::test]
async fn metadata_budget_and_postcheck_preserve_entered_outcome() {
    let f = Fixture::new().await;
    let mut small = budget();
    small.maximum_content_bytes = 1;
    let denied =
        with_current_shared_origin_metadata_v1::<()>(&f.store, &f.access, &f.origin, small, |_| {
            panic!("over-budget source admitted")
        })
        .await;
    assert!(matches!(denied,Err(E::Invalid(message)) if message=="derived origin content budget"));
    let mut duplicate = f.origin.clone();
    duplicate.sources.push(duplicate.sources[0].clone());
    let denied = with_current_shared_origin_metadata_v1::<()>(
        &f.store,
        &f.access,
        &duplicate,
        budget(),
        |_| panic!("duplicate source admitted"),
    )
    .await;
    assert!(
        matches!(denied,Err(E::AccessDenied(message)) if message=="derived origin source owner/duplicate")
    );
    let mut short = budget();
    short.maximum_elapsed_micros = 100_000;
    let entered =
        with_current_shared_origin_metadata_v1(&f.store, &f.access, &f.origin, short, |entry| {
            entry.check_current().unwrap();
            std::thread::sleep(Duration::from_millis(110));
            17
        })
        .await
        .unwrap();
    assert_eq!(entered.outcome, 17);
    assert!(
        matches!(entered.metadata_postcheck,Err(E::Unavailable(message)) if message=="derived origin metadata deadline")
    );
    f.store.close().await;
}

#[cfg(unix)]
#[path = "shared_experience_origin_pair_tests.rs"]
mod paired;

#[cfg(unix)]
#[path = "shared_experience_origins_tests.rs"]
mod aggregate;

#[cfg(unix)]
#[path = "shared_experience_origins_replay_tests.rs"]
mod origins_replay;
