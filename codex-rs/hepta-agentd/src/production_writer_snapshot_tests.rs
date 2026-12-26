//! Regression coverage for a production control snapshot crossing a real SQLite await.
//! The signed authority stays current while the independent fleet registry advances.

#![cfg(feature = "production-cognitive-write")]

use std::fs;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::sync::Condvar;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use anyhow::Context as _;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tokio::sync::Notify;
use tokio::time::timeout;

use super::*;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::intuition_policy_serving::ServingProfile;
use crate::state::AgentdState;

const WAIT_BOUND: Duration = Duration::from_secs(30);

#[path = "production_writer_retrieval_context_tests.rs"]
mod retrieval_context_tests;

struct SnapshotFixture {
    state: Arc<AgentdState>,
    host: Arc<AgentdProductionWriterHost>,
    verifier: Arc<CutAwaitVerifier>,
    config: AgentdConfig,
    registry: FleetRegistry,
    _directory: tempfile::TempDir,
}

impl SnapshotFixture {
    async fn new() -> anyhow::Result<Self> {
        Self::with_prior_fleet_spawn(false).await
    }

    async fn with_prior_fleet_spawn(prior_spawn: bool) -> anyhow::Result<Self> {
        let directory = tempfile::tempdir().context("private snapshot fixture")?;
        let root = directory
            .path()
            .canonicalize()
            .context("canonical fixture")?;
        fs::set_permissions(&root, fs::Permissions::from_mode(0o700))
            .context("private fixture root")?;
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).context("fleet root")?;
        let registry = FleetRegistry::initialize(fleet_root.clone()).context("fleet registry")?;
        let workspace = root.join("workspace");
        fs::create_dir(&workspace).context("workspace")?;
        let workspace = workspace.canonicalize().context("canonical workspace")?;
        let agent_id =
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").context("fixture agent")?;
        let manifest = AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(&workspace, &fleet_root).context("workspace binding")?,
            ResourceBudget::local_default(),
        )
        .context("manifest")?;
        let record = registry.register(manifest).context("register agent")?;
        registry
            .compare_and_transition(
                &agent_id,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .context("initial spawn")?;
        let spawn_generation = if prior_spawn {
            for (expected, lifecycle) in [
                (1, AgentLifecycle::Running),
                (2, AgentLifecycle::Draining),
                (3, AgentLifecycle::Stopped),
                (4, AgentLifecycle::Starting),
            ] {
                registry
                    .compare_and_transition(&agent_id, expected, lifecycle)
                    .context("real prior Fleet lifecycle transition")?;
            }
            5
        } else {
            1
        };
        let config = AgentdConfig::load(
            fleet_path,
            agent_id,
            spawn_generation,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .context("real process identity and writer lock")?;

        // This is a new empty owner, never a witness inferred from a recovery candidate.
        // Close its SQLite workers and shared opener before exact-cut recovery.
        let genesis = DurableCognitiveStore::open(&record.layout)
            .await
            .context("empty genesis owner")?;
        let expected_cut = genesis
            .recovery_anchor()
            .await
            .context("retain genesis cut")?;
        genesis.close().await;

        let authority_directory = root.join("external-authority");
        fs::create_dir(&authority_directory).context("external authority directory")?;
        fs::set_permissions(&authority_directory, fs::Permissions::from_mode(0o700))
            .context("private authority directory")?;
        let path = authority_directory.join("bootstrap.json");
        let key = SigningKey::from_bytes(&[47; 32]);
        let claims = ProductionWriterBootstrapV1 {
            schema_version: 1,
            signer_id: "snapshot-test.external-controller".to_string(),
            owner_agent_id: config.identity().agent_id.clone(),
            spawn_generation: config.identity().spawn_generation,
            cognitive_root: config.identity().layout.cognitive_root().to_path_buf(),
            workspace: config.identity().workspace.clone(),
            lease_id: "snapshot-test.cognitive-writer".to_string(),
            lease_generation: 1,
            authority_epoch: 11,
            owner_epoch: 1,
            lease_expires_at_unix_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .context("wall clock")?
                .as_secs()
                .checked_add(3_600)
                .context("test lease expiry")?,
            opaque_token: b"snapshot-test.external-opaque-token".to_vec(),
            expected_cut,
            revoked: false,
        };
        let payload = production_writer_bootstrap_payload_v1(&claims).context("signing input")?;
        let signed = SignedProductionWriterBootstrapV1 {
            claims,
            signature: key.sign(&payload).to_bytes().to_vec(),
        };
        let mut pending =
            tempfile::NamedTempFile::new_in(&authority_directory).context("private publication")?;
        pending
            .as_file()
            .set_permissions(fs::Permissions::from_mode(0o600))
            .context("private authority file")?;
        pending
            .write_all(&serde_json::to_vec(&signed).context("signed descriptor")?)
            .context("complete descriptor")?;
        pending.as_file().sync_all().context("descriptor fsync")?;
        pending
            .persist(&path)
            .context("atomic descriptor publication")?;
        fs::File::open(&authority_directory)
            .context("authority directory")?
            .sync_all()
            .context("authority directory fsync")?;

        let source = FileProductionAuthority::new(
            path,
            ProductionWriterBootstrapVerifierV1 {
                signer_id: signed.claims.signer_id.clone(),
                verifying_key: key.verifying_key().to_bytes(),
            },
            OwnerBinding::from_identity(config.identity()),
        )
        .context("independently pinned verifier")?;
        let verified = source.read_current().context("real signed bootstrap")?;
        let verifier = Arc::new(CutAwaitVerifier::new(source));
        let live: Arc<dyn ProductionAuthorityVerifier> = verifier.clone();
        let host = Arc::new(
            AgentdProductionWriterHost::open_with_recovery(
                &config,
                CognitiveRecoveryRequirement::ExactCurrentCut(&verified.claims.expected_cut),
                verified.authority,
                live,
                verified.claims.lease_id,
                verified.claims.lease_generation,
            )
            .await
            .context("existing exact-cut production owner")?,
        );
        let state = Arc::new(
            AgentdState::new_with_intuition_profile(
                config.identity().clone(),
                registry.clone(),
                /*event_capacity*/ 16,
                ServingProfile::Test,
            )
            .context("real Agentd control state")?,
        );
        state
            .production_writer
            .set(Arc::clone(&host))
            .map_err(|_| anyhow::anyhow!("one production owner attached to control state"))?;
        registry
            .compare_and_transition(
                &config.identity().agent_id,
                spawn_generation,
                AgentLifecycle::Running,
            )
            .context("running generation")?;
        state.refresh_generation().context("observe Running")?;
        Ok(Self {
            state,
            host,
            verifier,
            config,
            registry,
            _directory: directory,
        })
    }

    fn advance_registry(&self, successor: bool) -> anyhow::Result<()> {
        let agent_id = &self.config.identity().agent_id;
        self.registry
            .compare_and_transition(
                agent_id,
                /*expected_generation*/ 2,
                AgentLifecycle::Draining,
            )
            .context("drain while the snapshot is suspended")?;
        if successor {
            self.registry
                .compare_and_transition(
                    agent_id,
                    /*expected_generation*/ 3,
                    AgentLifecycle::Stopped,
                )
                .context("stop old generation")?;
            self.registry
                .compare_and_transition(
                    agent_id,
                    /*expected_generation*/ 4,
                    AgentLifecycle::Starting,
                )
                .context("register successor spawn")?;
        }
        Ok(())
    }
}

