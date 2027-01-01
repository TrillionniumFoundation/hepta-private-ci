use super::MemoryStore;
use crate::Phase2JobClaimOutcome;
use crate::SqliteConfig;
use crate::Stage1JobClaimOutcome;
use crate::Stage1Output;
use crate::StateRuntime;
use crate::runtime::test_support::test_thread_metadata;
use crate::runtime::test_support::unique_temp_dir;
use codex_protocol::ThreadId;
use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;
use sqlx::sqlite::SqlitePoolOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use tokio::sync::oneshot;

struct SelectionFixture {
    runtime: Arc<StateRuntime>,
    reader: MemoryStore,
    ids: [ThreadId; 3],
    expected: Vec<Stage1Output>,
    blocked: oneshot::Receiver<()>,
    release: Option<oneshot::Sender<()>>,
}

impl SelectionFixture {
    async fn close(self) {
        self.reader.pool.close().await;
        self.reader.state_pool.close().await;
        self.runtime.close().await;
    }
}

async fn write_output(
    runtime: &StateRuntime,
    thread_id: ThreadId,
    source_updated_at: i64,
    text: &str,
) -> anyhow::Result<()> {
    let Stage1JobClaimOutcome::Claimed { ownership_token } = runtime
        .memories()
        .try_claim_stage1_job(
            thread_id,
            ThreadId::new(),
            source_updated_at,
            /*lease_seconds*/ 3600,
            /*max_running_jobs*/ 3,
        )
        .await?
    else {
        anyhow::bail!("stage-1 fixture claim was not admitted");
    };
    assert!(
        runtime
            .memories()
            .mark_stage1_job_succeeded(
                thread_id,
                &ownership_token,
                source_updated_at,
                text,
                text,
                /*rollout_slug*/ None,
            )
            .await?
    );
    Ok(())
}

async fn selection_fixture(home: &Path) -> anyhow::Result<SelectionFixture> {
    let runtime = StateRuntime::init(
        SqliteConfig::new_for_testing(home.abs()),
        "test-provider".to_string(),
    )
    .await?;
    let ids = [ThreadId::new(), ThreadId::new(), ThreadId::new()];
    let source_updated_at = codex_utils_time::Timestamp::now().timestamp() - 1;
    for ((thread_id, count), text) in ids.into_iter().zip([4, 3, 2]).zip(["X", "A", "B"]) {
        runtime
            .upsert_thread(&test_thread_metadata(home, thread_id, home.join(text)))
            .await?;
        write_output(runtime.as_ref(), thread_id, source_updated_at, text).await?;
        assert_eq!(
            runtime
                .memories()
                .record_stage1_output_usage(&vec![thread_id; count])
                .await?,
            count
        );
    }
    assert!(
        runtime
            .memories()
            .mark_thread_memory_mode_polluted(ids[0])
            .await?
    );
    assert!(matches!(
        runtime
            .memories()
            .try_claim_global_phase2_job(ThreadId::new(), /*lease_seconds*/ 3600)
            .await?,
        Phase2JobClaimOutcome::Claimed { .. }
    ));
    let expected = runtime
        .memories()
        .get_phase2_input_selection(/*n*/ 2, /*max_unused_days*/ 30)
        .await?;
    let mut expected_ids = vec![ids[1], ids[2]];
    expected_ids.sort_by_key(ToString::to_string);
    assert_eq!(
        expected.iter().map(|entry| entry.thread_id).collect::<Vec<_>>(),
        expected_ids
    );

    let (blocked_tx, blocked) = oneshot::channel();
    let (release, release_rx) = oneshot::channel();
    let gate = Arc::new(Mutex::new(Some((blocked_tx, release_rx))));
    let state_options = SqlitePoolOptions::new()
        .max_connections(/*max*/ 1)
        .min_connections(/*min*/ 0)
        .after_connect(move |_, _| {
            let gate = gate.lock().expect("selection gate lock").take();
            Box::pin(async move {
                if let Some((blocked_tx, release_rx)) = gate {
                    let _ = blocked_tx.send(());
                    release_rx.await.map_err(|_| {
                        sqlx::Error::Protocol("selection test gate closed".to_string())
                    })?;
                }
                Ok(())
            })
        });
    // The existing shim preserves callbacks. Both pools are lazy and have no
    // background minimum connections, so the first state connection can only
    // be requested after the real selector has materialized its first page.
    let state_pool = SqliteConfig::open_existing_lazy_durable_evidence_url(
        &format!("sqlite://{}", runtime.sqlite().state_db_path().display()),
        state_options,
    )?;
    let memory_pool = SqliteConfig::open_existing_lazy_durable_evidence_url(
        &format!("sqlite://{}", runtime.sqlite().memories_db_path().display()),
        SqlitePoolOptions::new()
            .max_connections(/*max*/ 1)
            .min_connections(/*min*/ 0),
    )?;
    let reader = MemoryStore::new(Arc::new(memory_pool), Arc::new(state_pool));
    Ok(SelectionFixture {
        runtime,
        reader,
        ids,
        expected,
        blocked,
        release: Some(release),
    })
}

