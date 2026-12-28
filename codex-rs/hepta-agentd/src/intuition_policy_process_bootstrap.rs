//! Explicit reconstruction of the existing intuition policy and learning owners.
//!
//! The host pins the complete descriptor, policy semantics, signed distribution
//! and independent acknowledged frontier. This entry only reopens existing
//! files; it cannot bootstrap replacement history or issue learning authority.

use std::fs::File;
#[cfg(any(not(unix), test))]
use std::fs::OpenOptions;
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessFrontier;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use serde::Deserialize;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::IntuitionPolicyLearningSink;
use crate::intuition_policy::validate_product_pins;

#[path = "intuition_policy_process_trust.rs"]
mod trust;
use trust::ProcessTrustV1;
use trust::digest;
use trust::invalid;

const SCHEMA: &str = "hepta.agentd.intuition-policy-bootstrap.v1";
const MAX_DESCRIPTOR_BYTES: u64 = 1_048_576;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct DescriptorV1 {
    schema: String,
    agent_id: String,
    spawn_generation: u64,
    trust: ProcessTrustV1,
    pins: PinsV1,
    ledger_path: PathBuf,
    witness_path: PathBuf,
    ledger_binding: String,
    max_records: usize,
    required_frontier: FrontierV1,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FrontierV1 {
    sequence: u64,
    chain_digest: String,
    sealed: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PinsV1 {
    policy_profile_digest: String,
    policy_digest: String,
    policy_generation: u64,
    objective_class_digest: String,
    model_artifact_digest: String,
    scorer_contract_digest: String,
    calibration_artifact_digest: String,
    ood_artifact_digest: String,
    risk_rule_digest: String,
    rng_owner_digest: Option<String>,
}

/// Both handles share one reopened writer and immutable trust snapshot.
/// Embedders can retain the sink when attaching the shared-terminal runtime.
pub struct AgentdIntuitionPolicyProcessBootstrapV1 {
    host: Arc<AgentdIntuitionPolicyHostV1>,
    learning: Arc<IntuitionPolicyLearningSink>,
}

impl AgentdIntuitionPolicyProcessBootstrapV1 {
    pub fn into_host(self) -> Arc<AgentdIntuitionPolicyHostV1> {
        self.host
    }

    pub fn into_parts(
        self,
    ) -> (
        Arc<AgentdIntuitionPolicyHostV1>,
        Arc<IntuitionPolicyLearningSink>,
    ) {
        (self.host, self.learning)
    }
}

/// Load one host-selected descriptor using the actual process clock. The caller
/// must retain its digest and acknowledged frontier outside the reopened stores.
pub fn load_intuition_policy_process_bootstrap_v1(
    path: &Path,
    expected_descriptor_digest: Digest32,
    identity: &AgentdIdentity,
) -> Result<AgentdIntuitionPolicyProcessBootstrapV1, AgentdError> {
    let mut descriptor_file = open_existing(path, FileAccess::ReadOnly)?;
    let mut bytes = Vec::new();
    (&mut descriptor_file)
        .take(MAX_DESCRIPTOR_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_DESCRIPTOR_BYTES
        || expected_descriptor_digest.is_zero()
        || Digest32::of_bytes(&bytes) != expected_descriptor_digest
    {
        return Err(invalid(
            "intuition bootstrap descriptor size or digest mismatch",
        ));
    }
    let descriptor: DescriptorV1 = serde_json::from_slice(&bytes)?;
    if descriptor.schema != SCHEMA {
        return Err(invalid("intuition bootstrap descriptor schema mismatch"));
    }
    if descriptor.agent_id != identity.agent_id.as_str()
        || descriptor.spawn_generation != identity.spawn_generation
    {
        return Err(AgentdError::GenerationFenced(
            "intuition bootstrap identity/generation mismatch".to_string(),
        ));
    }
    let pins = descriptor.pins.into_pins()?;
    validate_product_pins(identity.spawn_generation, &pins)
        .map_err(|error| invalid(format!("intuition product pins: {error}")))?;
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| invalid(format!("intuition bootstrap clock: {error}")))?;
    let now = u64::try_from(now.as_millis())
        .map_err(|_| invalid("intuition bootstrap clock overflow"))?;
    let active = descriptor.trust.activate(now)?;
    let binding = digest(&descriptor.ledger_binding)?;
    let required = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: descriptor.required_frontier.sequence,
            chain_digest: digest(&descriptor.required_frontier.chain_digest)?,
        },
        segment: None,
        sealed: descriptor.required_frontier.sealed,
    };
    let ledger_file = open_existing(&descriptor.ledger_path, FileAccess::ReadWrite)?;
    let witness_file = open_existing(&descriptor.witness_path, FileAccess::ReadWrite)?;
    require_distinct(
        &descriptor_file,
        path,
        &ledger_file,
        &descriptor.ledger_path,
    )?;
    require_distinct(
        &descriptor_file,
        path,
        &witness_file,
        &descriptor.witness_path,
    )?;
    require_distinct(
        &ledger_file,
        &descriptor.ledger_path,
        &witness_file,
        &descriptor.witness_path,
    )?;
    let witness = LedgerWitnessStore::recover(witness_file, binding)
        .map_err(|error| invalid(format!("intuition witness recovery: {error}")))?;
    if witness
        .frontier()
        .map_err(|error| invalid(format!("intuition witness: {error}")))?
        != required
    {
        return Err(invalid(
            "intuition independent witness differs from host frontier",
        ));
    }
    let ledger = DurableLedger::recover(
        ledger_file,
        binding,
        descriptor.max_records,
        LedgerRecovery::Acknowledged(required.anchor),
    )
    .map_err(|error| invalid(format!("intuition ledger recovery: {error}")))?;
    let verifier = Arc::new(active.verifier().clone());
    let writer = LedgerWriter::from_durable(
        ledger,
        witness,
        active,
        &open_parent(&descriptor.ledger_path)?,
        &open_parent(&descriptor.witness_path)?,
    )
    .map_err(|error| invalid(format!("intuition writer recovery: {error}")))?;
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    let host = Arc::new(
        AgentdIntuitionPolicyHostV1::new_product(
            identity.agent_id.clone(),
            identity.spawn_generation,
            verifier,
            pins,
            Arc::clone(&learning),
        )
        .map_err(|error| invalid(format!("intuition product host: {error}")))?,
    );
    Ok(AgentdIntuitionPolicyProcessBootstrapV1 { host, learning })
}

