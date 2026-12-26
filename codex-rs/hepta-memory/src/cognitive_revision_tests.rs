use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::CognitiveAccess;
use crate::CognitiveRuntime;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::CognitiveUnavailableReason;
use crate::KgFactSetDraft;
use crate::MemoryDraft;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::StableMemoryId;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;

async fn seeded() -> (
    TempDir,
    CognitiveStore,
    CognitiveAccess,
    StableMemoryId,
    MemoryRevisionDraft,
) {
    let temp = TempDir::new().expect("temporary store");
    let owner = agent_id(/*suffix*/ 91);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("open store");
    let access = CognitiveAccess::agent_private(owner.clone());
    let citation = store
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "revision-boundary-source",
                "original citation",
            ),
        )
        .await
        .expect("source");
    let draft = MemoryRevisionDraft {
        scope: CognitiveScope::AgentPrivate,
        content: "original revision".to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: i64::MIN,
        valid_to_unix_seconds: Some(i64::MAX),
        citations: vec![citation],
    };
    let record = store
        .create_memory(
            &access,
            &MemoryDraft {
                stable_key: "revision-boundary".to_string(),
                revision: draft.clone(),
            },
        )
        .await
        .expect("initial revision");
    (temp, store, access, record.id.memory_id, draft)
}

async fn revision_count(store: &CognitiveStore) -> i64 {
    sqlx::query_scalar("SELECT COUNT(*) FROM memory_revisions")
        .fetch_one(&store.pool)
        .await
        .expect("revision count")
}

#[tokio::test]
async fn public_revision_preserves_byte_and_signed_time_boundaries() {
    let (_temp, store, access, id, mut draft) = seeded().await;
    draft.content = "é".repeat(32768);
    let accepted = store
        .revise_memory(&access, &id, /*expected_revision*/ 1, &draft)
        .await
        .expect("original 65536 byte boundary");
    assert_eq!(accepted.id.revision, 2);
    assert_eq!(accepted.content, draft.content);
    assert_eq!(accepted.valid_from_unix_seconds, i64::MIN);
    assert_eq!(accepted.valid_to_unix_seconds, Some(i64::MAX));
    draft.content.push('x');
    draft.valid_to_unix_seconds = Some(i64::MIN);
    draft.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "\u{3000}".to_string(),
    };
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ 2, &draft).await,
        Err(CognitiveStoreError::Invalid(message)) if message == "memory content must contain 1..=65536 bytes")
    );
    draft.content = "x".to_string();
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ 2, &draft).await,
        Err(CognitiveStoreError::Invalid(message)) if message == "memory valid_to must be after valid_from")
    );
    draft.valid_to_unix_seconds = Some(i64::MAX);
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ 2, &draft).await,
        Err(CognitiveStoreError::Invalid(message)) if message == "tombstone reason must contain 1..=256 bytes")
    );
    assert_eq!(revision_count(&store).await, 2);
    assert_eq!(
        store
            .latest_memory(&access, &id)
            .await
            .expect("head after rejections"),
        accepted
    );
}

#[tokio::test]
async fn public_revision_keeps_query_authorization_scope_and_range_order() {
    let (_temp, store, access, id, mut draft) = seeded().await;
    let absent = StableMemoryId::for_key(
        store.owner_agent_id(),
        &CognitiveScope::AgentPrivate,
        "absent",
    );
    assert!(
        matches!(store.revise_memory(&access, &absent, /*expected_revision*/ u64::MAX, &draft).await,
        Err(CognitiveStoreError::Invalid(message)) if message == "memory does not exist")
    );
    let foreign = CognitiveAccess::agent_private(agent_id(/*suffix*/ 92));
    assert!(matches!(
        store
            .revise_memory(&foreign, &id, /*expected_revision*/ u64::MAX, &draft)
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    draft.content.clear();
    assert!(
        matches!(store.revise_memory(&foreign, &id, /*expected_revision*/ u64::MAX, &draft).await,
        Err(CognitiveStoreError::Invalid(message)) if message == "memory content must contain 1..=65536 bytes")
    );
    draft.content = "new revision".to_string();
    draft.scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: workspace("scope-change"),
    };
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ u64::MAX, &draft).await,
        Err(CognitiveStoreError::AccessDenied(message)) if message == "memory scope cannot change across revisions")
    );
    draft.scope = CognitiveScope::AgentPrivate;
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ u64::MAX, &draft).await,
        Err(CognitiveStoreError::Invalid(message)) if message == "revision exceeds i64")
    );
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ 2, &draft).await,
        Err(CognitiveStoreError::Conflict(message)) if message == "expected memory revision 2, found 1")
    );
    assert_eq!(revision_count(&store).await, 1);
    let record = store
        .revise_memory(&access, &id, /*expected_revision*/ 1, &draft)
        .await
        .expect("valid retry");
    assert_eq!(record.id.revision, 2);
}

#[tokio::test]
async fn public_tombstone_is_not_resurrected_after_a_failed_cas() {
    let (_temp, store, access, id, mut draft) = seeded().await;
    draft.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "\u{200b}".to_string(),
    };
    let retired = store
        .revise_memory(&access, &id, /*expected_revision*/ 1, &draft)
        .await
        .expect("non-whitespace original reason");
    draft.lifecycle = MemoryLifecycleState::Active;
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ 1, &draft).await,
        Err(CognitiveStoreError::Conflict(message)) if message == "expected memory revision 1, found 2")
    );
    assert!(
        matches!(store.revise_memory(&access, &id, /*expected_revision*/ 2, &draft).await,
        Err(CognitiveStoreError::Conflict(message)) if message == "a tombstoned memory cannot be resurrected by correction")
    );
    assert_eq!(revision_count(&store).await, 2);
    assert_eq!(
        store
            .latest_memory(&access, &id)
            .await
            .expect("retired head"),
        retired
    );
}

#[tokio::test]
async fn pure_decision_rejection_rolls_back_real_writer_source_staging() {
    let (_temp, store, access, id, mut draft) = seeded().await;
    let count = "SELECT (SELECT COUNT(*) FROM source_ledger), (SELECT COUNT(*) FROM memory_revisions), (SELECT COUNT(*) FROM kg_projection_generation_receipts)";
    let before: (i64, i64, i64) = sqlx::query_as(count)
        .fetch_one(&store.pool)
        .await
        .expect("before");
    draft.content = "staged source".to_string();
    draft.citations.clear();
    draft.valid_to_unix_seconds = Some(draft.valid_from_unix_seconds);
    let correction_source = source(
        CognitiveScope::AgentPrivate,
        "rejected-revision-source",
        "staged source",
    );
    assert!(
        matches!(store.correct_with_kg(&access, &id, /*expected_revision*/ 1,
        &correction_source, &draft, &KgFactSetDraft::default()).await,
        Err(CognitiveStoreError::Invalid(message)) if message == "memory valid_to must be after valid_from")
    );
    let after: (i64, i64, i64) = sqlx::query_as(count)
        .fetch_one(&store.pool)
        .await
        .expect("after");
    assert_eq!(after, before);
}

#[test]
fn native_open_failure_retains_an_independent_sanitized_reason() {
    let runtime = CognitiveRuntime::from_open_result(Err(CognitiveStoreError::NativeBoundary(
        "native mismatch at /private/artifact".to_string(),
    )));
    assert!(runtime.available_store().is_none());
    assert_eq!(
        runtime.unavailable_reason(),
        Some(CognitiveUnavailableReason::NativeBoundary)
    );
    assert_eq!(
        runtime
            .unavailable_reason()
            .map(CognitiveUnavailableReason::code),
        Some("native_boundary")
    );
}
