//! Exact original migration compatibility through ordinary SQLite/SQLx owners.
//! Catalog selection only constructs old test databases; production always uses
//! the complete migrator and its unchanged version/checksum validation.
use std::collections::BTreeMap;

use codex_hepta_contracts::ProviderEffectAck;
use codex_hepta_contracts::ProviderEffectAckSource;
use codex_hepta_contracts::ProviderEffectAckStatus;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::ProviderEffectState;
use codex_hepta_contracts::Sha256Digest;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::provider_effect_observation_migration_tests::NoDispatch;
use super::*;

#[derive(Clone, Copy)]
enum PriorCatalog {
    Source16,
    Current19Without16,
}

#[tokio::test]
async fn original16_checksum_and_provider_history_survive_current_authbus_migrations() {
    preserve_original_observations(PriorCatalog::Source16).await;
}

#[tokio::test]
async fn current19_fills_original16_without_rewriting_applied_migrations_or_time_floor() {
    preserve_original_observations(PriorCatalog::Current19Without16).await;
}

async fn preserve_original_observations(prior: PriorCatalog) {
    let temp = tempfile::TempDir::new().expect("temp dir");
    let sqlite = SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(temp.path().to_path_buf()).expect("absolute temp path"),
    );
    let path = sqlite.home().join(EVIDENCE_DATABASE_LINEAGE);
    let pool = sqlite
        .open_durable_evidence_pool(&path)
        .await
        .expect("real prior evidence pool");
    match prior {
        PriorCatalog::Source16 => MIGRATOR
            .run_to(/*target*/ 16, &pool)
            .await
            .expect("exact original sixteen migrations"),
        PriorCatalog::Current19Without16 => {
            let prior_migrator = sqlx::migrate::Migrator::with_migrations(
                MIGRATOR
                    .iter()
                    .filter(|migration| migration.version != 16)
                    .cloned()
                    .collect(),
            );
            assert!(!prior_migrator.ignore_missing);
            prior_migrator
                .run(&pool)
                .await
                .expect("real current19 catalog");
            sqlx::query(
                "UPDATE authbus_time_floor
                 SET observed_at_ms = 900, revision = revision + 1 WHERE singleton = 1",
            )
            .execute(&pool)
            .await
            .expect("retained current owner clock");
        }
    }
    let legacy = HeptaEvidenceStore {
        pool,
        path,
        provider_effect_boundary_lock: Arc::new(tokio::sync::Mutex::new(())),
    };
    legacy
        .bind_recovery_store_id("store:exact-original16-upgrade")
        .await
        .expect("original store identity");
    let intent = ProviderEffectIntent::new(
        ProviderEffectKey::for_operation("provider", "exact-original16-upgrade", "step")
            .expect("stable original operation key"),
        Sha256Digest::for_bytes(b"retained provider payload"),
    );
    let accepted = ProviderEffectAck::new(
        intent.key.clone(),
        intent.payload_sha256.clone(),
        Sha256Digest::for_bytes(b"retained provider operation"),
        ProviderEffectAckStatus::Accepted,
    );
    legacy
        .append_provider_effect_intent(&intent)
        .await
        .expect("original intent");
    legacy
        .append_provider_effect_ack(&accepted)
        .await
        .expect("original dispatch ACK");
    legacy
        .mark_provider_effect_indeterminate(&intent.key, "response_lost")
        .await
        .expect("original uncertainty");
    sqlx::query(
        "UPDATE sqlite_sequence SET seq = seq + 100
         WHERE name IN ('provider_effect_acknowledgements', 'provider_effect_uncertainties')",
    )
    .execute(&legacy.pool)
    .await
    .expect("retain unused allocation floor");

    let before = legacy
        .get_provider_effect(&intent.key)
        .await
        .expect("old physical effect")
        .expect("retained effect");
    let old_snapshot = legacy
        .recovery_snapshot_v3()
        .await
        .expect("original provider snapshot");
    let old_allocators: Vec<(String, i64)> =
        sqlx::query_as("SELECT name, seq FROM sqlite_sequence ORDER BY name")
            .fetch_all(&legacy.pool)
            .await
            .expect("old allocation floors");
    let old_migrations: Vec<(i64, String, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&legacy.pool)
    .await
    .expect("real old migration ledger");
    let old_map = old_migrations
        .iter()
        .map(|(version, description, checksum)| (*version, (description.clone(), checksum.clone())))
        .collect::<BTreeMap<_, _>>();
    match prior {
        PriorCatalog::Source16 => {
            assert_eq!(
                old_map.keys().copied().collect::<Vec<_>>(),
                (1..=16).collect::<Vec<_>>()
            );
            assert_eq!(
                old_map[&16].1,
                MIGRATOR
                    .iter()
                    .find(|migration| migration.version == 16)
                    .expect("original16 embedded")
                    .checksum
                    .as_ref()
            );
        }
        PriorCatalog::Current19Without16 => {
            assert!(!old_map.contains_key(&16));
            assert_eq!(
                old_map.keys().copied().collect::<Vec<_>>(),
                (1..=15).chain([18, 19]).collect::<Vec<_>>()
            );
        }
    }
    let prior_floor: Option<(i64, i64, i64)> = match prior {
        PriorCatalog::Source16 => None,
        PriorCatalog::Current19Without16 => Some(
            sqlx::query_as("SELECT singleton, observed_at_ms, revision FROM authbus_time_floor")
                .fetch_one(&legacy.pool)
                .await
                .expect("old current floor"),
        ),
    };
    legacy.close().await;

    let migrated = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("ordinary complete upgrade");
    assert!(!MIGRATOR.ignore_missing);
    assert_eq!(
        migrated
            .get_provider_effect(&intent.key)
            .await
            .expect("new physical effect")
            .expect("retained effect"),
        before
    );
    assert_eq!(
        migrated
            .recovery_store_id()
            .await
            .expect("retained store id")
            .as_deref(),
        Some("store:exact-original16-upgrade")
    );
    let new_allocators: Vec<(String, i64)> =
        sqlx::query_as("SELECT name, seq FROM sqlite_sequence ORDER BY name")
            .fetch_all(&migrated.pool)
            .await
            .expect("retained allocation floors");
    assert_eq!(new_allocators, old_allocators);
    let new_migrations: Vec<(i64, String, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&migrated.pool)
    .await
    .expect("ordinary migration ledger");
    let new_map = new_migrations
        .iter()
        .map(|(version, description, checksum)| (*version, (description.clone(), checksum.clone())))
        .collect::<BTreeMap<_, _>>();
    assert_eq!(
        new_map.keys().copied().collect::<Vec<_>>(),
        (1..=16).chain([18, 19]).collect::<Vec<_>>()
    );
    for (version, original) in &old_map {
        assert_eq!(
            new_map.get(version),
            Some(original),
            "original migration {version} changed"
        );
    }
    assert_eq!(
        new_map[&16].1,
        MIGRATOR
            .iter()
            .find(|migration| migration.version == 16)
            .expect("original16 embedded")
            .checksum
            .as_ref()
    );
    if let Some(expected) = prior_floor {
        let current: (i64, i64, i64) =
            sqlx::query_as("SELECT singleton, observed_at_ms, revision FROM authbus_time_floor")
                .fetch_one(&migrated.pool)
                .await
                .expect("current owner floor");
        assert_eq!(current, expected);
    }
    let new_snapshot = migrated
        .recovery_snapshot_v3()
        .await
        .expect("new provider snapshot");
    assert_ne!(new_snapshot, old_snapshot);
    let mut compared = new_snapshot;
    compared.migration_set_sha256 = old_snapshot.migration_set_sha256.clone();
    assert_eq!(
        compared, old_snapshot,
        "upgrade changed original provider/replay history"
    );
    let refused = migrated
        .dispatch_provider_effect_qualification(&NoDispatch, &intent)
        .await
        .expect("migration never grants a new dispatch");
    assert!(!refused.dispatch_attempted);
    assert!(!refused.dispatch_claimed);
    assert_eq!(refused.state, ProviderEffectState::Indeterminate);

    migrated
        .append_provider_effect_ack_from_source(&accepted, ProviderEffectAckSource::StatusLookup)
        .await
        .expect("new authoritative observation of the same operation");
    let observed = migrated
        .get_provider_effect(&intent.key)
        .await
        .expect("observed effect")
        .expect("effect");
    assert_eq!(observed.state(), ProviderEffectState::Accepted);
    assert!(
        observed.acknowledgements.last().expect("new ACK").seq
            > old_allocators
                .iter()
                .find(|(name, _)| name == "provider_effect_acknowledgements")
                .expect("old allocation floor")
                .1
    );
    migrated.close().await;
    let reopened = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("strict read-only reopened complete lineage");
    assert_eq!(
        reopened
            .get_provider_effect(&intent.key)
            .await
            .expect("cold observed effect")
            .expect("effect"),
        observed
    );
    reopened.close().await;
}
