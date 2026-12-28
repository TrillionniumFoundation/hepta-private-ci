//! Real SQLx ledgers distinguish complete approved histories after consolidation.

use super::*;
use pretty_assertions::assert_eq;

async fn reopen_refused_source(layout: &HeptaAgentLayout) -> SqlitePool {
    let path = layout.cognitive_root().join(COGNITIVE_DB_FILENAME);
    assert!(path.is_file());
    SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::try_from(layout.cognitive_root().to_path_buf())
            .expect("existing source directory"),
    )
    .open_durable_evidence_pool(&path)
    .await
    .expect("inspect the original source without a migrator or metadata insertion")
}

#[tokio::test]
async fn canonical_and_replay_heads_reopen_without_original_arm_aliases() {
    for (lineage, version) in [
        ("canonical", 22),
        ("canonical", 23),
        ("canonical", 24),
        ("canonical", 25),
        ("canonical", 26),
        ("canonical", 27),
        ("replay", 26),
        ("replay", 27),
    ] {
        let temp = tempfile::tempdir().expect("isolated lineage fixture");
        let owner = agent_id(/*suffix*/ 248);
        let layout = layout(&temp, &owner);
        let pool = open_v2_test_pool(&layout).await.expect("real SQLx pool");
        let replay = migration_lineage::replay_migrator().expect("original replay SQL");
        let compiled = match lineage {
            "canonical" => &MIGRATOR,
            "replay" => &replay,
            _ => unreachable!(),
        };
        compiled
            .run_to(version, &pool)
            .await
            .expect("exact approved migration prefix");
        seed_business(&pool, &owner).await;
        let original_ledger = ledger(&pool).await;
        let original_business = business(&pool).await;
        let mut transaction = pool.begin().await.expect("lineage observation");
        assert_eq!(
            legacy_lineage::recognize(&mut transaction)
                .await
                .expect("bounded complete-ledger recognition"),
            None,
        );
        transaction.rollback().await.expect("read-only observation");
        pool.close().await;

        let store = CognitiveStore::open(&layout)
            .await
            .expect("approved canonical or complete replay reopen");
        let completed = ledger(&store.pool).await;
        assert_eq!(&completed[..original_ledger.len()], &original_ledger);
        assert_eq!(completed.len(), 27);
        for (row, expected) in completed.iter().zip(compiled.iter()) {
            assert_eq!(row.0, expected.version);
            assert_eq!(row.1, expected.description);
            assert!(row.3);
            assert_eq!(row.4.as_slice(), expected.checksum.as_ref());
        }
        assert_eq!(business(&store.pool).await, original_business);
        assert_eq!(
            store
                .recovery_anchor()
                .await
                .expect("complete exact current cut")
                .schema_digest
                .as_str(),
            REQUIRED_SCHEMA_ORACLE_SHA256,
        );
        store.close().await;
    }
}

#[tokio::test]
async fn interrupted_original_suffixes_and_mixed_complete_ledgers_stay_closed() {
    for version in [24, 25, 26] {
        let (_temp, layout, pool) = fixture(version, /*suffix*/ 248).await;
        let before = ledger(&pool).await;
        let before_schema = schema(&pool).await;
        let before_business = business(&pool).await;
        let mut transaction = pool.begin().await.expect("incomplete suffix observation");
        assert!(legacy_lineage::recognize(&mut transaction).await.is_err());
        transaction.rollback().await.expect("no identity rewriting");
        pool.close().await;
        assert!(CognitiveStore::open(&layout).await.is_err());
        let pool = reopen_refused_source(&layout).await;
        assert_eq!(ledger(&pool).await, before);
        assert_eq!(schema(&pool).await, before_schema);
        assert_eq!(business(&pool).await, before_business);
        pool.close().await;
    }

    for replacement_version in [23, 27] {
        let (_temp, layout, pool) = fixture(/*prefix*/ 27, /*suffix*/ 248).await;
        let replacement = MIGRATOR
            .iter()
            .find(|migration| migration.version == replacement_version)
            .expect("distinct canonical migration identity");
        sqlx::query("UPDATE _sqlx_migrations SET description = ?, checksum = ? WHERE version = 23")
            .bind(replacement.description.as_ref())
            .bind(replacement.checksum.as_ref())
            .execute(&pool)
            .await
            .expect("controlled mixed-ledger fixture");
        let before = ledger(&pool).await;
        let before_schema = schema(&pool).await;
        let before_business = business(&pool).await;
        let mut transaction = pool.begin().await.expect("mixed identity observation");
        assert!(legacy_lineage::recognize(&mut transaction).await.is_err());
        transaction.rollback().await.expect("read-only refusal");
        assert!(verify_store(&pool, layout.agent_id()).await.is_err());
        pool.close().await;
        assert!(CognitiveStore::open(&layout).await.is_err());
        let pool = reopen_refused_source(&layout).await;
        assert_eq!(ledger(&pool).await, before);
        assert_eq!(schema(&pool).await, before_schema);
        assert_eq!(business(&pool).await, before_business);
        pool.close().await;
    }
}

