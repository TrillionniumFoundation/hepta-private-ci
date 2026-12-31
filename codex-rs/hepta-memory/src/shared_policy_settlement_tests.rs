use std::task::Poll;

use pretty_assertions::assert_eq;

use super::*;

#[derive(Clone, Copy, Debug)]
enum SharedWrite {
    Grant,
    Revoke,
    WithdrawReplay,
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_shared_policy_writes_fence_before_rollback()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [
        SharedWrite::Grant,
        SharedWrite::Revoke,
        SharedWrite::WithdrawReplay,
    ] {
        let temp = tempfile::tempdir()?;
        let owner = agent_id(/*suffix*/ 96);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await?;
        let access = CognitiveAccess::agent_private(owner);
        let later = source(CognitiveScope::AgentPrivate, "later", "later memory");
        let citation = store
            .append_source(
                &access,
                &source(CognitiveScope::AgentPrivate, "shared.seed", "shared source"),
            )
            .await?;
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: "shared.seed".into(),
                    revision: memory_revision(
                        CognitiveScope::AgentPrivate,
                        "shared memory",
                        citation,
                    ),
                },
            )
            .await?;
        let request = SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id,
            memory_revision: memory.id.revision,
            consumer: FederationConsumerAccess::new(
                agent_id(/*suffix*/ 97),
                workspace("shared.consumer"),
            ),
            purpose: SharedExperiencePurposeV1::Replay {
                parameter_scope: "shared.scope".into(),
                artifact_consumer: agent_id(/*suffix*/ 97),
            },
            expires_at_unix_seconds: now()? + 60,
        };
        let receipt = store
            .grant_shared_experience(&access, &request, /*expected_revision*/ 0)
            .await?;
        let before = store.recovery_anchor().await?;
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut write = Box::pin(async {
            match operation {
                SharedWrite::Grant => store
                    .grant_shared_experience(&access, &request, /*expected_revision*/ 0)
                    .await
                    .map(|_| ()),
                SharedWrite::Revoke => store.revoke_shared_experience(&access, &receipt).await,
                SharedWrite::WithdrawReplay => store
                    .revoke_shared_replay_policy(
                        &access,
                        receipt.policy_id(),
                        /*expected_revision*/ 1,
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
            store.append_source(&access, &later).await,
            Err(CognitiveStoreError::Unavailable(_))
        ));
        store.close().await;
        let reopened = CognitiveStore::open(&owner_layout).await?;
        assert_eq!(
            reopened.recovery_anchor().await?,
            before,
            "unsettled {operation:?}"
        );
        reopened.close().await;
    }
    Ok(())
}
