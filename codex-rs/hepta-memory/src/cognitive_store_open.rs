//! Store opening with optional retention of the original Root writer file.

use super::*;

pub(super) enum WriterCustody {
    Unretained,
    Retained(Arc<File>),
}

pub(super) async fn open(
    layout: &HeptaAgentLayout,
    custody: WriterCustody,
) -> Result<CognitiveStore, CognitiveStoreError> {
    let root = create_private_directory(layout.cognitive_root())?;
    let open_guard = CognitiveStoreOpenGuard::acquire_shared(&root)?;
    open_guarded(layout, root, open_guard, custody).await
}

pub(super) async fn open_guarded(
    layout: &HeptaAgentLayout,
    root: PathBuf,
    open_guard: Arc<CognitiveStoreOpenGuard>,
    custody: WriterCustody,
) -> Result<CognitiveStore, CognitiveStoreError> {
    let path = resolve_active_database_path(&root)?;
    let sqlite_home = AbsolutePathBuf::try_from(root.to_path_buf())
        .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
    let sqlite_config = SqliteConfig::from_sqlite_home(sqlite_home);
    // Newly opened SQLite sidecars inherit the main database permissions.
    #[cfg(unix)]
    sqlite_config
        .prepare_private_bootstrap_database(&path)
        .map_err(unavailable)?;
    #[cfg(windows)]
    windows::prepare_private_bootstrap_database(&root, &path)?;
    let commit_gate = gate::CognitiveCommitGate::default();
    let pool_gate = commit_gate.clone();
    let pool = match &custody {
        WriterCustody::Unretained => {
            sqlite_config
                .open_durable_evidence_pool_guarded(&path, move || pool_gate.commit_allowed())
                .await
        }
        WriterCustody::Retained(writer) => {
            sqlite_config
                .open_durable_evidence_pool_guarded_with_custody(
                    &path,
                    move || pool_gate.commit_allowed(),
                    Arc::clone(writer),
                )
                .await
        }
    }
    .map_err(unavailable)?;

    // Preserve the original migration, owner metadata and integrity checks.
    // A known failure closes the pool before releasing this open attempt. If
    // this future is canceled instead, each real SQLite worker retains custody
    // through its handle close, including during the first connection attempt.
    let initialized = initialize(&pool, layout, &path).await;
    if let Err(error) = initialized {
        pool.close().await;
        return Err(error);
    }
    Ok(CognitiveStore {
        pool,
        observation_pool: None,
        checkpoint_barrier: None,
        bound_publication: None,
        owner_agent_id: layout.agent_id().clone(),
        commit_gate,
        path,
        _open_guard: Some(open_guard),
        local_lease_clock: super::lease_clock::LocalLeaseClock::default(),
    })
}

async fn initialize(
    pool: &SqlitePool,
    layout: &HeptaAgentLayout,
    path: &Path,
) -> Result<(), CognitiveStoreError> {
    #[cfg(all(test, unix))]
    super::custody_test_support::pause_if_armed(pool, path)
        .await
        .map_err(unavailable)?;
    let mut migration = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(unavailable)?;
    let replay = super::migration_lineage::replay_migrator()?;
    // The previous complete replay release is an exact whole lineage. It may
    // append migration 27 without rewriting any previously stored checksum.
    let previous_replay = sqlx::migrate::Migrator::with_migrations(
        replay
            .iter()
            .filter(|migration| migration.version <= 26)
            .cloned()
            .collect(),
    );
    let ledger_exists: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE type = 'table' AND name = '_sqlx_migrations'",
    )
    .fetch_one(&mut *migration)
    .await
    .map_err(unavailable)?;
    let complete_replay = if ledger_exists == 1 {
        let rows = sqlx::query(
            "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version LIMIT 28",
        )
        .fetch_all(&mut *migration)
        .await
        .map_err(unavailable)?;
        super::migration_lineage::matches_complete(&rows, &replay)?
            || super::migration_lineage::matches_complete(&rows, &previous_replay)?
    } else {
        false
    };
    // Historical 18..24 and mixed ledgers are never accepted as aliases.
    // Only an exact complete 26- or 27-row replay lineage selects the original SQL.
    let compiled = if complete_replay {
        &replay
    } else {
        // Original ARM and canonical 18..=21 are byte-identical incomplete
        // prefixes. They require the explicit independently authenticated
        // Current transition, never an invented historical-origin inference.
        super::legacy_lineage::normal_migrator(&mut migration).await?
    };
    compiled
        .run_direct(/*target*/ None, &mut *migration, /*skip*/ false)
        .await
        .map_err(classify_migrate_error)?;
    migration.commit().await.map_err(unavailable)?;
    #[cfg(not(unix))]
    protect_database_file(path)?;
    #[cfg(unix)]
    let _ = path;
    sqlx::query(
        "INSERT INTO cognitive_meta (singleton, schema_version, owner_agent_id)
             VALUES (1, ?, ?) ON CONFLICT(singleton) DO NOTHING",
    )
    .bind(i64::from(COGNITIVE_SCHEMA_VERSION))
    .bind(layout.agent_id().as_str())
    .execute(pool)
    .await
    .map_err(unavailable)?;
    verify_store(pool, layout.agent_id()).await
}
