use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn current_v25_digest_history_retains_its_catalog_and_opaque_recovery() {
    let mut original = legacy_effect(LegacyReceipt::CurrentDigestV25).await;
    let history: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version,checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&original.store.pool)
            .await
            .expect("actual current v25 history");
    assert_eq!(history.len(), 25);
    original.reopen().await;
    let retained: Vec<(i64, Vec<u8>)> = sqlx::query_as(
        "SELECT version,checksum FROM _sqlx_migrations WHERE version<=25 ORDER BY version",
    )
    .fetch_all(&original.store.pool)
    .await
    .expect("unchanged applied migrations");
    assert_eq!(retained, history);
    let pending = original
        .store
        .pending_authorized_taskflow_effects(8)
        .await
        .expect("current pending");
    assert_eq!(pending.len(), 1);
    assert!(!pending[0].exact_recovery);
    assert_eq!(pending[0].wire_payload, None);
    assert_eq!(pending[0].provider_ack, None);
    assert!(
        original
            .recover(AuthorizedEffectRecovery::Observed(
                AuthorizedEffectProviderReceipt::from_provider_ack(
                    original.ack.clone(),
                    ProviderEffectAckSource::StatusLookup
                )
            ))
            .await
            .is_err(),
        "a digest-only occurrence cannot acquire typed identity"
    );
    let evidence = Sha256Digest::for_bytes(b"original-generic-provider-completion");
    let result = original
        .recover(AuthorizedEffectRecovery::Observed(
            AuthorizedEffectProviderReceipt {
                outcome: AuthorizedEffectOutcome::Succeeded,
                receipt_digest: evidence,
                provider_ack: None,
            },
        ))
        .await
        .expect("existing generic owner can finish its opaque observation");
    assert!(
        matches!(result, AuthorizedEffectRecoveryResult::Observed(receipt)
        if receipt.final_outcome == Some(TaskFlowReconcileOutcome::Succeeded))
    );
    original.reopen().await;
    assert!(
        original
            .store
            .pending_authorized_taskflow_effects(8)
            .await
            .expect("settled current")
            .is_empty()
    );
    let bindings: i64 =
        sqlx::query_scalar("SELECT count(*) FROM taskflow_effect_provider_bindings")
            .fetch_one(&original.store.pool)
            .await
            .expect("no invented binding");
    assert_eq!(bindings, 0);
}

#[tokio::test]
async fn current_v25_open_writer_cannot_create_digest_only_rows_after_upgrade() {
    let mut original = legacy_effect(LegacyReceipt::CurrentUnobservedV25).await;
    let old_pool = SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::try_from(original.root.clone()).expect("root"),
    )
    .open_durable_evidence_pool(original.store.path())
    .await
    .expect("old current writer");
    let mut connection = old_pool
        .acquire()
        .await
        .expect("pre-upgrade current connection");
    let statements = [
        "INSERT INTO taskflow_effect_dispatch_attempts
         (owner_agent_id,run_id,step_id,attempt,intent_digest,payload_digest,provider_effect_key,
          binding_digest,destination_id,authority_epoch,grant_id,grant_nonce_digest,record_command_id,started_at_ms)
         SELECT owner_agent_id,run_id,step_id,2,intent_digest,payload_digest,provider_effect_key,
                binding_digest,destination_id,authority_epoch,'old-current',payload_digest,'old-current',26
         FROM taskflow_effect_dispatch_attempts WHERE attempt=1",
        "INSERT INTO taskflow_effect_dispatch_observations
         (owner_agent_id,run_id,step_id,attempt,observation,evidence_digest,observed_at_ms)
         SELECT owner_agent_id,run_id,step_id,attempt,'succeeded',payload_digest,26
         FROM taskflow_effect_dispatch_attempts WHERE attempt=1",
        "INSERT INTO taskflow_effect_dispatch_reconciliations
         (owner_agent_id,run_id,step_id,attempt,observation,evidence_digest,observed_at_ms)
         SELECT owner_agent_id,run_id,step_id,attempt,'proven_absent',payload_digest,26
         FROM taskflow_effect_dispatch_attempts WHERE attempt=1",
    ];
    for statement in statements {
        (&mut *connection)
            .prepare(sqlx::SqlStr::from_static(statement))
            .await
            .expect("prepare the actual old statement");
    }
    original.reopen().await;
    let before = original
        .store
        .pending_authorized_taskflow_effects(8)
        .await
        .expect("retained old pending");
    for statement in statements {
        let mut transaction = connection
            .begin()
            .await
            .expect("old connection transaction");
        assert!(
            sqlx::query(statement)
                .execute(&mut *transaction)
                .await
                .is_err()
        );
        transaction
            .rollback()
            .await
            .expect("preserve denied fixture");
    }
    drop(connection);
    old_pool.close().await;
    original.reopen().await;
    assert_eq!(
        original
            .store
            .pending_authorized_taskflow_effects(8)
            .await
            .expect("same current pending"),
        before
    );
}

