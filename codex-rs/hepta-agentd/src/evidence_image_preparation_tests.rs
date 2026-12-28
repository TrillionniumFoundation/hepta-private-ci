//! Actual stopped-Registry ownership and original migration-ledger regressions.
//! Only historical fixture construction selects a catalog. Production uses the
//! complete existing Evidence migrator and never rewrites an applied checksum.

use std::collections::BTreeMap;
use std::error::Error;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use pretty_assertions::assert_eq;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

struct Fixture {
    _temp: tempfile::TempDir,
    root: PathBuf,
    registry: FleetRegistry,
    record: AgentRecord,
}

impl Fixture {
    fn new() -> TestResult<Self> {
        let temp = tempfile::tempdir()?;
        let parent = temp.path().canonicalize()?;
        let root = parent.join("fleet");
        let fleet = HeptaFleetRoot::parse(root.clone())?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = parent.join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent_id = AgentId::parse("00000000-0000-4000-8000-00000000e404")?;
        let record = registry.register(AgentManifest::new(
            agent_id,
            WorkspaceBinding::new(workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Stopped);
        assert_eq!(record.lifecycle.generation, 0);
        Ok(Self {
            _temp: temp,
            root,
            registry,
            record,
        })
    }

    fn sqlite(&self) -> TestResult<SqliteConfig> {
        Ok(SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::from_absolute_path(self.record.layout.home_root())?,
        ))
    }

    fn database(&self) -> PathBuf {
        self.record
            .layout
            .home_root()
            .join(EVIDENCE_DATABASE_LINEAGE)
    }

    async fn prepare(
        &self,
        mode: EvidenceRecoveryImageMode,
    ) -> Result<PreparedEvidenceRecoveryImage, AgentdError> {
        prepare_evidence_recovery_image(
            &self.root,
            &self.record.manifest.agent_id,
            /*expected_generation*/ 0,
            mode,
        )
        .await
    }
}

#[tokio::test]
async fn explicit_initialization_returns_unsigned_facts_without_replacing_an_image() -> TestResult {
    let fixture = Fixture::new()?;
    assert!(!fixture.database().exists());
    assert!(
        fixture
            .prepare(EvidenceRecoveryImageMode::Migrate)
            .await
            .is_err()
    );
    assert!(!fixture.database().exists());

    let prepared = fixture
        .prepare(EvidenceRecoveryImageMode::Initialize)
        .await?;
    assert_eq!(prepared.schema_version, 1);
    assert_eq!(prepared.agent_id, fixture.record.manifest.agent_id);
    assert_eq!(prepared.registry_generation, 0);
    assert_eq!(prepared.mode, EvidenceRecoveryImageMode::Initialize);
    assert_eq!(prepared.bound_store_id, None);
    assert_eq!(prepared.snapshot.schema_version, 3);
    assert_eq!(
        fixture.registry.load_agent(&prepared.agent_id)?,
        fixture.record
    );
    // The original writer lock was released before unsigned output was returned.
    let owner = EvidenceImagePreparationOwner::open(
        &fixture.root,
        &prepared.agent_id,
        /*expected_generation*/ 0,
    )?;
    drop(owner);
    let observed = HeptaEvidenceStore::open_existing_read_only(&fixture.sqlite()?).await?;
    assert_eq!(observed.recovery_snapshot_v3().await?, prepared.snapshot);
    assert_eq!(observed.recovery_store_id().await?, None);
    observed.close().await;

    let bytes = std::fs::read(fixture.database())?;
    assert!(
        fixture
            .prepare(EvidenceRecoveryImageMode::Initialize)
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(fixture.database())?, bytes);
    assert_eq!(
        fixture.registry.load_agent(&prepared.agent_id)?,
        fixture.record
    );
    Ok(())
}

#[tokio::test]
async fn image_preparation_requires_the_stopped_generation_and_original_writer_lock() -> TestResult
{
    let fixture = Fixture::new()?;
    let id = &fixture.record.manifest.agent_id;
    assert!(
        prepare_evidence_recovery_image(
            &fixture.root,
            id,
            /*expected_generation*/ 1,
            EvidenceRecoveryImageMode::Initialize,
        )
        .await
        .is_err()
    );
    assert!(!fixture.database().exists());
    fixture
        .prepare(EvidenceRecoveryImageMode::Initialize)
        .await?;
    let bytes = std::fs::read(fixture.database())?;
    let owner =
        EvidenceImagePreparationOwner::open(&fixture.root, id, /*expected_generation*/ 0)?;
    assert!(
        fixture
            .prepare(EvidenceRecoveryImageMode::Migrate)
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(fixture.database())?, bytes);
    drop(owner);

    fixture.registry.compare_and_transition(
        id,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    assert!(
        prepare_evidence_recovery_image(
            &fixture.root,
            id,
            /*expected_generation*/ 1,
            EvidenceRecoveryImageMode::Migrate,
        )
        .await
        .is_err()
    );
    assert_eq!(std::fs::read(fixture.database())?, bytes);
    assert_eq!(
        fixture.registry.load_agent(id)?.lifecycle.lifecycle,
        AgentLifecycle::Starting
    );
    Ok(())
}

#[tokio::test]
async fn explicit_migration_preserves_the_original_ledger_identity_and_owner_clock() -> TestResult {
    static MIGRATIONS: sqlx::migrate::Migrator = sqlx::migrate!("../hepta-evidence/migrations");
    {
        use std::os::unix::fs::OpenOptionsExt;
        let unidentified = Fixture::new()?;
        let file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(unidentified.database())?;
        file.sync_all()?;
        drop(file);
        assert!(
            unidentified
                .prepare(EvidenceRecoveryImageMode::Migrate)
                .await
                .is_err()
        );
        assert!(std::fs::read(unidentified.database())?.is_empty());
    }
    let fixture = Fixture::new()?;
    let owner = EvidenceImagePreparationOwner::open(
        &fixture.root,
        &fixture.record.manifest.agent_id,
        /*expected_generation*/ 0,
    )?;
    let sqlite = fixture.sqlite()?;
    let pool = sqlite
        .open_durable_evidence_pool(&fixture.database())
        .await?;
    // This is the original integrated catalog that shipped through 19 without
    // the independently retained 16. SQLx creates its real applied ledger.
    let prior = sqlx::migrate::Migrator::with_migrations(
        MIGRATIONS
            .iter()
            .filter(|migration| migration.version != 16)
            .cloned()
            .collect(),
    );
    assert!(!prior.ignore_missing);
    prior.run(&pool).await?;
    sqlx::query("INSERT INTO evidence_recovery_identity (singleton, store_id) VALUES (1, ?)")
        .bind("store:explicit-offline-migration")
        .execute(&pool)
        .await?;
    sqlx::query(
        "UPDATE authbus_time_floor SET observed_at_ms = 900, revision = revision + 1 WHERE singleton = 1",
    )
    .execute(&pool)
    .await?;
    let before: Vec<(i64, String, bool, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&pool)
    .await?;
    assert!(!before.iter().any(|row| row.0 == 16));
    let floor: (i64, i64, i64) =
        sqlx::query_as("SELECT singleton, observed_at_ms, revision FROM authbus_time_floor")
            .fetch_one(&pool)
            .await?;
    pool.close().await;
    owner.require_current()?;
    drop(owner);

    let prepared = fixture.prepare(EvidenceRecoveryImageMode::Migrate).await?;
    assert_eq!(prepared.mode, EvidenceRecoveryImageMode::Migrate);
    assert_eq!(
        prepared.bound_store_id.as_deref(),
        Some("store:explicit-offline-migration")
    );
    assert_eq!(
        fixture.registry.load_agent(&prepared.agent_id)?,
        fixture.record
    );
    let observed = HeptaEvidenceStore::open_existing_read_only(&sqlite).await?;
    assert_eq!(observed.recovery_snapshot_v3().await?, prepared.snapshot);
    assert_eq!(observed.recovery_store_id().await?, prepared.bound_store_id);
    observed.close().await;

    let pool = sqlite
        .open_durable_evidence_pool(&fixture.database())
        .await?;
    let after: Vec<(i64, String, bool, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&pool)
    .await?;
    let after_map = after
        .iter()
        .map(|row| (row.0, row))
        .collect::<BTreeMap<_, _>>();
    for original in &before {
        assert_eq!(after_map.get(&original.0).copied(), Some(original));
    }
    let restored = after_map
        .get(&16)
        .expect("the exact retained original migration was installed");
    assert!(restored.2);
    assert_eq!(
        restored.3.as_slice(),
        MIGRATIONS
            .iter()
            .find(|migration| migration.version == 16)
            .expect("original16 is embedded")
            .checksum
            .as_ref(),
    );
    let after_floor: (i64, i64, i64) =
        sqlx::query_as("SELECT singleton, observed_at_ms, revision FROM authbus_time_floor")
            .fetch_one(&pool)
            .await?;
    assert_eq!(after_floor, floor);
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn cancelled_public_maintenance_keeps_the_writer_until_migration_and_close() -> TestResult {
    static MIGRATIONS: sqlx::migrate::Migrator = sqlx::migrate!("../hepta-evidence/migrations");
    let fixture = Fixture::new()?;
    let owner = EvidenceImagePreparationOwner::open(
        &fixture.root,
        &fixture.record.manifest.agent_id,
        /*expected_generation*/ 0,
    )?;
    let sqlite = fixture.sqlite()?;
    let pool = sqlite
        .open_durable_evidence_pool(&fixture.database())
        .await?;
    let prior = sqlx::migrate::Migrator::with_migrations(
        MIGRATIONS
            .iter()
            .filter(|migration| migration.version != 16)
            .cloned()
            .collect(),
    );
    prior.run(&pool).await?;
    let mut transaction = pool.acquire().await?;
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *transaction)
        .await?;
    let missing: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM _sqlx_migrations WHERE version = 16")
            .fetch_one(&mut *transaction)
            .await?;
    assert_eq!(missing, 0);
    drop(owner);

    let probe = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(fixture.record.layout.writer_lock())?;
    probe.try_lock()?;
    probe.unlock()?;
    let root = fixture.root.clone();
    let agent_id = fixture.record.manifest.agent_id.clone();
    let caller = tokio::spawn(async move {
        prepare_evidence_recovery_image(
            &root,
            &agent_id,
            /*expected_generation*/ 0,
            EvidenceRecoveryImageMode::Migrate,
        )
        .await
    });
    // The owned write transaction makes the genuinely missing migration wait.
    // Observe the actual public entry taking its original File before cancel.
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            assert!(
                !caller.is_finished(),
                "maintenance ended before owner observation"
            );
            if probe.try_lock().is_err() {
                break;
            }
            probe.unlock()?;
            tokio::task::yield_now().await;
        }
        Ok::<(), std::io::Error>(())
    })
    .await??;
    caller.abort();
    assert!(caller.await.is_err_and(|error| error.is_cancelled()));
    assert!(probe.try_lock().is_err());

    sqlx::query("ROLLBACK").execute(&mut *transaction).await?;
    drop(transaction);
    pool.close().await;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            if probe.try_lock().is_ok() {
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await?;
    // Inspect completion before a second maintenance call could install anything.
    let observed = HeptaEvidenceStore::open_existing_read_only(&sqlite).await?;
    let snapshot = observed.recovery_snapshot_v3().await?;
    observed.close().await;
    let pool = sqlite.open_read_only_pool(&fixture.database()).await?;
    let installed: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM _sqlx_migrations WHERE version = 16 AND success = 1",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(installed, 1);
    pool.close().await;
    probe.unlock()?;
    let prepared = fixture.prepare(EvidenceRecoveryImageMode::Migrate).await?;
    assert_eq!(prepared.registry_generation, 0);
    assert_eq!(
        fixture.registry.load_agent(&prepared.agent_id)?,
        fixture.record
    );
    assert_eq!(snapshot, prepared.snapshot);
    Ok(())
}

#[tokio::test]
async fn failed_public_maintenance_query_closes_before_releasing_the_writer() -> TestResult {
    use std::os::unix::fs::OpenOptionsExt;

    let fixture = Fixture::new()?;
    let image = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(fixture.database())?;
    image.sync_all()?;
    drop(image);
    let error = fixture
        .prepare(EvidenceRecoveryImageMode::Migrate)
        .await
        .err()
        .ok_or("unidentified image was accepted")?;
    assert!(error.to_string().contains("_sqlx_migrations"));
    let owner = EvidenceImagePreparationOwner::open(
        &fixture.root,
        &fixture.record.manifest.agent_id,
        /*expected_generation*/ 0,
    )?;
    owner.require_current()?;
    drop(owner);
    assert!(std::fs::read(fixture.database())?.is_empty());
    assert_eq!(
        fixture
            .registry
            .load_agent(&fixture.record.manifest.agent_id)?,
        fixture.record
    );
    Ok(())
}
