//! The opening lease floor is independent of the current execution deadline.
//! These tests keep the same real owner and clock while committing a shorter,
//! still-live lease through a separate SQLite writer.

use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use sqlx::SqlitePool;

use super::CompactionCoordinatorErrorV2;
use super::DurableCompactionError;
use super::Fixture;
use super::LEASE_EXPIRES;
use super::NOW;
use super::OPERATION_KEY;
use super::Operation;
use super::observe_first_writer_wait;
use crate::durable_v2::CompactionOutboxClaimRequestV3;

async fn business_rows(pool: &SqlitePool) -> Vec<(String, Vec<String>)> {
    let tables: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM sqlite_schema WHERE type = 'table'
         AND name LIKE 'compaction_%' AND name != 'compaction_owner_fence_v2'
         ORDER BY name",
    )
    .fetch_all(pool)
    .await
    .expect("all actual compaction business tables");
    let mut image = Vec::with_capacity(tables.len());
    for table in tables {
        let columns: Vec<String> =
            sqlx::query_scalar("SELECT name FROM pragma_table_info(?) ORDER BY cid")
                .bind(&table)
                .fetch_all(pool)
                .await
                .expect("actual table columns");
        assert!(!columns.is_empty(), "{table}");
        let expression = columns
            .iter()
            .map(|name| format!("quote(\"{}\")", name.replace('"', "\"\"")))
            .collect::<Vec<_>>()
            .join(" || '|' || ");
        let query = format!(
            "SELECT {expression} FROM \"{}\" ORDER BY 1",
            table.replace('"', "\"\"")
        );
        let rows = sqlx::query_scalar(sqlx::AssertSqlSafe(query))
            .fetch_all(pool)
            .await
            .expect("complete physical rows including mutation and recovery journals");
        image.push((table, rows));
    }
    image
}

async fn lease_floor_writer_wait(operation: Operation) {
    for expiry in [LEASE_EXPIRES - 1, LEASE_EXPIRES, LEASE_EXPIRES + 1] {
        let fixture = Fixture::new(!matches!(operation, Operation::Publish)).await;
        if matches!(operation, Operation::Release) {
            fixture.settle_for_release().await;
        }
        fixture.clock.set((NOW + 10) * 1_000 + 500);
        assert!(
            expiry > NOW + 10,
            "the negative case is not an expired lease"
        );
        let before = business_rows(&fixture.observer).await;
        let mut writer = fixture
            .writer_pool
            .acquire()
            .await
            .expect("independent FULL writer");
        sqlx::query("BEGIN IMMEDIATE")
            .execute(&mut *writer)
            .await
            .expect("hold the actual write lock");
        let changed = sqlx::query(
            "UPDATE compaction_owner_fence_v2 SET lease_expires_at_unix_seconds = ?
             WHERE owner_id = ? AND lease_expires_at_unix_seconds = ?",
        )
        .bind(expiry as i64)
        .bind(fixture.coordinator.owner_id())
        .bind(LEASE_EXPIRES as i64)
        .execute(&mut *writer)
        .await
        .expect("change only the same owner's lease expiry");
        assert_eq!(changed.rows_affected(), 1);
        let baseline = fixture.clock.samples.load(Ordering::SeqCst);
        let mut mutation = Box::pin(fixture.execute(operation, &fixture.clock));
        observe_first_writer_wait(mutation.as_mut(), &fixture.clock, baseline).await;
        // Preflight has read the original committed lease. The transaction must
        // compare the newly committed value with the retained opening floor.
        sqlx::query("COMMIT")
            .execute(&mut *writer)
            .await
            .expect("publish the lease change after the real writer wait");
        let result = mutation.await;
        let stored: i64 = sqlx::query_scalar(
            "SELECT lease_expires_at_unix_seconds FROM compaction_owner_fence_v2
             WHERE owner_id = ?",
        )
        .bind(fixture.coordinator.owner_id())
        .fetch_one(&fixture.observer)
        .await
        .expect("the separate writer's actual expiry remains");
        assert_eq!(stored, expiry as i64);
        if expiry < LEASE_EXPIRES {
            assert!(matches!(
                result,
                Err(CompactionCoordinatorErrorV2::Durable(
                    DurableCompactionError::Conflict(_)
                ))
            ));
            assert_eq!(business_rows(&fixture.observer).await, before);
        } else {
            result.expect("equal and extended opening floors permit the actual mutation");
            assert_ne!(business_rows(&fixture.observer).await, before);
        }
    }
}

#[tokio::test]
async fn publication_retains_opening_lease_floor_after_writer_wait() {
    lease_floor_writer_wait(Operation::Publish).await;
}

