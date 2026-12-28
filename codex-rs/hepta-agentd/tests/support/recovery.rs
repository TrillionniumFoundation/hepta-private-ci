//! Test-only custody for explicitly prepared evidence images. Registration stages
//! the initial checkpoint; ordinary restart never refreshes it. A test may renew
//! authority only at an explicit stopped checkpoint after observed business work.

use std::path::Path;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use super::recovery_api::EvidenceRecoveryFrontierV4;
use super::recovery_api::EvidenceRecoveryImageMode;
use super::recovery_api::PreparedEvidenceRecoveryImage;
use super::recovery_api::evidence_recovery_frontier_v4_signing_bytes;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::pq_auth::ML_DSA_65_SIGNATURE_BYTES;
use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
use codex_hepta_contracts::pq_auth::ml_dsa_65_key_id_from_spki;
use serde_json::json;
#[cfg(unix)]
use std::fs::OpenOptions;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
#[cfg(unix)]
use std::process::Command;

/// Real standalone product preparation for the process fixtures.
#[cfg(unix)]
#[allow(dead_code)]
pub(crate) fn stage_initial(
    root: &Path,
    fleet_root: &Path,
    agent_id: &AgentId,
    expected_generation: u64,
) -> Result<(PathBuf, PathBuf)> {
    let output = Command::new(codex_utils_cargo_bin::cargo_bin("codex-hepta-agentd")?)
        .arg("--prepare-evidence-recovery-image")
        .arg("initialize")
        .arg("--fleet-root")
        .arg(fleet_root)
        .arg("--agent-id")
        .arg(agent_id.as_str())
        .arg("--generation")
        .arg(expected_generation.to_string())
        .output()?;
    ensure!(
        output.status.success(),
        "real image preparation failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    stage_prepared(
        root,
        agent_id,
        expected_generation,
        serde_json::from_slice(&output.stdout)?,
    )
}

/// In-process library fixtures use the identical production owner. A dedicated
/// thread avoids entering a nested Tokio runtime from an existing async test.
#[allow(dead_code)]
pub(crate) fn stage_initial_with_owner(
    root: PathBuf,
    fleet_root: PathBuf,
    agent_id: AgentId,
    expected_generation: u64,
) -> Result<(PathBuf, PathBuf)> {
    std::thread::spawn(move || -> Result<_> {
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()?;
        let prepared = runtime.block_on(super::recovery_api::prepare_evidence_recovery_image(
            &fleet_root,
            &agent_id,
            expected_generation,
            EvidenceRecoveryImageMode::Initialize,
        ))?;
        stage_prepared(&root, &agent_id, expected_generation, prepared)
    })
    .join()
    .map_err(|_| anyhow::anyhow!("actual fixture image preparation panicked"))?
}

