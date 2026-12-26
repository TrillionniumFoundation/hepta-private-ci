//! External supervisor fixture. The signing key and retained frontier stay in
//! this process; the production Agentd receives only a signed descriptor.

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_agentd::ProductionWriterBootstrapV1;
use codex_hepta_agentd::ProductionWriterRecoverySnapshotV1;
use codex_hepta_agentd::SignedProductionWriterBootstrapV1;
use codex_hepta_agentd::production_writer_bootstrap_payload_v1;
use codex_hepta_cognitive_store::CognitiveRecoveryAnchor;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde::Serialize;

use super::super::support::fleet::AgentFixture;
use super::super::support::fleet::FleetHarness;

const SIGNER: &str = "production-e2e.external-supervisor";
const LEASE_SECONDS: u64 = 20;

/// The independent controller retains lease identity/sequence and the complete
/// state cut in one durable CAS. A recovery candidate is never a cursor source.
#[derive(Clone, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct RetainedProductionFrontier {
    cut: CognitiveRecoveryAnchor,
    lease_id: String,
    lease_generation: u64,
}

pub(super) struct ExternalProductionSupervisor {
    _root: tempfile::TempDir,
    descriptor: PathBuf,
    key: SigningKey,
    owner_id: String,
    frontier: FileAuthorityFrontierStoreV1<RetainedProductionFrontier>,
    current: Option<ProductionWriterBootstrapV1>,
}

impl ExternalProductionSupervisor {
    pub(super) async fn initialize_new_owner(agent: &AgentFixture) -> Result<Self> {
        let cognitive_root = agent.layout.cognitive_root();
        ensure!(
            !cognitive_root.exists() || std::fs::read_dir(cognitive_root)?.next().is_none(),
            "external genesis requires a genuinely new empty cognitive scope"
        );
        // Provision only the empty schema, never memory or a production lease.
        // close(self).await waits for SQLite workers and releases every opener
        // before the daemon enters the existing exclusive recovery path.
        let store = DurableCognitiveStore::open(&agent.layout).await?;
        let initial_cut = store.recovery_anchor().await?;
        store.close().await;
        let root = tempfile::Builder::new()
            .permissions(std::fs::Permissions::from_mode(0o700))
            .tempdir()
            .context("create private external authority directory")?;
        let directory = root.path().canonicalize()?;
        let owner_id = format!("agentd-production-cognitive:{}", agent.agent_id);
        let frontier = FileAuthorityFrontierStoreV1::create(
            File::open(&directory)?,
            owner_id.clone(),
            RetainedProductionFrontier {
                cut: initial_cut,
                lease_id: format!("agentd.cognitive.{}", agent.agent_id),
                lease_generation: 0,
            },
        )
        .context("create externally retained Cognitive recovery frontier")?;
        Ok(Self {
            _root: root,
            descriptor: directory.join("production-writer-bootstrap.json"),
            key: SigningKey::from_bytes(&[83; 32]),
            owner_id,
            frontier,
            current: None,
        })
    }

    pub(super) fn path(&self) -> &Path {
        &self.descriptor
    }

    pub(super) fn signer(&self) -> &str {
        SIGNER
    }

    pub(super) fn verifying_key_hex(&self) -> String {
        self.key
            .verifying_key()
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect()
    }

    pub(super) fn publish_next_spawn(
        &mut self,
        fleet: &FleetHarness,
        agent: &AgentFixture,
    ) -> Result<u64> {
        let now = now_seconds()?;
        if let Some(previous) = &self.current {
            ensure!(
                now >= previous.lease_expires_at_unix_seconds,
                "successor authority cannot bypass the predecessor's real lease expiry"
            );
        }
        let registry = fleet.registry.load()?;
        let record = registry
            .agent(&agent.agent_id)
            .context("registered agent missing")?;
        ensure!(
            record.lifecycle.lifecycle == AgentLifecycle::Stopped,
            "sign only the next spawn of an inactive stopped agent"
        );
        let generation = record
            .lifecycle
            .generation
            .checked_add(1)
            .context("spawn generation overflow")?;
        // This load is the independently retained frontier, not a new witness
        // computed from the interrupted candidate database.
        let retained = self.frontier.load(&self.owner_id)?;
        ensure!(
            retained.cut.owner_agent_id == agent.agent_id
                && retained.lease_id == format!("agentd.cognitive.{}", agent.agent_id),
            "retained frontier belongs to a different owner or lease"
        );
        if let Some(previous) = &self.current {
            ensure!(
                retained.lease_generation == previous.lease_generation
                    && retained.lease_id == previous.lease_id,
                "successor requires an independently retained cut from the previous lease"
            );
        } else {
            ensure!(
                retained.lease_generation == 0,
                "initial publication requires the externally provisioned genesis cursor"
            );
        }
        let lease_generation = retained
            .lease_generation
            .checked_add(1)
            .context("durable writer lease generation overflow")?;
        let claims = ProductionWriterBootstrapV1 {
            schema_version: 1,
            signer_id: SIGNER.to_string(),
            owner_agent_id: agent.agent_id.clone(),
            spawn_generation: generation,
            cognitive_root: agent.layout.cognitive_root().to_path_buf(),
            workspace: agent.workspace.clone(),
            lease_id: retained.lease_id,
            lease_generation,
            authority_epoch: 1,
            owner_epoch: generation,
            lease_expires_at_unix_seconds: now
                .checked_add(LEASE_SECONDS)
                .context("lease expiry overflow")?,
            opaque_token: format!("external-supervisor-fence:{}:{generation}", agent.agent_id)
                .into_bytes(),
            expected_cut: retained.cut,
            revoked: false,
        };
        let payload = production_writer_bootstrap_payload_v1(&claims)?;
        let signed = SignedProductionWriterBootstrapV1 {
            claims: claims.clone(),
            signature: self.key.sign(&payload).to_bytes().to_vec(),
        };
        let temporary = self.descriptor.with_extension("next");
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(&temporary)?;
        file.write_all(&serde_json::to_vec(&signed)?)?;
        file.sync_all()?;
        std::fs::rename(&temporary, &self.descriptor)?;
        File::open(self.descriptor.parent().context("descriptor parent")?)?.sync_all()?;
        self.current = Some(claims);
        Ok(generation)
    }

