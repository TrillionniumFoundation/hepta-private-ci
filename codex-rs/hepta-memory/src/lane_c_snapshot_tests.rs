use codex_hepta_cognitive_read::ReadRequest;
use codex_hepta_cognitive_read::ReadRequestV2;
use codex_hepta_cognitive_read::SnapshotProviderError;
use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::DurableCognitiveSnapshot;
use crate::ForgetMemoryDraft;
use crate::MemoryDraft;
use crate::MemoryVerification;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;

fn vector(cut: &DurableCognitiveSnapshot) -> LaneCGenerationVectorV1 {
    let digest = Digest32::of_bytes(b"test frozen external profile");
    LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("read-only-context").unwrap(),
        memory_ledger_frontier: cut.frontiers().memory,
        source_ledger_frontier: cut.frontiers().source,
        tombstone_frontier: cut.frontiers().tombstone,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(/*value*/ 1).unwrap(),
        prompt_registry_revision: Revision::new(/*value*/ 1).unwrap(),
        retrieval_profile_digest: digest,
        encoder_preprocessor_digest: digest,
        authority_epoch: 1,
        model_digest: digest,
        tokenizer_digest: digest,
        template_digest: digest,
        tool_schema_digest: digest,
    }
}

#[tokio::test]
async fn durable_lane_c_pages_preserve_ancestry_and_global_tombstone_frontier() {
    let temp = TempDir::new().unwrap();
    let owner = agent_id(/*suffix*/ 100);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(&access, &source(scope.clone(), "page-source", "evidence"))
        .await
        .unwrap();

    let first = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "page-a".to_string(),
                revision: memory_revision(scope.clone(), "a-v1", citation.clone()),
            },
        )
        .await
        .unwrap();
    store
        .correct_memory(
            &access,
            &first.id.memory_id,
            first.id.revision,
            &memory_revision(scope.clone(), "a-v2", citation.clone()),
        )
        .await
        .unwrap();
    let second = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "page-b".to_string(),
                revision: memory_revision(scope.clone(), "b-v1", citation.clone()),
            },
        )
        .await
        .unwrap();
    store
        .forget_memory(
            &access,
            &second.id.memory_id,
            second.id.revision,
            &ForgetMemoryDraft {
                scope: scope.clone(),
                reason: "page delete".to_string(),
                valid_from_unix_seconds: 200,
                citations: vec![citation],
            },
        )
        .await
        .unwrap();

    let full = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 300)
        .await
        .unwrap();
    let first_page = store
        .lane_c_snapshot_page(
            &access, &scope, /*now_unix_seconds*/ 300, /*maximum_heads*/ 1,
            /*after*/ None,
        )
        .await
        .unwrap();
    assert_eq!(first_page.frontiers(), full.frontiers());
    assert_eq!(first_page.frontiers().tombstone, 1);
    assert!(!first_page.is_complete());
    assert_eq!(
        first_page.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let cursor = first_page.next().cloned().expect("continuation");

    let second_page = store
        .lane_c_snapshot_page(
            &access,
            &scope,
            /*now_unix_seconds*/ 300,
            /*maximum_heads*/ 1,
            Some(cursor),
        )
        .await
        .unwrap();
    assert_eq!(second_page.frontiers(), full.frontiers());
    assert!(second_page.is_complete());

    let mut records = first_page.records().to_vec();
    records.extend_from_slice(second_page.records());
    records.sort_by(|left, right| left.record_id.cmp(&right.record_id));
    let mut expected = full.snapshot().records.clone();
    expected.sort_by(|left, right| left.record_id.cmp(&right.record_id));
    assert_eq!(records, expected);
    assert!(
        records
            .iter()
            .any(|record| { record.revision.get() == 2 && record.predecessor_digest.is_some() })
    );
}