// Every verification delegates to the real signed-file implementation. Only the
// scheduling point is controlled; no allow-all authority or synthetic cut is used.
struct CutAwaitVerifier {
    source: FileProductionAuthority,
    armed: AtomicBool,
    calls: AtomicUsize,
    entered: Notify,
    released: Mutex<bool>,
    release: Condvar,
}

impl CutAwaitVerifier {
    fn new(source: FileProductionAuthority) -> Self {
        Self {
            source,
            armed: AtomicBool::new(false),
            calls: AtomicUsize::new(0),
            entered: Notify::new(),
            released: Mutex::new(false),
            release: Condvar::new(),
        }
    }

    fn arm(self: &Arc<Self>) -> anyhow::Result<ReleaseCutAwait> {
        *self
            .released
            .lock()
            .map_err(|_| anyhow::anyhow!("gate state"))? = false;
        self.calls.store(0, Ordering::SeqCst);
        self.armed.store(true, Ordering::SeqCst);
        Ok(ReleaseCutAwait(Arc::clone(self)))
    }
}

impl ProductionAuthorityVerifier for CutAwaitVerifier {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        self.source.verify(authority, expected_agent)?;
        if self.armed.load(Ordering::SeqCst) && self.calls.fetch_add(1, Ordering::SeqCst) == 1 {
            // production_writer_recovery_snapshot_v1 verifies once before the
            // SQLite recovery_anchor().await and once after it. Construction
            // calls are excluded because the gate is armed only after startup.
            self.armed.store(false, Ordering::SeqCst);
            self.entered.notify_one();
            let released = self
                .released
                .lock()
                .map_err(|_| "snapshot gate poisoned".to_string())?;
            let (released, _) = self
                .release
                .wait_timeout_while(released, WAIT_BOUND, |released| !*released)
                .map_err(|_| "snapshot gate poisoned".to_string())?;
            if !*released {
                return Err("snapshot test did not release its gate".to_string());
            }
        }
        Ok(())
    }
}

