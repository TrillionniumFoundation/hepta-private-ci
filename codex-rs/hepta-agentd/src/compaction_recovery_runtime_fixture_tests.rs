//! Private runtime fixtures. The reserved rows below are durable metadata-only
//! images; they contain no artifact or current-source authority claim.

use std::fs;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Result;
use anyhow::ensure;
use codex_hepta_cognitive_store::CognitiveRecoveryRequirement;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_cognitive_store::ProductionAuthorityLease;
use codex_hepta_cognitive_store::ProductionAuthorityToken;
use codex_hepta_cognitive_store::ProductionAuthorityVerifier;
use codex_hepta_cognitive_store::ProductionDurableWriter;
use codex_hepta_compact_engine::durable_v2::COMPACTION_TRUST_SCHEMA_VERSION;
use codex_hepta_compact_engine::durable_v2::CompactionTrustRoleV1;
use codex_hepta_compact_engine::durable_v2::CompactionTrustedPrincipalV1;
use codex_hepta_compact_engine::durable_v2::SignedCompactionTrustManifestV1;
use codex_hepta_compact_engine::durable_v2::TrustEnrollmentV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
#[cfg(unix)]
use codex_state::SqliteConfig;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
#[cfg(unix)]
use sqlx::Connection;
#[cfg(unix)]
use sqlx::SqlitePool;

#[cfg(any(unix, windows))]
use crate as recovery_api;

#[cfg(any(unix, windows))]
#[path = "../tests/support/recovery.rs"]
mod recovery;

use super::AgentdConfig;
use crate::AgentdProductionWriterHost;
use crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1;

pub(super) const OWNER: &str = "00000000-0000-4000-8000-00000000c069";
pub(super) const REVOKED: &str = "metadata recovery fixture authority revoked";

