//! Actual SQLx historical-fork and current-lineage upgrades in isolated owners.

use pretty_assertions::assert_eq;

use super::*;

type LedgerRow = (i64, String, String, bool, Vec<u8>, i64);

async fn ledger(pool: &sqlx::SqlitePool) -> Vec<LedgerRow> {
    sqlx::query_as(
        "SELECT version, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations ORDER BY version",
    ).fetch_all(pool).await.expect("full actual SQLx ledger")
}

#[tokio::test]
async fn historical_0017_and_current_0021_preserve_every_prior_ledger_column() {
    for version in [17, 21, 24] {
        let f = fixture(version).await;
        let old_pool = pool_for(&f.source_path).await;
        let old_ledger = ledger(&old_pool).await;
        old_pool.close().await;
        let mut prepared = prepare(&f).await;
        let transition = prepared.transition().clone();
        assert_eq!(transition.old_anchor(), &f.old);
        assert_eq!(std::fs::read(&f.source_path).unwrap(), f.source_bytes);
        let store = prepared
            .activate(&f.host, &f.authority, &f.verifier)
            .await
            .unwrap();
        let actual = ledger(&store.pool).await;
        assert_eq!(
            actual.iter().map(|row| row.0).collect::<Vec<_>>(),
            (1..=26).collect::<Vec<_>>()
        );
        for old in &old_ledger {
            let mut expected = old.clone();
            if version == 17 && old.0 >= 16 {
                expected.0 += 6;
            }
            let row = actual
                .iter()
                .find(|row| row.0 == expected.0)
                .expect("retained migration row");
            assert_eq!(
                row, &expected,
                "only the explicitly approved fork version may relocate"
            );
        }
        assert_eq!(
            store.recovery_anchor().await.unwrap(),
            *transition.new_anchor()
        );
        let source: Vec<u8> = sqlx::query_scalar("SELECT content FROM source_ledger")
            .fetch_one(&store.pool)
            .await
            .unwrap();
        assert_eq!(source, b"retained old bytes\0including a NUL");
        assert_eq!(
            f.host.current_witness(&f.owner).unwrap(),
            CognitiveSchemaUpgradeWitnessV1::RetainedTransition(Box::new(transition.clone()))
        );
        store.close().await;
        assert_eq!(std::fs::read(&f.source_path).unwrap(), f.source_bytes);
        let reopened = CognitiveStore::open_with_recovery(
            &f.layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(transition.new_anchor()),
            &f.authority,
            &f.verifier,
        )
        .await
        .unwrap();
        assert_eq!(ledger(&reopened.pool).await, actual);
        assert_eq!(
            reopened.recovery_anchor().await.unwrap(),
            *transition.new_anchor()
        );
        reopened.close().await;
    }
}

#[tokio::test]
async fn independently_retained_cut_cannot_waive_exact_historical_ledger_identity() {
    for statement in [
        "UPDATE _sqlx_migrations SET version = 99 WHERE version = 16",
        "UPDATE _sqlx_migrations SET description = 'different historical migration' WHERE version = 16",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 16",
        "UPDATE _sqlx_migrations SET checksum = zeroblob(48) WHERE version = 16",
    ] {
        let f = fixture(17).await;
        let pool = pool_for(&f.source_path).await;
        sqlx::raw_sql(statement).execute(&pool).await.unwrap();
        let old_profile = profile::historical(&f.old).unwrap();
        let mut transaction = pool.begin().await.unwrap();
        let changed = super::super::super::capture_profile(
            &mut transaction,
            &f.owner,
            &old_profile.objects,
            old_profile.oracle,
        )
        .await
        .unwrap();
        transaction.rollback().await.unwrap();
        pool.close().await;
        f.host
            .write(&CognitiveSchemaUpgradeWitnessV1::CurrentAnchor(changed));
        let before = std::fs::read(&f.source_path).unwrap();
        assert!(
            CognitiveStore::prepare_schema_upgrade(&f.layout, &f.host, &f.authority, &f.verifier,)
                .await
                .is_err()
        );
        assert_eq!(std::fs::read(&f.source_path).unwrap(), before);
        assert_eq!(
            resolve_active_database_path(f.layout.cognitive_root()).unwrap(),
            f.source_path
        );
    }
}
