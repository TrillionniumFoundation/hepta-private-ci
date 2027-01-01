use crate::StateRuntime;
use crate::runtime::test_support::test_thread_metadata;
use crate::runtime::test_support::unique_temp_dir;
use codex_protocol::ThreadId;
use codex_protocol::protocol::ThreadHistoryMode;
use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn snapshot_upsert_keeps_explicitly_cleared_paginated_git_fields() {
    let home = unique_temp_dir();
    let runtime = StateRuntime::init(
        crate::SqliteConfig::new_for_testing(home.as_path().abs()),
        "test-provider".to_string(),
    )
    .await
    .expect("initialize state");
    for stale_mode in [ThreadHistoryMode::Paginated, ThreadHistoryMode::Legacy] {
        let id = ThreadId::new();
        let mut seed = test_thread_metadata(&home, id, home.clone());
        seed.history_mode = ThreadHistoryMode::Paginated;
        seed.git_sha = Some("old-sha".to_string());
        seed.git_branch = Some("old-branch".to_string());
        seed.git_origin_url = Some("old-origin".to_string());
        runtime
            .upsert_thread_preserving_paginated_git_info(&seed)
            .await
            .expect("new rows retain their supplied Git fields");
        let mut stale = runtime.get_thread(id).await.unwrap().unwrap();
        assert_eq!(
            (
                stale.git_sha.as_deref(),
                stale.git_branch.as_deref(),
                stale.git_origin_url.as_deref()
            ),
            (Some("old-sha"), Some("old-branch"), Some("old-origin"))
        );
        stale.history_mode = stale_mode;
        stale.title = "refreshed title".to_string();
        assert!(
            runtime
                .update_thread_git_info(id, Some(None), Some(None), Some(None))
                .await
                .unwrap()
        );
        // A real read happened before the committed clear; this write is the
        // deterministic suffix of the read-clear-stale-write interleaving.
        runtime
            .upsert_thread_preserving_paginated_git_info(&stale)
            .await
            .unwrap();
        let actual = runtime.get_thread(id).await.unwrap().unwrap();
        assert_eq!(
            (
                actual.history_mode,
                actual.git_sha,
                actual.git_branch,
                actual.git_origin_url,
                actual.title,
            ),
            (
                ThreadHistoryMode::Paginated,
                None,
                None,
                None,
                "refreshed title".to_string(),
            )
        );
    }
    runtime.close().await;
    let _ = tokio::fs::remove_dir_all(home).await;
}

#[tokio::test]
async fn snapshot_upsert_preserves_a_partial_git_clear_and_newer_value() {
    let home = unique_temp_dir();
    let runtime = StateRuntime::init(
        crate::SqliteConfig::new_for_testing(home.as_path().abs()),
        "test-provider".to_string(),
    )
    .await
    .expect("initialize state");
    let id = ThreadId::new();
    let mut seed = test_thread_metadata(&home, id, home.clone());
    seed.history_mode = ThreadHistoryMode::Paginated;
    seed.git_sha = Some("old-sha".to_string());
    seed.git_branch = Some("old-branch".to_string());
    seed.git_origin_url = Some("old-origin".to_string());
    runtime.upsert_thread(&seed).await.unwrap();
    let stale = runtime.get_thread(id).await.unwrap().unwrap();
    assert!(
        runtime
            .update_thread_git_info(
                id,
                Some(None),
                Some(Some("new-branch")),
                /*git_origin_url*/ None,
            )
            .await
            .unwrap()
    );
    runtime
        .upsert_thread_preserving_paginated_git_info(&stale)
        .await
        .unwrap();
    let actual = runtime.get_thread(id).await.unwrap().unwrap();
    assert_eq!(
        (actual.git_sha, actual.git_branch, actual.git_origin_url),
        (
            None,
            Some("new-branch".to_string()),
            Some("old-origin".to_string())
        )
    );
    runtime.close().await;
    let _ = tokio::fs::remove_dir_all(home).await;
}

#[tokio::test]
async fn legacy_promotion_and_literal_upserts_keep_their_fill_missing_contract() {
    let home = unique_temp_dir();
    let runtime = StateRuntime::init(
        crate::SqliteConfig::new_for_testing(home.as_path().abs()),
        "test-provider".to_string(),
    )
    .await
    .expect("initialize state");
    let id = ThreadId::new();
    let mut seed = test_thread_metadata(&home, id, home.clone());
    seed.git_branch = Some("existing-branch".to_string());
    runtime.upsert_thread(&seed).await.unwrap();
    let mut incoming = seed;
    incoming.history_mode = ThreadHistoryMode::Paginated;
    incoming.git_sha = Some("first-sha".to_string());
    incoming.git_branch = Some("ignored-branch".to_string());
    incoming.git_origin_url = Some("first-origin".to_string());
    runtime
        .upsert_thread_preserving_paginated_git_info(&incoming)
        .await
        .unwrap();
    let promoted = runtime.get_thread(id).await.unwrap().unwrap();
    assert_eq!(
        (
            promoted.history_mode,
            promoted.git_sha,
            promoted.git_branch,
            promoted.git_origin_url,
        ),
        (
            ThreadHistoryMode::Paginated,
            Some("first-sha".to_string()),
            Some("existing-branch".to_string()),
            Some("first-origin".to_string()),
        )
    );
    assert!(
        runtime
            .update_thread_git_info(id, Some(None), Some(None), Some(None))
            .await
            .unwrap()
    );
    // This entry point is intentionally unchanged for literal Git patches.
    runtime.upsert_thread(&incoming).await.unwrap();
    let literal = runtime.get_thread(id).await.unwrap().unwrap();
    assert_eq!(
        (literal.git_sha, literal.git_branch, literal.git_origin_url),
        (
            incoming.git_sha,
            incoming.git_branch,
            incoming.git_origin_url
        )
    );
    runtime.close().await;
    let _ = tokio::fs::remove_dir_all(home).await;
}
