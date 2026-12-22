use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum Publication {
    Remember,
    Correct,
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_engram_publication_fences_before_releasing_the_writer_lock()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [Publication::Remember, Publication::Correct] {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 95);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await?;
        let access = CognitiveAccess::agent_private(owner);
        let scope = CognitiveScope::AgentPrivate;
        let before = store
            .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
            .await?;
        let initial_source = source(scope.clone(), "seed", "initial fact");
        let initial = MemoryDraft {
            stable_key: "seed".to_string(),
            revision: revision("initial fact"),
        };
        let facts = facts("effect");
        let seed = store
            .publish_engram_source(
                &access,
                &before,
                CognitiveEngramMutationV1::Remember {
                    source: &initial_source,
                    draft: &initial,
                    facts: &facts,
                },
                /*now_unix_seconds*/ 100,
            )
            .await?;
        let anchor = store.recovery_anchor().await?;
        let later_source = source(scope, "later", "later fact");
        let later = MemoryDraft {
            stable_key: "later".to_string(),
            revision: revision("later fact"),
        };
        let mutation = match operation {
            Publication::Remember => CognitiveEngramMutationV1::Remember {
                source: &later_source,
                draft: &later,
                facts: &facts,
            },
            Publication::Correct => CognitiveEngramMutationV1::Correct {
                memory_id: &seed.write.memory.id.memory_id,
                expected_revision: seed.write.memory.id.revision,
                source: &later_source,
                draft: &later.revision,
                facts: &facts,
            },
        };
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut publication = Box::pin(store.publish_engram_source(
            &access,
            seed.source.cut(),
            mutation,
            /*now_unix_seconds*/ 100,
        ));
        std::future::poll_fn(|context| {
            assert!(publication.as_mut().poll(context).is_pending());
            Poll::Ready(())
        })
        .await;
        drop(publication);
        assert!(!store.commit_gate.commit_allowed());
        held.rollback().await?;
        assert!(matches!(
            store.append_source(&access, &later_source).await,
            Err(CognitiveStoreError::Unavailable(_))
        ));
        store.close().await;
        let reopened = CognitiveStore::open(&owner_layout).await?;
        assert_eq!(reopened.recovery_anchor().await?, anchor);
        reopened.close().await;
    }
    Ok(())
}
