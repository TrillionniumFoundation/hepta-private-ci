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
use sqlx::SqlitePool;

use super::AgentdConfig;
use crate::AgentdProductionWriterHost;
use crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1;

pub(super) const OWNER: &str = "00000000-0000-4000-8000-00000000c069";
pub(super) const REVOKED: &str = "metadata recovery fixture authority revoked";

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
        let directory = tempfile::Builder::new().prefix("a6r").tempdir_in("/tmp")?;
        #[cfg(not(unix))]
        let directory = tempfile::Builder::new().prefix("a6r").tempdir()?;
        let root = directory.path().canonicalize()?;
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet_root.clone())?;
        let workspace = root.join("workspace");
        fs::create_dir(&workspace)?;
        let owner = AgentId::parse(OWNER)?;
        let binding = WorkspaceBinding::new(&workspace, &fleet_root)?;
        let record = registry.register(AgentManifest::new(
            owner.clone(),
            binding,
            ResourceBudget::local_default(),
        )?)?;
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
    #[cfg(unix)]
    pub(super) live: Arc<AtomicBool>,
    #[cfg(unix)]
    pub(super) pool: SqlitePool,
    #[cfg(unix)]
    pub(super) now: u64,
}

impl RuntimeFixture {
    pub(super) async fn new() -> Result<Self> {
        let mut fleet = FleetFixture::new()?;
        let now = now_seconds()?;
        let live = Arc::new(AtomicBool::new(true));
        let retained_verifier = verifier(Arc::clone(&live));
        let config = fleet.config()?;
        let lease = authority(config.identity().agent_id.clone(), now)?;
        let store = DurableCognitiveStore::open(&config.identity().layout).await?;
        let predecessor = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            lease.clone(),
            Arc::clone(&retained_verifier),
            "a6-runtime-recovery-writer",
            /*generation*/ 1,
        )
        .await?;
        let expected = predecessor.recovery_anchor().await?;
        drop(predecessor);
        store.close().await;
        let writer = Arc::new(
            AgentdProductionWriterHost::open_with_recovery(
                config,
                CognitiveRecoveryRequirement::ExactCurrentCut(&expected),
                lease,
                retained_verifier,
                "a6-runtime-recovery-writer",
                /*lease_generation*/ 1,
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
            #[cfg(unix)]
            live,
            #[cfg(unix)]
            pool,
            #[cfg(unix)]
            now,
        })
    }

    #[cfg(unix)]
    pub(super) async fn seed_reserved_metadata(&self, count: u32) -> Result<()> {
        // Model ordinary admission-before-artifact crash images in an isolated
        // real schema. No publication or signed candidate is invented here.
        let mut transaction = self.pool.begin().await?;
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
