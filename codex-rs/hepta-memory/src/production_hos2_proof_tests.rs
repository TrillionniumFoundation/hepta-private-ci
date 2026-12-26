//! Verify an original owner witness survives the migration to the proof guard.

use super::*;
use pretty_assertions::assert_eq;

type ProofRow = (
    i64,
    String,
    String,
    String,
    String,
    String,
    String,
    String,
    i64,
);
const PROOF_ROWS: &str = "SELECT rowid, operation_id, entered_claim_sha256,
    settled_claim_sha256, dispatch_event_id, lease_id, proof_json, proof_sha256,
    recorded_at_unix_ms FROM cognitive_operation_pre_boundary_rejections
    ORDER BY operation_id, entered_claim_sha256";

#[tokio::test]
async fn pre_boundary_proof_upgrade_preserves_the_existing_owner_witness() -> TestResult {
    let directory = tempfile::tempdir()?;
    let fixture = Fixture::open(directory.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let claim = fixture.reject_claim(&queued).await?;
    let before: Vec<ProofRow> = sqlx::query_as(PROOF_ROWS)
        .fetch_all(&fixture.writer.store.pool)
        .await?;
    assert_eq!(before.len(), 1);
    // Source16d's v19 -> v20 guard is canonical v22 -> v23 in the union.
    // Isolate that exact prior schema/ledger after a real owner witness.
    // Remove the empty Replay24 schema and restore the empty federation tables
    // to their exact original0002 definitions before removing ledger23..25.
    // No proof or older migration bytes are changed. This is only a fixture.
    let replay_effects: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM replay_grant_effect_v1")
        .fetch_one(&fixture.writer.store.pool)
        .await?;
    assert_eq!(replay_effects, 0);
    let federation_rows: i64 = sqlx::query_scalar(
        "SELECT (SELECT COUNT(*) FROM memory_federation_events)
              + (SELECT COUNT(*) FROM memory_federation_heads)",
    )
    .fetch_one(&fixture.writer.store.pool)
    .await?;
    assert_eq!(federation_rows, 0);
    sqlx::raw_sql(concat!(
        "BEGIN IMMEDIATE;
         DROP TRIGGER replay_grant_effect_v1_no_replace;
         DROP TRIGGER replay_grant_effect_v1_no_update;
         DROP TRIGGER replay_grant_effect_v1_no_delete;
         DROP TABLE replay_grant_effect_v1;
         DROP TRIGGER cognitive_operation_pre_boundary_rejections_no_replace;
         DROP TABLE memory_federation_heads;
         DROP TABLE memory_federation_events;
        ",
        include_str!("../migrations/0002_memory_federation.sql"),
        "
         DELETE FROM _sqlx_migrations WHERE version IN (23, 24, 25);
         COMMIT;",
    ))
    .execute(&fixture.writer.store.pool)
    .await?;
    let legacy: Vec<(i64, String, bool, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&fixture.writer.store.pool)
    .await?;
    assert_eq!(
        legacy.iter().map(|row| row.0).collect::<Vec<_>>(),
        (1..=22).collect::<Vec<_>>()
    );
    fixture.writer.store.pool.close().await;
    drop(fixture);

    let reopened = Fixture::open(directory.path()).await?;
    let after: Vec<ProofRow> = sqlx::query_as(PROOF_ROWS)
        .fetch_all(&reopened.writer.store.pool)
        .await?;
    assert_eq!(after, before);
    let migrated: Vec<(i64, String, bool, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&reopened.writer.store.pool)
    .await?;
    assert_eq!(
        migrated.iter().map(|row| row.0).collect::<Vec<_>>(),
        (1..=25).collect::<Vec<_>>()
    );
    assert_eq!(&migrated[..22], legacy.as_slice());
    reopened.wait_eligible(&claim).await?;
    let mut expected = queued;
    expected.replayed = true;
    assert_eq!(
        reopened
            .writer
            .awaiting_authorization(HOS2_DESTINATION_V1, /*limit*/ 8)
            .await?,
        vec![expected]
    );
    assert_eq!(reopened.device.calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn pre_boundary_guard_rejects_primary_settled_and_rowid_replace_without_recursive_triggers()
-> TestResult {
    let directory = tempfile::tempdir()?;
    let fixture = Fixture::open(directory.path()).await?;
    let queued = fixture.prepare(OPERATION, 1).await?;
    let claim = fixture.reject_claim(&queued).await?;
    let original: Vec<ProofRow> = sqlx::query_as(PROOF_ROWS)
        .fetch_all(&fixture.writer.store.pool)
        .await?;
    assert_eq!(original.len(), 1);
    assert_ne!(original[0].2, original[0].3);
    let mut connection = fixture.writer.store.pool.acquire().await?;
    for pragma in [
        "PRAGMA recursive_triggers = OFF",
        "PRAGMA recursive_triggers = ON",
    ] {
        sqlx::raw_sql(pragma).execute(&mut *connection).await?;
        for statement in [
            "INSERT OR REPLACE INTO cognitive_operation_pre_boundary_rejections
             SELECT operation_id, entered_claim_sha256, settled_claim_sha256, dispatch_event_id, lease_id,
                    '{\"replaced\":true}', proof_sha256, recorded_at_unix_ms
             FROM cognitive_operation_pre_boundary_rejections",
            "INSERT OR REPLACE INTO cognitive_operation_pre_boundary_rejections
             SELECT operation_id, settled_claim_sha256, settled_claim_sha256, dispatch_event_id, lease_id,
                    '{\"replaced\":true}', proof_sha256, recorded_at_unix_ms
             FROM cognitive_operation_pre_boundary_rejections",
            "INSERT OR REPLACE INTO cognitive_operation_pre_boundary_rejections
             (rowid, operation_id, entered_claim_sha256, settled_claim_sha256, dispatch_event_id,
              lease_id, proof_json, proof_sha256, recorded_at_unix_ms)
             SELECT rowid, operation_id, settled_claim_sha256, entered_claim_sha256, dispatch_event_id, lease_id,
                    '{\"replaced\":true}', proof_sha256, recorded_at_unix_ms
             FROM cognitive_operation_pre_boundary_rejections",
        ] {
            let error = sqlx::raw_sql(statement).execute(&mut *connection).await.unwrap_err();
            assert!(error.to_string().contains("pre-boundary rejection proofs are immutable"));
            let retained: Vec<ProofRow> = sqlx::query_as(PROOF_ROWS).fetch_all(&mut *connection).await?;
            assert_eq!(retained, original);
        }
    }
    drop(connection);
    fixture.wait_eligible(&claim).await?;
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    Ok(())
}
