use super::FIRST_AGENT;
use super::TestResult;
use super::agent;
use super::bind_room;
use super::layout;
use super::outbox_draft;
use super::room;
use super::user;

use codex_hepta_matrix_store::ChangeEvent;
use codex_hepta_matrix_store::ChangeKind;
use codex_hepta_matrix_store::ChangePage;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::OutboxKind;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

#[tokio::test]
async fn cursor_retention_preserves_gaps_and_deleted_tail_across_reopen() -> TestResult {
    for capacity in [4_usize, 65_536] {
        let temp = TempDir::new()?;
        let agent_id = agent(FIRST_AGENT)?;
        let layout = layout(&temp, &agent_id)?;
        let config = MatrixDurableConfig {
            event_capacity: capacity,
            ..MatrixDurableConfig::default()
        };
        let store = MatrixDurableStore::open(&layout, config.clone()).await?;
        let room_id = room("!cursor-gaps:example.test")?;
        bind_room(
            &store,
            &room_id,
            &user("@agent:example.test")?,
            /*at_ms*/ 10,
        )
        .await?;
        let path = store.path().to_path_buf();
        store.close().await;
        let parent = path.parent().ok_or("missing database parent")?;
        let sqlite = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(parent.to_path_buf())?);
        let capacity_cursor = u64::try_from(capacity)?;
        let capacity_sql = i64::try_from(capacity)?;

        // This test owns the closed database. Model a previously consumed
        // cursor prefix without turning the capacity-65_536 boundary case
        // into another large write benchmark.
        let pool = sqlite.open_durable_evidence_pool(&path).await?;
        let seeded = sqlx::query("UPDATE sqlite_sequence SET seq = ? WHERE name = 'change_log'")
            .bind(capacity_sql - 3)
            .execute(&pool)
            .await?;
        assert_eq!(seeded.rows_affected(), 1);
        pool.close().await;

        let store = MatrixDurableStore::open(&layout, config.clone()).await?;
        for index in 0..4_u64 {
            store
                .enqueue_outbox(&outbox_draft(
                    &agent_id,
                    &room_id,
                    &format!("before-hole-{index}"),
                    OutboxKind::Final,
                    b"before hole",
                    20 + index,
                )?)
                .await?;
        }
        store.close().await;

        let pool = sqlite.open_durable_evidence_pool(&path).await?;
        sqlx::query("DELETE FROM change_log WHERE cursor = ?")
            .bind(capacity_sql)
            .execute(&pool)
            .await?;
        pool.close().await;
        let store = MatrixDurableStore::open(&layout, config.clone()).await?;
        store
            .enqueue_outbox(&outbox_draft(
                &agent_id,
                &room_id,
                "after-hole",
                OutboxKind::Final,
                b"after hole",
                /*created_at_ms*/ 30,
            )?)
            .await?;
        store.close().await;

        let pool = sqlite.open_durable_evidence_pool(&path).await?;
        let retained: Vec<i64> =
            sqlx::query_scalar("SELECT cursor FROM change_log ORDER BY cursor")
                .fetch_all(&pool)
                .await?;
        let expected_after_hole = if capacity == 4 {
            vec![3, 5, 6]
        } else {
            vec![65_534, 65_535, 65_537, 65_538]
        };
        assert_eq!(retained, expected_after_hole);
        sqlx::query("DELETE FROM change_log WHERE cursor >= ?")
            .bind(capacity_sql + 1)
            .execute(&pool)
            .await?;
        pool.close().await;

        let store = MatrixDurableStore::open(&layout, config.clone()).await?;
        let final_draft = outbox_draft(
            &agent_id,
            &room_id,
            "after-tail-delete",
            OutboxKind::Final,
            b"after tail delete",
            /*created_at_ms*/ 40,
        )?;
        store.enqueue_outbox(&final_draft).await?;
        let expected = ChangePage {
            events: vec![ChangeEvent {
                cursor: capacity_cursor + 3,
                kind: ChangeKind::OutboxEnqueued,
                room_id: Some(room_id),
                event_id: None,
                txn_id: Some(final_draft.txn_id),
                recorded_at_ms: 40,
            }],
            next_cursor: capacity_cursor + 3,
            latest_cursor: capacity_cursor + 3,
            gap: false,
        };
        assert_eq!(
            store
                .read_changes(capacity_cursor + 2, /*limit*/ 100)
                .await?,
            expected
        );
        assert_eq!(
            store.read_changes(/*after_cursor*/ 0, /*limit*/ 100).await?,
            ChangePage {
                events: Vec::new(),
                next_cursor: 0,
                latest_cursor: capacity_cursor + 3,
                gap: true,
            }
        );
        store.close().await;

        let pool = sqlite.open_durable_evidence_pool(&path).await?;
        let retained: Vec<i64> =
            sqlx::query_scalar("SELECT cursor FROM change_log ORDER BY cursor")
                .fetch_all(&pool)
                .await?;
        let expected_after_tail = if capacity == 4 {
            vec![7]
        } else {
            vec![65_534, 65_535, 65_539]
        };
        assert_eq!(retained, expected_after_tail);
        pool.close().await;
        let reopened = MatrixDurableStore::open(&layout, config).await?;
        assert_eq!(
            reopened
                .read_changes(capacity_cursor + 2, /*limit*/ 100)
                .await?,
            expected
        );
        reopened.close().await;
    }
    Ok(())
}

