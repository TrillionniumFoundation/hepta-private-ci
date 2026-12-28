//! Preserve the materialized frontier format while streaming retained history.
//! Direct SQL rows below are inert projection fixtures, not issuer authority.

use codex_hepta_authbus::AuthBusAlgorithm;
use codex_hepta_authbus::AuthBusVerifyingKey;
use codex_hepta_authbus::IssuerRegistration;
use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Transaction;

use super::blob;
use super::replay_frontier_digest_tx;
use super::stage_replay_checkpoint_after_mutation;
use crate::EvidenceError;
use crate::HeptaEvidenceStore;
use crate::ReplayCheckpoint;
use crate::schema_validation::classify_sqlx_error;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

#[tokio::test]
async fn streamed_frontier_preserves_all_profiles_and_retirement_history_after_reopen() -> TestResult
{
    for profile in [
        None,
        Some(AuthBusAlgorithm::Ed25519V1),
        Some(AuthBusAlgorithm::MlDsa65V2),
    ] {
        let temp = tempfile::tempdir()?;
        let configuration =
            SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(temp.path().to_path_buf())?);
        let store = HeptaEvidenceStore::open(&configuration).await?;
        if let Some(algorithm) = profile {
            store.bind_authbus_profile(algorithm).await?;
        }
        let mut external_checkpoint = None;
        if profile == Some(AuthBusAlgorithm::MlDsa65V2) {
            let checkpoint = ReplayCheckpoint {
                generation: 1,
                digest: store.authbus_replay_frontier_digest().await?,
            };
            store
                .initialize_authbus_restore_checkpoint(checkpoint)
                .await?;
            let spki = PqNativeSigningKey::public_spki_from_seed(&[109; 32].into());
            let issuer = IssuerRegistration {
                issuer_id: StableId::new("issuer:stream-owner")?,
                key_epoch: Generation::new(1)?,
                verifying_key: AuthBusVerifyingKey::from_pq_spki(&spki)?,
                revoked: false,
            };
            store
                .pin_authbus_issuer_with_owner_policy(
                    &issuer,
                    Generation::new(1)?,
                    Digest32::of_bytes(b"streaming owner policy"),
                )
                .await?;
            let pending = store
                .pending_authbus_restore_checkpoint()
                .await?
                .ok_or("owner policy pin did not stage its checkpoint")?;
            store
                .advance_authbus_restore_checkpoint(checkpoint.generation, pending)
                .await?;
            external_checkpoint = Some(pending);
        }

        let mut previous_count = 0_u64;
        let mut previous_digest = None;
        for retired_count in [0_u64, 65, 4097] {
            let mut transaction = store.pool.begin().await?;
            if previous_count == 0 && retired_count != 0 {
                for index in (0_u64..67).rev() {
                    sqlx::query(
                        "INSERT INTO authbus_replay_sequences
                         (issuer_id, key_epoch, subject_id, scope_digest, sequence, envelope_digest)
                         VALUES (?, ?, ?, ?, ?, ?)",
                    )
                    .bind(format!("issuer:live:{}", index % 3))
                    .bind((index % 5 + 1).to_be_bytes().as_slice())
                    .bind(format!("subject:stream:{}", index % 11))
                    .bind(
                        Digest32::of_bytes(&index.to_be_bytes())
                            .as_array()
                            .as_slice(),
                    )
                    .bind((index + 1).to_be_bytes().as_slice())
                    .bind(
                        Digest32::of_bytes(&(index + 1).to_be_bytes())
                            .as_array()
                            .as_slice(),
                    )
                    .execute(&mut *transaction)
                    .await?;
                }
            }
            // One retired issuer can accumulate more epochs than the live
            // issuer capacity. Insert backwards to exercise the canonical order.
            for epoch in ((previous_count + 1)..=retired_count).rev() {
                sqlx::query(
                    "INSERT INTO authbus_retired_epochs
                     (issuer_id, key_epoch, retirement_digest, retired_at_ms)
                     VALUES ('issuer:retirement-history', ?, ?, 1)",
                )
                .bind(epoch.to_be_bytes().as_slice())
                .bind(
                    Digest32::of_bytes(&epoch.to_be_bytes())
                        .as_array()
                        .as_slice(),
                )
                .execute(&mut *transaction)
                .await?;
            }
            if external_checkpoint.is_some() && retired_count > previous_count {
                stage_replay_checkpoint_after_mutation(&mut transaction).await?;
            }
            transaction.commit().await?;
            if let Some(current) = external_checkpoint
                && retired_count > previous_count
            {
                let pending = store
                    .pending_authbus_restore_checkpoint()
                    .await?
                    .ok_or("retirement fixture did not stage its checkpoint")?;
                store
                    .advance_authbus_restore_checkpoint(current.generation, pending)
                    .await?;
                external_checkpoint = Some(pending);
            }

            let mut transaction = store.pool.begin().await?;
            let materialized = materialized_replay_frontier_digest_tx(&mut transaction).await?;
            let streamed = replay_frontier_digest_tx(&mut transaction).await?;
            let retained: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM authbus_retired_epochs")
                .fetch_one(&mut *transaction)
                .await?;
            let live: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM authbus_replay_sequences")
                .fetch_one(&mut *transaction)
                .await?;
            assert_eq!(u64::try_from(retained)?, retired_count);
            assert_eq!(live, if retired_count == 0 { 0 } else { 67 });
            assert_eq!(
                streamed, materialized,
                "profile={profile:?}, retired={retired_count}"
            );
            if let Some(previous) = previous_digest {
                assert_ne!(streamed, previous);
            }
            transaction.commit().await?;
            assert_eq!(store.authbus_replay_frontier_digest().await?, streamed);
            if let Some(external) = external_checkpoint {
                assert_eq!(
                    store.reconcile_authbus_restore_checkpoint(external).await?,
                    None
                );
            }
            previous_count = retired_count;
            previous_digest = Some(streamed);
        }

        store.close().await;
        let reopened = HeptaEvidenceStore::open_existing_read_only(&configuration).await?;
        let mut transaction = reopened.pool.begin().await?;
        let reopened_digest = replay_frontier_digest_tx(&mut transaction).await?;
        transaction.commit().await?;
        assert_eq!(reopened_digest, previous_digest.unwrap());
        let retained: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM authbus_retired_epochs")
            .fetch_one(&reopened.pool)
            .await?;
        assert_eq!(retained, 4097);
        reopened.close().await;
    }
    Ok(())
}