#[tokio::test]
async fn durable_lane_c_page_continuation_rejects_intervening_owner_change() {
    let temp = TempDir::new().unwrap();
    let owner = agent_id(/*suffix*/ 99);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(&access, &source(scope.clone(), "stable-source", "evidence"))
        .await
        .unwrap();
    for key in ["stable-a", "stable-b"] {
        store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: key.to_string(),
                    revision: memory_revision(scope.clone(), key, citation.clone()),
                },
            )
            .await
            .unwrap();
    }
    let first_page = store
        .lane_c_snapshot_page(
            &access, &scope, /*now_unix_seconds*/ 300, /*maximum_heads*/ 1,
            /*after*/ None,
        )
        .await
        .unwrap();
    let cursor = first_page.next().cloned().expect("continuation");

    store
        .append_source(
            &access,
            &source(scope.clone(), "intervening-source", "new evidence"),
        )
        .await
        .unwrap();

    assert!(matches!(
        store
            .lane_c_snapshot_page(
                &access,
                &scope,
                /*now_unix_seconds*/ 300,
                /*maximum_heads*/ 1,
                Some(cursor)
            )
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
}

#[tokio::test]
async fn existing_sqlite_writes_are_readable_by_new_lane_c_after_reopen() {
    let temp = TempDir::new().unwrap();
    let owner = agent_id(/*suffix*/ 101);
    let layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(&access, &source(scope.clone(), "event", "evidence"))
        .await
        .unwrap();
    let first = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "first".to_string(),
                revision: memory_revision(scope.clone(), "known fact", citation.clone()),
            },
        )
        .await
        .unwrap();
    let before = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .unwrap();
    assert_eq!(before.frontiers().memory, 1);
    assert_eq!(before.frontiers().source, 1);
    assert_eq!(
        before.snapshot().records[0].record_id.as_str(),
        first.id.memory_id.as_str()
    );
    let result = before
        .read(ReadRequestV2 {
            read_request: ReadRequest {
                snapshot_digest: before.snapshot().snapshot_digest,
                allowed_kinds: vec![MemoryKind::Fact],
                maximum_results: 10,
                include_tombstones: false,
            },
            maximum_encoded_bytes: 8192,
        })
        .unwrap();
    assert_eq!(result.records(), before.snapshot().records);
    store.pool.close().await;
    let reopened = CognitiveStore::open(&layout).await.unwrap();
    let recovered = reopened
        .revalidate_lane_c_snapshot(&access, &scope, &before, /*now_unix_seconds*/ 201)
        .await
        .unwrap();
    assert_eq!(recovered.snapshot(), before.snapshot());
    reopened
        .append_source(
            &access,
            &source(scope.clone(), "later-event", "new unassociated evidence"),
        )
        .await
        .unwrap();
    assert!(matches!(
        reopened
            .revalidate_lane_c_snapshot(&access, &scope, &recovered, /*now_unix_seconds*/ 201)
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let second = reopened
        .correct_memory(
            &access,
            &first.id.memory_id,
            /*expected_revision*/ 1,
            &memory_revision(scope.clone(), "corrected fact", citation),
        )
        .await
        .unwrap();
    let corrected = reopened
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 202)
        .await
        .unwrap();
    assert_eq!(
        corrected.snapshot().records[0].revision.get(),
        second.id.revision
    );
    assert_eq!(
        corrected.snapshot().records[0].predecessor_digest,
        Some(before.snapshot().records[0].record_digest())
    );
    assert!(matches!(
        reopened
            .revalidate_lane_c_snapshot(&access, &scope, &before, /*now_unix_seconds*/ 202)
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
}

#[tokio::test]
async fn tombstone_invalidates_prior_cut_and_survives_reopen() {
    let temp = TempDir::new().unwrap();
    let owner = agent_id(/*suffix*/ 102);
    let layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(&access, &source(scope.clone(), "event", "evidence"))
        .await
        .unwrap();
    let first = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "forget-me".to_string(),
                revision: memory_revision(scope.clone(), "withdraw this", citation.clone()),
            },
        )
        .await
        .unwrap();
    let before = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .unwrap();
    store
        .forget_memory(
            &access,
            &first.id.memory_id,
            /*expected_revision*/ 1,
            &ForgetMemoryDraft {
                scope: scope.clone(),
                reason: "owner request".to_string(),
                valid_from_unix_seconds: 300,
                citations: vec![citation],
            },
        )
        .await
        .unwrap();
    // A committed deletion is immediate, even when its validity label is future-dated.
    let deleted = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 201)
        .await
        .unwrap();
    assert_eq!(deleted.frontiers().tombstone, 1);
    assert_eq!(deleted.snapshot().records[0].state, RecordState::Tombstone);
    assert!(matches!(
        store
            .revalidate_lane_c_snapshot(&access, &scope, &before, /*now_unix_seconds*/ 201)
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let result = deleted
        .read(ReadRequestV2 {
            read_request: ReadRequest {
                snapshot_digest: deleted.snapshot().snapshot_digest,
                allowed_kinds: vec![MemoryKind::Fact],
                maximum_results: 10,
                include_tombstones: false,
            },
            maximum_encoded_bytes: 8192,
        })
        .unwrap();
    assert!(result.records().is_empty());
    store.pool.close().await;
    let reopened = CognitiveStore::open(&layout).await.unwrap();
    assert_eq!(
        reopened
            .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 202)
            .await
            .unwrap()
            .snapshot(),
        deleted.snapshot()
    );
}

