//! Upgrade the current time-floor lineage without replacing its existing rows.

use pretty_assertions::assert_eq;
use sqlx::Row;
use sqlx::SqlitePool;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

async fn original_outbox_image(pool: &SqlitePool) -> TestResult<Vec<String>> {
    let row = sqlx::query(
        "SELECT quote(delivery_id), quote(issuer_id), quote(key_epoch), quote(message_id),
                quote(subject_id), quote(scope_digest), quote(payload_digest), quote(sequence),
                quote(expires_at_ms), quote(signature), quote(payload), quote(state),
                quote(fence), quote(attempts), quote(worker_id), quote(lease_until_ms),
                quote(available_at_ms), quote(created_at_ms), quote(updated_at_ms),
                quote(terminal_at_ms), quote(acknowledgement)
         FROM authbus_outbox",
    )
    .fetch_one(pool)
    .await?;
    Ok((0_usize..21)
        .map(|index| row.try_get::<String, _>(index))
        .collect::<Result<Vec<_>, _>>()?)
}

#[tokio::test]
async fn pq_schema_upgrade_preserves_current_ledger_time_floor_and_all_v1_outbox_fields()
-> TestResult {
    const RETAINED_FLOOR: i64 = 9_000_000_000_000;
    let temp = TempDir::new()?;
    let configuration = config(temp.path());
    let path = configuration.home().join(crate::EVIDENCE_DATABASE_LINEAGE);
    let legacy = configuration.open_durable_evidence_pool(&path).await?;
    let mut prior = sqlx::migrate!("./migrations");
    prior
        .migrations
        .to_mut()
        .retain(|migration| matches!(migration.version, 1..=12 | 18 | 19));
    prior.run(&legacy).await?;
    let ledger_query =
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version";
    let ledger_before: Vec<(i64, String, bool, Vec<u8>)> =
        sqlx::query_as(ledger_query).fetch_all(&legacy).await?;
    assert_eq!(
        ledger_before.iter().map(|row| row.0).collect::<Vec<_>>(),
        vec![1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 18, 19]
    );

    let (issuer, message) = fixture(/*sequence*/ 7, u64::MAX);
    let delivery_id = message.delivery_id();
    let authenticated = message.authenticate(
        &issuer,
        message.claims.scope_digest,
        message.claims.payload_digest,
        /*now_ms*/ 20,
    )?;
    assert_eq!(delivery_id, authenticated.receipt().envelope_digest);
    sqlx::query(
        "INSERT INTO authbus_outbox (
            delivery_id, issuer_id, key_epoch, message_id, subject_id, scope_digest,
            payload_digest, sequence, expires_at_ms, signature, payload, state,
            fence, attempts, worker_id, lease_until_ms, available_at_ms,
            created_at_ms, updated_at_ms, terminal_at_ms, acknowledgement
         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'leased',
                   3, 2, 'worker:kept', 100, 15, 10, 20, NULL, NULL)",
    )
    .bind(delivery_id.as_array().as_slice())
    .bind(issuer.issuer_id.as_str())
    .bind(issuer.key_epoch.get().to_be_bytes().as_slice())
    .bind(message.claims.message_id.as_str())
    .bind(message.claims.subject_id.as_str())
    .bind(message.claims.scope_digest.as_array().as_slice())
    .bind(message.claims.payload_digest.as_array().as_slice())
    .bind(message.claims.sequence.to_be_bytes().as_slice())
    .bind(message.claims.expires_at_ms.to_be_bytes().as_slice())
    .bind(message.signature.as_slice())
    .bind(b"payload".as_slice())
    .execute(&legacy)
    .await?;
    sqlx::query(
        "INSERT INTO authbus_replay_sequences
         (issuer_id, key_epoch, subject_id, scope_digest, sequence, envelope_digest)
         VALUES (?, ?, ?, ?, ?, ?)",
    )
    .bind(issuer.issuer_id.as_str())
    .bind(issuer.key_epoch.get().to_be_bytes().as_slice())
    .bind(message.claims.subject_id.as_str())
    .bind(message.claims.scope_digest.as_array().as_slice())
    .bind(message.claims.sequence.to_be_bytes().as_slice())
    .bind(
        authenticated
            .receipt()
            .envelope_digest
            .as_array()
            .as_slice(),
    )
    .execute(&legacy)
    .await?;
    sqlx::query(
        "UPDATE authbus_time_floor SET observed_at_ms = ?, revision = 2 WHERE singleton = 1",
    )
    .bind(RETAINED_FLOOR)
    .execute(&legacy)
    .await?;
    let original_image = original_outbox_image(&legacy).await?;
    legacy.close().await;

    let store = HeptaEvidenceStore::open(&configuration).await?;
    let ledger_after: Vec<(i64, String, bool, Vec<u8>)> =
        sqlx::query_as(ledger_query).fetch_all(&store.pool).await?;
    assert_eq!(
        ledger_after
            .iter()
            .filter(|row| matches!(row.0, 1..=12 | 18 | 19))
            .cloned()
            .collect::<Vec<_>>(),
        ledger_before
    );
    assert_eq!(
        ledger_after.iter().map(|row| row.0).collect::<Vec<_>>(),
        vec![
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19
        ]
    );
    assert_eq!(original_outbox_image(&store.pool).await?, original_image);
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT auth_version FROM authbus_outbox")
            .fetch_one(&store.pool)
            .await?,
        1
    );
    assert_eq!(
        store.authbus_time_floor().await?,
        crate::AuthBusTimeFloor {
            wall_time_ms: u64::try_from(RETAINED_FLOOR)?,
            revision: 2,
        }
    );
    assert!(matches!(
        store
            .bind_authbus_profile(codex_hepta_authbus::AuthBusAlgorithm::MlDsa65V2)
            .await,
        Err(crate::AuthBusAdmissionError::CryptoProfileMismatch)
    ));
    let observed = store.retained_authbus_delivery(delivery_id).await?;
    assert_eq!(observed.message.claims, message.claims);
    assert_eq!(observed.message.signature, message.signature);
    assert_eq!(observed.payload, b"payload");
    assert_eq!(observed.status.state, AuthBusDeliveryState::Leased);
    store.close().await;

    let reader = HeptaEvidenceStore::open_existing_read_only(&configuration).await?;
    assert_eq!(original_outbox_image(&reader.pool).await?, original_image);
    reader.close().await;
    Ok(())
}