#[tokio::test]
async fn equal_historical_schema_oracles_do_not_alias_replay_and_original_ledgers() {
    let temp = tempfile::tempdir().expect("isolated replay predecessor");
    let owner = agent_id(/*suffix*/ 248);
    let layout = layout(&temp, &owner);
    let pool = open_v2_test_pool(&layout)
        .await
        .expect("real replay predecessor pool");
    migration_lineage::historical_replay_migrator(22)
        .expect("exact historical replay 22")
        .run(&pool)
        .await
        .expect("original replay SQL executed");
    seed_business(&pool, &owner).await;
    let before = ledger(&pool).await;
    let mut transaction = pool.begin().await.expect("observe equal-schema history");
    let cut = recovery::capture_legacy(
        &mut transaction,
        &owner,
        legacy_lineage::LegacyPrefix::Reconciled22,
    )
    .await
    .expect("the historical DDL oracles really coincide");
    assert_eq!(
        cut.schema_digest.as_str(),
        legacy_lineage::LegacyPrefix::Reconciled22.schema_digest(),
    );
    assert_eq!(
        legacy_lineage::recognize(&mut transaction)
            .await
            .expect("full replay identity is not original ARM"),
        None,
    );
    transaction.rollback().await.expect("no identity change");
    assert_eq!(ledger(&pool).await, before);
    pool.close().await;
}

#[tokio::test]
async fn shared_checksum_corruption_keeps_the_original_error_and_all_three_ledgers() {
    let replay = migration_lineage::replay_migrator().expect("original replay migrations");
    let original = legacy_lineage::migrator().expect("original ARM migrations");
    for compiled in [&MIGRATOR, &replay, original] {
        for version in [1_i64, 8, 17] {
            let temp = tempfile::tempdir().expect("isolated checksum corruption fixture");
            let owner = agent_id(/*suffix*/ 248);
            let layout = layout(&temp, &owner);
            let pool = open_v2_test_pool(&layout).await.expect("real SQLx pool");
            compiled.run(&pool).await.expect("complete original ledger");
            seed_business(&pool, &owner).await;
            sqlx::query("UPDATE _sqlx_migrations SET checksum = ? WHERE version = ?")
                .bind(vec![0_u8; 48])
                .bind(version)
                .execute(&pool)
                .await
                .expect("change only one shared migration checksum");
            let before = ledger(&pool).await;
            let before_schema = schema(&pool).await;
            let before_business = business(&pool).await;
            pool.close().await;

            let error = match CognitiveStore::open(&layout).await {
                Ok(_) => panic!("a modified shared migration must refuse every lineage"),
                Err(error) => error,
            };
            let expected = sqlx::migrate::MigrateError::VersionMismatch(version).to_string();
            match error {
                CognitiveStoreError::Corrupt(detail) => assert_eq!(detail, expected),
                error => panic!("expected unchanged migration corruption class, got {error:?}"),
            }
            let pool = reopen_refused_source(&layout).await;
            assert_eq!(ledger(&pool).await, before);
            assert_eq!(schema(&pool).await, before_schema);
            assert_eq!(business(&pool).await, before_business);
            pool.close().await;
        }
    }
}
