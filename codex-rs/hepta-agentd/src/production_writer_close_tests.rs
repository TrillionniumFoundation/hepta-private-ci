//! Real owner shutdown regressions. The verifier below is an explicit fixture,
//! not a production issuer; all pools, fences and SQLite readers are physical.

use super::*;
use crate::runtime_tasks::RuntimeTasks;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_paths::HeptaFleetRoot;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio_util::sync::CancellationToken;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;
const LEASE: &str = "original-close-fixture";
// Each fixture opens a fresh store, so its first durable lease is generation one.
const LOCAL_GENERATION: u64 = 1;
const SPAWN_GENERATION: u64 = 1;

struct Verifier {
    owner: AgentId,
    binding_calls: AtomicUsize,
    reject_binding_call: Option<usize>,
}

impl ProductionAuthorityVerifier for Verifier {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected: &AgentId,
    ) -> Result<(), String> {
        if expected != &self.owner
            || authority.agent_id != self.owner
            || authority.grant_digest != Sha256Digest::for_bytes(b"original-close-fixture")
            || authority.authority_epoch != 13
            || authority.owner_epoch != 17
        {
            return Err("original close fixture authority differs".into());
        }
        Ok(())
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        expected: &AgentId,
        local_lease_id: &str,
        local_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.verify(authority, expected)?;
        if local_lease_id != LEASE
            || local_generation != LOCAL_GENERATION
            || spawn_generation != SPAWN_GENERATION
        {
            return Err("original close fixture process binding differs".into());
        }
        let call = self.binding_calls.fetch_add(/*val*/ 1, Ordering::SeqCst) + 1;
        if self.reject_binding_call == Some(call) {
            return Err("original post-recovery binding refusal".into());
        }
        Ok(())
    }
}

struct Fixture {
    _directory: tempfile::TempDir,
    config: AgentdConfig,
    cut: CognitiveRecoveryAnchor,
    authority: ProductionAuthorityLease,
}