fn stage_prepared(
    root: &Path,
    agent_id: &AgentId,
    expected_generation: u64,
    prepared: PreparedEvidenceRecoveryImage,
) -> Result<(PathBuf, PathBuf)> {
    #[cfg(unix)]
    use std::os::unix::fs::DirBuilderExt;
    let directory = root.join("recovery").join(agent_id.as_str());
    #[cfg(unix)]
    std::fs::DirBuilder::new()
        .recursive(true)
        .mode(0o700)
        .create(&directory)?;
    #[cfg(windows)]
    let recovery_directory = {
        let _parent = codex_utils_path::open_private_state_directory(&root.join("recovery"))?;
        codex_utils_path::open_private_state_directory(&directory)?
    };
    let (frontier_file, trust_file) = existing_files(root, agent_id);
    ensure!(
        !frontier_file.exists() && !trust_file.exists(),
        "fixture recovery is already staged"
    );
    ensure!(
        prepared.schema_version == 1
            && prepared.agent_id == *agent_id
            && prepared.registry_generation == expected_generation
            && prepared.mode == EvidenceRecoveryImageMode::Initialize
            && prepared.bound_store_id.is_none(),
        "unsigned image facts do not identify the new registered owner"
    );
    let snapshot = prepared.snapshot;
    let seed = [62; 32].into();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key = PqNativeSigningKey::from_owned_seed(seed, ml_dsa_65_key_id_from_spki(&spki)?)?;
    let mut frontier = EvidenceRecoveryFrontierV4 {
        schema_version: 4,
        authentication_profile: "ml_dsa65_v2".into(),
        store_id: format!("store:fixture:{agent_id}"),
        frontier_generation: 1,
        snapshot,
        source_commit: "e".repeat(/*n*/ 40),
        source_tree: "f".repeat(/*n*/ 40),
        created_at_unix_ms: u64::try_from(
            SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis(),
        )?,
        signer_principal_id: "issuer:fixture-recovery".into(),
        signer_key_epoch: 1,
        signer_public_key_id_hex: hex(&key.public_key_id()),
        signature_hex: "00".repeat(ML_DSA_65_SIGNATURE_BYTES),
    };
    frontier.signature_hex =
        hex(&key.sign_exact_message(&evidence_recovery_frontier_v4_signing_bytes(&frontier)?)?);
    for (path, value) in [
        (&frontier_file, serde_json::to_value(&frontier)?),
        (
            &trust_file,
            json!({
                "schemaVersion": 2, "authenticationProfile": "ml_dsa65_v2",
                "storeId": frontier.store_id, "minimumFrontierGeneration": 1,
                "signerPrincipalId": frontier.signer_principal_id, "signerKeyEpoch": 1,
                "publicSpkiHex": hex(key.public_spki()), "publicKeyIdHex": hex(&key.public_key_id()),
                "revoked": false
            }),
        ),
    ] {
        #[cfg(unix)]
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(path)?;
        #[cfg(windows)]
        let mut file = {
            let name = path
                .file_name()
                .and_then(std::ffi::OsStr::to_str)
                .ok_or_else(|| anyhow::anyhow!("recovery fixture file needs a UTF-8 leaf"))?;
            codex_utils_path::create_new_private_state_child(&recovery_directory, name)?
        };
        file.write_all(&serde_json::to_vec(&value)?)?;
        file.sync_all()?;
    }
    Ok((frontier_file, trust_file))
}