// Assertion failures also release the synchronous verifier, so they cannot
// strand a Tokio worker or obscure a failure with a hanging runtime shutdown.
struct ReleaseCutAwait(Arc<CutAwaitVerifier>);

impl Drop for ReleaseCutAwait {
    fn drop(&mut self) {
        if let Ok(mut released) = self.0.released.lock() {
            *released = true;
            self.0.release.notify_all();
        }
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn production_snapshot_with_stable_generation_preserves_the_complete_cut()
-> anyhow::Result<()> {
    let fixture = SnapshotFixture::new().await?;
    let writer = fixture.host.writer();
    let before = writer.recovery_anchor().await.expect("current cut");
    let authority = writer.authority();
    let expected = ProductionWriterRecoverySnapshotV1 {
        owner_agent_id: before.owner_agent_id.clone(),
        spawn_generation: fixture.host.spawn_generation(),
        lease_generation: writer.generation(),
        database_path: writer.database_path().to_path_buf(),
        lease_id: writer.lease_id().to_string(),
        authority_grant_digest: authority.grant_digest.clone(),
        authority_epoch: authority.authority_epoch,
        owner_epoch: authority.owner_epoch,
        lease_expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
        profile: before.profile.clone(),
        schema_digest: before.schema_digest.clone(),
        state_digest: before.state_digest.clone(),
    };
    let response = fixture
        .state
        .response(
            /*request_id*/ 1,
            fixture.config.identity().spawn_generation,
            AgentdMethod::ProductionWriterRecoverySnapshot,
        )
        .await
        .expect("current Running snapshot");
    assert_eq!(response.current_generation, 2);
    assert_eq!(
        response.payload,
        AgentdPayload::ProductionWriterRecoverySnapshot(expected)
    );
    assert_eq!(
        writer.recovery_anchor().await.expect("cut after snapshot"),
        before
    );
    Ok(())
}

async fn assert_snapshot_fenced_after_cut_await(successor: bool) -> anyhow::Result<()> {
    let fixture = SnapshotFixture::new().await?;
    let before = fixture
        .host
        .writer()
        .recovery_anchor()
        .await
        .context("cut before suspended control request")?;
    let release_on_drop = fixture.verifier.arm()?;
    let state = Arc::clone(&fixture.state);
    let spawn_generation = fixture.config.identity().spawn_generation;
    let request = tokio::spawn(async move {
        state
            .response(
                /*request_id*/ 2,
                spawn_generation,
                AgentdMethod::ProductionWriterRecoverySnapshot,
            )
            .await
    });
    timeout(WAIT_BOUND, fixture.verifier.entered.notified())
        .await
        .context("snapshot reached the live check after the real SQLite await")?;
    fixture.advance_registry(successor)?;
    drop(release_on_drop);
    let result = timeout(WAIT_BOUND, request)
        .await
        .context("snapshot completed after gate release")?
        .context("snapshot task joined")?;
    assert!(
        matches!(result, Err(AgentdError::GenerationFenced(_))),
        "an obsolete Running snapshot must be fenced after its await: {result:?}"
    );
    assert_eq!(fixture.verifier.calls.load(Ordering::SeqCst), 2);
    fixture
        .verifier
        .source
        .verify(
            fixture.host.writer().authority(),
            &fixture.config.identity().agent_id,
        )
        .map_err(anyhow::Error::msg)
        .context("the genuine signature and lease still validate; only fleet state changed")?;
    assert_eq!(
        fixture
            .host
            .writer()
            .recovery_anchor()
            .await
            .context("cut after refused snapshot")?,
        before,
        "the refused control request must not mutate or release its durable owner"
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn production_snapshot_rechecks_draining_after_real_cut_await() -> anyhow::Result<()> {
    assert_snapshot_fenced_after_cut_await(/*successor*/ false).await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn production_snapshot_rechecks_successor_spawn_after_real_cut_await() -> anyhow::Result<()> {
    assert_snapshot_fenced_after_cut_await(/*successor*/ true).await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn production_host_and_snapshot_bind_spawn_separately_from_durable_lease()
-> anyhow::Result<()> {
    let fixture = SnapshotFixture::with_prior_fleet_spawn(true).await?;
    assert_eq!(fixture.host.spawn_generation(), 5);
    assert_eq!(fixture.host.writer().generation(), 1);

    let before = fixture
        .host
        .writer()
        .recovery_anchor()
        .await
        .expect("real current durable cut");
    let response = fixture
        .state
        .response(41, 5, AgentdMethod::ProductionWriterRecoverySnapshot)
        .await
        .expect("Fleet spawn five can own durable lease one");
    assert_eq!(response.current_generation, 6);
    let AgentdPayload::ProductionWriterRecoverySnapshot(snapshot) = response.payload else {
        panic!("expected production recovery snapshot");
    };
    assert_eq!(snapshot.spawn_generation, 5);
    assert_eq!(snapshot.lease_generation, 1);
    assert_eq!(snapshot.state_digest, before.state_digest);

    let mut wrong_spawn = fixture.config.identity().clone();
    wrong_spawn.spawn_generation = 1;
    assert!(
        production_writer_recovery_snapshot_v1(&fixture.host, &wrong_spawn)
            .await
            .is_err(),
        "the durable lease number cannot substitute for the exact Fleet spawn"
    );
    let mut wrong_owner = fixture.config.identity().clone();
    wrong_owner.agent_id =
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").expect("foreign owner");
    assert!(
        production_writer_recovery_snapshot_v1(&fixture.host, &wrong_owner)
            .await
            .is_err(),
        "separate counters must not weaken owner identity"
    );

    let other_spawn = SnapshotFixture::new().await?;
    let rejected = other_spawn
        .config
        .with_production_writer_host(Arc::clone(&fixture.host))
        .err()
        .expect("a host for Fleet spawn five cannot attach to spawn one");
    assert!(matches!(rejected, AgentdError::GenerationFenced(_)));
    let attached = fixture
        .config
        .with_production_writer_host(Arc::clone(&fixture.host))
        .expect("exact host spawn attaches even when durable lease differs");
    assert_eq!(attached.identity().spawn_generation, 5);

    fixture
        .host
        .writer()
        .verify_current_authority()
        .await
        .expect("real signed authority remains live after rejected bindings");
    assert_eq!(
        fixture
            .host
            .writer()
            .recovery_anchor()
            .await
            .expect("cut after binding checks"),
        before,
        "binding checks and snapshots do not mutate the durable cut"
    );
    Ok(())
}