// Exact pre-stream implementation with only the function/helper names changed.
// Its complete materialized bytes remain the compatibility oracle.
async fn materialized_replay_frontier_digest_tx(
    tx: &mut Transaction<'_, Sqlite>,
) -> Result<Digest32, EvidenceError> {
    let replay_rows = sqlx::query(
        "SELECT issuer_id, key_epoch, subject_id, scope_digest, sequence, envelope_digest
         FROM authbus_replay_sequences
         ORDER BY issuer_id, key_epoch, subject_id, scope_digest",
    )
    .fetch_all(&mut **tx)
    .await
    .map_err(classify_sqlx_error)?;
    let retired_rows = sqlx::query(
        "SELECT issuer_id, key_epoch, retirement_digest
         FROM authbus_retired_epochs ORDER BY issuer_id, key_epoch",
    )
    .fetch_all(&mut **tx)
    .await
    .map_err(classify_sqlx_error)?;

    let mut bytes = b"hepta.authbus.replay-frontier.v1\0".to_vec();
    match crate::authbus_crypto_profile::profile(tx).await? {
        None | Some(1) => {}
        Some(2) => {
            bytes = b"hepta.authbus.replay-frontier.pq.v2\0".to_vec();
            crate::authbus_issuer_floor::append_frontier(tx, &mut bytes).await?;
            crate::authbus_owner_policy::append_frontier(tx, &mut bytes).await?;
        }
        Some(_) => return Err(EvidenceError::Corrupt("invalid AuthBus profile".into())),
    }
    bytes.extend_from_slice(&(replay_rows.len() as u64).to_be_bytes());
    for row in replay_rows {
        legacy_push_text(
            &mut bytes,
            row.try_get::<String, _>("issuer_id")
                .map_err(classify_sqlx_error)?
                .as_bytes(),
        );
        bytes.extend_from_slice(&blob::<8>(&row, "key_epoch")?);
        legacy_push_text(
            &mut bytes,
            row.try_get::<String, _>("subject_id")
                .map_err(classify_sqlx_error)?
                .as_bytes(),
        );
        bytes.extend_from_slice(&blob::<32>(&row, "scope_digest")?);
        bytes.extend_from_slice(&blob::<8>(&row, "sequence")?);
        bytes.extend_from_slice(&blob::<32>(&row, "envelope_digest")?);
    }
    bytes.extend_from_slice(&(retired_rows.len() as u64).to_be_bytes());
    for row in retired_rows {
        legacy_push_text(
            &mut bytes,
            row.try_get::<String, _>("issuer_id")
                .map_err(classify_sqlx_error)?
                .as_bytes(),
        );
        bytes.extend_from_slice(&blob::<8>(&row, "key_epoch")?);
        bytes.extend_from_slice(&blob::<32>(&row, "retirement_digest")?);
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn legacy_push_text(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}