// Exact original FENCE_SCHEMA objects. Keep the runtime schema equality check
// below so this fixture cannot silently diverge from the real owner schema.
#[cfg(unix)]
const LEGACY_RECOVERY_FENCE_SCHEMA: &str = r#"
CREATE TABLE IF NOT EXISTS compaction_owner_fence_v2 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    lease_token_digest TEXT NOT NULL CHECK (length(lease_token_digest) = 64),
    lease_epoch INTEGER NOT NULL CHECK (lease_epoch > 0),
    lease_expires_at_unix_seconds INTEGER NOT NULL CHECK (lease_expires_at_unix_seconds > 0),
    updated_at_unix_seconds INTEGER NOT NULL CHECK (updated_at_unix_seconds >= 0)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_manifest_log_v2 (
    owner_id TEXT NOT NULL,
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    predecessor_manifest_digest TEXT CHECK (
        predecessor_manifest_digest IS NULL OR length(predecessor_manifest_digest) = 64
    ),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    manifest_bytes BLOB NOT NULL CHECK (length(manifest_bytes) BETWEEN 1 AND 1048576),
    activated_at_unix_seconds INTEGER NOT NULL CHECK (activated_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, manifest_digest),
    UNIQUE (owner_id, sequence)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS active_compaction_manifest_v2 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    updated_at_unix_seconds INTEGER NOT NULL CHECK (updated_at_unix_seconds >= 0),
    FOREIGN KEY (owner_id, manifest_digest)
      REFERENCES compaction_manifest_log_v2(owner_id, manifest_digest) ON DELETE RESTRICT
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_nonce_reservations_v2 (
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN ('retention-selector', 'semantic-generator', 'tokenizer', 'evaluator')
    ),
    key_id TEXT NOT NULL,
    trust_epoch INTEGER NOT NULL CHECK (trust_epoch > 0),
    nonce_digest TEXT NOT NULL CHECK (length(nonce_digest) = 64),
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    idempotency_key TEXT NOT NULL,
    reserved_at_unix_seconds INTEGER NOT NULL CHECK (reserved_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, role, key_id, trust_epoch, nonce_digest)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_publication_admissions_v2 (
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    archive_digest TEXT NOT NULL CHECK (length(archive_digest) = 64),
    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    publication_digest TEXT CHECK (
        publication_digest IS NULL OR length(publication_digest) = 64
    ),
    state TEXT NOT NULL CHECK (state IN ('reserved', 'committed')),
    retain_source_until_unix_seconds INTEGER NOT NULL CHECK (
        retain_source_until_unix_seconds >= 0
    ),
    reserved_at_unix_seconds INTEGER NOT NULL CHECK (reserved_at_unix_seconds >= 0),
    committed_at_unix_seconds INTEGER,
    released_at_unix_seconds INTEGER,
    PRIMARY KEY (owner_id, idempotency_key),
    UNIQUE (owner_id, checkpoint_digest)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS compaction_admission_checkpoint_v2
  ON compaction_publication_admissions_v2(owner_id, checkpoint_digest, state);
CREATE TRIGGER IF NOT EXISTS compaction_manifest_log_v2_no_update
BEFORE UPDATE ON compaction_manifest_log_v2 BEGIN
  SELECT RAISE(ABORT, 'signed compaction manifests are immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_manifest_log_v2_no_delete
BEFORE DELETE ON compaction_manifest_log_v2 BEGIN
  SELECT RAISE(ABORT, 'signed compaction manifests are append-only');
END;
CREATE TRIGGER IF NOT EXISTS compaction_nonce_reservations_v2_no_update
BEFORE UPDATE ON compaction_nonce_reservations_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction nonce reservations are immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_nonce_reservations_v2_no_delete
BEFORE DELETE ON compaction_nonce_reservations_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction nonce reservations are append-only');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_identity_v2
BEFORE UPDATE ON compaction_publication_admissions_v2
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.idempotency_key != OLD.idempotency_key
 OR NEW.request_digest != OLD.request_digest
 OR NEW.archive_digest != OLD.archive_digest
 OR NEW.checkpoint_digest != OLD.checkpoint_digest
 OR NEW.root_key_digest != OLD.root_key_digest
 OR NEW.manifest_digest != OLD.manifest_digest
 OR NEW.retain_source_until_unix_seconds != OLD.retain_source_until_unix_seconds
 OR NEW.reserved_at_unix_seconds != OLD.reserved_at_unix_seconds
 OR (OLD.state = 'committed' AND NEW.state != 'committed')
BEGIN
  SELECT RAISE(ABORT, 'compaction admission identity is immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_v2_no_delete
BEFORE DELETE ON compaction_publication_admissions_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction admissions are append-only');
END;
"#;

pub(super) struct FixtureClock(pub(super) AtomicU64);
impl AuthorityClock for FixtureClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

pub(super) struct FleetFixture {
    pub(super) directory: tempfile::TempDir,
    pub(super) config: Option<AgentdConfig>,
}
impl FleetFixture {
    pub(super) fn new() -> Result<Self> {
        // Unix Agentd embeds real sockets. Use the repository's short private
        // socket-root convention rather than the potentially long source tree.
        #[cfg(unix)]
        let directory = {
            use std::os::unix::fs::PermissionsExt;

            let mut fixture = tempfile::Builder::new();
            fixture
                .prefix("a6r")
                .permissions(fs::Permissions::from_mode(/*mode*/ 0o700));
            let directory = if let Some(socket_tmp) = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR") {
                let socket_tmp = std::path::PathBuf::from(socket_tmp);
                ensure!(
                    socket_tmp.is_absolute(),
                    "HEPTA_TEST_SOCKET_TMPDIR must be an absolute existing directory"
                );
                let socket_tmp = socket_tmp.canonicalize()?;
                ensure!(
                    socket_tmp.is_dir(),
                    "HEPTA_TEST_SOCKET_TMPDIR must be a directory"
                );
                fixture.tempdir_in(socket_tmp)?
            } else {
                fixture.tempdir_in("/tmp")?
            };
            let metadata = fs::symlink_metadata(directory.path())?;
            ensure!(
                metadata.file_type().is_dir() && metadata.permissions().mode() & 0o777 == 0o700,
                "runtime fixture root must be a real private directory"
            );
            directory
        };
        #[cfg(not(unix))]
        let directory = tempfile::Builder::new().prefix("a6r").tempdir()?;
        let root = directory.path().canonicalize()?;
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet_root.clone())?;
        let workspace = root.join("workspace");
        fs::create_dir(&workspace)?;
        let owner = AgentId::parse(OWNER)?;
        #[cfg(unix)]
        {
            use std::os::unix::ffi::OsStrExt;

            let layout = fleet_root.layout().agent(&owner);
            for socket in [layout.agentd_control_socket(), layout.app_server_socket()] {
                ensure!(
                    socket.as_os_str().as_bytes().len() < 104,
                    "fixture socket exceeds portable Unix limit: {}",
                    socket.display()
                );
                std::os::unix::net::SocketAddr::from_pathname(socket)?;
            }
        }
        let binding = WorkspaceBinding::new(&workspace, &fleet_root)?;
        let record = registry.register(AgentManifest::new(
            owner.clone(),
            binding,
            ResourceBudget::local_default(),
        )?)?;
        // Prepare the real image while registration is still stopped and before
        // AgentdConfig acquires the original writer. Startup keeps the V4 gate.
        #[cfg(any(unix, windows))]
        let (recovery_frontier, recovery_trust) = recovery::stage_initial_with_owner(
            root,
            fleet_path.clone(),
            owner.clone(),
            record.lifecycle.generation,
        )?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let config = AgentdConfig::load(
            fleet_path,
            owner,
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?;
        #[cfg(any(unix, windows))]
        let config =
            config.with_evidence_recovery_frontier_files(recovery_frontier, recovery_trust);
        Ok(Self {
            directory,
            config: Some(config),
        })
    }

    pub(super) fn config(&self) -> Result<&AgentdConfig> {
        self.config
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("fixture config was already moved"))
    }

    pub(super) fn take_config(&mut self) -> Result<AgentdConfig> {
        self.config
            .take()
            .ok_or_else(|| anyhow::anyhow!("fixture config was already moved"))
    }
}

pub(super) fn authority(owner: AgentId, now: u64) -> Result<ProductionAuthorityLease> {
    Ok(ProductionAuthorityLease::from_verified_parts(
        owner,
        Sha256Digest::for_bytes(b"a6-runtime-recovery-explicit-fixture-grant"),
        /*authority_epoch*/ 13,
        /*owner_epoch*/ 17,
        now + 300,
        ProductionAuthorityToken::from_verified_bytes(
            b"a6-runtime-recovery-explicit-fixture-token".to_vec(),
        )?,
    )?)
}

// Explicitly authenticated process/lease split for this private fixture.
// The ordinary verifier below retains its equal-generation contract.
struct RegisteredFixtureVerifier {
    inner: Arc<dyn ProductionAuthorityVerifier>,
    authority: ProductionAuthorityLease,
    lease_generation: u64,
    spawn_generation: u64,
}

impl ProductionAuthorityVerifier for RegisteredFixtureVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        self.inner.verify(authority, owner)?;
        if authority != &self.authority {
            return Err("registered compaction fixture authority changed".to_string());
        }
        Ok(())
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        owner: &AgentId,
        lease_id: &str,
        lease_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.verify(authority, owner)?;
        if lease_id != "a6-runtime-recovery-writer"
            || lease_generation != self.lease_generation
            || spawn_generation != self.spawn_generation
        {
            return Err("registered compaction fixture process binding changed".to_string());
        }
        Ok(())
    }
}

