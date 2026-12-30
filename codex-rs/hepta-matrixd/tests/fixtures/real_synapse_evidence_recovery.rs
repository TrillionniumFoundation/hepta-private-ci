//! Initial fixture custody for the real paired-release test.
//!
//! The production maintenance owner prepares each registered stopped image.
//! This fixture supplies its own retained authority outside the Fleet/home/run
//! and workspace roots. Neither ordinary restart nor this helper renews it.

use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::EvidenceRecoveryFrontierV4;
use codex_hepta_agentd::EvidenceRecoveryImageMode;
use codex_hepta_agentd::evidence_recovery_frontier_v4_signing_bytes;
use codex_hepta_agentd::preflight_evidence_recovery_paths;
use codex_hepta_agentd::prepare_evidence_recovery_image;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::pq_auth::ML_DSA_65_SIGNATURE_BYTES;
use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
use codex_hepta_contracts::pq_auth::ml_dsa_65_key_id_from_spki;
use codex_hepta_fleet::AgentLifecycle;
use serde_json::json;

use super::AgentFixture;
use super::FleetHarness;

pub(super) struct RetainedRecovery {
    agent_id: AgentId,
    frontier_file: PathBuf,
    trust_file: PathBuf,
    frontier_bytes: Vec<u8>,
    trust_bytes: Vec<u8>,
}

impl RetainedRecovery {
    pub(super) fn paths(&self, agent_id: &AgentId) -> Result<(&Path, &Path)> {
        ensure!(
            self.agent_id == *agent_id,
            "recovery fixture selected another Agent"
        );
        ensure!(
            std::fs::read(&self.frontier_file)? == self.frontier_bytes
                && std::fs::read(&self.trust_file)? == self.trust_bytes,
            "retained fixture frontier or signer trust changed"
        );
        Ok((&self.frontier_file, &self.trust_file))
    }

    pub(super) fn arguments(&self, agent_id: &AgentId) -> Result<Vec<String>> {
        let (frontier, trust) = self.paths(agent_id)?;
        Ok(vec![
            "--evidence-recovery-frontier-file".to_owned(),
            frontier
                .to_str()
                .context("frontier path must be UTF-8")?
                .to_owned(),
            "--evidence-recovery-frontier-trust-file".to_owned(),
            trust
                .to_str()
                .context("frontier trust path must be UTF-8")?
                .to_owned(),
        ])
    }
}

pub(super) async fn stage_initial(
    root: &Path,
    fleet_root: &Path,
    agent_id: &AgentId,
    registry_generation: u64,
    source_commit: &str,
    source_tree: &str,
) -> Result<RetainedRecovery> {
    let prepared = prepare_evidence_recovery_image(
        fleet_root,
        agent_id,
        registry_generation,
        EvidenceRecoveryImageMode::Initialize,
    )
    .await?;
    ensure!(
        prepared.schema_version == 1
            && prepared.agent_id == *agent_id
            && prepared.registry_generation == registry_generation
            && prepared.mode == EvidenceRecoveryImageMode::Initialize
            && prepared.bound_store_id.is_none(),
        "initial image facts did not identify the stopped registered Agent"
    );
    let directory = root.join("evidence-recovery").join(agent_id.as_str());
    std::fs::DirBuilder::new()
        .recursive(true)
        .mode(0o700)
        .create(&directory)?;
    let frontier_file = directory.join("frontier.json");
    let trust_file = directory.join("trust.json");
    ensure!(
        !frontier_file.exists() && !trust_file.exists(),
        "recovery fixture was already initialized"
    );

    // A test-only authority, never supplied to either product child.
    let seed = [62; 32].into();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key = PqNativeSigningKey::from_owned_seed(seed, ml_dsa_65_key_id_from_spki(&spki)?)?;
    let mut frontier = EvidenceRecoveryFrontierV4 {
        schema_version: 4,
        authentication_profile: "ml_dsa65_v2".to_owned(),
        store_id: format!("store:real-synapse:{agent_id}"),
        frontier_generation: 1,
        snapshot: prepared.snapshot,
        source_commit: source_commit.to_owned(),
        source_tree: source_tree.to_owned(),
        created_at_unix_ms: u64::try_from(
            SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis(),
        )?,
        signer_principal_id: "issuer:real-synapse-recovery".to_owned(),
        signer_key_epoch: 1,
        signer_public_key_id_hex: hex(&key.public_key_id()),
        signature_hex: "00".repeat(ML_DSA_65_SIGNATURE_BYTES),
    };
    frontier.signature_hex =
        hex(&key.sign_exact_message(&evidence_recovery_frontier_v4_signing_bytes(&frontier)?)?);
    let frontier_bytes = serde_json::to_vec(&frontier)?;
    let trust_bytes = serde_json::to_vec(&json!({
        "schemaVersion": 2,
        "authenticationProfile": "ml_dsa65_v2",
        "storeId": frontier.store_id,
        "minimumFrontierGeneration": frontier.frontier_generation,
        "signerPrincipalId": frontier.signer_principal_id,
        "signerKeyEpoch": frontier.signer_key_epoch,
        "publicSpkiHex": hex(key.public_spki()),
        "publicKeyIdHex": hex(&key.public_key_id()),
        "revoked": false,
    }))?;
    for (path, bytes) in [
        (&frontier_file, &frontier_bytes),
        (&trust_file, &trust_bytes),
    ] {
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(path)?;
        file.write_all(bytes)?;
        file.sync_all()?;
    }
    std::fs::File::open(&directory)?.sync_all()?;
    let retained = RetainedRecovery {
        agent_id: agent_id.clone(),
        frontier_file,
        trust_file,
        frontier_bytes,
        trust_bytes,
    };
    retained.paths(agent_id)?;
    Ok(retained)
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

impl FleetHarness {
    pub(super) async fn stage_initial_evidence_recovery(
        &mut self,
        agent: &AgentFixture,
        source_commit: &str,
        source_tree: &str,
    ) -> Result<()> {
        ensure!(!self.started, "recovery image must precede product startup");
        ensure!(
            !self.evidence_recovery.contains_key(&agent.agent_id),
            "recovery fixture was already retained for this Agent"
        );
        let record = self.registry.load_agent(&agent.agent_id)?;
        ensure!(
            record.lifecycle.lifecycle == AgentLifecycle::Stopped
                && record.layout == agent.layout
                && record.manifest.workspace.as_path() == agent.workspace.as_path(),
            "initial recovery fixture requires the exact stopped registered Agent"
        );
        let retained = stage_initial(
            &self.root,
            self.fleet_root.as_path(),
            &agent.agent_id,
            record.lifecycle.generation,
            source_commit,
            source_tree,
        )
        .await?;
        let (frontier, trust) = retained.paths(&agent.agent_id)?;
        let identity = AgentdIdentity {
            agent_id: agent.agent_id.clone(),
            layout: agent.layout.clone(),
            spawn_generation: record.lifecycle.generation,
            fleet_root: self.fleet_root.as_path().to_owned(),
            workspace: agent.workspace.clone(),
            resources: record.manifest.resources,
            home_root: agent.layout.home_root().to_owned(),
            run_root: agent.layout.run_root().to_owned(),
            control_socket: agent.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: agent.layout.app_server_socket().to_path_buf(),
        };
        preflight_evidence_recovery_paths(&identity, frontier, trust).await?;
        self.evidence_recovery
            .insert(agent.agent_id.clone(), retained);
        Ok(())
    }
}
