//! Explicit process owner composition. It opens existing owners and accepts
//! only existing root-signed learning identities and a live Memory Replay grant.
//! No key, grant, empty learning ledger or artifact service is created here.

use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::workspace_binding_digest;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::NativeCaptureTrustWireV1;
use crate::authbus_trust::read_private_owner_file;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use crate::shared_terminal_runtime::NativeTerminalCaptureOwnerV1;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Descriptor {
    schema: String,
    agent_id: AgentId,
    spawn_generation: u64,
    source_owner: AgentId,
    policy_id: String,
    parameter_scope: String,
    ledger_path: PathBuf,
    witness_path: PathBuf,
    ledger_binding: String,
    max_records: usize,
    trust: NativeCaptureTrustWireV1,
}

pub struct NativeCaptureProcessBootstrapV1 {
    pub(crate) identity: AgentdIdentity,
    pub(crate) owner_binding: Digest32,
    pub(crate) ledger_binding: Digest32,
    pub(crate) policy_id: Sha256Digest,
    pub(crate) capture: NativeTerminalCaptureOwnerV1,
    pub(crate) learning: Arc<IntuitionPolicyLearningSink>,
    pub(crate) observers: BTreeMap<StableId, TrustedLearningSignerV1>,
    pub(crate) trust_valid_until_ms: u64,
}

impl NativeCaptureProcessBootstrapV1 {
    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if self.identity != *identity {
            return Err(invalid("capture process identity/generation"));
        }
        Ok(())
    }
}

#[cfg(unix)]
pub async fn load_native_capture_process_bootstrap_v1(
    path: &Path,
    expected_digest: Digest32,
    identity: &AgentdIdentity,
) -> Result<NativeCaptureProcessBootstrapV1, AgentdError> {
    use std::os::unix::fs::MetadataExt;
    let bytes = read_private_owner_file(path, identity, 131_072)?;
    if expected_digest.is_zero() || Digest32::of_bytes(&bytes) != expected_digest {
        return Err(invalid("capture descriptor digest"));
    }
    let value: Descriptor = serde_json::from_slice(&bytes)?;
    if value.schema != "hepta.agentd.native-capture-process.v1"
        || value.agent_id != identity.agent_id
        || value.spawn_generation != identity.spawn_generation
        || !(1..=8192).contains(&value.max_records)
    {
        return Err(invalid("capture descriptor identity or bounds"));
    }
    let now = SharedTerminalClockV1::NativeMilliseconds
        .now()
        .map_err(|e| invalid(&e.to_string()))?;
    let activated =
        activate_learning_trust(&value.trust.root, value.trust.signed.clone(), None, now)
            .map_err(|e| invalid(&e.to_string()))?;
    // Activation validates the root-signed distribution, but the original
    // verifier alone does not retain its delivery lease. Every process
    // preparation is additionally bounded by this fixed startup lease.
    let trust_valid_until_ms = configured_trust_deadline_ms(&value.trust);
    let observers = value
        .trust
        .signed
        .distribution
        .trust
        .signers
        .into_iter()
        .filter(|signer| signer.roles.contains(&LearningEvidenceRoleV1::Observer))
        .map(|signer| (signer.principal.principal_id.clone(), signer))
        .collect::<BTreeMap<_, _>>();
    if observers.is_empty() {
        return Err(invalid("capture descriptor has no admitted Observer"));
    }
    let registry = FleetRegistry::open_existing(
        HeptaFleetRoot::parse(identity.fleet_root.clone()).map_err(|e| invalid(&e.to_string()))?,
    )?;
    let snapshot = registry.load()?;
    let source = snapshot
        .agent(&value.source_owner)
        .ok_or_else(|| invalid("unknown capture source owner"))?;
    let store = CognitiveStore::open_existing_read_only(&source.layout)
        .await
        .map_err(|e| invalid(&e.to_string()))?;
    let replay = AgentdSharedReplayHostV1::new(
        Arc::new(store),
        FederationConsumerAccess::new(
            identity.agent_id.clone(),
            workspace_binding_digest(&identity.workspace),
        ),
        value.parameter_scope,
        identity.agent_id.clone(),
    )
    .map_err(|e| invalid(&e.to_string()))?;
    let policy_id =
        Sha256Digest::parse(value.policy_id).map_err(|_| invalid("capture source policy"))?;
    replay
        .read_source(&policy_id)
        .await
        .map_err(|e| invalid(&e.to_string()))?;
    let ledger_binding = value
        .ledger_binding
        .parse()
        .map_err(|_| invalid("capture ledger binding"))?;
    let ledger_file = existing_owner_file(&value.ledger_path, identity)?;
    let witness_file = existing_owner_file(&value.witness_path, identity)?;
    let ledger_meta = ledger_file.metadata()?;
    let witness_meta = witness_file.metadata()?;
    if (ledger_meta.dev(), ledger_meta.ino()) == (witness_meta.dev(), witness_meta.ino()) {
        return Err(invalid(
            "capture ledger and witness must be independent files",
        ));
    }
    let witness = LedgerWitnessStore::recover(witness_file, ledger_binding)
        .map_err(|e| invalid(&e.to_string()))?;
    let anchor = witness
        .frontier()
        .map_err(|e| invalid(&e.to_string()))?
        .anchor;
    if anchor.sequence == 0 {
        return Err(invalid(
            "capture requires existing acknowledged learning history",
        ));
    }
    let ledger = DurableLedger::recover(
        ledger_file,
        ledger_binding,
        value.max_records,
        LedgerRecovery::Acknowledged(anchor),
    )
    .map_err(|e| invalid(&e.to_string()))?;
    let ledger_directory = File::open(
        value
            .ledger_path
            .parent()
            .ok_or_else(|| invalid("ledger directory"))?,
    )?;
    let witness_directory = File::open(
        value
            .witness_path
            .parent()
            .ok_or_else(|| invalid("witness directory"))?,
    )?;
    let writer = LedgerWriter::from_durable(
        ledger,
        witness,
        activated,
        &ledger_directory,
        &witness_directory,
    )
    .map_err(|e| invalid(&e.to_string()))?;
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    Ok(NativeCaptureProcessBootstrapV1 {
        identity: identity.clone(),
        owner_binding: expected_digest,
        ledger_binding,
        policy_id,
        capture: NativeTerminalCaptureOwnerV1::new(replay, Arc::clone(&learning), Arc::new(())),
        learning,
        observers,
        trust_valid_until_ms,
    })
}

