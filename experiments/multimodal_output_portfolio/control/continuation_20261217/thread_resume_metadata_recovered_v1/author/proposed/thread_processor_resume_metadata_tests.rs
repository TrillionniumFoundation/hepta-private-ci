use super::merge_persisted_resume_metadata;
use super::read_persisted_resume_metadata;
use crate::error_code::INTERNAL_ERROR_CODE;
use anyhow::Result;
use codex_core::config::ConfigOverrides;
use codex_protocol::ThreadId;
use codex_protocol::openai_models::ReasoningEffort;
use codex_protocol::protocol::SessionSource;
use codex_rollout::state_db::StateDbHandle;
use codex_state::SqliteConfig;
use codex_state::StateRuntime;
use codex_state::ThreadMetadataBuilder;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use serde_json::Value;
use std::collections::HashMap;
use tempfile::TempDir;

fn resume_thread_id() -> Result<ThreadId> {
    Ok(ThreadId::from_string(
        "3f941c35-29b3-493b-b0a4-e25800d9aeb0",
    )?)
}

async fn open_state_db(temp_dir: &TempDir) -> Result<StateDbHandle> {
    let sqlite = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(
        temp_dir.path().join("state"),
    )?);
    StateRuntime::init(sqlite, "persisted-provider".to_string()).await
}

#[tokio::test]
async fn read_persisted_resume_metadata_without_optional_database_is_absent() -> Result<()> {
    let metadata =
        read_persisted_resume_metadata(/*state_db*/ None, resume_thread_id()?)
            .await
            .expect("an unconfigured optional database is not an error");

    assert_eq!(metadata, None);
    Ok(())
}

#[tokio::test]
async fn read_persisted_resume_metadata_missing_row_is_absent() -> Result<()> {
    let temp_dir = TempDir::new()?;
    let state_db = open_state_db(&temp_dir).await?;
    let metadata = read_persisted_resume_metadata(Some(&state_db), resume_thread_id()?).await;
    state_db.close().await;

    assert_eq!(metadata.expect("a missing row is not an error"), None);
    Ok(())
}

#[tokio::test]
async fn read_persisted_resume_metadata_preserves_row_and_explicit_overrides() -> Result<()> {
    let temp_dir = TempDir::new()?;
    let state_db = open_state_db(&temp_dir).await?;
    let thread_id = resume_thread_id()?;
    let mut builder = ThreadMetadataBuilder::new(
        thread_id,
        temp_dir.path().join("rollout.jsonl"),
        codex_utils_time::Timestamp::now(),
        SessionSource::Cli,
    );
    builder.cwd = temp_dir.path().to_path_buf();
    let mut metadata = builder.build("persisted-provider");
    metadata.model = Some("persisted-model".to_string());

    for reasoning_effort in [Some(ReasoningEffort::High), None] {
        metadata.reasoning_effort = reasoning_effort;
        state_db.upsert_thread(&metadata).await?;
        let expected = state_db
            .get_thread(thread_id)
            .await?
            .expect("the upserted row should exist");
        let persisted = read_persisted_resume_metadata(Some(&state_db), thread_id)
            .await
            .expect("an available database should be readable")
            .expect("the persisted row should be retained");

        assert_eq!(persisted, expected);
        let mut request_overrides = None;
        let mut typesafe_overrides = ConfigOverrides::default();
        merge_persisted_resume_metadata(
            &mut request_overrides,
            &mut typesafe_overrides,
            &persisted,
        );
        let expected_reasoning = metadata.reasoning_effort.as_ref().map(|effort| {
            HashMap::from([(
                "model_reasoning_effort".to_string(),
                Value::String(effort.to_string()),
            )])
        });
        assert_eq!(
            (
                typesafe_overrides.model,
                typesafe_overrides.model_provider,
                request_overrides,
            ),
            (
                Some("persisted-model".to_string()),
                Some("persisted-provider".to_string()),
                expected_reasoning,
            )
        );

        let explicit = Some(HashMap::from([(
            "model_reasoning_effort".to_string(),
            Value::String("low".to_string()),
        )]));
        let mut request_overrides = explicit.clone();
        let mut typesafe_overrides = ConfigOverrides {
            model: Some("request-model".to_string()),
            ..Default::default()
        };
        merge_persisted_resume_metadata(
            &mut request_overrides,
            &mut typesafe_overrides,
            &persisted,
        );
        assert_eq!(
            (
                typesafe_overrides.model,
                typesafe_overrides.model_provider,
                request_overrides,
            ),
            (Some("request-model".to_string()), None, explicit)
        );
    }

    state_db.close().await;
    Ok(())
}

#[tokio::test]
async fn read_persisted_resume_metadata_closed_database_returns_original_error() -> Result<()> {
    let temp_dir = TempDir::new()?;
    let state_db = open_state_db(&temp_dir).await?;
    let thread_id = resume_thread_id()?;
    state_db.close().await;

    let original_error = state_db
        .get_thread(thread_id)
        .await
        .expect_err("reading a normally closed database should fail");
    let error = read_persisted_resume_metadata(Some(&state_db), thread_id)
        .await
        .expect_err("database read failure must not become missing metadata");

    assert_eq!(
        (error.code, error.message, error.data),
        (
            INTERNAL_ERROR_CODE,
            format!(
                "failed to read persisted resume metadata for thread {thread_id}: {original_error}"
            ),
            None,
        )
    );
    Ok(())
}