#[tokio::test]
async fn phase2_selection_keeps_one_snapshot_when_usage_reorders_pages() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let mut fixture = selection_fixture(&home).await?;
    let reader = fixture.reader.clone();
    let selection = tokio::spawn(async move {
        reader
            .get_phase2_input_selection(/*n*/ 2, /*max_unused_days*/ 30)
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), &mut fixture.blocked).await??;
    // Initial page: X (not enabled), A. Promote B ahead of X while the
    // selector is paused before its first state-eligibility read.
    let b = fixture.ids[2];
    assert_eq!(
        tokio::time::timeout(
            Duration::from_secs(/*secs*/ 10),
            fixture
                .runtime
                .memories()
                .record_stage1_output_usage(&[b, b, b]),
        )
        .await??,
        3
    );
    fixture
        .release
        .take()
        .expect("release gate")
        .send(())
        .expect("selector waiting");
    let selected = tokio::time::timeout(Duration::from_secs(/*secs*/ 10), selection).await???;
    assert_eq!(selected, fixture.expected);
    fixture.close().await;
    Ok(())
}

#[tokio::test]
async fn phase2_selection_hydrates_the_same_snapshot_after_output_replacement() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let mut fixture = selection_fixture(&home).await?;
    let reader = fixture.reader.clone();
    let selection = tokio::spawn(async move {
        reader
            .get_phase2_input_selection(/*n*/ 2, /*max_unused_days*/ 30)
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), &mut fixture.blocked).await??;
    let a = fixture.ids[1];
    let old_a = fixture
        .expected
        .iter()
        .find(|entry| entry.thread_id == a)
        .expect("A");
    let new_source_updated_at = old_a.source_updated_at.timestamp() + 1;
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 10),
        write_output(
            fixture.runtime.as_ref(),
            a,
            new_source_updated_at,
            "replacement",
        ),
    )
    .await??;
    fixture
        .release
        .take()
        .expect("release gate")
        .send(())
        .expect("selector waiting");
    let selected = tokio::time::timeout(Duration::from_secs(/*secs*/ 10), selection).await???;
    assert_eq!(selected, fixture.expected);
    let fresh = fixture
        .runtime
        .memories()
        .get_phase2_input_selection(/*n*/ 2, /*max_unused_days*/ 30)
        .await?;
    let mut expected_fresh = fixture.expected.clone();
    let replacement = fresh
        .iter()
        .find(|entry| entry.thread_id == a)
        .expect("new A");
    assert_eq!(
        replacement.source_updated_at.timestamp(),
        new_source_updated_at
    );
    assert_eq!(replacement.raw_memory, "replacement");
    assert_eq!(replacement.rollout_summary, "replacement");
    *expected_fresh
        .iter_mut()
        .find(|entry| entry.thread_id == a)
        .expect("old A") = replacement.clone();
    assert_eq!(fresh, expected_fresh);
    fixture.close().await;
    Ok(())
}

#[tokio::test]
async fn cancelling_phase2_selection_releases_its_single_connection_snapshot() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let mut fixture = selection_fixture(&home).await?;
    let reader = fixture.reader.clone();
    let selection = tokio::spawn(async move {
        reader
            .get_phase2_input_selection(/*n*/ 2, /*max_unused_days*/ 30)
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), &mut fixture.blocked).await??;
    let b = fixture.ids[2];
    assert_eq!(
        tokio::time::timeout(
            Duration::from_secs(/*secs*/ 10),
            fixture
                .runtime
                .memories()
                .record_stage1_output_usage(&[b, b, b]),
        )
        .await??,
        3
    );
    selection.abort();
    let cancelled = tokio::time::timeout(Duration::from_secs(/*secs*/ 10), selection)
        .await?
        .expect_err("selection was cancelled");
    assert!(cancelled.is_cancelled());
    fixture
        .release
        .take()
        .expect("release gate")
        .send(())
        .expect_err("callback dropped");
    // A single-connection pool cannot replace a leaked checked-out snapshot.
    // A custom BEGIN also rejects a still-open nested transaction.
    let tx = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 10),
        fixture.reader.pool.begin_with("BEGIN IMMEDIATE"),
    )
    .await??;
    tx.rollback().await?;
    let fresh = fixture
        .reader
        .get_phase2_input_selection(/*n*/ 1, /*max_unused_days*/ 30)
        .await?;
    let expected_b = fixture
        .expected
        .iter()
        .find(|entry| entry.thread_id == b)
        .expect("B");
    assert_eq!(fresh, vec![expected_b.clone()]);
    fixture.close().await;
    Ok(())
}