impl Fixture {
    async fn new() -> TestResult<Self> {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        fs::set_permissions(&root, fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let fleet_path = root.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = root.join("workspace");
        fs::create_dir(&workspace)?;
        let owner = AgentId::parse("00000000-0000-4000-8000-00000000c062")?;
        let record = registry.register(AgentManifest::new(
            owner.clone(),
            WorkspaceBinding::new(workspace.clone(), &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let config = AgentdConfig::load(
            fleet_path,
            owner.clone(),
            SPAWN_GENERATION,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?;
        // Qualification-only genesis is retained independently before the
        // production entry point performs its exact-current-cut recovery.
        let store = CognitiveStore::open(&config.identity().layout).await?;
        let cut = store.recovery_anchor().await?;
        store.close().await;
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner,
            Sha256Digest::for_bytes(b"original-close-fixture"),
            /*authority_epoch*/ 13,
            /*owner_epoch*/ 17,
            /*lease_expires_at_unix_seconds*/ 4_000_000_000,
            ProductionAuthorityToken::from_verified_bytes(
                b"original-close-fixture-token".to_vec(),
            )?,
        )?;
        Ok(Self {
            _directory: directory,
            config,
            cut,
            authority,
        })
    }

    fn verifier(&self, reject_binding_call: Option<usize>) -> Arc<Verifier> {
        Arc::new(Verifier {
            owner: self.config.identity().agent_id.clone(),
            binding_calls: AtomicUsize::new(/*v*/ 0),
            reject_binding_call,
        })
    }

    async fn open(
        &self,
        verifier: Arc<Verifier>,
    ) -> Result<AgentdProductionWriterHost, AgentdError> {
        AgentdProductionWriterHost::open_with_recovery(
            &self.config,
            CognitiveRecoveryRequirement::ExactCurrentCut(&self.cut),
            self.authority.clone(),
            verifier,
            LEASE,
            LOCAL_GENERATION,
        )
        .await
    }

    async fn reopen(&self, cut: &CognitiveRecoveryAnchor) -> TestResult {
        let verifier = self.verifier(/*reject_binding_call*/ None);
        let reopened = CognitiveStore::open_with_recovery(
            &self.config.identity().layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(cut),
            &self.authority,
            verifier.as_ref(),
        )
        .await?;
        assert_eq!(reopened.recovery_anchor().await?, *cut);
        reopened.close().await;
        Ok(())
    }
}

#[tokio::test]
async fn failed_initialization_closes_the_real_pool_and_preserves_the_original_error() -> TestResult
{
    let fixture = Fixture::new().await?;
    let host = Arc::new(
        fixture
            .open(fixture.verifier(/*reject_binding_call*/ None))
            .await?,
    );
    let writer = host.writer();
    writer
        .admit("before-initialization-refusal", "test", "{}")
        .await?;
    let cut = writer.recovery_anchor().await?;
    let sqlite = SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(
        &fixture.config.identity().home_root,
    )?);
    let reader_pool = sqlite.open_read_only_pool(writer.database_path()).await?;
    let mut reader = reader_pool.acquire().await?;
    sqlx::query("BEGIN").execute(&mut *reader).await?;
    let owner: String =
        sqlx::query_scalar("SELECT owner_agent_id FROM cognitive_meta WHERE singleton = 1")
            .fetch_one(&mut *reader)
            .await?;
    assert_eq!(owner, fixture.config.identity().agent_id.as_str());
    drop(writer);
    let runtime = host.cognitive_runtime();

    let error = AgentdProductionWriterHost::close_failed_initialization(
        host,
        AgentdError::GenerationFenced("original initialization refusal".into()),
    )
    .await;
    assert!(matches!(
        error,
        AgentdError::GenerationFenced(reason) if reason == "original initialization refusal"
    ));
    assert!(
        runtime
            .available_store()
            .expect("the original read side")
            .recovery_anchor()
            .await
            .is_err()
    );
    // The retained read-side fence remains real even after its pool is closed.
    assert!(
        CognitiveStore::open(&fixture.config.identity().layout)
            .await
            .is_err()
    );
    let after_close: String =
        sqlx::query_scalar("SELECT owner_agent_id FROM cognitive_meta WHERE singleton = 1")
            .fetch_one(&mut *reader)
            .await?;
    assert_eq!(after_close, owner);
    sqlx::query("ROLLBACK").execute(&mut *reader).await?;
    reader.close().await?;
    reader_pool.close().await;
    drop(runtime);
    fixture.reopen(&cut).await?;
    assert!(fixture.config.production_writer_host().is_none());
    Ok(())
}

#[tokio::test]
async fn shared_failed_initialization_preserves_both_errors_and_the_live_owner() -> TestResult {
    let fixture = Fixture::new().await?;
    let host = Arc::new(
        fixture
            .open(fixture.verifier(/*reject_binding_call*/ None))
            .await?,
    );
    let error = AgentdProductionWriterHost::close_failed_initialization(
        Arc::clone(&host),
        AgentdError::Protocol("original assembly failure".into()),
    )
    .await;
    // Even an optional component cannot isolate a failed owner shutdown.
    // Exercise the actual runtime task boundary with the real shared-owner
    // refusal above, then retain both typed errors and the live original pool.
    let cancellation = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(cancellation.clone(), Duration::from_millis(/*millis*/ 100))?;
    let quarantined = Arc::new(AtomicBool::new(/*v*/ false));
    let quarantine_observed = Arc::clone(&quarantined);
    tasks.spawn_optional(
        "original-writer-shutdown",
        async move { Err(error) },
        move || {
            quarantine_observed.store(/*val*/ true, Ordering::SeqCst);
            Ok(())
        },
    )?;
    let error = tasks
        .observe_next()
        .await
        .expect_err("failed owner shutdown must fail the host, not quarantine a component");
    assert!(cancellation.is_cancelled());
    assert!(!quarantined.load(Ordering::SeqCst));
    match error {
        AgentdError::ProductionOwnerShutdown { original, shutdown } => {
            assert!(matches!(
                *original,
                AgentdError::Protocol(reason) if reason == "original assembly failure"
            ));
            assert!(matches!(
                *shutdown,
                AgentdError::Invalid(reason)
                    if reason == "failed initialization retained a shared original writer host"
            ));
        }
        other => panic!("both typed errors must remain available: {other:?}"),
    }
    let writer = host.writer();
    writer.verify_current_authority().await?;
    writer
        .admit("after-shared-shutdown-refusal", "test", "{}")
        .await?;
    let cut = writer.recovery_anchor().await?;
    drop(writer);
    Arc::try_unwrap(host)
        .expect("only the original fixture retains the host")
        .close()
        .await?;
    fixture.reopen(&cut).await?;
    Ok(())
}

#[tokio::test]
async fn host_close_refuses_an_outstanding_writer_without_closing_its_pool() -> TestResult {
    let fixture = Fixture::new().await?;
    let host = fixture
        .open(fixture.verifier(/*reject_binding_call*/ None))
        .await?;
    let writer = host.writer();
    assert!(matches!(host.close().await, Err(AgentdError::Invalid(_))));
    writer.verify_current_authority().await?;
    writer
        .admit("after-shared-writer-refusal", "test", "{}")
        .await?;
    let cut = writer.recovery_anchor().await?;
    Arc::try_unwrap(writer)
        .expect("the original writer is now sole")
        .close()
        .await?;
    fixture.reopen(&cut).await?;
    Ok(())
}

#[tokio::test]
async fn post_recovery_binding_failure_closes_before_physical_reopen() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let verifier = fixture.verifier(/*reject_binding_call*/ Some(2));
    let error = fixture
        .open(Arc::clone(&verifier))
        .await
        .expect_err("post-recovery binding must still be checked");
    assert!(matches!(
        error,
        AgentdError::GenerationFenced(reason)
            if reason == "original post-recovery binding refusal"
    ));
    assert_eq!(verifier.binding_calls.load(Ordering::SeqCst), 2);
    assert!(fixture.config.production_writer_host().is_none());
    assert!(fixture.config.take_production_operations().is_none());
    // Read the actual post-lease state only in this fixture. Production still
    // requires an independently retained exact cut and has no path fallback.
    let reopened = CognitiveStore::open(&fixture.config.identity().layout).await?;
    let cut = reopened.recovery_anchor().await?;
    reopened.close().await;
    fixture.reopen(&cut).await?;
    Ok(())
}

#[tokio::test]
async fn writer_open_failure_closes_the_recovered_pool_before_releasing_its_fence() -> TestResult {
    let fixture = Fixture::new().await?;
    let verifier = fixture.verifier(/*reject_binding_call*/ None);
    let recovered = CognitiveStore::open_with_recovery(
        &fixture.config.identity().layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&fixture.cut),
        &fixture.authority,
        verifier.as_ref(),
    )
    .await?;
    let retained_read_side = recovered.clone();
    // Reach the actual writer constructor after recovery; its original empty
    // lease rejection must not leave SQLx cleanup behind a released store fence.
    let error = AgentdProductionWriterHost::from_recovered_store(
        &fixture.config,
        recovered,
        fixture.authority.clone(),
        verifier,
        String::new(),
        LOCAL_GENERATION,
    )
    .await
    .expect_err("the original writer rejects an empty lease id");
    assert!(matches!(error, AgentdError::ProductionWriter(_)));
    assert!(retained_read_side.recovery_anchor().await.is_err());
    assert!(
        CognitiveStore::open(&fixture.config.identity().layout)
            .await
            .is_err()
    );
    retained_read_side.close().await;
    fixture.reopen(&fixture.cut).await?;
    Ok(())
}
