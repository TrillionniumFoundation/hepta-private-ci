//! Actual schema-16 upgrade and independent exact-cut recovery boundaries.

use super::*;
use pretty_assertions::assert_eq;

#[path = "cognitive_store_schema16_fixture.rs"]
mod schema16;
use schema16::MIGRATIONS_16;
use schema16::SCHEMA_16_OBJECTS;
use schema16::SCHEMA_16_ORACLE;
use schema16::SCHEMA_16_VERSION;

async fn healthy_schema_16(
    layout: &HeptaAgentLayout,
) -> Result<CognitiveRecoveryAnchor, Box<dyn std::error::Error>> {
    let root = super::super::super::create_private_directory(layout.cognitive_root())?;
    let database = root.join(super::super::super::COGNITIVE_DB_FILENAME);
    let sqlite_home = AbsolutePathBuf::try_from(root)?;
    let config = SqliteConfig::from_sqlite_home(sqlite_home);
    config.prepare_private_bootstrap_database(&database)?;
    let pool = config.open_durable_evidence_pool(&database).await?;
    super::super::super::MIGRATOR
        .run_to(SCHEMA_16_VERSION, &pool)
        .await?;
    sqlx::query(
        "INSERT INTO cognitive_meta (singleton, schema_version, owner_agent_id) VALUES (1, ?, ?)",
    )
    .bind(i64::from(crate::cognitive_model::COGNITIVE_SCHEMA_VERSION))
    .bind(layout.agent_id().as_str())
    .execute(&pool)
    .await?;

    let actual: Vec<(i64, String, bool, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&pool)
    .await?;
    let actual = actual
        .into_iter()
        .map(|(version, description, success, checksum)| {
            (
                version,
                description,
                success,
                checksum
                    .iter()
                    .map(|byte| format!("{byte:02x}"))
                    .collect::<String>(),
            )
        })
        .collect::<Vec<_>>();
    let expected = MIGRATIONS_16
        .iter()
        .map(|(version, description, checksum)| {
            (
                *version,
                (*description).to_string(),
                true,
                (*checksum).to_string(),
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(actual, expected);

    // Capture the complete real predecessor schema and state, including its
    // original migration ledger; never edit a schema-17 anchor into a fake cut.
    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await?;
    let old_cut = super::super::capture_with_schema(
        &mut transaction,
        layout.agent_id(),
        SCHEMA_16_OBJECTS,
        SCHEMA_16_ORACLE,
    )
    .await?;
    transaction.commit().await?;
    pool.close().await;
    Ok(old_cut)
}

#[tokio::test]
async fn schema_16_upgrade_requires_an_independently_retained_schema_17_cut()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d96")?;
    let owner_layout = layout(&temp, &owner);
    let old_cut = healthy_schema_16(&owner_layout).await?;
    let retained_old: CognitiveRecoveryAnchor =
        serde_json::from_slice(&serde_json::to_vec(&old_cut)?)?;
    let authority = recovery_authority(&owner);

    let before_old_recovery = capture_recovery_tree(owner_layout.cognitive_root());
    assert!(matches!(
        CognitiveStore::open_with_recovery(
            &owner_layout, CognitiveRecoveryRequirement::ExactCurrentCut(&retained_old),
            &authority, &RecoveryVerifier,
        ).await,
        Err(CognitiveRecoveryError::Invalid(reason))
            if reason == "unsupported cognitive recovery profile or schema"
    ));
    assert_eq!(
        capture_recovery_tree(owner_layout.cognitive_root()),
        before_old_recovery
    );

    // This is an explicit upgrade of a known healthy legacy store, never a
    // fallback from failed recovery of an unauthenticated or corrupt backup.
    let upgraded = CognitiveStore::open(&owner_layout).await?;
    let current_cut = upgraded.recovery_anchor().await?;
    assert_ne!(current_cut, retained_old);
    assert_eq!(current_cut.owner_agent_id, retained_old.owner_agent_id);
    assert_eq!(current_cut.profile, retained_old.profile);
    assert_eq!(
        current_cut.schema_digest.as_str(),
        super::super::REQUIRED_SCHEMA_ORACLE_SHA256
    );
    let rows: Vec<(i64, bool)> =
        sqlx::query_as("SELECT version, success FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&upgraded.pool)
            .await?;
    let expected: Vec<_> = (1..=17).map(|version| (version, true)).collect();
    assert_eq!(rows, expected);
    let proof_rows: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_pre_boundary_rejections")
            .fetch_one(&upgraded.pool)
            .await?;
    assert_eq!(proof_rows, 0);
    upgraded.close().await;

    let before_rejected_cut = capture_recovery_tree(owner_layout.cognitive_root());
    assert!(matches!(
        CognitiveStore::open_with_recovery(
            &owner_layout, CognitiveRecoveryRequirement::ExactCurrentCut(&retained_old),
            &authority, &RecoveryVerifier,
        ).await,
        Err(CognitiveRecoveryError::Invalid(reason))
            if reason == "unsupported cognitive recovery profile or schema"
    ));
    assert_eq!(
        capture_recovery_tree(owner_layout.cognitive_root()),
        before_rejected_cut
    );

    let retained_current: CognitiveRecoveryAnchor =
        serde_json::from_slice(&serde_json::to_vec(&current_cut)?)?;
    let recovered = CognitiveStore::open_with_recovery(
        &owner_layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&retained_current),
        &authority,
        &RecoveryVerifier,
    )
    .await?;
    assert_eq!(recovered.recovery_anchor().await?, retained_current);
    recovered.close().await;
    Ok(())
}

#[tokio::test]
async fn graceful_close_retains_store_fence_until_sqlite_connections_finish() {
    let temp = TempDir::new().expect("temp dir");
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d97").expect("owner");
    let (store, _, _) = seeded(&temp, &owner).await;
    let anchor = store.recovery_anchor().await.expect("current witness");
    let authority = recovery_authority(&owner);
    let pool = store.pool.clone();
    let connection = pool.acquire().await.expect("retain original connection");
    let closing = tokio::spawn(store.close());

    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), async {
        while !pool.is_closed() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("graceful shutdown starts");
    assert!(!closing.is_finished());
    assert!(matches!(
        CognitiveStore::open_with_recovery(
            &layout(&temp, &owner),
            CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
            &authority,
            &RecoveryVerifier,
        )
        .await,
        Err(CognitiveRecoveryError::Unavailable(reason))
            if reason.contains("cannot fence active store handles")
    ));

    drop(connection);
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), closing)
        .await
        .expect("graceful shutdown finishes")
        .expect("close task succeeds");
    drop(pool);
    let recovered = CognitiveStore::open_with_recovery(
        &layout(&temp, &owner),
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &authority,
        &RecoveryVerifier,
    )
    .await
    .expect("recovery follows the completed close");
    assert_eq!(
        recovered.recovery_anchor().await.expect("recovered anchor"),
        anchor
    );
    recovered.close().await;
}
