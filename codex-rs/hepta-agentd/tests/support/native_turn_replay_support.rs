//! Real source Store controls for the Native Replay integration fixture.
use std::time::Duration;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_worker_host::native_app_server::NativeObservedTurnV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnReplayErrorV1;
use codex_hepta_memory::*;
use codex_hepta_types::AuthorityPosture;
use sqlx::Connection;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteConnectOptions;

use crate::TestResult;
use crate::document_support::assert_same;
use crate::document_support::check_document;

pub(super) fn seconds() -> TestResult<i64> {
    Ok(i64::try_from(
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)?
            .as_secs(),
    )?)
}

pub(super) fn purpose(
    consumer: &FederationConsumerAccess,
    scope: &str,
) -> SharedExperiencePurposeV1 {
    SharedExperiencePurposeV1::Replay {
        parameter_scope: scope.into(),
        artifact_consumer: consumer.agent_id().clone(),
    }
}

pub(super) async fn counts(store: &CognitiveStore) -> TestResult<(i64, i64, i64)> {
    let mut connection = SqliteConnection::connect_with(
        &SqliteConnectOptions::new().filename(store.path()).read_only(true),
    )
    .await?;
    Ok(sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM source_ledger), \
         (SELECT COUNT(*) FROM memory_heads), \
         (SELECT COUNT(*) FROM shared_experience_use_events)",
    )
    .fetch_one(&mut connection)
    .await?)
}

async fn grant(
    store: &CognitiveStore,
    owner: &CognitiveAccess,
    memory: &MemoryRevisionRecord,
    consumer: &FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
    expires_at: i64,
) -> TestResult<SharedExperienceUseV1> {
    Ok(store
        .grant_shared_experience(
            owner,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id.clone(),
                memory_revision: memory.id.revision,
                consumer: consumer.clone(),
                purpose,
                expires_at_unix_seconds: expires_at,
            },
            0,
        )
        .await?)
}

pub(super) async fn check_permissions(
    observed: &NativeObservedTurnV1,
    store: &CognitiveStore,
    consumer: &FederationConsumerAccess,
    other_store: &CognitiveStore,
) -> TestResult<()> {
    let owner = CognitiveAccess::agent_private(observed.owner().clone());
    let time = seconds()?;
    let initial = counts(store).await?;
    assert!(observed
        .save_for_replay(
            store,
            &CognitiveAccess::agent_private(consumer.agent_id().clone()),
            time,
        )
        .await
        .is_err());
    assert!(observed
        .save_for_replay(
            store,
            &CognitiveAccess::workspace_private(
                observed.owner().clone(),
                consumer.workspace_sha256().clone(),
            ),
            time,
        )
        .await
        .is_err());
    assert!(observed.save_for_replay(other_store, &owner, time).await.is_err());
    assert_eq!(counts(store).await?, initial);
    let saved = observed.save_for_replay(store, &owner, time).await?;
    assert_eq!(saved.observation_digest(), observed.digest());
    assert_eq!(saved.authority(), AuthorityPosture::DENY_ALL);
    assert!(saved.memory().content.len() <= 64 * 1024);
    check_document(&saved.memory().content, observed)?;
    assert_eq!(counts(store).await?, (initial.0 + 1, initial.1 + 1, initial.2));
    let scope = purpose(consumer, "native-turn.replay.fixture");
    assert!(saved
        .admit_replay(store, consumer, &Sha256Digest::for_bytes(b"absent"), &scope)
        .await
        .is_err());
    let recall = grant(
        store, &owner, saved.memory(), consumer,
        SharedExperiencePurposeV1::Recall, seconds()? + 3600,
    ).await?;
    assert!(saved
        .admit_replay(store, consumer, recall.policy_id(), &SharedExperiencePurposeV1::Recall)
        .await
        .is_err());
    assert!(saved.admit_replay(store, consumer, recall.policy_id(), &scope).await.is_err());
    let allowed = grant(
        store, &owner, saved.memory(), consumer, scope.clone(), seconds()? + 3600,
    ).await?;
    let wrong_workspace = FederationConsumerAccess::new(
        consumer.agent_id().clone(), Sha256Digest::for_bytes(b"wrong-workspace"),
    );
    let wrong_consumer = FederationConsumerAccess::new(
        observed.owner().clone(), consumer.workspace_sha256().clone(),
    );
    for wrong in [&wrong_workspace, &wrong_consumer] {
        assert!(saved.admit_replay(store, wrong, allowed.policy_id(), &scope).await.is_err());
    }
    for wrong in [
        purpose(consumer, "other-parameters"),
        purpose(&wrong_consumer, "native-turn.replay.fixture"),
        purpose(consumer, ""),
    ] {
        assert!(saved.admit_replay(store, consumer, allowed.policy_id(), &wrong).await.is_err());
    }
    assert!(saved.admit_replay(other_store, consumer, allowed.policy_id(), &scope).await.is_err());
    let copied = store.remember_memory(&owner, &MemoryDraft {
        stable_key: "caller-authored-native-copy".into(),
        revision: revision(saved.memory(), saved.memory().content.clone(), time),
    }).await?;
    let copied_grant = grant(
        store, &owner, &copied, consumer, scope.clone(), seconds()? + 3600,
    ).await?;
    assert!(saved.admit_replay(store, consumer, copied_grant.policy_id(), &scope).await.is_err());
    let replay = saved.admit_replay(store, consumer, allowed.policy_id(), &scope).await?;
    assert_eq!(replay.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(replay.source_use(), &allowed);
    assert_eq!(replay.source_support_digest(), allowed.source_support_digest());
    assert!(!replay.binding_digest().is_zero());
    let exported = replay.read_observation(store).await?;
    assert_same(&exported, observed);
    assert!(replay.read_observation(other_store).await.is_err());

    // The Store's real Unix clock ends this separately granted short use.
    let expiry_scope = purpose(consumer, "native-turn.expiry.fixture");
    let expiry = seconds()? + 2;
    let expiring = grant(
        store, &owner, saved.memory(), consumer, expiry_scope.clone(), expiry,
    ).await?;
    let expiring_replay = saved.admit_replay(
        store, consumer, expiring.policy_id(), &expiry_scope,
    ).await?;
    assert_same(&expiring_replay.read_observation(store).await?, observed);
    tokio::time::timeout(Duration::from_secs(4), async {
        while seconds()? < expiry {
            tokio::time::sleep(Duration::from_millis(20)).await;
        }
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    }).await??;
    assert!(expiring_replay.read_observation(store).await.is_err());
    assert!(saved.admit_replay(store, consumer, expiring.policy_id(), &expiry_scope).await.is_err());
    assert_same(&replay.read_observation(store).await?, observed);

    store.revoke_shared_experience(&owner, &allowed).await?;
    assert!(replay.read_observation(store).await.is_err());
    assert!(saved.admit_replay(store, consumer, allowed.policy_id(), &scope).await.is_err());

    // Equal bytes at a new revision still cannot replace the original pin.
    let changed_scope = purpose(consumer, "native-turn.revision.fixture");
    let before_change = grant(
        store, &owner, saved.memory(), consumer, changed_scope.clone(), seconds()? + 3600,
    ).await?;
    let retained = saved.admit_replay(
        store, consumer, before_change.policy_id(), &changed_scope,
    ).await?;
    let mut current = saved.memory().clone();
    for replace_content in [false, true] {
        let content = if replace_content {
            format!("{} ", current.content)
        } else {
            current.content.clone()
        };
        current = store.correct_memory(
            &owner, &current.id.memory_id, current.id.revision,
            &revision(&current, content, seconds()?),
        ).await?;
        assert!(retained.read_observation(store).await.is_err());
        let new_grant = grant(
            store, &owner, &current, consumer, changed_scope.clone(), seconds()? + 3600,
        ).await?;
        assert!(saved.admit_replay(store, consumer, new_grant.policy_id(), &changed_scope).await.is_err());
    }
    assert_same(&exported, observed); // Withdrawal cannot erase an earlier export.
    Ok(())
}

fn revision(
    memory: &MemoryRevisionRecord,
    content: String,
    time: i64,
) -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope: CognitiveScope::AgentPrivate,
        content,
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: time,
        valid_to_unix_seconds: None,
        citations: memory.citations.clone(),
    }
}

