//! Original complete product verification, without a proposal write.

use super::CandidateEvaluationAdmissionV1;
use super::ParameterPlasticityDispositionV1;
use super::ParameterPlasticityProductErrorV1;
use super::ParameterPlasticityProductRequestV1;
use super::attestation_digest;
use super::no_change_disposition_signing_payload_v1;
use super::plasticity_admission_signing_payload_v1;
use super::push_id;
use super::validate_admission_binding;
use codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1;
use codex_hepta_intelligence_eval::SignedEvaluationError;
use codex_hepta_intelligence_eval::decide_with_signed_evidence_v2;
use codex_hepta_intelligence_eval::evaluation_signing_payload_v2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::verify_signed_independent_roles_v1;
use codex_hepta_learning_ledger::verify_signed_role_separation;
use codex_hepta_plasticity::GeneratorCoverageTerminalV1;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterProposalRequestV2;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_plasticity::generator_coverage_signing_payload_v1;
use codex_hepta_plasticity::parameter_generator_signing_payload_v3;
use codex_hepta_plasticity::propose_v2;
use codex_hepta_plasticity::verify_generated_parameter_candidates_v3;
use codex_hepta_plasticity::verify_generator_coverage_receipt_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;

/// Fresh verification facts without CURRENT, writer, publication or selection authority.
#[derive(Debug)]
pub struct VerifiedParameterPlasticityRequestV1 {
    pub(super) proposal: ParameterProposalV2,
    pub(super) generator_authentication_digest: Digest32,
    pub(super) admission_authentication_digest: Digest32,
    pub(super) coverage_authentication_digest: Digest32,
    pub(super) coverage_digest: Digest32,
    pub(super) evaluation_digest: Digest32,
    pub(super) disposition: ParameterPlasticityDispositionV1,
    pub(super) generator_digest: Digest32,
    pub(super) expected_registry_predecessor: Digest32,
}

impl VerifiedParameterPlasticityRequestV1 {
    pub fn proposal(&self) -> &ParameterProposalV2 {
        &self.proposal
    }
}

