use std::task::Poll;

use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::CognitiveStore;
use super::CognitiveStoreError;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::ForgetMemoryDraft;
use crate::KgFactSetDraft;
use crate::MemoryDraft;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;

#[derive(Clone, Copy, Debug)]
enum DomainWrite {
    Create,
    Revise,
    RememberWithKg,
    CorrectWithKg,
    ForgetWithKg,
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_domain_writes_fence_their_original_pool()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [
        DomainWrite::Create,
        DomainWrite::Revise,
        DomainWrite::RememberWithKg,
        DomainWrite::CorrectWithKg,
        DomainWrite::ForgetWithKg,
    ] {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 93);
        let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
        let access = CognitiveAccess::agent_private(owner);
        let citation = store
            .append_source(
                &access,
                &source(CognitiveScope::AgentPrivate, "seed", "initial memory"),
            )
            .await?;
        let record = store
            .create_memory(
                &access,
                &MemoryDraft {
                    stable_key: "seed".to_string(),
                    revision: memory_revision(
                        CognitiveScope::AgentPrivate,
                        "initial memory",
                        citation.clone(),
                    ),
                },
            )
            .await?;
        let later_source = source(CognitiveScope::AgentPrivate, "later", "later memory");
        let later = MemoryDraft {
            stable_key: "later".to_string(),
            revision: memory_revision(
                CognitiveScope::AgentPrivate,
                "later memory",
                citation.clone(),
            ),
        };
        let facts = KgFactSetDraft::default();
        let forget = ForgetMemoryDraft {
            scope: CognitiveScope::AgentPrivate,
            reason: "explicit forget".to_string(),
            valid_from_unix_seconds: 200,
            citations: vec![citation],
        };
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut write = Box::pin(async {
            match operation {
                DomainWrite::Create => store.create_memory(&access, &later).await.map(|_| ()),
                DomainWrite::Revise => store
                    .revise_memory(
                        &access,
                        &record.id.memory_id,
                        /*expected_revision*/ 1,
                        &later.revision,
                    )
                    .await
                    .map(|_| ()),
                DomainWrite::RememberWithKg => store
                    .remember_with_kg(&access, &later_source, &later, &facts)
                    .await
                    .map(|_| ()),
                DomainWrite::CorrectWithKg => store
                    .correct_with_kg(
                        &access,
                        &record.id.memory_id,
                        /*expected_revision*/ 1,
                        &later_source,
                        &later.revision,
                        &facts,
                    )
                    .await
                    .map(|_| ()),
                DomainWrite::ForgetWithKg => store
                    .forget_with_kg(
                        &access,
                        &record.id.memory_id,
                        /*expected_revision*/ 1,
                        &later_source,
                        &forget,
                    )
                    .await
                    .map(|_| ()),
            }
        });
        std::future::poll_fn(|context| {
            assert!(write.as_mut().poll(context).is_pending());
            Poll::Ready(())
        })
        .await;
        drop(write);
        assert!(
            !store.commit_gate.commit_allowed(),
            "unsettled {operation:?}"
        );
        held.rollback().await?;
        assert!(matches!(
            store.append_source(&access, &later_source).await,
            Err(CognitiveStoreError::Unavailable(_))
        ));
        let counts: (i64, i64, i64) = sqlx::query_as(
            "SELECT (SELECT COUNT(*) FROM source_ledger),
                    (SELECT COUNT(*) FROM memory_revisions),
                    (SELECT COUNT(*) FROM kg_revision_fact_sets)",
        )
        .fetch_one(&store.pool)
        .await?;
        assert_eq!(
            counts,
            (1, 1, 1),
            "unsettled {operation:?} must not publish"
        );
        store.close().await;
    }
    Ok(())
}