#[tokio::test]
async fn scope_provisional_and_time_filters_do_not_leak_unadmitted_facts() {
    let temp = TempDir::new().unwrap();
    let owner = agent_id(/*suffix*/ 103);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
    let access = CognitiveAccess::workspace_private(owner.clone(), workspace("allowed"));
    let scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: workspace("allowed"),
    };
    let citation = store
        .append_source(&access, &source(scope.clone(), "event", "private evidence"))
        .await
        .unwrap();
    let mut provisional = memory_revision(scope.clone(), "unverified", citation.clone());
    provisional.verification = MemoryVerification::Provisional;
    store
        .create_memory(
            &access,
            &MemoryDraft {
                stable_key: "provisional".to_string(),
                revision: provisional,
            },
        )
        .await
        .unwrap();
    let mut expired = memory_revision(scope.clone(), "expired", citation);
    expired.valid_to_unix_seconds = Some(150);
    store
        .create_memory(
            &access,
            &MemoryDraft {
                stable_key: "expired".to_string(),
                revision: expired,
            },
        )
        .await
        .unwrap();
    let unexpired = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 140)
        .await
        .unwrap();
    assert_eq!(unexpired.snapshot().records.len(), 1);
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .unwrap();
    assert!(cut.snapshot().records.is_empty());
    assert_eq!(cut.frontiers().memory, 2);
    assert_eq!(cut.frontiers(), unexpired.frontiers());
    assert!(matches!(
        store
            .revalidate_lane_c_snapshot(&access, &scope, &unexpired, /*now_unix_seconds*/ 200)
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    assert!(matches!(
        store
            .lane_c_snapshot(
                &CognitiveAccess::agent_private(owner),
                &scope,
                /*now_unix_seconds*/ 200
            )
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    assert!(matches!(
        store
            .lane_c_snapshot(
                &CognitiveAccess::agent_private(agent_id(/*suffix*/ 104)),
                &CognitiveScope::AgentPrivate,
                /*now_unix_seconds*/ 200
            )
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    let agent_cut = store
        .lane_c_snapshot(
            &access,
            &CognitiveScope::AgentPrivate,
            /*now_unix_seconds*/ 200,
        )
        .await
        .unwrap();
    assert_eq!(agent_cut.frontiers().memory, 0);
    assert!(agent_cut.snapshot().records.is_empty());
}

#[tokio::test]
async fn context_binding_rejects_forged_owner_frontiers_and_clock_regression() {
    let temp = TempDir::new().unwrap();
    let owner = agent_id(/*suffix*/ 105);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .unwrap();
    let bound = cut
        .bind_context(
            vector(&cut),
            /*acquired_at_unix_ms*/ 200_001,
            /*lease_expires_unix_ms*/ 210_000,
        )
        .unwrap();
    assert_eq!(bound.snapshot(), cut.snapshot());
    let mut forged = vector(&cut);
    forged.tombstone_frontier += 1;
    assert_eq!(
        cut.bind_context(
            forged, /*acquired_at_unix_ms*/ 200_001, /*lease_expires_unix_ms*/ 210_000
        ),
        Err(SnapshotProviderError::GenerationGone)
    );
    assert_eq!(
        cut.bind_context(
            vector(&cut),
            /*acquired_at_unix_ms*/ 201_000,
            /*lease_expires_unix_ms*/ 210_000
        ),
        Err(SnapshotProviderError::InvalidLeaseWindow)
    );
    assert!(matches!(
        store
            .revalidate_lane_c_snapshot(&access, &scope, &cut, /*now_unix_seconds*/ 199)
            .await,
        Err(CognitiveStoreError::Invalid(_))
    ));
}

#[tokio::test]
async fn retained_cut_detects_old_valid_backup_after_ordinary_reopen() {
    let temp = TempDir::new().unwrap();
    let owner = agent_id(/*suffix*/ 106);
    let layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(&access, &source(scope.clone(), "event", "evidence"))
        .await
        .unwrap();
    let first = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "versioned".to_string(),
                revision: memory_revision(scope.clone(), "old", citation.clone()),
            },
        )
        .await
        .unwrap();
    let backup = temp.path().join("old.sqlite3");
    sqlx::query("VACUUM INTO ?")
        .bind(backup.to_str().unwrap())
        .execute(&store.pool)
        .await
        .unwrap();
    store
        .correct_memory(
            &access,
            &first.id.memory_id,
            /*expected_revision*/ 1,
            &memory_revision(scope.clone(), "current", citation),
        )
        .await
        .unwrap();
    let current = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .unwrap();
    let retained_witness = current.cut_digest().to_string();
    store.pool.close().await;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        // VACUUM creates this fixture's new backup with the process umask.
        // Restore a valid private bundle; opening must not repair unsafe files.
        std::fs::set_permissions(&backup, std::fs::Permissions::from_mode(/*mode*/ 0o600)).unwrap();
        assert_eq!(
            std::fs::metadata(&backup).unwrap().permissions().mode() & 0o7777,
            0o600
        );
    }
    std::fs::copy(&backup, layout.cognitive_root().join("cognitive_1.sqlite3")).unwrap();
    // Legacy open verifies internal integrity, but cannot know which backup is latest.
    let reopened = CognitiveStore::open(&layout).await.unwrap();
    assert!(matches!(
        reopened
            .revalidate_lane_c_cut(
                &access,
                &scope,
                retained_witness.parse().unwrap(),
                /*now_unix_seconds*/ 201
            )
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
}