/// Re-run the complete original signature, role, generator and evaluation checks.
/// The host must separately re-resolve owner admission and bound inputs before
/// cloning. Use the live verifier and current host time on every invocation.
pub fn verify_authenticated_parameter_plasticity_request_v1(
    request: ParameterPlasticityProductRequestV1,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<VerifiedParameterPlasticityRequestV1, ParameterPlasticityProductErrorV1> {
    use ParameterPlasticityProductErrorV1 as E;

    verify_generated_parameter_candidates_v3(
        request.generator_profile.clone(),
        &request.generated,
    )?;
    verify_generator_coverage_receipt_v1(
        &request.generator_profile,
        &request.generated,
        &request.coverage,
    )?;
    validate_admission_binding(&request)?;

    let generator_payload = parameter_generator_signing_payload_v3(&request.generated);
    let generator = verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &request.generator_attestation,
            &generator_payload,
            now,
        )
        .map_err(E::GeneratorEvidence)?;
    let admission_payload = plasticity_admission_signing_payload_v1(&request.admission);
    let observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &request.admission_attestation,
            &admission_payload,
            now,
        )
        .map_err(E::AdmissionEvidence)?;
    verify_signed_role_separation(&generator, &observer, now).map_err(E::AdmissionEvidence)?;
    let coverage_payload = generator_coverage_signing_payload_v1(&request.coverage);
    let coverage_observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &request.coverage_attestation,
            &coverage_payload,
            now,
        )
        .map_err(E::CoverageEvidence)?;
    verify_signed_role_separation(&generator, &coverage_observer, now)
        .map_err(E::CoverageEvidence)?;
    if coverage_observer.principal() != observer.principal() {
        return Err(E::Binding("coverage observer identity"));
    }

    if request.generator_attestation.objective_digest != request.admission.objective_digest
        || request.admission_attestation.objective_digest != request.admission.objective_digest
        || request.coverage_attestation.objective_digest != request.admission.objective_digest
    {
        return Err(E::Binding("objective trust context"));
    }

    let update_candidates = request
        .generated
        .candidates
        .iter()
        .filter(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
        .collect::<Vec<_>>();
    let disposition = match request.coverage.terminal {
        GeneratorCoverageTerminalV1::UpdateCandidates if !update_candidates.is_empty() => {
            ParameterPlasticityDispositionV1::UpdateCandidates
        }
        GeneratorCoverageTerminalV1::NoAdmissibleUpdate if update_candidates.is_empty() => {
            ParameterPlasticityDispositionV1::NoAdmissibleUpdate
        }
        GeneratorCoverageTerminalV1::ZeroEligibleSignals if update_candidates.is_empty() => {
            ParameterPlasticityDispositionV1::ZeroEligibleSignals
        }
        GeneratorCoverageTerminalV1::PolicyDisabledUpdates if update_candidates.is_empty() => {
            ParameterPlasticityDispositionV1::PolicyDisabledUpdates
        }
        _ => return Err(E::Binding("generator coverage terminal")),
    };

    let mut evaluations = BTreeMap::new();
    for evaluation in request.evaluations {
        let key = evaluation.bundle.candidate_id.clone();
        if evaluations.insert(key.clone(), evaluation).is_some() {
            return Err(E::DuplicateEvaluation(key.to_string()));
        }
    }

    let mut evaluator_id: Option<StableId> = None;
    let mut evaluation_binding = b"hepta.intelligence.plasticity-evaluations.v1\0".to_vec();

    if disposition.requires_no_change_attestation() {
        if let Some(unexpected) = evaluations.keys().next() {
            return Err(E::UnexpectedEvaluation(unexpected.to_string()));
        }
        let attestation = request
            .no_change_attestation
            .as_ref()
            .ok_or(E::MissingNoChangeAttestation)?;
        let payload = no_change_disposition_signing_payload_v1(
            &request.generated,
            &request.admission,
            disposition,
        )?;
        let evaluator = verifier
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                attestation,
                &payload,
                now,
            )
            .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;
        verify_signed_independent_roles_v1(&observer, &evaluator, now)
            .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;
        verify_signed_independent_roles_v1(&coverage_observer, &evaluator, now)
            .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;
        verify_signed_independent_roles_v1(&generator, &evaluator, now)
            .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;
        if attestation.objective_digest != request.admission.objective_digest {
            return Err(E::Binding("no-change evaluation trust context"));
        }
        evaluator_id = Some(evaluator.principal().principal_id.clone());
        evaluation_binding.extend_from_slice(&payload);
        evaluation_binding.extend_from_slice(attestation_digest(attestation).as_array());
        evaluation_binding.extend_from_slice(verifier.trust_digest().as_array());
    } else if request.no_change_attestation.is_some() {
        return Err(E::UnexpectedNoChangeAttestation);
    }

    for candidate in update_candidates {
        let candidate_id = candidate.candidate_id.clone();
        let CandidateEvaluationAdmissionV1 {
            bundle,
            metric_roles,
            evidence,
        } = evaluations
            .remove(&candidate_id)
            .ok_or_else(|| E::MissingEvaluation(candidate_id.to_string()))?;
        if bundle.candidate_id != candidate_id
            || bundle.baseline_id != request.admission.baseline_id
            || bundle.objective_digest != request.admission.objective_digest
            || bundle.dataset_digest != request.admission.dataset_digest
            || &bundle.generator != generator.principal()
        {
            return Err(E::Binding("candidate evaluation lineage"));
        }
        let this_evaluator = bundle.evaluator.principal_id.clone();
        if evaluator_id
            .as_ref()
            .is_some_and(|existing| existing != &this_evaluator)
        {
            return Err(E::EvaluatorMismatch);
        }
        evaluator_id.get_or_insert(this_evaluator);

        let evaluator_payload = evaluation_signing_payload_v2(&bundle, &metric_roles)
            .map_err(|error| E::Evaluation(error.into()))?;
        let evaluator = verifier
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &evidence.evaluator_bundle,
                &evaluator_payload,
                now,
            )
            .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;
        if evaluator.principal() != &bundle.evaluator {
            return Err(E::Evaluation(SignedEvaluationError::IdentityBinding));
        }
        verify_signed_independent_roles_v1(&observer, &evaluator, now)
            .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;
        verify_signed_independent_roles_v1(&coverage_observer, &evaluator, now)
            .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;

        let decision =
            decide_with_signed_evidence_v2(bundle, metric_roles, &evidence, verifier, now)
                .map_err(E::Evaluation)?;
        if decision.decision.disposition
            != IndependentEvaluationDispositionV1::EligibleForIndependentSelection
        {
            return Err(E::Ineligible(decision.decision.disposition));
        }
        push_id(&mut evaluation_binding, &candidate_id);
        evaluation_binding.extend_from_slice(decision.decision.evidence_digest.as_array());
        evaluation_binding.extend_from_slice(decision.authentication_digest.as_array());
        evaluation_binding.extend_from_slice(decision.trust_digest.as_array());
    }
    if let Some(unexpected) = evaluations.keys().next() {
        return Err(E::UnexpectedEvaluation(unexpected.to_string()));
    }
    let evaluator_id = evaluator_id.ok_or(E::NoUpdateCandidate)?;
    let candidate_evaluation_digest = Digest32::of_bytes(&evaluation_binding);
    let generator_authentication_digest = attestation_digest(&request.generator_attestation);
    let admission_authentication_digest = attestation_digest(&request.admission_attestation);
    let coverage_authentication_digest = attestation_digest(&request.coverage_attestation);
    let mut governed_evaluation = b"hepta.intelligence.plasticity-governed-admission.v1\0".to_vec();
    governed_evaluation.push(disposition.tag());
    for digest in [
        candidate_evaluation_digest,
        generator_authentication_digest,
        admission_authentication_digest,
        coverage_authentication_digest,
        request.coverage.coverage_digest,
        request.admission.owner_evidence_set_digest,
        request.generated.generator_digest,
        verifier.trust_digest(),
    ] {
        governed_evaluation.extend_from_slice(digest.as_array());
    }
    let evaluation_digest = Digest32::of_bytes(&governed_evaluation);

    let proposal = propose_v2(ParameterProposalRequestV2 {
        proposal_id: request.proposal_id,
        proposer_id: generator.principal().principal_id.clone(),
        evaluator_id,
        selected_artifact_digest: request.generated.selected_artifact_digest,
        window: request.generated.window.clone(),
        baseline_generation: request.admission.baseline_generation,
        candidate_generation: request.admission.candidate_generation,
        dataset_digest: request.admission.dataset_digest,
        update_rule_digest: request.admission.update_rule_digest,
        modulator_digest: request.admission.modulator_digest,
        modulator_broadcast_digest: request.admission.modulator_broadcast_digest,
        eligibility_digest: request.admission.eligibility_digest,
        evaluation_digest,
        rollback_predecessor_digest: request.admission.selected_artifact_digest,
        norm_layers: request.generated.norm_layers.clone(),
        candidates: request.generated.candidates.clone(),
    })?;

    Ok(VerifiedParameterPlasticityRequestV1 {
        proposal,
        generator_authentication_digest,
        admission_authentication_digest,
        coverage_authentication_digest,
        coverage_digest: request.coverage.coverage_digest,
        evaluation_digest,
        disposition,
        generator_digest: request.generated.generator_digest,
        expected_registry_predecessor: request.expected_registry_predecessor,
    })
}