fn authority_for_generation(
    owner: AgentId,
    now: u64,
    generation: u64,
) -> Result<ProductionAuthorityLease> {
    if generation == 1 {
        return authority(owner, now);
    }
    Ok(ProductionAuthorityLease::from_verified_parts(
        owner,
        Sha256Digest::for_bytes(b"a6-runtime-recovery-explicit-fixture-grant"),
        /*authority_epoch*/ 13,
        generation
            .checked_add(/*rhs*/ 16)
            .ok_or_else(|| anyhow::anyhow!("fixture owner epoch overflow"))?,
        now + 300,
        ProductionAuthorityToken::from_verified_bytes(
            format!("a6-runtime-recovery-explicit-fixture-token:{generation}").into_bytes(),
        )?,
    )?)
}

pub(super) fn verifier(live: Arc<AtomicBool>) -> Arc<dyn ProductionAuthorityVerifier> {
    Arc::new(
        move |lease: &ProductionAuthorityLease, owner: &AgentId| -> Result<(), String> {
            if !live.load(Ordering::SeqCst) {
                return Err(REVOKED.to_string());
            }
            if lease.agent_id != *owner
                || lease.grant_digest
                    != Sha256Digest::for_bytes(b"a6-runtime-recovery-explicit-fixture-grant")
            {
                return Err("metadata recovery fixture identity mismatch".to_string());
            }
            Ok(())
        },
    )
}

