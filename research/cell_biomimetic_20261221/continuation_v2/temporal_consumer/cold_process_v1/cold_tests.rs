//! Research-only child of the original real AuthBus/private-capture fixture.
//! Each entry is a separate nextest process; no production installation occurs.
use super::*;
use codex_hepta_contracts::authority_lease::{AuthorityLease, AuthorityLeaseFrontier};
use serde::{Deserialize, Serialize};
use std::path::PathBuf;

#[path = "wire.rs"] mod wire;
#[path = "wire_manifest.rs"] mod wire_manifest;
#[path = "wire_owner.rs"] mod wire_owner;
#[path = "wire_bundle.rs"] mod wire_bundle;
#[path = "wire_handoff.rs"] mod wire_handoff;
#[path = "wire_policy.rs"] mod wire_policy;
#[path = "wire_selection.rs"] mod wire_selection;
#[path = "process_seal.rs"] mod process_seal;
#[path = "cold_authority.rs"] mod cold_authority;
#[path = "cold_source.rs"] mod cold_source;
#[path = "cold_authbus.rs"] mod cold_authbus;
#[path = "cold_activation.rs"] mod cold_activation;
#[path = "warm.rs"] mod warm;
#[path = "cold.rs"] mod cold;

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct WarmExport {
    schema: String,
    warm_pid: u32,
    authbus_root: PathBuf,
    agent_id: String,
    artifact_root: PathBuf,
    owner: wire_owner::OwnerWire,
    issued: wire_owner::RequestWire,
    bundles: wire_bundle::BundleOwnerWire,
    encoder: wire_policy::EncoderWire,
    profile: wire_policy::PolicyWire,
    selection: wire_selection::SelectionWire,
    activation_frontier: AuthorityLeaseFrontier,
    activation_lease: AuthorityLease,
    source_use: wire::Hash,
    artifact_digest: wire::Hash,
    binding_digest: wire::Hash,
    ack_head: wire::Hash,
    qualification_digest: wire::Hash,
    holdout_run: String,
}

// Called by the qualification-only overlay immediately before the existing
// TemporalCase constructor's actual prepare_action_publication call.
pub(super) fn capture_original_inputs(root: &Path, owners: &TemporalCreditOwnerBindingV1,
    handoff: &ScalarCreditHandoffBindingV1, samples: &[ScalarCreditEvaluationSampleV1],
    pins: &TemporalActionPublicationPinsV1) -> PipelineResult {
    wire::write(root, "ORIGINAL_PREPARATION.json", &wire_handoff::OriginalInputsWire::capture(owners, handoff, samples, pins)?)
}

// Called with the exact public trust value supplied to the original verifier.
// The original random selector private key never enters this function or wire.
pub(super) fn capture_selector_public(root: &Path, trust: &ArtifactSelectionTrustV1, expected: Digest32) -> PipelineResult {
    wire::write(root, "SELECTOR_PUBLIC_TRUST.json", &wire_selection::PublicTrustWire::capture(trust, expected))
}

fn root() -> PipelineResult<PathBuf> {
    let path = PathBuf::from(std::env::var_os("HEPTA_TEMPORAL_PROCESS_ROOT").ok_or("explicit process root")?);
    wire::require(path.is_absolute(), "absolute process root")?;
    Ok(path)
}

#[tokio::test]
async fn temporal_consumer_process_warm_export() -> PipelineResult {
    warm::execute(&root()?).await
}

#[tokio::test]
#[ignore = "requires successful distinct warm process and externally pinned original seal"]
async fn temporal_consumer_process_cold_adoption() -> PipelineResult {
    cold::execute(&root()?).await
}

#[test]
#[ignore = "requires successful distinct warm process; mutates only an independent activation copy"]
fn temporal_consumer_process_missing_frontier_refuses() -> PipelineResult {
    cold::missing_frontier(&root()?)
}
