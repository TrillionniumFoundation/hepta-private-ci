//! Topology proposal admission at the current locked learning-owner frontier.

use codex_hepta_intelligence::TopologyAdmissionEvidenceV1;
use codex_hepta_intelligence::TopologyPlasticityProductErrorV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;
use codex_hepta_intelligence::propose_authenticated_topology_plasticity_v1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_plasticity::DurableTopologyRegistryErrorV1;
use codex_hepta_types::Digest32;

use super::AgentdTopologyAdmissionInputV1;
use super::AgentdTopologyAnchorStoreV1;
use super::AgentdTopologyHostErrorV1;
use super::AgentdTopologyWriterStateV1;
use super::AgentdTopologyWriterV1;

pub(crate) fn resolve_topology_at_owner_head(
    input: &AgentdTopologyAdmissionInputV1,
    artifacts: &ArtifactRegistry,
    ledger_head_digest: Digest32,
) -> Result<TopologyAdmissionEvidenceV1, AgentdTopologyHostErrorV1> {
    let manifest = artifacts
        .manifest(&input.baseline_id)
        .ok_or(AgentdTopologyHostErrorV1::ArtifactMissing)?;
    if !artifacts.is_eligible(&input.baseline_id) {
        return Err(AgentdTopologyHostErrorV1::ArtifactIneligible);
    }
    if !matches!(manifest.kind, ArtifactKind::Topology | ArtifactKind::Model)
        || manifest.content_digest != input.selected_artifact_digest
        || manifest.objective_digest != input.objective_digest
        || manifest.generation != input.baseline_generation
        || input.baseline_generation.next() != Ok(input.candidate_generation)
    {
        return Err(AgentdTopologyHostErrorV1::ArtifactBinding);
    }
    let artifact_registry_head_digest = artifacts.snapshot().head_digest;
    if artifact_registry_head_digest.is_zero()
        || ledger_head_digest.is_zero()
        || input.generation_digest.is_zero()
        || input.evaluation_receipt_digest.is_zero()
    {
        return Err(AgentdTopologyHostErrorV1::ArtifactBinding);
    }
    Ok(TopologyAdmissionEvidenceV1 {
        baseline_id: input.baseline_id.clone(),
        objective_digest: input.objective_digest,
        selected_artifact_digest: input.selected_artifact_digest,
        artifact_registry_head_digest,
        qualification_evidence_head_digest: ledger_head_digest,
        window: input.window.clone(),
        baseline_generation: input.baseline_generation,
        candidate_generation: input.candidate_generation,
        generation_digest: input.generation_digest,
        evaluation_receipt_digest: input.evaluation_receipt_digest,
    })
}

pub(crate) fn propose_topology_at_owner_head(
    mut request: TopologyPlasticityProductRequestV1,
    artifacts: &ArtifactRegistry,
    ledger_head_digest: Digest32,
    verifier: &LearningEvidenceVerifierV1,
    writer: &mut AgentdTopologyWriterV1,
    anchor_store: &mut AgentdTopologyAnchorStoreV1,
    now: u64,
) -> Result<TopologyPlasticityProductReceiptV1, AgentdTopologyHostErrorV1> {
    if writer.state != AgentdTopologyWriterStateV1::Healthy {
        return Err(AgentdTopologyHostErrorV1::Poisoned);
    }
    let resolved = resolve_topology_at_owner_head(
        &AgentdTopologyAdmissionInputV1 {
            baseline_id: request.admission.baseline_id.clone(),
            objective_digest: request.admission.objective_digest,
            selected_artifact_digest: request.selected_artifact_digest,
            window: request.window.clone(),
            baseline_generation: request.baseline_generation,
            candidate_generation: request.candidate_generation,
            generation_digest: request.admission.generation_digest,
            evaluation_receipt_digest: request.admission.evaluation_receipt_digest,
        },
        artifacts,
        ledger_head_digest,
    )?;
    if resolved != request.admission {
        return Err(AgentdTopologyHostErrorV1::AdmissionDrift);
    }
    request.admission = resolved;

    writer.state = AgentdTopologyWriterStateV1::AppendPendingAnchor;
    let receipt = match propose_authenticated_topology_plasticity_v1(
        request,
        verifier,
        &mut writer.registry,
        now,
    ) {
        Ok(receipt) => receipt,
        Err(error) => {
            writer.state = if matches!(
                error,
                TopologyPlasticityProductErrorV1::Registry(
                    DurableTopologyRegistryErrorV1::Corrupt
                        | DurableTopologyRegistryErrorV1::Indeterminate
                        | DurableTopologyRegistryErrorV1::Poisoned
                        | DurableTopologyRegistryErrorV1::Io(_)
                ) | TopologyPlasticityProductErrorV1::MissingAnchor
            ) {
                AgentdTopologyWriterStateV1::Poisoned
            } else {
                AgentdTopologyWriterStateV1::Healthy
            };
            return Err(AgentdTopologyHostErrorV1::Product(error));
        }
    };
    if anchor_store
        .persist_anchor(writer.scope, writer.fence, receipt.next_registry_anchor)
        .is_err()
    {
        writer.state = AgentdTopologyWriterStateV1::Poisoned;
        return Err(AgentdTopologyHostErrorV1::AnchorPersistenceFailed);
    }
    writer.state = AgentdTopologyWriterStateV1::Healthy;
    Ok(receipt)
}