pub(super) fn now_seconds() -> Result<u64> {
    Ok(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())
}

pub(super) fn fixture_manifest(now: u64) -> Result<([u8; 32], Vec<u8>)> {
    let root = SigningKey::from_bytes(&[41; 32]);
    let evaluator = SigningKey::from_bytes(&[42; 32]);
    let implementation = Digest32::of_bytes(b"ordinary runtime fixture evaluator");
    let mut manifest = SignedCompactionTrustManifestV1 {
        schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
        owner_id: StableId::new(OWNER.to_string())?,
        sequence: 1,
        predecessor_manifest_digest: None,
        valid_from_unix_seconds: now,
        valid_until_unix_seconds: now + 300,
        entries: vec![CompactionTrustedPrincipalV1 {
            enrollment: TrustEnrollmentV1 {
                schema_version: COMPACTION_TRUST_SCHEMA_VERSION,
                role: CompactionTrustRoleV1::Evaluator,
                key_id: StableId::new("runtime:fixture:evaluator".to_string())?,
                trust_epoch: 1,
                valid_from_unix_seconds: now,
                valid_until_unix_seconds: now + 300,
                revoked_at_unix_seconds: None,
                predecessor_key_digest: None,
                implementation_digest: implementation,
                attestation_digest: Digest32::of_bytes(b"ordinary runtime fixture attestation"),
                verifying_key: evaluator.verifying_key().to_bytes(),
            },
            principal_id: StableId::new("runtime:fixture:principal".to_string())?,
            subject_id: StableId::new("runtime:fixture:subject".to_string())?,
            artifact_digest: implementation,
        }],
        signature: [0; 64],
    };
    manifest.signature = root.sign(&manifest.signing_bytes()?).to_bytes();
    Ok((root.verifying_key().to_bytes(), manifest.encode()?))
}

pub(super) struct RuntimeFixture {
    pub(super) fleet: FleetFixture,
    pub(super) writer: Arc<AgentdProductionWriterHost>,
    pub(super) compaction: Arc<AgentdCompactionCheckpointHostV1>,
    pub(super) clock: Arc<FixtureClock>,
    pub(super) live: Arc<AtomicBool>,
    #[cfg(unix)]
    pub(super) pool: SqlitePool,
    #[cfg(unix)]
    pub(super) now: u64,
}

impl RuntimeFixture {
    pub(super) async fn new() -> Result<Self> {
        Self::with_lease_generation(/*lease_generation*/ 1).await
    }

