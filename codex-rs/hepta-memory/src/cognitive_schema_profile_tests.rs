use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::CognitiveRecoveryError;
use super::MIGRATOR;
use super::current;
use super::verify_ledger;

#[tokio::test]
async fn current_ledger_rejects_an_extra_unapproved_migration() {
    let temp = tempfile::tempdir().expect("ledger profile fixture");
    let home = AbsolutePathBuf::try_from(temp.path().canonicalize().expect("fixture path"))
        .expect("absolute fixture path");
    let pool = SqliteConfig::new_for_testing(home)
        .open_durable_evidence_pool(&temp.path().join("schema-ledger.sqlite"))
        .await
        .expect("reference SQLite");
    MIGRATOR.run(&pool).await.expect("compiled migration chain");
    let profile = current().expect("reviewed current profile");
    let mut connection = pool.acquire().await.expect("ledger connection");
    verify_ledger(&mut connection, &profile)
        .await
        .expect("exact approved ledger");

    // Keep every approved row/checksum intact and append one extra ledger row.
    // A query capped at 26 would incorrectly hide this unapproved successor.
    let inserted = sqlx::query(
        "INSERT INTO _sqlx_migrations (version, description, success, checksum, execution_time)
         SELECT 27, 'unapproved successor', 1, checksum, 0
         FROM _sqlx_migrations WHERE version = 26",
    )
    .execute(&mut *connection)
    .await
    .expect("append one unapproved successor");
    assert_eq!(inserted.rows_affected(), 1);

    match verify_ledger(&mut connection, &profile).await {
        Err(CognitiveRecoveryError::Indeterminate(message)) => assert_eq!(
            message,
            "historical migration ledger is not the exact compiled lineage"
        ),
        result => panic!("unexpected ledger verification result: {result:?}"),
    }
    drop(connection);
    pool.close().await;
}