impl PinsV1 {
    fn into_pins(self) -> Result<AgentdIntuitionPolicyPinsV2, AgentdError> {
        Ok(AgentdIntuitionPolicyPinsV2 {
            policy_profile_digest: digest(&self.policy_profile_digest)?,
            policy_digest: digest(&self.policy_digest)?,
            policy_generation: PolicyGeneration::new(self.policy_generation)
                .map_err(|error| invalid(format!("intuition policy generation: {error}")))?,
            objective_class_digest: digest(&self.objective_class_digest)?,
            model_artifact_digest: digest(&self.model_artifact_digest)?,
            scorer_contract_digest: digest(&self.scorer_contract_digest)?,
            calibration_artifact_digest: digest(&self.calibration_artifact_digest)?,
            ood_artifact_digest: digest(&self.ood_artifact_digest)?,
            risk_rule_digest: digest(&self.risk_rule_digest)?,
            rng_owner_digest: self.rng_owner_digest.as_deref().map(digest).transpose()?,
        })
    }
}

enum FileAccess {
    ReadOnly,
    ReadWrite,
}

fn open_existing(path: &Path, access: FileAccess) -> Result<File, AgentdError> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(invalid(
            "intuition bootstrap requires canonical absolute paths",
        ));
    }
    let metadata = std::fs::symlink_metadata(path)?;
    if !metadata.is_file() {
        return Err(invalid(
            "intuition bootstrap requires existing regular files",
        ));
    }
    #[cfg(unix)]
    let file = {
        use rustix::fs::Mode;
        use rustix::fs::OFlags;
        let access = match access {
            FileAccess::ReadOnly => OFlags::RDONLY,
            FileAccess::ReadWrite => OFlags::RDWR,
        };
        let fd = rustix::fs::open(
            path,
            access | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(std::io::Error::from)?;
        File::from(fd)
    };
    #[cfg(not(unix))]
    let file = OpenOptions::new()
        .read(true)
        .write(matches!(access, FileAccess::ReadWrite))
        .open(path)?;
    let opened = file.metadata()?;
    if !opened.is_file() {
        return Err(invalid(
            "intuition bootstrap requires an ordinary file handle",
        ));
    }
    #[cfg(unix)]
    if metadata.dev() != opened.dev() || metadata.ino() != opened.ino() || opened.nlink() != 1 {
        return Err(invalid(
            "intuition bootstrap file identity changed or is aliased",
        ));
    }
    Ok(file)
}

fn require_distinct(
    left: &File,
    left_path: &Path,
    right: &File,
    right_path: &Path,
) -> Result<(), AgentdError> {
    if left_path == right_path {
        return Err(invalid("intuition bootstrap owner files must be distinct"));
    }
    #[cfg(unix)]
    {
        let left = left.metadata()?;
        let right = right.metadata()?;
        if left.dev() == right.dev() && left.ino() == right.ino() {
            return Err(invalid("intuition bootstrap owner file aliases"));
        }
    }
    #[cfg(not(unix))]
    let _ = (left, right);
    Ok(())
}

fn open_parent(path: &Path) -> Result<File, AgentdError> {
    let parent = path
        .parent()
        .ok_or_else(|| invalid("intuition owner path has no parent"))?;
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        Ok(OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(/*flags*/ 0x0200_0000 | 0x0020_0000)
            .open(parent)?)
    }
    #[cfg(not(windows))]
    Ok(File::open(parent)?)
}

#[cfg(test)]
#[path = "intuition_policy_process_bootstrap_tests.rs"]
mod tests;