    pub(super) async fn with_lease_generation(lease_generation: u64) -> Result<Self> {
        ensure!(lease_generation != 0);
        let mut fleet = FleetFixture::new()?;
        let now = now_seconds()?;
        let live = Arc::new(AtomicBool::new(true));
        let retained_verifier = verifier(Arc::clone(&live));
        let config = fleet.config()?;
        let lease = authority_for_generation(
            config.identity().agent_id.clone(),
            now,
            lease_generation,
        )?;
        let store = DurableCognitiveStore::open(&config.identity().layout).await?;
        // Advance the actual lease CAS through exact released predecessors.
        // No lease table, token, owner epoch or generation is patched by this fixture.
        for generation in 1..lease_generation {
            let predecessor = ProductionDurableWriter::open_with_live_verifier(
                store.clone(),
                authority_for_generation(config.identity().agent_id.clone(), now, generation)?,
                Arc::clone(&retained_verifier),
                "a6-runtime-recovery-writer",
                generation,
            )
            .await?;
            predecessor.release().await?;
            drop(predecessor);
        }
        let predecessor = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            lease.clone(),
            Arc::clone(&retained_verifier),
            "a6-runtime-recovery-writer",
            lease_generation,
        )
        .await?;
        let expected = predecessor.recovery_anchor().await?;
        drop(predecessor);
        store.close().await;
        let retained_verifier: Arc<dyn ProductionAuthorityVerifier> = if lease_generation == 1 {
            retained_verifier
        } else {
            Arc::new(RegisteredFixtureVerifier {
                inner: retained_verifier,
                authority: lease.clone(),
                lease_generation,
                spawn_generation: config.identity().spawn_generation,
            })
        };
        let writer = Arc::new(
            AgentdProductionWriterHost::open_with_recovery(
                config,
                CognitiveRecoveryRequirement::ExactCurrentCut(&expected),
                lease,
                retained_verifier,
                "a6-runtime-recovery-writer",
                lease_generation,
            )
            .await?,
        );
        ensure!(writer.writer().recovery_anchor().await? == expected);
        let url = format!(
            "sqlite://{}",
            fleet.directory.path().join("compaction.db").display()
        );
        let (root_key, manifest) = fixture_manifest(now)?;
        let compaction = Arc::new(
            AgentdCompactionCheckpointHostV1::open(
                Arc::clone(&writer),
                &url,
                root_key,
                &[manifest],
                "a6-runtime-recovery-owner",
                /*lease_epoch*/ 1,
                now + 120,
                now,
            )
            .await?,
        );
        #[cfg(unix)]
        let pool = SqliteConfig::open_durable_evidence_url(&url).await?;
        let config = fleet
            .take_config()?
            .with_production_writer_host(Arc::clone(&writer))?;
        fleet.config = Some(config);
        Ok(Self {
            fleet,
            writer,
            compaction,
            clock: Arc::new(FixtureClock(AtomicU64::new(now * 1_000))),
            live,
            #[cfg(unix)]
            pool,
            #[cfg(unix)]
            now,
        })
    }

    #[cfg(unix)]
    pub(super) async fn seed_legacy_reserved_metadata(&mut self, count: u32) -> Result<()> {
        // Build a separate pre-journal database, then run the real product
        // opener's one-time classification. An admission inserted after the
        // journal is installed would be missing its required registration.
        // These twelve objects are the unchanged original owner/admission
        // schema, including its immutable-history triggers. No new journal or
        // transaction authorization trigger is copied or disabled.
        let definitions: Vec<String> = sqlx::query_scalar(
            "SELECT sql FROM sqlite_schema WHERE name IN (
               'compaction_owner_fence_v2', 'compaction_manifest_log_v2',
               'active_compaction_manifest_v2', 'compaction_nonce_reservations_v2',
               'compaction_publication_admissions_v2', 'compaction_admission_checkpoint_v2',
               'compaction_manifest_log_v2_no_update', 'compaction_manifest_log_v2_no_delete',
               'compaction_nonce_reservations_v2_no_update', 'compaction_nonce_reservations_v2_no_delete',
               'compaction_admission_identity_v2', 'compaction_admission_v2_no_delete')
             ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END, name",
        )
        .fetch_all(&self.pool)
        .await?;
        ensure!(definitions.len() == 12);
        let database = self.fleet.directory.path().join("legacy_compaction.db");
        ensure!(!database.try_exists()?);
        let url = format!("sqlite://{}", database.display());
        let pool = SqliteConfig::open_durable_evidence_url(&url).await?;
        let mut connection = pool.acquire().await?;
        sqlx::query("ATTACH DATABASE ? AS original_owner")
            .bind(format!(
                "file:{}?mode=ro",
                self.fleet.directory.path().join("compaction.db").display()
            ))
            .execute(&mut *connection)
            .await?;
        let mut transaction = connection.begin_with("BEGIN IMMEDIATE").await?;
        sqlx::raw_sql(LEGACY_RECOVERY_FENCE_SCHEMA)
            .execute(&mut *transaction)
            .await?;
        let recreated: Vec<String> = sqlx::query_scalar(
            "SELECT sql FROM sqlite_schema WHERE name IN (
               'compaction_owner_fence_v2', 'compaction_manifest_log_v2',
               'active_compaction_manifest_v2', 'compaction_nonce_reservations_v2',
               'compaction_publication_admissions_v2', 'compaction_admission_checkpoint_v2',
               'compaction_manifest_log_v2_no_update', 'compaction_manifest_log_v2_no_delete',
               'compaction_nonce_reservations_v2_no_update', 'compaction_nonce_reservations_v2_no_delete',
               'compaction_admission_identity_v2', 'compaction_admission_v2_no_delete')
             ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END, name",
        )
        .fetch_all(&mut *transaction)
        .await?;
        ensure!(recreated == definitions);
        // Preserve every original owner and signed-manifest column. The source
        // was created by the actual root-authenticated product opener above.
        sqlx::raw_sql(
            "INSERT INTO compaction_owner_fence_v2 SELECT * FROM original_owner.compaction_owner_fence_v2;
             INSERT INTO compaction_manifest_log_v2 SELECT * FROM original_owner.compaction_manifest_log_v2;
             INSERT INTO active_compaction_manifest_v2 SELECT * FROM original_owner.active_compaction_manifest_v2;",
        )
        .execute(&mut *transaction)
        .await?;
        // Ordinary admission-before-artifact crash images: no publication or
        // signed candidate is invented, and the original row shape is retained.
        for index in 0..count {
            let key = format!("runtime:reserved:{index}");
            let digest = Digest32::of_bytes(key.as_bytes()).to_string();
            let inserted = sqlx::query(
                "INSERT INTO compaction_publication_admissions_v2
                 (owner_id, idempotency_key, request_digest, archive_digest,
                  checkpoint_digest, root_key_digest, manifest_digest, publication_digest,
                  state, retain_source_until_unix_seconds, reserved_at_unix_seconds,
                  committed_at_unix_seconds, released_at_unix_seconds)
                 SELECT f.owner_id, ?, ?, ?, ?, f.root_key_digest, m.manifest_digest, NULL,
                        'reserved', ?, ?, NULL, NULL
                 FROM compaction_owner_fence_v2 AS f
                 JOIN active_compaction_manifest_v2 AS m ON m.owner_id = f.owner_id
                 WHERE f.owner_id = ?",
            )
            .bind(&key)
            .bind(&digest)
            .bind(&digest)
            .bind(&digest)
            .bind(i64::try_from(self.now + 300)?)
            .bind(i64::try_from(self.now)?)
            .bind(OWNER)
            .execute(&mut *transaction)
            .await?;
            ensure!(inserted.rows_affected() == 1);
        }
        transaction.commit().await?;
        sqlx::query("DETACH DATABASE original_owner")
            .execute(&mut *connection)
            .await?;
        drop(connection);
        let journal_objects: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM sqlite_schema WHERE name GLOB 'compaction_mutation_*'
             OR name GLOB 'compaction_publication_mutation*'",
        )
        .fetch_one(&pool)
        .await?;
        ensure!(journal_objects == 0);
        let (root_key, manifest) = fixture_manifest(self.now)?;
        let compaction = Arc::new(
            AgentdCompactionCheckpointHostV1::open(
                Arc::clone(&self.writer),
                &url,
                root_key,
                &[manifest],
                "a6-runtime-recovery-owner",
                /*lease_epoch*/ 1,
                self.now + 120,
                self.now,
            )
            .await?,
        );
        let classified: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM compaction_mutation_keys_v4 WHERE owner_id = ?
             AND origin_version = 2 AND management = 'legacy'
             AND legacy_terminal_at_unix_seconds IS NULL
             AND journal_owner_id IS NULL AND journal_operation_id IS NULL",
        )
        .bind(OWNER)
        .fetch_one(&pool)
        .await?;
        ensure!(classified == i64::from(count));
        self.compaction = compaction;
        let previous_pool = std::mem::replace(&mut self.pool, pool);
        previous_pool.close().await;
        Ok(())
    }

    #[cfg(unix)]
    pub(super) async fn cursor(&self) -> Result<Option<(i64, i64, i64)>> {
        Ok(sqlx::query_as(
            "SELECT round, last_sequence, high_sequence
             FROM compaction_admission_scan_v4 WHERE owner_id = ?",
        )
        .bind(OWNER)
        .fetch_optional(&self.pool)
        .await?)
    }
}
