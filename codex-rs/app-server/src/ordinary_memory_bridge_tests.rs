//! Authored policy/authority and SSE fixtures exercise the real existing-thread
//! transport and SQLite owner. They do not establish a production issuer, UI
//! delivery, correct teacher semantics, Replay consent, Cell rows, or training.
use super::*;
use anyhow::Result;
use codex_core::context::ContextualUserFragment;
use codex_core::context::InternalContextSource;
use codex_core::context::InternalModelContextFragment;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::test_codex::test_codex;
use pretty_assertions::assert_eq;
use std::time::Duration;
use tokio::time::timeout;

#[path = "ordinary_memory_bridge_test_support.rs"]
mod support;
use support::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_thread_observation_commits_once_and_cold_query_preserves_original_ack() -> Result<()>
{
    let temp = tempfile::TempDir::new()?;
    let fixture = writer_fixture(&temp).await?;
    let owner = fixture.writer.owner_agent_id().clone();
    let bridge = host(&fixture.writer);
    let server = start_mock_server().await;
    let policy = Policy::new();
    let test = test_codex()
        .with_extensions(extensions(Arc::clone(&policy)))
        .build_with_auto_env(&server)
        .await?;
    let thread = test.session_configured.thread_id;
    assert!(matches!(
        bridge.enable(thread).await,
        Err(OrdinaryMemoryHostError::Unavailable)
    ));
    bridge.bind_thread_manager(&test.thread_manager);
    bridge.enable(thread).await?;
    bridge.enable(thread).await?;
    let foreign_host = host(&fixture.writer);
    foreign_host.bind_thread_manager(&test.thread_manager);
    assert!(matches!(
        foreign_host.enable(thread).await,
        Err(OrdinaryMemoryHostError::SelectionMismatch)
    ));
    drop(foreign_host);
    test.codex
        .inject_response_items(vec![ContextualUserFragment::into(
            InternalModelContextFragment::new(
                InternalContextSource::from_static("qualification"),
                "hidden-runtime-sentinel",
            ),
        )])
        .await?;
    let response = mount_sse_once(
        &server,
        sse(vec![
            ev_response_created("response-original"),
            final_answer("final-original", "physical final answer"),
            ev_completed("response-original"),
        ]),
    )
    .await;
    let before = fixture.writer.recovery_anchor().await?;
    let turn = test.submit_text_turn("actual submitted input");
    tokio::pin!(turn);
    timeout(Duration::from_secs(/*secs*/ 5), async {
        tokio::select! {
            result = &mut turn => panic!("turn settled before its real terminal gate: {result:?}"),
            () = policy.wait_terminal() => {}
        }
    })
    .await?;
    assert!(matches!(
        bridge.prepare(thread).await,
        Err(OrdinaryMemoryHostError::NoObservation)
    ));
    policy.release.add_permits(/*n*/ 1);
    timeout(Duration::from_secs(/*secs*/ 5), &mut turn).await??;
    let query = bridge.prepare(thread).await?;
    assert_eq!(bridge.prepare(thread).await?, query);
    assert_eq!(fixture.writer.recovery_anchor().await?, before);
    let mut changed = query.clone();
    changed.source_content_sha256 = codex_hepta_contracts::Sha256Digest::for_bytes(b"other source");
    assert!(matches!(
        bridge.commit(thread, &changed).await,
        Err(OrdinaryMemoryHostError::QueryMismatch)
    ));
    let acknowledgement = bridge.commit(thread, &query).await?;
    let committed = fixture.writer.recovery_anchor().await?;
    // Treat the original reply as lost: repeating commit remains query-only.
    assert!(matches!(
        bridge.commit(thread, &query).await,
        Err(OrdinaryMemoryHostError::AlreadySubmitted)
    ));
    assert!(matches!(
        bridge.commit(thread, &changed).await,
        Err(OrdinaryMemoryHostError::QueryMismatch)
    ));
    assert_eq!(
        bridge.read_commit(&query).await?,
        Some(acknowledgement.clone())
    );
    assert_eq!(fixture.writer.recovery_anchor().await?, committed);
    let memory = fixture
        .reader
        .latest_memory(
            &CognitiveAccess::agent_private(owner.clone()),
            &acknowledgement.memory.memory_id,
        )
        .await?;
    assert_eq!(
        memory.verification,
        codex_hepta_memory::MemoryVerification::Verified
    );
    let doc: serde_json::Value = serde_json::from_str(&memory.content)?;
    assert_eq!(
        doc["schema"],
        "hepta.ordinary-provider-physical-observation.v1"
    );
    assert!(memory.content.contains("actual submitted input"));
    assert!(memory.content.contains("physical final answer"));
    assert!(!memory.content.contains("hidden-runtime-sentinel"));
    assert!(
        memory
            .content
            .contains("source-use permission are not established")
    );
    assert_eq!(response.requests().len(), 1);
    assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
    assert!(
        response
            .single_request()
            .body_json()
            .pointer("/text/format")
            .is_none()
    );
    assert_eq!(bridge.disable(thread).await?, Some(query.clone()));
    drop(bridge);
    drop(fixture.writer);
    let reopened_store =
        codex_hepta_memory::CognitiveStore::open(&fixture.fleet.layout().agent(&owner)).await?;
    let reopened = Arc::new(
        codex_hepta_memory::ProductionDurableWriter::open_with_live_verifier(
            reopened_store,
            fixture.authority,
            fixture.verifier,
            "ordinary-bridge-lease",
            /*generation*/ 1,
        )
        .await?,
    );
    let cold = host(&reopened);
    let token = serde_json::from_slice(&serde_json::to_vec(&query)?)?;
    assert_eq!(cold.read_commit(&token).await?, Some(acknowledgement));
    assert!(matches!(
        cold.enable(thread).await,
        Err(OrdinaryMemoryHostError::Unavailable)
    ));
    assert_eq!(response.requests().len(), 1);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn encoded_material_limit_and_revoked_writer_never_retry_the_provider_or_write() -> Result<()>
{
    let temp = tempfile::TempDir::new()?;
    let fixture = writer_fixture(&temp).await?;
    let bridge = host(&fixture.writer);
    let server = start_mock_server().await;
    let policy = Policy::new();
    policy.release.add_permits(/*n*/ 2);
    let test = test_codex()
        .with_extensions(extensions(Arc::clone(&policy)))
        .build_with_auto_env(&server)
        .await?;
    let thread = test.session_configured.thread_id;
    bridge.bind_thread_manager(&test.thread_manager);
    bridge.enable(thread).await?;
    let before = fixture.writer.recovery_anchor().await?;
    let text = "\"".repeat(16 * 1024);
    let response = mount_sse_once(
        &server,
        sse(vec![
            ev_response_created("response-large"),
            final_answer("final-large", &text),
            ev_completed("response-large"),
        ]),
    )
    .await;
    test.submit_text_turn(&text).await?;
    assert_eq!(text.len() * 2, 32 * 1024);
    assert!(matches!(
        bridge.prepare(thread).await,
        Err(OrdinaryMemoryHostError::MaterialTooLarge)
    ));
    assert_eq!(fixture.writer.recovery_anchor().await?, before);
    assert_eq!(response.requests().len(), 1);
    bridge.disable(thread).await?;
    bridge.enable(thread).await?;
    let response = mount_sse_once(
        &server,
        sse(vec![
            ev_response_created("response-small"),
            final_answer("final-small", "bounded answer"),
            ev_completed("response-small"),
        ]),
    )
    .await;
    test.submit_text_turn("second explicit user turn").await?;
    let query = bridge.prepare(thread).await?;
    fixture.revoked.store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        bridge.commit(thread, &query).await,
        Err(OrdinaryMemoryHostError::CommitNotAcknowledged)
    ));
    assert!(bridge.read_commit(&query).await.is_err());
    fixture.revoked.store(/*val*/ false, Ordering::SeqCst);
    assert!(matches!(
        bridge.commit(thread, &query).await,
        Err(OrdinaryMemoryHostError::AlreadySubmitted)
    ));
    assert_eq!(bridge.read_commit(&query).await?, None);
    assert_eq!(fixture.writer.recovery_anchor().await?, before);
    assert_eq!(response.requests().len(), 1);
    assert_eq!(policy.calls.load(Ordering::SeqCst), 2);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn dropping_old_host_cannot_remove_a_replacement_attachment() -> Result<()> {
    let temp = tempfile::TempDir::new()?;
    let fixture = writer_fixture(&temp).await?;
    let bridge = host(&fixture.writer);
    let server = start_mock_server().await;
    let test = test_codex().build_with_auto_env(&server).await?;
    let thread = test.session_configured.thread_id;
    bridge.bind_thread_manager(&test.thread_manager);
    bridge.enable(thread).await?;
    let data = test.codex.thread_extension_data();
    let original = data.get::<VisibleProviderCaptureV1>().unwrap();
    data.insert(VisibleProviderCaptureV1::new(/*capacity*/ 1).unwrap());
    let replacement = data.get::<VisibleProviderCaptureV1>().unwrap();
    assert!(!Arc::ptr_eq(&original, &replacement));
    drop(bridge);
    assert!(Arc::ptr_eq(
        &data.get::<VisibleProviderCaptureV1>().unwrap(),
        &replacement
    ));
    assert_eq!(original.pending_count().unwrap(), 0);
    assert!(
        original.restart().is_ok(),
        "the old host stopped only its original capture"
    );
    assert!(
        replacement.restart().is_err(),
        "the replacement remains active"
    );
    assert!(data.remove_if_same(&replacement).is_some());
    let fresh = host(&fixture.writer);
    fresh.bind_thread_manager(&test.thread_manager);
    fresh.enable(thread).await?;
    fresh.disable(thread).await?;
    assert!(data.get::<VisibleProviderCaptureV1>().is_none());
    fresh.enable(thread).await?;
    assert!(data.get::<VisibleProviderCaptureV1>().is_some());
    Ok(())
}

#[path = "ordinary_memory_bridge_concurrency_tests.rs"]
mod concurrency;