#[cfg(unix)]
fn existing_owner_file(path: &Path, identity: &AgentdIdentity) -> Result<File, AgentdError> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(invalid(
            "capture storage must use an existing canonical path",
        ));
    }
    let owner = std::fs::metadata(&identity.home_root)?.uid();
    let before = std::fs::symlink_metadata(path)?;
    let parent = std::fs::metadata(path.parent().ok_or_else(|| invalid("storage directory"))?)?;
    if !before.is_file()
        || before.len() == 0
        || before.nlink() != 1
        || before.uid() != owner
        || before.mode() & 0o077 != 0
        || !parent.is_dir()
        || parent.uid() != owner
        || parent.mode() & 0o077 != 0
    {
        return Err(invalid(
            "capture storage must be existing private owner files",
        ));
    }
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32)
        .open(path)?;
    let opened = file.metadata()?;
    if (before.dev(), before.ino()) != (opened.dev(), opened.ino()) {
        return Err(invalid("capture storage changed while opening"));
    }
    Ok(file)
}

#[cfg(not(unix))]
pub async fn load_native_capture_process_bootstrap_v1(
    _path: &Path,
    _expected_digest: Digest32,
    _identity: &AgentdIdentity,
) -> Result<NativeCaptureProcessBootstrapV1, AgentdError> {
    Err(invalid("native capture process requires Unix"))
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(message.to_owned())
}

pub(crate) fn configured_trust_deadline_ms(trust: &NativeCaptureTrustWireV1) -> u64 {
    trust
        .root
        .expires_at
        .min(trust.signed.expires_at)
        .min(trust.root.revoked_at.unwrap_or(u64::MAX))
}