#[tokio::test]
async fn revocation_retains_opening_lease_floor_after_writer_wait() {
    lease_floor_writer_wait(Operation::Revoke).await;
}

#[tokio::test]
async fn retention_release_retains_opening_lease_floor_after_writer_wait() {
    lease_floor_writer_wait(Operation::Release).await;
}

#[tokio::test]
async fn managed_claims_and_recovery_retain_the_same_opening_floor() {
    let fixture = Fixture::new(/*published*/ true).await;
    let request = CompactionOutboxClaimRequestV3 {
        worker_id: "worker:opening-floor",
        claim_token: "claim:opening-floor",
        claim_deadline_unix_seconds: NOW + 30,
    };
    let claim = fixture
        .coordinator
        .claim_next_outbox_for_worker(request, &fixture.clock)
        .await
        .expect("actual managed claim under the original owner")
        .expect("the real publication outbox event");
    fixture.clock.set((NOW + 10) * 1_000 + 500);
    let changed = sqlx::query(
        "UPDATE compaction_owner_fence_v2 SET lease_expires_at_unix_seconds = ?
         WHERE owner_id = ? AND lease_expires_at_unix_seconds = ?",
    )
    .bind((LEASE_EXPIRES - 1) as i64)
    .bind(fixture.coordinator.owner_id())
    .bind(LEASE_EXPIRES as i64)
    .execute(&fixture.writer_pool)
    .await
    .expect("same owner, root, manifest, token and epoch with a shorter future expiry");
    assert_eq!(changed.rows_affected(), 1);
    let before = business_rows(&fixture.observer).await;
    let results = [
        (
            "managed claim",
            fixture
                .coordinator
                .claim_next_outbox_for_worker(request, &fixture.clock)
                .await
                .map(|_| ()),
        ),
        (
            "managed completion",
            fixture
                .coordinator
                .complete_outbox_claim(&claim, &fixture.clock)
                .await,
        ),
        (
            "bounded claim recovery",
            fixture
                .coordinator
                .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
                .await
                .map(|_| ()),
        ),
        (
            "bounded admission recovery",
            fixture
                .coordinator
                .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
                .await
                .map(|_| ()),
        ),
        (
            "startup recovery",
            fixture
                .coordinator
                .reconcile_startup_with_clock(&fixture.clock)
                .await
                .map(|_| ()),
        ),
        (
            "operation query",
            fixture
                .coordinator
                .query_operation(OPERATION_KEY, &fixture.clock)
                .await
                .map(|_| ()),
        ),
        (
            "legacy claim",
            fixture
                .coordinator
                .claim_next_outbox(NOW + 10, "legacy:opening-floor")
                .await
                .map(|_| ()),
        ),
        (
            "legacy completion",
            fixture
                .coordinator
                .complete_outbox(claim.event(), NOW + 10)
                .await,
        ),
        (
            "legacy recovery",
            fixture
                .coordinator
                .reconcile_claims(NOW + 10)
                .await
                .map(|_| ()),
        ),
        (
            "renewal cannot repair a shortened lease",
            fixture
                .coordinator
                .renew_lease(LEASE_EXPIRES + 10, NOW + 10)
                .await,
        ),
        (
            "compatibility publication",
            fixture
                .coordinator
                .publish_verified_checkpoint(OPERATION_KEY, &fixture.publication, NOW + 5, NOW + 10)
                .await
                .map(|_| ()),
        ),
    ];
    for (operation, result) in results {
        assert!(
            matches!(
                result,
                Err(CompactionCoordinatorErrorV2::Durable(
                    DurableCompactionError::Conflict(_)
                ))
            ),
            "{operation}"
        );
        assert_eq!(
            business_rows(&fixture.observer).await,
            before,
            "{operation}"
        );
    }
    let restored = sqlx::query(
        "UPDATE compaction_owner_fence_v2 SET lease_expires_at_unix_seconds = ?
         WHERE owner_id = ? AND lease_expires_at_unix_seconds = ?",
    )
    .bind(LEASE_EXPIRES as i64)
    .bind(fixture.coordinator.owner_id())
    .bind((LEASE_EXPIRES - 1) as i64)
    .execute(&fixture.writer_pool)
    .await
    .expect("explicit fixture restoration to the original accepted floor");
    assert_eq!(restored.rows_affected(), 1);
    fixture
        .coordinator
        .complete_outbox_claim(&claim, &fixture.clock)
        .await
        .expect("the exact original managed claim is still completable");
    assert_ne!(business_rows(&fixture.observer).await, before);
}
