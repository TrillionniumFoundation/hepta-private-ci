//! Original FinalUse fence for this candidate arithmetic consumer.
//! The host supplies trust and grants; artifact publication supplies neither.
use std::path::PathBuf;

use codex_hepta_contracts::claim_final_use;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::json;
use serde_json::Value;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

/// Compatibility harness input only. Production hosts must provide their own
/// configured authority with protected time and external rollback frontier.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CompatibilityFinalUseConfig {
    pub state_dir: PathBuf,
    pub signer_id: String,
    pub verifying_key: [u8; 32],
    pub revocations: FinalUseRevocations,
}

/// Every pin comes from the independently expected contract and the actual
/// verified cold load. Candidate metadata cannot provide a signed grant.
pub fn forward_binding(
    expected: &HeadLearningContractV1,
    head: &CellHeadV1,
    selected: &PinnedCandidateSpec,
    cases: &Value,
) -> Result<FinalUseBinding> {
    expected.require_head(head)?;
    let contract_digest = expected.digest()?;
    if selected.manifest.compatibility_digest != contract_digest {
        return Err("FinalUse contract differs from pinned manifest".into());
    }
    let scope = json!({
        "profile":"hepta.research.candidate-head-forward.v1",
        "contract":contract_digest.to_string(),
        "head":head.head_digest().to_string(),
        "artifact_id":selected.manifest.artifact_id.as_str(),
        "payload":selected.manifest.content_digest.to_string(),
        "registry_head":selected.registry_receipt.head_digest.to_string(),
        "registry_file":selected.registry_receipt.file_digest.to_string(),
        "storage":selected.registry_receipt.binding.to_string(),
    });
    let request = json!({"profile":"hepta.research.head-forward-input.v1","cases":cases});
    Ok(FinalUseBinding {
        subject_id: head.cell_id().as_str().to_string(),
        destination_id: "research:a892:candidate-head-forward".to_string(),
        request_sha256: Digest32::of_bytes(&serde_json::to_vec(&request)?).into_array(),
        scope_sha256: Digest32::of_bytes(&serde_json::to_vec(&scope)?).into_array(),
        payload_sha256: selected.manifest.content_digest.into_array(),
    })
}

/// Holds the original active-effect guard through the entire synchronous
/// callback, including forward and output validation. Panic also drops it.
/// This grants only the exact signed operation, never selection or Evaluation.
pub fn with_final_use_forward<T>(
    authority: &FinalUseAuthority,
    signed: &SignedFinalUseGrant,
    expected: &FinalUseBinding,
    forward: impl FnOnce() -> T,
) -> std::result::Result<T, FinalUseError> {
    let token = claim_final_use(authority, signed, expected)?;
    authority.with_verified_effect(token, expected, forward)
}
