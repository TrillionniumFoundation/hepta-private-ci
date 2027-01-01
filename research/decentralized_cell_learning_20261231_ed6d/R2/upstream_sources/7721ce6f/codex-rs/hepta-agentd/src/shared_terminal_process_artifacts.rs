//! Explicit artifact-owner bootstrap for the colocated ordinary-learning host.
//! These are host-selected claims. The original artifact owner verifies the
//! supplied lease and independently retained CURRENT floor; no keys are created.

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceConfigV1;
use codex_hepta_learning_artifacts::read_dataset_withdrawal_snapshot;
use codex_hepta_types::Digest32;
use std::io::Read;
use std::path::Path;

use crate::AgentdError;
use crate::AgentdIdentity;

#[path = "shared_terminal_process_artifact_claims.rs"]
mod claims;
use claims::Descriptor;
use claims::Recovery;

pub fn load_shared_terminal_artifact_owner_v1(
    path: &Path,
    expected_digest: Digest32,
    identity: &AgentdIdentity,
) -> Result<LearningArtifactOwnerService, AgentdError> {
    let mut bytes = Vec::new();
    crate::shared_terminal_process_ledger::open_existing(path, false)?
        .take(1_048_577)
        .read_to_end(&mut bytes)?;
    if bytes.len() > 1_048_576
        || expected_digest.is_zero()
        || Digest32::of_bytes(&bytes) != expected_digest
    {
        return Err(AgentdError::Invalid(
            "shared artifact descriptor bytes".into(),
        ));
    }
    let descriptor: Descriptor = serde_json::from_slice(&bytes)
        .map_err(|error| AgentdError::Invalid(format!("shared artifact descriptor: {error}")))?;
    if descriptor.schema != "hepta.agentd.shared-artifact-owner.v1"
        || descriptor.agent_id != identity.agent_id.as_str()
        || descriptor.spawn_generation != identity.spawn_generation
        || descriptor.workspace != identity.workspace
        || !descriptor.root.is_absolute()
        || descriptor.root.canonicalize()? != descriptor.root
        || !std::fs::metadata(&descriptor.root)?.is_dir()
    {
        return Err(AgentdError::Invalid(
            "shared artifact identity or root".into(),
        ));
    }
    let current = match descriptor.recovery {
        Recovery::Genesis => {
            if std::fs::read_dir(&descriptor.root)?.next().is_some() {
                return Err(AgentdError::Invalid(
                    "artifact genesis requires an empty root".into(),
                ));
            }
            None
        }
        Recovery::Resume { current } => Some(current),
    };
    let withdrawals = read_dataset_withdrawal_snapshot(
        crate::shared_terminal_process_ledger::open_existing(&descriptor.withdrawals, false)?,
        descriptor.withdrawal_receipt,
    )
    .map_err(|error| AgentdError::Invalid(format!("shared artifact withdrawals: {error}")))?;
    let now = crate::authbus_ingress::now_ms()?;
    LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: descriptor.root,
        trust: descriptor.trust,
        writer_lease: descriptor.writer_lease,
        required_current_head: current,
        withdrawal_registry: withdrawals,
        storage_binding: descriptor.storage_binding,
        now,
    })
    .map_err(|error| AgentdError::Invalid(format!("shared artifact owner: {error}")))
}

#[cfg(test)]
#[path = "shared_terminal_process_artifact_tests.rs"]
pub(crate) mod tests;
