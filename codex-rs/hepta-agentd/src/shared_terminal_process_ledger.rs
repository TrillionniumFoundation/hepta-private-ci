//! Restore one externally pinned product ledger; never create a missing store.
//! Trust times are native Unix milliseconds. Descriptor pins and independently
//! retained witness frontiers are host inputs, not facts derived from the ledger.

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::IntuitionPolicyLearningSink;

#[path = "shared_terminal_process_trust.rs"]
pub(crate) mod trust;
use trust::Descriptor;

const MAX_DESCRIPTOR_BYTES: u64 = 1_048_576;

/// Recover existing ledger and independent witness files under the original
/// root-signed distribution. The caller supplies a current host-selected pin;
/// this loader does not discover a newer trust generation or issue credentials.
/// The returned sink must be shared by the product intuition and terminal owner.
pub fn load_shared_terminal_learning_owner_v1(
    path: &Path,
    expected_digest: Digest32,
    identity: &AgentdIdentity,
) -> Result<
    (
        Arc<IntuitionPolicyLearningSink>,
        Arc<LearningEvidenceVerifierV1>,
    ),
    AgentdError,
> {
    let mut bytes = Vec::new();
    open_existing(path, false)?
        .take(MAX_DESCRIPTOR_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_DESCRIPTOR_BYTES
        || expected_digest.is_zero()
        || Digest32::of_bytes(&bytes) != expected_digest
    {
        return Err(AgentdError::Invalid(
            "shared learning descriptor bytes".into(),
        ));
    }
    let descriptor: Descriptor = serde_json::from_slice(&bytes)
        .map_err(|error| AgentdError::Invalid(format!("shared learning descriptor: {error}")))?;
    if descriptor.schema != "hepta.agentd.shared-learning-owner.v1"
        || descriptor.agent_id != identity.agent_id.as_str()
        || descriptor.spawn_generation != identity.spawn_generation
        || descriptor.workspace != identity.workspace
        || !(1..=1_000_000).contains(&descriptor.max_records)
        || descriptor.required_trust_generation == 0
        || descriptor.distribution.distribution.generation != descriptor.required_trust_generation
        || descriptor.ledger == descriptor.witness
    {
        return Err(AgentdError::Invalid(
            "shared learning identity or bounds".into(),
        ));
    }
    let now = crate::authbus_ingress::now_ms()?;
    let activated =
        activate_learning_trust(&descriptor.root, descriptor.distribution, None, now)
            .map_err(|error| AgentdError::Invalid(format!("shared learning trust: {error}")))?;
    let verifier = Arc::new(activated.verifier().clone());
    let witness = LedgerWitnessStore::recover(
        open_existing(&descriptor.witness, true)?,
        descriptor.binding,
    )
    .map_err(|error| AgentdError::Invalid(format!("shared learning witness: {error}")))?;
    let frontier = witness
        .frontier()
        .map_err(|error| AgentdError::Invalid(format!("shared learning frontier: {error}")))?;
    let required = LedgerAnchor {
        sequence: descriptor.acknowledged_sequence,
        chain_digest: descriptor.acknowledged_chain_digest,
    };
    if frontier.anchor != required || frontier.segment.is_some() || frontier.sealed {
        return Err(AgentdError::Invalid(
            "shared learning independent frontier mismatch".into(),
        ));
    }
    let ledger = DurableLedger::recover(
        open_existing(&descriptor.ledger, true)?,
        descriptor.binding,
        descriptor.max_records,
        LedgerRecovery::Acknowledged(required),
    )
    .map_err(|error| AgentdError::Invalid(format!("shared learning ledger: {error}")))?;
    let ledger_parent = open_directory(
        descriptor
            .ledger
            .parent()
            .ok_or_else(|| AgentdError::Invalid("shared ledger parent".into()))?,
    )?;
    let witness_parent = open_directory(
        descriptor
            .witness
            .parent()
            .ok_or_else(|| AgentdError::Invalid("shared witness parent".into()))?,
    )?;
    let writer =
        LedgerWriter::from_durable(ledger, witness, activated, &ledger_parent, &witness_parent)
            .map_err(|error| AgentdError::Invalid(format!("shared learning writer: {error}")))?;
    Ok((Arc::new(IntuitionPolicyLearningSink::new(writer)), verifier))
}

fn open_directory(path: &Path) -> std::io::Result<File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(path)
    }
    #[cfg(not(windows))]
    {
        File::open(path)
    }
}

pub(crate) fn open_existing(path: &Path, writable: bool) -> Result<File, AgentdError> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(AgentdError::Invalid(
            "shared learning path must be canonical".into(),
        ));
    }
    let mut options = OpenOptions::new();
    options.read(true).write(writable);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32);
    }
    let file = options.open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(AgentdError::Invalid(
            "shared learning requires regular files".into(),
        ));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if metadata.nlink() != 1 {
            return Err(AgentdError::Invalid(
                "shared learning hard-linked file".into(),
            ));
        }
    }
    Ok(file)
}

#[cfg(test)]
#[path = "shared_terminal_process_ledger_tests.rs"]
pub(crate) mod tests;
