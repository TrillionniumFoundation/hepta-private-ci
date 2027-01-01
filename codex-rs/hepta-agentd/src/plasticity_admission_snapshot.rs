//! Internal admission core over the original owner's immutable ledger view.
//!
//! A live caller must retain that owner's synchronous writer guard through this
//! call and proposal commit. This module does not refresh a snapshot, construct
//! evidence or grant selection/adoption authority.

use codex_hepta_intelligence::propose_authenticated_parameter_plasticity_v1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_plasticity::verify_generator_coverage_receipt_v1;

use super::AgentdPlasticityAdmissionInputV1;
use super::AgentdPlasticityAnchorStoreV1;
use super::AgentdPlasticityHostErrorV1;
use super::AnchoredPlasticityWriterV1;
use super::ArtifactRegistry;
use super::GeneratorCoverageReceiptV1;
use super::ParameterPlasticityProductErrorV1;
use super::ParameterPlasticityProductReceiptV1;
use super::ParameterPlasticityProductRequestV1;
use super::PlasticityAdmissionEvidenceV1;
use super::PlasticityOwnerEvidencePolicyV1;
use super::PlasticityOwnerEvidenceResolverV1;
use super::resolve_agentd_plasticity_owner_evidence_set_v1;

pub(crate) fn resolve_agentd_plasticity_admission_from_snapshot_v1(
    input: &AgentdPlasticityAdmissionInputV1,
    coverage: &GeneratorCoverageReceiptV1,
    artifacts: &ArtifactRegistry,
    ledger_snapshot: &LedgerSnapshot,
    owner_evidence_resolver: &dyn PlasticityOwnerEvidenceResolverV1,
    owner_evidence_policy: &PlasticityOwnerEvidencePolicyV1,
    now: u64,
) -> Result<PlasticityAdmissionEvidenceV1, AgentdPlasticityHostErrorV1> {
    let manifest = artifacts
        .manifest(&input.baseline_id)
        .ok_or(AgentdPlasticityHostErrorV1::ArtifactMissing)?;
    if !artifacts.is_eligible(&input.baseline_id) {
        return Err(AgentdPlasticityHostErrorV1::ArtifactIneligible);
    }
    if !matches!(
        manifest.kind,
        ArtifactKind::Parameters | ArtifactKind::Model
    ) || manifest.content_digest != input.generated.selected_artifact_digest
        || manifest.objective_digest != input.objective_digest
        || manifest.generation != input.baseline_generation
        || input.baseline_generation.next() != Ok(input.candidate_generation)
    {
        return Err(AgentdPlasticityHostErrorV1::ArtifactBinding);
    }
    let artifact_registry_head_digest = artifacts.snapshot().head_digest;
    if artifact_registry_head_digest.is_zero() || ledger_snapshot.head_digest.is_zero() {
        return Err(AgentdPlasticityHostErrorV1::ArtifactBinding);
    }
    let owner_evidence_set_digest = resolve_agentd_plasticity_owner_evidence_set_v1(
        input,
        owner_evidence_resolver,
        owner_evidence_policy,
        artifact_registry_head_digest,
        ledger_snapshot.head_digest,
        now,
    )?;
    verify_generator_coverage_receipt_v1(&input.generator_profile, &input.generated, coverage)
        .map_err(|error| {
            AgentdPlasticityHostErrorV1::Product(ParameterPlasticityProductErrorV1::Generator(
                error,
            ))
        })?;
    if coverage.owner_frontier_digest != owner_evidence_set_digest
        || coverage.selected_artifact_digest != input.generated.selected_artifact_digest
        || coverage.window != input.generated.window
        || coverage.mutation_grammar_digest
            != input
                .generator_profile
                .mutation_policy
                .mutation_grammar_digest
    {
        return Err(AgentdPlasticityHostErrorV1::AdmissionDrift);
    }
    Ok(PlasticityAdmissionEvidenceV1 {
        baseline_id: input.baseline_id.clone(),
        objective_digest: input.objective_digest,
        selected_artifact_digest: input.generated.selected_artifact_digest,
        artifact_registry_binding: manifest.compatibility_digest,
        artifact_registry_head_digest,
        qualification_evidence_head_digest: ledger_snapshot.head_digest,
        owner_evidence_set_digest,
        generator_coverage_digest: coverage.coverage_digest,
        window: input.generated.window.clone(),
        baseline_generation: input.baseline_generation,
        candidate_generation: input.candidate_generation,
        dataset_digest: input.dataset_digest,
        update_rule_digest: input.update_rule_digest,
        modulator_digest: input.modulator_digest,
        modulator_broadcast_digest: input.modulator_broadcast_digest,
        eligibility_digest: input.eligibility_digest,
        generator_digest: input.generated.generator_digest,
    })
}

/// Re-resolve the original owner receipts against the live immutable snapshot.
/// This is only a read: it neither trusts a cached admission nor appends a proposal.
pub(crate) fn revalidate_agentd_plasticity_request_admission_from_snapshot_v1(
    request: &ParameterPlasticityProductRequestV1,
    artifacts: &ArtifactRegistry,
    ledger_snapshot: &LedgerSnapshot,
    owner_evidence_resolver: &dyn PlasticityOwnerEvidenceResolverV1,
    owner_evidence_policy: &PlasticityOwnerEvidencePolicyV1,
    now: u64,
) -> Result<PlasticityAdmissionEvidenceV1, AgentdPlasticityHostErrorV1> {
    let resolved = resolve_agentd_plasticity_admission_from_snapshot_v1(
        &AgentdPlasticityAdmissionInputV1 {
            baseline_id: request.admission.baseline_id.clone(),
            objective_digest: request.admission.objective_digest,
            generator_profile: request.generator_profile.clone(),
            generated: request.generated.clone(),
            baseline_generation: request.admission.baseline_generation,
            candidate_generation: request.admission.candidate_generation,
            dataset_digest: request.admission.dataset_digest,
            update_rule_digest: request.admission.update_rule_digest,
            modulator_digest: request.admission.modulator_digest,
            modulator_broadcast_digest: request.admission.modulator_broadcast_digest,
            eligibility_digest: request.admission.eligibility_digest,
        },
        &request.coverage,
        artifacts,
        ledger_snapshot,
        owner_evidence_resolver,
        owner_evidence_policy,
        now,
    )?;
    if resolved != request.admission {
        return Err(AgentdPlasticityHostErrorV1::AdmissionDrift);
    }
    Ok(resolved)
}

pub(crate) fn propose_agentd_plasticity_from_snapshot_v1(
    mut request: ParameterPlasticityProductRequestV1,
    artifacts: &ArtifactRegistry,
    ledger_snapshot: &LedgerSnapshot,
    owner_evidence_resolver: &dyn PlasticityOwnerEvidenceResolverV1,
    owner_evidence_policy: &PlasticityOwnerEvidencePolicyV1,
    verifier: &LearningEvidenceVerifierV1,
    writer: &mut AnchoredPlasticityWriterV1,
    anchor_store: &mut AgentdPlasticityAnchorStoreV1,
    now: u64,
) -> Result<ParameterPlasticityProductReceiptV1, AgentdPlasticityHostErrorV1> {
    request.admission = revalidate_agentd_plasticity_request_admission_from_snapshot_v1(
        &request,
        artifacts,
        ledger_snapshot,
        owner_evidence_resolver,
        owner_evidence_policy,
        now,
    )?;
    propose_authenticated_parameter_plasticity_v1(request, verifier, writer, anchor_store, now)
        .map_err(Into::into)
}