pub(super) async fn check_partial_write(
    observed: &NativeObservedTurnV1,
    store: &CognitiveStore,
) -> TestResult<()> {
    let owner = CognitiveAccess::agent_private(observed.owner().clone());
    let time = seconds()?;
    let citation = store.append_source(&owner, &SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::PersistedToolResult,
        event_key: "preexisting-native-memory-collision".into(),
        content: b"preexisting owner Memory".to_vec(),
        observed_at_unix_seconds: time,
    }).await?;
    let collision = store.remember_memory(&owner, &MemoryDraft {
        stable_key: format!("native-turn:{}", observed.digest()),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: "preexisting owner Memory".into(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: time,
            valid_to_unix_seconds: None,
            citations: vec![citation],
        },
    }).await?;
    let before = counts(store).await?;
    let error = observed.save_for_replay(store, &owner, time).await.unwrap_err();
    let source = match &error {
        NativeTurnReplayErrorV1::SourceAcknowledged {
            citation, source: CognitiveStoreError::Conflict(_),
        } => citation,
        _ => return Err(format!("expected acknowledged source plus Memory conflict: {error}").into()),
    };
    assert_eq!(error.acknowledged_source(), Some(source));
    assert_eq!(counts(store).await?, (before.0 + 1, before.1, before.2));
    assert_eq!(store.latest_memory(&owner, &collision.id.memory_id).await?, collision);
    let mut connection = SqliteConnection::connect_with(
        &SqliteConnectOptions::new().filename(store.path()).read_only(true),
    ).await?;
    let content: Vec<u8> = sqlx::query_scalar(
        "SELECT content FROM source_ledger WHERE source_id = ? AND source_revision = ?",
    ).bind(source.source_id.as_str())
        .bind(i64::try_from(source.revision)?)
        .fetch_one(&mut connection)
        .await?;
    check_document(std::str::from_utf8(&content)?, observed)?;
    // A different save time conflicts at the immutable source step, before a
    // new source ACK. The previously acknowledged durable row still exists.
    let after = counts(store).await?;
    let before_ack = observed.save_for_replay(store, &owner, time + 1).await.unwrap_err();
    assert!(matches!(&before_ack, NativeTurnReplayErrorV1::Store(CognitiveStoreError::Conflict(_))));
    assert_eq!(before_ack.acknowledged_source(), None);
    assert_eq!(counts(store).await?, after);
    Ok(())
}
