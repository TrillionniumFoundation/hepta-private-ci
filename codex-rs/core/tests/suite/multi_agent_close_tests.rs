use std::sync::Arc;
use std::sync::OnceLock;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use anyhow::Context;
use anyhow::Result;
use codex_agent_graph_store::AgentGraphStore;
use codex_agent_graph_store::ThreadSpawnEdgeStatus;
use codex_core::test_support::auth_manager_from_auth_with_home;
use codex_core::test_support::resume_thread_from_rollout_with_environments;
use codex_login::CodexAuth;
use codex_protocol::mcp::ClientMcpExtensions;
use core_test_support::responses::start_mock_server;
use core_test_support::skip_if_no_network;
use futures::FutureExt;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tokio::sync::Notify;

#[path = "multi_agent_close_store.rs"]
mod store;
#[path = "multi_agent_close_test_support.rs"]
mod support;

use store::*;
use support::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn close_agent_tool_preserves_a_runtime_replaced_during_shutdown() -> Result<()> {
    skip_if_no_network!(Ok(()));

    tokio::time::timeout(TEST_TIMEOUT, async {
        let server = start_mock_server().await;
        let stop = Arc::new(CloseStoreGate {
            target: OnceLock::new(),
            fired: AtomicBool::new(/*v*/ false),
            entered: Notify::new(),
            release: Notify::new(),
        });
        let store_gate = Arc::clone(&stop);
        let test = agent_builder()
            .with_thread_store_wrapper(move |inner| {
                Arc::new(GatedThreadStore {
                    inner,
                    gate: Arc::clone(&store_gate),
                })
            })
            .build_with_auto_env(&server)
            .await?;
        let (child_id, original) = spawn_child(
            &server,
            &test.thread_manager,
            &test.codex,
            "replacement-spawn",
        )
        .await?;
        assert!(stop.target.set(child_id).is_ok());
        let _release_on_error = ReleaseStoreGate(Arc::clone(&stop));
        let observed = start_tool_turn(
            &server,
            &test.codex,
            "replacement-close",
            "close_agent",
            json!({"target": child_id}),
        )
        .await?;
        stop.entered.notified().await;
        let removed = test
            .thread_manager
            .remove_thread_if_matches(&child_id, &original)
            .await
            .context("remove the exact stopped runtime")?;
        assert!(Arc::ptr_eq(&removed, &original));
        let config = original.config().await.as_ref().clone();
        let auth = auth_manager_from_auth_with_home(
            CodexAuth::from_api_key("dummy"),
            config.codex_home.to_path_buf(),
        );
        let replacement = resume_thread_from_rollout_with_environments(
            &test.thread_manager,
            config,
            original
                .rollout_path()
                .context("materialized child rollout")?,
            auth,
            ClientMcpExtensions::default(),
            original.environment_selections().await,
        )
        .await?;
        assert_eq!(replacement.thread_id, child_id);
        assert!(!Arc::ptr_eq(&replacement.thread, &original));
        stop.release.notify_one();
        let output = finish_tool_turn(&test.codex, &observed, "replacement-close").await?;
        assert!(output.contains("changed runtime while closing; retry the close"));
        let current = test.thread_manager.get_thread(child_id).await?;
        assert!(Arc::ptr_eq(&current, &replacement.thread));
        assert!(current.wait_until_terminated().now_or_never().is_none());
        ordinary_turn(&server, &current, "replacement-still-runs").await?;
        let retry = start_tool_turn(
            &server,
            &test.codex,
            "replacement-retry",
            "close_agent",
            json!({"target": child_id}),
        )
        .await?;
        let output = finish_tool_turn(&test.codex, &retry, "replacement-retry").await?;
        let output: Value = serde_json::from_str(&output)?;
        assert!(output.get("previous_status").is_some());
        assert!(test.thread_manager.get_thread(child_id).await.is_err());
        test.codex.shutdown_and_wait().await?;
        Ok(())
    })
    .await
    .context("agent replacement tool integration exceeded 60 seconds")?
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn close_agent_tool_storage_failure_preserves_the_live_tree_until_retry() -> Result<()> {
    skip_if_no_network!(Ok(()));

    tokio::time::timeout(TEST_TIMEOUT, async {
        let server = start_mock_server().await;
        let fail_close = Arc::new(AtomicBool::new(/*v*/ false));
        let recorded = Arc::new(OnceLock::<Arc<dyn AgentGraphStore>>::new());
        let graph_slot = Arc::clone(&recorded);
        let failure_flag = Arc::clone(&fail_close);
        let test = agent_builder()
            .with_agent_graph_store_wrapper(move |inner| {
                assert!(graph_slot.set(Arc::clone(&inner)).is_ok());
                Arc::new(FailingCloseGraph {
                    inner,
                    fail_close: Arc::clone(&failure_flag),
                })
            })
            .build_with_auto_env(&server)
            .await?;
        let root_id = test.codex.session_configured().thread_id;
        let (child_id, child) =
            spawn_child(&server, &test.thread_manager, &test.codex, "failure-child").await?;
        let (grandchild_id, grandchild) =
            spawn_child(&server, &test.thread_manager, &child, "failure-grandchild").await?;
        let graph = recorded.get().context("retain the actual SQLite graph")?;
        let open_before = graph
            .list_thread_spawn_descendants(root_id, Some(ThreadSpawnEdgeStatus::Open))
            .await?;
        assert_eq!(open_before, vec![child_id, grandchild_id]);
        fail_close.store(/*val*/ true, Ordering::Release);
        let failed = start_tool_turn(
            &server,
            &test.codex,
            "storage-failure-close",
            "close_agent",
            json!({"target": child_id}),
        )
        .await?;
        let output = finish_tool_turn(&test.codex, &failed, "storage-failure-close").await?;
        assert!(output.contains("failed to persist thread-spawn edge status"));
        assert!(output.contains(STORE_FAILURE));
        assert_eq!(
            graph
                .list_thread_spawn_descendants(root_id, Some(ThreadSpawnEdgeStatus::Open))
                .await?,
            open_before,
        );
        for (id, expected) in [(child_id, &child), (grandchild_id, &grandchild)] {
            let current = test.thread_manager.get_thread(id).await?;
            assert!(Arc::ptr_eq(&current, expected));
            assert!(current.wait_until_terminated().now_or_never().is_none());
        }
        ordinary_turn(&server, &child, "child-survives-storage-failure").await?;
        ordinary_turn(&server, &grandchild, "grandchild-survives-storage-failure").await?;
        fail_close.store(/*val*/ false, Ordering::Release);
        let retry = start_tool_turn(
            &server,
            &test.codex,
            "storage-retry-close",
            "close_agent",
            json!({"target": child_id}),
        )
        .await?;
        let output = finish_tool_turn(&test.codex, &retry, "storage-retry-close").await?;
        let output: Value = serde_json::from_str(&output)?;
        assert!(output.get("previous_status").is_some());
        assert!(test.thread_manager.get_thread(child_id).await.is_err());
        assert!(test.thread_manager.get_thread(grandchild_id).await.is_err());
        assert_eq!(
            graph
                .list_thread_spawn_children(root_id, Some(ThreadSpawnEdgeStatus::Closed))
                .await?,
            vec![child_id],
        );
        test.codex.shutdown_and_wait().await?;
        Ok(())
    })
    .await
    .context("agent close persistence integration exceeded 60 seconds")?
}