#[tokio::test]
async fn original_v22_open_writer_cannot_bypass_the_new_writer_profile() {
    let mut original = legacy_effect(LegacyReceipt::UnobservedV22).await;
    let old_pool = SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::try_from(original.root.clone()).expect("root"),
    )
    .open_durable_evidence_pool(original.store.path())
    .await
    .expect("original v22 writer");
    let mut connection = old_pool
        .acquire()
        .await
        .expect("pre-upgrade v22 connection");
    let statement = "INSERT INTO taskflow_effect_dispatch_observations
        (owner_agent_id,run_id,step_id,attempt,observation,evidence_digest,observed_at_ms,append_profile_version)
        SELECT owner_agent_id,run_id,step_id,attempt,'succeeded',payload_digest,26,1
        FROM taskflow_effect_dispatch_attempts WHERE attempt=1";
    (&mut *connection)
        .prepare(sqlx::SqlStr::from_static(statement))
        .await
        .expect("actual v22 append statement");
    original.reopen().await;
    let before = original
        .store
        .pending_authorized_taskflow_effects(8)
        .await
        .expect("retained original pending");
    let mut transaction = connection.begin().await.expect("old v22 transaction");
    assert!(
        sqlx::query(statement)
            .execute(&mut *transaction)
            .await
            .is_err()
    );
    transaction
        .rollback()
        .await
        .expect("no partial old writer append");
    drop(connection);
    old_pool.close().await;
    original.reopen().await;
    assert_eq!(
        original
            .store
            .pending_authorized_taskflow_effects(8)
            .await
            .expect("same original pending"),
        before
    );
}

#[tokio::test]
async fn original_wire_payload_survives_provider_catalog_convergence_without_promotion() {
    let mut original = legacy_effect(LegacyReceipt::CurrentUnobservedV25).await;
    migration_profiles::original_wire_migrator()
        .expect("published original wire catalog")
        .run_to(27, &original.store.pool)
        .await
        .expect("execute only the two original wire migrations");
    let wire = b"legacy-wire";
    sqlx::query(
        "INSERT INTO taskflow_effect_dispatch_payloads
         (owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload)
         SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, ?
         FROM taskflow_effect_dispatch_attempts
         WHERE run_id='legacy-run' AND step_id='work' AND attempt=1",
    )
    .bind(wire.as_slice())
    .execute(&original.store.pool)
    .await
    .expect("actual retained original wire row");
    let history: Vec<(i64, String, String, bool, Vec<u8>, i64)> = sqlx::query_as(
        "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&original.store.pool)
    .await
    .expect("all original journal fields");
    assert_eq!(history.len(), 27);
    let payload: Vec<(String, String, String, i64, String, Vec<u8>)> = sqlx::query_as(
        "SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload
         FROM taskflow_effect_dispatch_payloads",
    )
    .fetch_all(&original.store.pool)
    .await
    .expect("complete nonempty original payload");
    assert_eq!(payload.len(), 1);
    let mut first_pending = None;
    for _ in 0..2 {
        original.reopen().await;
        let retained: Vec<(i64, String, String, bool, Vec<u8>, i64)> = sqlx::query_as(
            "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
             FROM _sqlx_migrations WHERE version<=27 ORDER BY version",
        )
        .fetch_all(&original.store.pool)
        .await
        .expect("exact applied wire journal");
        assert_eq!(retained, history);
        let retained_payload: Vec<(String, String, String, i64, String, Vec<u8>)> = sqlx::query_as(
            "SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, wire_payload
             FROM taskflow_effect_dispatch_payloads",
        )
        .fetch_all(&original.store.pool)
        .await
        .expect("unchanged retained original packet");
        assert_eq!(retained_payload, payload);
        let pending = original
            .store
            .pending_authorized_taskflow_effects(8)
            .await
            .expect("original pending");
        assert_eq!(pending.len(), 1);
        assert!(!pending[0].exact_recovery);
        assert_eq!(pending[0].wire_payload, None);
        assert_eq!(pending[0].provider_ack, None);
        assert_eq!(
            original
                .store
                .authorized_taskflow_effect_wire_payload(&pending[0])
                .await
                .expect("read original packet without dispatch"),
            Some(wire.to_vec()),
        );
        if let Some(first) = &first_pending {
            assert_eq!(&pending, first);
        } else {
            first_pending = Some(pending);
        }
        assert!(
            original
                .recover(AuthorizedEffectRecovery::Observed(
                    AuthorizedEffectProviderReceipt::from_provider_ack(
                        original.ack.clone(),
                        ProviderEffectAckSource::StatusLookup,
                    ),
                ))
                .await
                .is_err(),
            "the separate original packet does not fabricate a typed provider binding",
        );
        let bindings: i64 =
            sqlx::query_scalar("SELECT count(*) FROM taskflow_effect_provider_bindings")
                .fetch_one(&original.store.pool)
                .await
                .expect("no fabricated typed provider history");
        assert_eq!(bindings, 0);
    }
    original.store.close().await;
}
