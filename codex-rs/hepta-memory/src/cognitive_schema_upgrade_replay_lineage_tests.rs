//! Genuine historical SQLx owners, independently retained upgrade cuts and cold reads.

use pretty_assertions::assert_eq;

use super::*;
use crate::cognitive_store::migration_lineage;

type LedgerRow = (i64, String, String, bool, Vec<u8>, i64);

async fn ledger(pool: &sqlx::SqlitePool) -> Vec<LedgerRow> {
    sqlx::query_as(
        "SELECT version, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .expect("complete actual migration ledger")
}

async fn replay_fixture(version: i64) -> Fixture {
    let oracle = match version {
        18 => "5ee864095c4cfbdece7326d739d7b40d18d5bb680887763d432c5d6e745a7e72",
        19 => "c93836cf7fbcd75a0a6986a664e7c7ad0eed50bb353731b11e914cb6e7df4d4d",
        20 => "35e34f034c59c776c700262a9cedd6f199ce1410b97b7d374eb164acadd8ae28",
        21 => "8e429d59bf2697dafdb2987f7df86623d5ed8dd50f3f0a1408c059698a970b7c",
        22 => "2b8f272f51d99825f6a2e87ec015215017851bb1c1199b54bbc6d44301ca64b1",
        23 => "1da33d701c2e6d0e538f8a825e3eddebef19513d7a6cb9d9e28cefea606174cc",
        24 => "e0b259dd1ad130d818d65367aaf35e7a624f8273bf771021e777e1d16f203d87",
        _ => panic!("unapproved historical replay fixture"),
    };
    fixture_with_migrations(
        migration_lineage::historical_replay_migrator(version).unwrap(),
        oracle,
    )
    .await
}

#[tokio::test]
async fn replay_0018_through0024_upgrade_and_cold_read_preserve_every_original_ledger_column() {
    for version in 18..=24 {
        let f = replay_fixture(version).await;
        let old_pool = pool_for(&f.source_path).await;
        let original_ledger = ledger(&old_pool).await;
        old_pool.close().await;
        assert!(CognitiveStore::open(&f.layout).await.is_err());
        assert_eq!(std::fs::read(&f.source_path).unwrap(), f.source_bytes);
        let mut prepared = prepare(&f).await;
        let transition = prepared.transition().clone();
        assert_eq!(transition.old_anchor(), &f.old);
        assert_eq!(transition.target_version, 26);
        let store = prepared
            .activate(&f.host, &f.authority, &f.verifier)
            .await
            .unwrap();
        let current_ledger = ledger(&store.pool).await;
        assert_eq!(
            current_ledger.iter().map(|row| row.0).collect::<Vec<_>>(),
            (1..=26).collect::<Vec<_>>()
        );
        for original in original_ledger {
            let mut expected = original;
            expected.0 = match expected.0 {
                18 => 19,
                19 => 25,
                20 => 18,
                21 => 20,
                22 => 21,
                23 => 26,
                version => version,
            };
            let current = current_ledger
                .iter()
                .find(|row| row.0 == expected.0)
                .expect("same retained historical migration");
            assert_eq!(
                current, &expected,
                "only version may change; the original other five columns must survive"
            );
        }
        let content: Vec<u8> = sqlx::query_scalar("SELECT content FROM source_ledger")
            .fetch_one(&store.pool)
            .await
            .unwrap();
        assert_eq!(content, b"retained old bytes\0including a NUL");
        assert_eq!(
            store.recovery_anchor().await.unwrap(),
            *transition.new_anchor()
        );
        assert_eq!(
            f.host.current_witness(&f.owner).unwrap(),
            CognitiveSchemaUpgradeWitnessV1::RetainedTransition(Box::new(transition.clone()))
        );
        store.close().await;
        assert_eq!(std::fs::read(&f.source_path).unwrap(), f.source_bytes);

        // Ordinary reopen selects the complete historical lineage, then the
        // unchanged SQLx and full schema verification run again.
        let ordinary = CognitiveStore::open(&f.layout).await.unwrap();
        assert_eq!(ledger(&ordinary.pool).await, current_ledger);
        ordinary.close().await;
        let reopened = CognitiveStore::open_with_recovery(
            &f.layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(transition.new_anchor()),
            &f.authority,
            &f.verifier,
        )
        .await
        .unwrap();
        assert_eq!(ledger(&reopened.pool).await, current_ledger);
        assert_eq!(
            reopened.recovery_anchor().await.unwrap(),
            *transition.new_anchor()
        );
        reopened.close().await;
    }
}

#[tokio::test]
async fn independent_replay_witness_cannot_authorize_relabelled_or_mixed_old_migrations() {
    for attack in ["version", "description", "success", "checksum"] {
        let f = replay_fixture(24).await;
        let pool = pool_for(&f.source_path).await;
        match attack {
            "version" => {
                sqlx::query("UPDATE _sqlx_migrations SET version = 99 WHERE version = 21")
                    .execute(&pool)
                    .await
                    .unwrap();
            }
            "description" => {
                sqlx::query("UPDATE _sqlx_migrations SET description = 'notes fence settlement' WHERE version = 22")
                    .execute(&pool).await.unwrap();
            }
            "success" => {
                sqlx::query("UPDATE _sqlx_migrations SET success = 0 WHERE version = 21")
                    .execute(&pool)
                    .await
                    .unwrap();
            }
            "checksum" => {
                let current = MIGRATOR
                    .iter()
                    .find(|migration| migration.version == 20)
                    .unwrap();
                sqlx::query("UPDATE _sqlx_migrations SET checksum = ? WHERE version = 21")
                    .bind(current.checksum.as_ref())
                    .execute(&pool)
                    .await
                    .unwrap();
            }
            _ => unreachable!(),
        }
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
            CognitiveStore::prepare_schema_upgrade(&f.layout, &f.host, &f.authority, &f.verifier)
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

#[tokio::test]
async fn completed_replay_lineage_rejects_a_mixed_checksum_an_extra_row_or_weaker_schema() {
    for attack in ["mixed-checksum", "extra-row", "schema"] {
        let f = replay_fixture(24).await;
        let mut prepared = prepare(&f).await;
        let store = prepared
            .activate(&f.host, &f.authority, &f.verifier)
            .await
            .unwrap();
        let active = store.path().to_path_buf();
        store.close().await;
        let pool = pool_for(&active).await;
        match attack {
            "mixed-checksum" => {
                let current = MIGRATOR
                    .iter()
                    .find(|migration| migration.version == 20)
                    .unwrap();
                sqlx::query("UPDATE _sqlx_migrations SET checksum = ? WHERE version = 20")
                    .bind(current.checksum.as_ref())
                    .execute(&pool)
                    .await
                    .unwrap();
            }
            "extra-row" => {
                sqlx::query("INSERT INTO _sqlx_migrations (version, description, installed_on, success, checksum, execution_time) SELECT 27, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 26")
                    .execute(&pool).await.unwrap();
            }
            "schema" => {
                sqlx::query("DROP TRIGGER cognitive_operation_destination_terminal_no_reinsert")
                    .execute(&pool)
                    .await
                    .unwrap();
            }
            _ => unreachable!(),
        }
        let changed_ledger = ledger(&pool).await;
        pool.close().await;
        assert!(CognitiveStore::open(&f.layout).await.is_err());
        let pool = pool_for(&active).await;
        assert_eq!(ledger(&pool).await, changed_ledger);
        pool.close().await;
    }
}

#[tokio::test]
async fn retained_replay_transition_resumes_after_ack_without_losing_its_original_lineage() {
    let f = replay_fixture(24).await;
    let mut prepared = prepare(&f).await;
    let transition = prepared.transition().clone();
    f.host.fail_after.store(true, Ordering::SeqCst);
    assert!(
        prepared
            .activate(&f.host, &f.authority, &f.verifier)
            .await
            .is_err()
    );
    assert_eq!(prepared.active_database_path().unwrap(), f.source_path);
    drop(prepared);
    let resumed =
        CognitiveStore::resume_schema_upgrade(&f.layout, &f.host, &f.authority, &f.verifier)
            .await
            .unwrap();
    let retained = ledger(&resumed.pool).await;
    assert_eq!(
        resumed.recovery_anchor().await.unwrap(),
        *transition.new_anchor()
    );
    resumed.close().await;
    let reopened =
        CognitiveStore::resume_schema_upgrade(&f.layout, &f.host, &f.authority, &f.verifier)
            .await
            .unwrap();
    assert_eq!(ledger(&reopened.pool).await, retained);
    assert_eq!(
        reopened.recovery_anchor().await.unwrap(),
        *transition.new_anchor()
    );
    reopened.close().await;
    assert_eq!(std::fs::read(&f.source_path).unwrap(), f.source_bytes);
}
