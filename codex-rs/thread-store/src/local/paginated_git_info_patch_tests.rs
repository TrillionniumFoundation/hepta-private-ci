use super::super::LocalThreadStore;
use super::super::test_support::test_config;
use super::super::test_support::write_session_file_with_history_mode;
use crate::GitInfoPatch;
use crate::ThreadMetadataPatch;
use crate::ThreadStore;
use crate::UpdateThreadMetadataParams;
use codex_protocol::ThreadId;
use codex_protocol::protocol::GitInfo;
use codex_protocol::protocol::ThreadHistoryMode;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use uuid::Uuid;

#[tokio::test]
async fn combined_literal_patch_fills_paginated_git_fields_after_an_explicit_clear() {
    let home = TempDir::new().expect("temp dir");
    let config = test_config(home.path());
    let uuid = Uuid::new_v4();
    let id = ThreadId::from_string(&uuid.to_string()).expect("thread id");
    let path = write_session_file_with_history_mode(
        home.path(),
        "2025-01-03T14-35-00",
        uuid,
        ThreadHistoryMode::Paginated,
    )
    .expect("session file");
    let original = std::fs::read(&path).expect("original rollout");
    let runtime = codex_state::StateRuntime::init(
        config.sqlite.clone(),
        config.default_model_provider_id.clone(),
    )
    .await
    .expect("initialize state");
    codex_rollout::state_db::reconcile_rollout(
        Some(runtime.as_ref()),
        &path,
        &config.default_model_provider_id,
        /*builder*/ None,
        &[],
        /*archived_only*/ None,
        /*new_thread_memory_mode*/ None,
    )
    .await;
    assert!(
        runtime
            .update_thread_git_info(id, Some(None), Some(None), Some(None))
            .await
            .expect("clear current Git fields")
    );
    let store = LocalThreadStore::new(config, Some(runtime.clone()));
    let result = store
        .update_thread_metadata(UpdateThreadMetadataParams {
            thread_id: id,
            patch: ThreadMetadataPatch {
                // A model observation makes requires_rollout_compatibility_update
                // false, so this must work through the ordinary upsert itself.
                model: Some("updated-model".to_string()),
                git_info: Some(GitInfoPatch {
                    sha: Some(Some("literal-sha".to_string())),
                    branch: Some(Some("literal-branch".to_string())),
                    origin_url: Some(Some("literal-origin".to_string())),
                }),
                ..Default::default()
            },
            include_archived: false,
        })
        .await
        .expect("combined metadata update")
        .expect("updated thread");
    assert_eq!(
        serde_json::to_value(&result.git_info).expect("serialize updated Git info"),
        serde_json::to_value(Some(GitInfo {
            commit_hash: Some(codex_git_utils::GitSha::new("literal-sha")),
            branch: Some("literal-branch".to_string()),
            repository_url: Some("literal-origin".to_string()),
        }))
        .expect("serialize expected Git info")
    );
    let actual = runtime.get_thread(id).await.unwrap().unwrap();
    assert_eq!(
        (
            actual.model,
            actual.git_sha,
            actual.git_branch,
            actual.git_origin_url,
        ),
        (
            Some("updated-model".to_string()),
            Some("literal-sha".to_string()),
            Some("literal-branch".to_string()),
            Some("literal-origin".to_string()),
        )
    );
    assert_eq!(std::fs::read(&path).expect("unchanged rollout"), original);
    runtime.close().await;
}