    pub(super) fn verify_snapshot(
        &self,
        snapshot: &ProductionWriterRecoverySnapshotV1,
    ) -> Result<()> {
        let claims = self
            .current
            .as_ref()
            .context("supervisor has not issued a grant")?;
        ensure!(
            snapshot.owner_agent_id == claims.owner_agent_id
                && snapshot.spawn_generation == claims.spawn_generation
                && snapshot.lease_id == claims.lease_id
                && snapshot.lease_generation == claims.lease_generation
                && snapshot.authority_epoch == claims.authority_epoch
                && snapshot.owner_epoch == claims.owner_epoch
                && snapshot.lease_expires_at_unix_seconds == claims.lease_expires_at_unix_seconds
                && snapshot.authority_grant_digest
                    == Sha256Digest::for_bytes(&production_writer_bootstrap_payload_v1(claims)?),
            "physical Agentd snapshot did not bind the externally signed owner and lease"
        );
        ensure!(
            snapshot.profile == claims.expected_cut.profile
                && snapshot.schema_digest == claims.expected_cut.schema_digest
                && snapshot.database_path.is_absolute()
                && snapshot.database_path.parent() == Some(claims.cognitive_root.as_path()),
            "snapshot omitted the verified owner path or recovery schema"
        );
        Ok(())
    }

    pub(super) fn retain_accepted_cut(
        &self,
        snapshot: &ProductionWriterRecoverySnapshotV1,
    ) -> Result<()> {
        self.verify_snapshot(snapshot)?;
        let retained = RetainedProductionFrontier {
            cut: CognitiveRecoveryAnchor {
                profile: snapshot.profile.clone(),
                owner_agent_id: snapshot.owner_agent_id.clone(),
                schema_digest: snapshot.schema_digest.clone(),
                state_digest: snapshot.state_digest.clone(),
            },
            lease_id: snapshot.lease_id.clone(),
            lease_generation: snapshot.lease_generation,
        };
        let previous = self.frontier.load(&self.owner_id)?;
        ensure!(
            previous.cut.owner_agent_id == retained.cut.owner_agent_id
                && previous.lease_id == retained.lease_id
                && (previous.lease_generation == retained.lease_generation
                    || previous.lease_generation.checked_add(1) == Some(retained.lease_generation)),
            "retained cut cannot change owner/lease or skip or regress its durable sequence"
        );
        self.frontier
            .compare_and_set(&self.owner_id, &previous, &retained)?;
        ensure!(
            self.frontier.load(&self.owner_id)? == retained,
            "external frontier failed to acknowledge the complete exact cut and lease cursor"
        );
        eprintln!(
            "{}",
            serde_json::json!({
                "evidence": "production_cognitive_external_cut_retained",
                "spawn_generation": snapshot.spawn_generation,
                "lease_generation": snapshot.lease_generation,
                "lease_id": snapshot.lease_id,
                "state_digest": snapshot.state_digest,
                "grant_digest": snapshot.authority_grant_digest,
                "lease_expires_at_unix_seconds": snapshot.lease_expires_at_unix_seconds,
                "lease_released": false,
            })
        );
        Ok(())
    }

    pub(super) async fn wait_for_natural_expiry(&self) -> Result<()> {
        let expiry = self
            .current
            .as_ref()
            .context("supervisor has not issued a grant")?
            .lease_expires_at_unix_seconds;
        let deadline = Instant::now() + Duration::from_secs(LEASE_SECONDS + 2);
        while now_seconds()? < expiry {
            ensure!(
                Instant::now() < deadline,
                "real authority expiry did not arrive within the existing test budget"
            );
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
        Ok(())
    }
}

fn now_seconds() -> Result<u64> {
    Ok(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())
}
