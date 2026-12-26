//! The existing atomic Evidence binding must include restored PQ owner state.

use codex_hepta_authbus::AuthBusAlgorithm;
use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
use codex_hepta_types::Digest32;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn configuration(temp: &tempfile::TempDir) -> TestResult<SqliteConfig> {
    Ok(SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(
        temp.path().to_path_buf(),
    )?))
}

#[tokio::test]
async fn classical_profile_binding_keeps_the_original_recovery_snapshot() -> TestResult {
    let temp = tempfile::tempdir()?;
    let store = HeptaEvidenceStore::open(&configuration(&temp)?).await?;
    let before = store.recovery_snapshot().await?;
    store
        .bind_authbus_profile(AuthBusAlgorithm::Ed25519V1)
        .await?;
    assert_eq!(store.recovery_snapshot().await?, before);
    store
        .bind_recovery_store_id_at_snapshot("store:classical-profile", &before)
        .await?;
    assert_eq!(
        store.recovery_store_id().await?,
        Some("store:classical-profile".to_string())
    );
    store.close().await;
    Ok(())
}

#[derive(Clone, Copy, Debug)]
enum PhysicalChange {
    Profile,
    IssuerFloor,
    OwnerPolicy,
    Retirement,
}

#[tokio::test]
async fn pq_profile_owner_and_retirement_rows_are_bound_before_store_identity() -> TestResult {
    for change in [
        PhysicalChange::Profile,
        PhysicalChange::IssuerFloor,
        PhysicalChange::OwnerPolicy,
        PhysicalChange::Retirement,
    ] {
        let temp = tempfile::tempdir()?;
        let store = HeptaEvidenceStore::open(&configuration(&temp)?).await?;
        if !matches!(change, PhysicalChange::Profile) {
            store
                .bind_authbus_profile(AuthBusAlgorithm::MlDsa65V2)
                .await?;
        }
        let before = store.recovery_snapshot().await?;
        // These inert database fixtures isolate each persisted field family.
        // They exercise snapshot observation and the real atomic binding, not
        // production issuer enrollment, retirement authority or an effect.
        match change {
            PhysicalChange::Profile => {
                store
                    .bind_authbus_profile(AuthBusAlgorithm::MlDsa65V2)
                    .await?;
            }
            PhysicalChange::IssuerFloor => {
                let spki = PqNativeSigningKey::public_spki_from_seed(&[119; 32].into());
                sqlx::query(
                    "INSERT INTO authbus_issuer_floor
                     (issuer_id, key_epoch, public_key, revoked, wall_time_floor_ms)
                     VALUES ('issuer:snapshot', x'0000000000000001', ?, 0, 1)",
                )
                .bind(spki.as_slice())
                .execute(&store.pool)
                .await?;
            }
            PhysicalChange::OwnerPolicy => {
                sqlx::query(
                    "INSERT INTO authbus_owner_policy_floor
                     (singleton, policy_revision, policy_digest)
                     VALUES (1, x'0000000000000001', ?)",
                )
                .bind(
                    Digest32::of_bytes(b"fixture owner policy")
                        .as_array()
                        .as_slice(),
                )
                .execute(&store.pool)
                .await?;
            }
            PhysicalChange::Retirement => {
                sqlx::query(
                    "INSERT INTO authbus_retired_epochs
                     (issuer_id, key_epoch, retirement_digest, retired_at_ms)
                     VALUES ('issuer:snapshot', x'0000000000000001', ?, 1)",
                )
                .bind(
                    Digest32::of_bytes(b"fixture retired epoch")
                        .as_array()
                        .as_slice(),
                )
                .execute(&store.pool)
                .await?;
            }
        }
        let after = store.recovery_snapshot().await?;
        assert_eq!(after.schema_version, before.schema_version);
        assert_eq!(after.database_lineage, before.database_lineage);
        assert_eq!(after.migration_set_sha256, before.migration_set_sha256);
        assert_eq!(after.qualification_max_seq, before.qualification_max_seq);
        assert_eq!(
            after.qualification_frontier_sha256,
            before.qualification_frontier_sha256
        );
        assert_ne!(
            after.authbus_replay_frontier_sha256, before.authbus_replay_frontier_sha256,
            "{change:?}"
        );
        assert!(matches!(
            store
                .bind_recovery_store_id_at_snapshot("store:pq-snapshot", &before)
                .await,
            Err(EvidenceError::InvalidRecord(message)) if message.contains("frontier")
        ));
        assert_eq!(store.recovery_store_id().await?, None);
        store
            .bind_recovery_store_id_at_snapshot("store:pq-snapshot", &after)
            .await?;
        assert_eq!(
            store.recovery_store_id().await?,
            Some("store:pq-snapshot".to_string())
        );
        store.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn real_legacy_migrations_do_not_authorize_an_old_recovery_snapshot_after_upgrade()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let configuration = configuration(&temp)?;
    let path = configuration.home().join(EVIDENCE_DATABASE_LINEAGE);
    let legacy = configuration.open_durable_evidence_pool(&path).await?;
    let mut prior = sqlx::migrate!("./migrations");
    prior
        .migrations
        .to_mut()
        .retain(|migration| matches!(migration.version, 1..=12 | 18 | 19));
    prior.run(&legacy).await?;
    let old_versions: Vec<i64> =
        sqlx::query_scalar("SELECT version FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&legacy)
            .await?;
    assert_eq!(
        old_versions,
        vec![1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 18, 19]
    );
    let mut transaction = legacy.begin().await?;
    let old_snapshot = legacy_recovery_snapshot_in_transaction(&mut transaction).await?;
    transaction.commit().await?;
    legacy.close().await;

    // The real current constructor applies the restored migration set.
    // The checkpoint below is an observed historical fixture, not a newly
    // signed or automatically authorized checkpoint.
    let store = HeptaEvidenceStore::open(&configuration).await?;
    let upgraded = store.recovery_snapshot().await?;
    assert_ne!(
        upgraded.migration_set_sha256,
        old_snapshot.migration_set_sha256
    );
    assert_eq!(
        upgraded.qualification_max_seq,
        old_snapshot.qualification_max_seq
    );
    assert_eq!(
        upgraded.qualification_frontier_sha256,
        old_snapshot.qualification_frontier_sha256
    );
    assert_eq!(
        upgraded.authbus_replay_frontier_sha256,
        old_snapshot.authbus_replay_frontier_sha256
    );
    assert!(matches!(
        store
            .bind_recovery_store_id_at_snapshot("store:legacy-checkpoint", &old_snapshot)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("frontier")
    ));
    assert_eq!(store.recovery_store_id().await?, None);
    assert_eq!(store.recovery_snapshot().await?, upgraded);
    store.close().await;

    let reopened = HeptaEvidenceStore::open(&configuration).await?;
    assert!(matches!(
        reopened
            .bind_recovery_store_id_at_snapshot("store:legacy-checkpoint", &old_snapshot)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("frontier")
    ));
    assert_eq!(reopened.recovery_store_id().await?, None);
    assert_eq!(reopened.recovery_snapshot().await?, upgraded);
    // Exercise the local receiver of an explicitly supplied replacement.
    // Agentd authenticates this complete snapshot before calling the same API.
    // This fixture does not sign or publish an external checkpoint.
    reopened
        .bind_recovery_store_id_at_snapshot("store:legacy-checkpoint", &upgraded)
        .await?;
    assert_eq!(
        reopened.recovery_store_id().await?,
        Some("store:legacy-checkpoint".to_string())
    );
    assert!(matches!(
        reopened
            .bind_recovery_store_id_at_snapshot("store:legacy-checkpoint", &old_snapshot)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("frontier")
    ));
    assert_eq!(reopened.recovery_snapshot().await?, upgraded);
    reopened.close().await;

    let qualified = HeptaEvidenceStore::open(&configuration).await?;
    assert_eq!(qualified.recovery_snapshot().await?, upgraded);
    assert_eq!(
        qualified.recovery_store_id().await?,
        Some("store:legacy-checkpoint".to_string())
    );
    qualified
        .bind_recovery_store_id_at_snapshot("store:legacy-checkpoint", &upgraded)
        .await?;
    assert!(matches!(
        qualified
            .bind_recovery_store_id_at_snapshot("store:different-checkpoint", &upgraded)
            .await,
        Err(EvidenceError::IdempotencyConflict { .. })
    ));
    assert_eq!(
        qualified.recovery_store_id().await?,
        Some("store:legacy-checkpoint".to_string())
    );
    assert_eq!(qualified.recovery_snapshot().await?, upgraded);
    qualified.close().await;
    Ok(())
}

// Exact e62 recovery_snapshot_in_transaction body, renamed only. Retaining
// this historical reader defines the pre-upgrade checkpoint from the actual
// old migration ledger without guessing or weakening the current verifier.
async fn legacy_recovery_snapshot_in_transaction(
    transaction: &mut Transaction<'_, Sqlite>,
) -> Result<EvidenceRecoverySnapshotV1, EvidenceError> {
    let migration_rows = sqlx::query(
        "SELECT version, description, checksum
             FROM _sqlx_migrations
             WHERE success = 1
             ORDER BY version",
    )
    .fetch_all(&mut **transaction)
    .await
    .map_err(classify_sqlx_error)?;
    let mut migration_frontier = empty_frontier(b"hepta.evidence.migrations.v1");
    for row in migration_rows {
        let version: i64 = row.try_get("version").map_err(classify_sqlx_error)?;
        let description: String = row.try_get("description").map_err(classify_sqlx_error)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(classify_sqlx_error)?;
        migration_frontier = extend_frontier(
            b"hepta.evidence.migrations.v1",
            &migration_frontier,
            &[
                &version.to_be_bytes(),
                description.as_bytes(),
                checksum.as_slice(),
            ],
        );
    }

    let qualification_rows = sqlx::query(
        "SELECT seq, evidence_id, envelope_sha256
             FROM qualification_evidence
             ORDER BY seq ASC
             LIMIT ?",
    )
    .bind(
        i64::try_from(MAX_QUALIFICATION_FRONTIER_ROWS + 1).map_err(|_| {
            EvidenceError::InvalidRecord("qualification recovery bound overflow".into())
        })?,
    )
    .fetch_all(&mut **transaction)
    .await
    .map_err(classify_sqlx_error)?;
    if qualification_rows.len() > MAX_QUALIFICATION_FRONTIER_ROWS {
        return Err(EvidenceError::Unavailable(
            "qualification recovery frontier exceeds one million rows".to_string(),
        ));
    }
    let mut qualification_frontier = empty_frontier(b"hepta.evidence.qualification-frontier.v1");
    let mut qualification_max_seq = 0_u64;
    for row in qualification_rows {
        let seq: i64 = row.try_get("seq").map_err(classify_sqlx_error)?;
        let seq = u64::try_from(seq)
            .map_err(|_| EvidenceError::Corrupt("negative qualification sequence".into()))?;
        let evidence_id: String = row.try_get("evidence_id").map_err(classify_sqlx_error)?;
        let envelope_sha256: String = row
            .try_get("envelope_sha256")
            .map_err(classify_sqlx_error)?;
        qualification_frontier = extend_frontier(
            b"hepta.evidence.qualification-frontier.v1",
            &qualification_frontier,
            &[
                &seq.to_be_bytes(),
                evidence_id.as_bytes(),
                envelope_sha256.as_bytes(),
            ],
        );
        qualification_max_seq = seq;
    }

    let replay_rows = sqlx::query(
        "SELECT issuer_id, key_epoch, subject_id, scope_digest, sequence, envelope_digest
             FROM authbus_replay_sequences
             ORDER BY issuer_id, key_epoch, subject_id, scope_digest
             LIMIT ?",
    )
    .bind(
        i64::try_from(MAX_AUTHBUS_REPLAY_FRONTIER_ROWS + 1)
            .map_err(|_| EvidenceError::InvalidRecord("AuthBus recovery bound overflow".into()))?,
    )
    .fetch_all(&mut **transaction)
    .await
    .map_err(classify_sqlx_error)?;
    if replay_rows.len() > MAX_AUTHBUS_REPLAY_FRONTIER_ROWS {
        return Err(EvidenceError::Unavailable(
            "AuthBus replay recovery frontier exceeds registered capacity".to_string(),
        ));
    }
    let mut replay_frontier = empty_frontier(b"hepta.evidence.authbus-replay-frontier.v1");
    for row in replay_rows {
        let issuer_id: String = row.try_get("issuer_id").map_err(classify_sqlx_error)?;
        let key_epoch: Vec<u8> = row.try_get("key_epoch").map_err(classify_sqlx_error)?;
        let subject_id: String = row.try_get("subject_id").map_err(classify_sqlx_error)?;
        let scope_digest: Vec<u8> = row.try_get("scope_digest").map_err(classify_sqlx_error)?;
        let sequence: Vec<u8> = row.try_get("sequence").map_err(classify_sqlx_error)?;
        let envelope_digest: Vec<u8> = row
            .try_get("envelope_digest")
            .map_err(classify_sqlx_error)?;
        if key_epoch.len() != 8
            || scope_digest.len() != 32
            || sequence.len() != 8
            || envelope_digest.len() != 32
        {
            return Err(EvidenceError::Corrupt(
                "AuthBus replay frontier contains invalid fixed-width fields".to_string(),
            ));
        }
        replay_frontier = extend_frontier(
            b"hepta.evidence.authbus-replay-frontier.v1",
            &replay_frontier,
            &[
                issuer_id.as_bytes(),
                key_epoch.as_slice(),
                subject_id.as_bytes(),
                scope_digest.as_slice(),
                sequence.as_slice(),
                envelope_digest.as_slice(),
            ],
        );
    }

    Ok(EvidenceRecoverySnapshotV1 {
        schema_version: 1,
        database_lineage: EVIDENCE_DATABASE_LINEAGE.to_string(),
        migration_set_sha256: migration_frontier,
        qualification_max_seq,
        qualification_frontier_sha256: qualification_frontier,
        authbus_replay_frontier_sha256: replay_frontier,
    })
}