/// Renew only after the test has observed legitimate business advancement and
/// stopped admission for this exact owner. Ordinary restart never calls this.
#[cfg(unix)]
#[allow(dead_code)]
pub(crate) fn checkpoint_stopped(
    root: &Path,
    fleet_root: &Path,
    agent_id: &AgentId,
    expected_generation: u64,
) -> Result<()> {
    let (frontier_file, trust_file) = existing_files(root, agent_id);
    let previous_frontier_bytes = std::fs::read(&frontier_file)?;
    let previous_trust_bytes = std::fs::read(&trust_file)?;
    let previous: EvidenceRecoveryFrontierV4 = serde_json::from_slice(&previous_frontier_bytes)?;
    let mut trust: serde_json::Value = serde_json::from_slice(&previous_trust_bytes)?;

    let seed = [62; 32].into();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key = PqNativeSigningKey::from_owned_seed(seed, ml_dsa_65_key_id_from_spki(&spki)?)?;
    ensure!(
        previous.store_id == format!("store:fixture:{agent_id}")
            && previous.signer_principal_id == "issuer:fixture-recovery"
            && previous.signer_key_epoch == 1
            && previous.signer_public_key_id_hex == hex(&key.public_key_id())
            && trust
                == json!({
                    "schemaVersion": 2, "authenticationProfile": "ml_dsa65_v2",
                    "storeId": previous.store_id,
                    "minimumFrontierGeneration": previous.frontier_generation,
                    "signerPrincipalId": previous.signer_principal_id, "signerKeyEpoch": 1,
                    "publicSpkiHex": hex(key.public_spki()),
                    "publicKeyIdHex": hex(&key.public_key_id()), "revoked": false
                }),
        "stopped checkpoint does not retain the fixture authority and exact floor"
    );
    let signing_bytes = evidence_recovery_frontier_v4_signing_bytes(&previous)?;
    let signature = (0..ML_DSA_65_SIGNATURE_BYTES)
        .map(|index| {
            u8::from_str_radix(
                &previous.signature_hex[index * 2..index * 2 + 2],
                /*radix*/ 16,
            )
        })
        .collect::<std::result::Result<Vec<_>, _>>()?;
    codex_hepta_contracts::pq_auth::PqNativeVerifier::from_pinned_spki(
        key.public_spki(),
        key.public_key_id(),
    )?
    .verify_exact_message(&signing_bytes, &signature)?;

    // This is the same product maintenance entry used by an offline operator.
    // It holds the original writer lock through the same pool's close and
    // returns unsigned facts only after checking the stopped Registry again.
    let output = Command::new(codex_utils_cargo_bin::cargo_bin("codex-hepta-agentd")?)
        .arg("--prepare-evidence-recovery-image")
        .arg("migrate")
        .arg("--fleet-root")
        .arg(fleet_root)
        .arg("--agent-id")
        .arg(agent_id.as_str())
        .arg("--generation")
        .arg(expected_generation.to_string())
        .output()?;
    ensure!(
        output.status.success(),
        "stopped image preparation failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let prepared: PreparedEvidenceRecoveryImage = serde_json::from_slice(&output.stdout)?;
    ensure!(
        prepared.schema_version == 1
            && prepared.agent_id == *agent_id
            && prepared.registry_generation == expected_generation
            && prepared.mode == EvidenceRecoveryImageMode::Migrate
            && prepared.bound_store_id.as_deref() == Some(previous.store_id.as_str()),
        "stopped preparation did not preserve the admitted owner and store"
    );
    ensure!(
        prepared.snapshot.database_lineage == previous.snapshot.database_lineage
            && prepared.snapshot.migration_set_sha256 == previous.snapshot.migration_set_sha256
            && prepared.snapshot.qualification_max_seq >= previous.snapshot.qualification_max_seq
            && prepared.snapshot.provider_effect_rows >= previous.snapshot.provider_effect_rows
            && prepared.snapshot.provider_invocation_rows
                >= previous.snapshot.provider_invocation_rows,
        "stopped fixture checkpoint regressed its retained image facts"
    );
    let generation = previous
        .frontier_generation
        .checked_add(/*rhs*/ 1)
        .ok_or_else(|| anyhow::anyhow!("fixture recovery generation exhausted"))?;
    let created_at_unix_ms =
        u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    ensure!(
        created_at_unix_ms >= previous.created_at_unix_ms,
        "fixture recovery clock regressed"
    );
    let mut frontier = previous;
    frontier.frontier_generation = generation;
    frontier.created_at_unix_ms = created_at_unix_ms;
    frontier.snapshot = prepared.snapshot;
    frontier.signature_hex =
        hex(&key.sign_exact_message(&evidence_recovery_frontier_v4_signing_bytes(&frontier)?)?);
    trust["minimumFrontierGeneration"] = json!(generation);
    let next_frontier_bytes = serde_json::to_vec(&frontier)?;
    let next_trust_bytes = serde_json::to_vec(&trust)?;
    let next_frontier_file = frontier_file.with_extension(format!("pending-{generation}"));
    let next_trust_file = trust_file.with_extension(format!("pending-{generation}"));
    for (path, bytes) in [
        (&next_frontier_file, &next_frontier_bytes),
        (&next_trust_file, &next_trust_bytes),
    ] {
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(path)?;
        file.write_all(bytes)?;
        file.sync_all()?;
    }
    ensure!(
        std::fs::read(&frontier_file)? == previous_frontier_bytes
            && std::fs::read(&trust_file)? == previous_trust_bytes,
        "fixture recovery authority changed during stopped preparation"
    );
    let directory = std::fs::File::open(
        frontier_file
            .parent()
            .ok_or_else(|| anyhow::anyhow!("checkpoint parent missing"))?,
    )?;
    // Publish the higher floor first: an interrupted two-file replacement must
    // reject the old checkpoint, never temporarily authorize an older image.
    std::fs::rename(next_trust_file, &trust_file)?;
    directory.sync_all()?;
    std::fs::rename(next_frontier_file, &frontier_file)?;
    directory.sync_all()?;
    ensure!(
        std::fs::read(&frontier_file)? == next_frontier_bytes
            && std::fs::read(&trust_file)? == next_trust_bytes,
        "stopped checkpoint publication changed before return"
    );
    Ok(())
}

/// Return the retained fixture paths without preparing or re-signing the image.
/// Ordinary restart validates the last explicitly approved V4 checkpoint.
pub(crate) fn existing_files(root: &Path, agent_id: &AgentId) -> (PathBuf, PathBuf) {
    let directory = root.join("recovery").join(agent_id.as_str());
    (
        directory.join("frontier.json"),
        directory.join("trust.json"),
    )
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}
