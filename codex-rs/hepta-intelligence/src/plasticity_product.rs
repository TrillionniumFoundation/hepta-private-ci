//! Authenticated product-workspace composition for governed plasticity proposals.
//!
//! This adapter closes the gap between the authority-free proposal crate and the
//! existing signed learning-evidence/evaluation boundary. It authenticates a
//! deterministic generator-complete candidate set, a current lineage/evidence
//! witness, and an independent signed evaluation for every update candidate before
//! writing one proposal record. It still cannot select, apply, activate, train,
//! promote or release any candidate.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::fs::File;

use codex_hepta_intelligence_eval::IndependentEvaluationBundleV1;
use codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1;
use codex_hepta_intelligence_eval::MetricRoleContractV2;
use codex_hepta_intelligence_eval::SignedEvaluationError;
use codex_hepta_intelligence_eval::SignedEvaluationEvidenceV1;
use codex_hepta_intelligence_eval::decide_with_signed_evidence_v2;
use codex_hepta_intelligence_eval::evaluation_signing_payload_v2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_signed_independent_roles_v1;
use codex_hepta_learning_ledger::verify_signed_role_separation;
use codex_hepta_plasticity::DurableProposalAppendReceiptV1;
use codex_hepta_plasticity::DurableProposalRegistry;
use codex_hepta_plasticity::DurableProposalRegistryError;
use codex_hepta_plasticity::DurableRegistryAnchorV1;
use codex_hepta_plasticity::GeneratedParameterCandidateSetV3;
use codex_hepta_plasticity::GeneratorCoverageReceiptV1;
use codex_hepta_plasticity::GeneratorCoverageTerminalV1;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterGeneratorErrorV3;
use codex_hepta_plasticity::ParameterGeneratorProfileV3;
use codex_hepta_plasticity::ParameterProposalRequestV2;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::generator_coverage_signing_payload_v1;
use codex_hepta_plasticity::parameter_generator_signing_payload_v3;
use codex_hepta_plasticity::propose_v2;
use codex_hepta_plasticity::verify_generated_parameter_candidates_v3;
use codex_hepta_plasticity::verify_generator_coverage_receipt_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

#[path = "plasticity_product_replay.rs"]
mod replay;
pub use replay::replay_authenticated_parameter_plasticity_v1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlasticityAdmissionEvidenceV1 {
    pub baseline_id: StableId,
    pub objective_digest: Digest32,
    pub selected_artifact_digest: Digest32,
    pub artifact_registry_binding: Digest32,
    pub artifact_registry_head_digest: Digest32,
    pub qualification_evidence_head_digest: Digest32,
    /// Canonical digest of host-resolved, context-bound owner evidence receipts.
    pub owner_evidence_set_digest: Digest32,
    /// Digest of the Observer-signed generator coverage proof.
    pub generator_coverage_digest: Digest32,
    pub window: ProposalWindowV2,
    pub baseline_generation: Generation,
    pub candidate_generation: Generation,
    pub dataset_digest: Digest32,
    pub update_rule_digest: Digest32,
    pub modulator_digest: Digest32,
    pub modulator_broadcast_digest: Digest32,
    pub eligibility_digest: Digest32,
    pub generator_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CandidateEvaluationAdmissionV1 {
    pub bundle: IndependentEvaluationBundleV1,
    pub metric_roles: Vec<MetricRoleContractV2>,
    pub evidence: SignedEvaluationEvidenceV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterPlasticityProductRequestV1 {
    pub proposal_id: StableId,
    pub generator_profile: ParameterGeneratorProfileV3,
    pub generated: GeneratedParameterCandidateSetV3,
    pub coverage: GeneratorCoverageReceiptV1,
    pub generator_attestation: SignedLearningEvidenceV1,
    pub admission: PlasticityAdmissionEvidenceV1,
    pub admission_attestation: SignedLearningEvidenceV1,
    pub coverage_attestation: SignedLearningEvidenceV1,
    /// Required only when deterministic generation produces no admissible update.
    /// The independent Evaluator attests that terminal disposition rather than
    /// fabricating a candidate evaluation for a nonexistent update.
    pub no_change_attestation: Option<SignedLearningEvidenceV1>,
    pub evaluations: Vec<CandidateEvaluationAdmissionV1>,
    pub expected_registry_predecessor: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ParameterPlasticityDispositionV1 {
    UpdateCandidates,
    NoAdmissibleUpdate,
    ZeroEligibleSignals,
    PolicyDisabledUpdates,
}

impl ParameterPlasticityDispositionV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::UpdateCandidates => 0,
            Self::NoAdmissibleUpdate => 1,
            Self::ZeroEligibleSignals => 2,
            Self::PolicyDisabledUpdates => 3,
        }
    }

    const fn requires_no_change_attestation(self) -> bool {
        !matches!(self, Self::UpdateCandidates)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterPlasticityProductReceiptV1 {
    pub proposal: ParameterProposalV2,
    pub registry: DurableProposalAppendReceiptV1,
    pub generator_authentication_digest: Digest32,
    pub admission_authentication_digest: Digest32,
    pub coverage_authentication_digest: Digest32,
    pub coverage_digest: Digest32,
    pub evaluation_digest: Digest32,
    pub disposition: ParameterPlasticityDispositionV1,
    pub committed_registry_anchor: DurableRegistryAnchorV1,
    pub composition_digest: Digest32,
}

#[derive(Debug)]
pub enum ParameterPlasticityProductErrorV1 {
    Binding(&'static str),
    Generator(ParameterGeneratorErrorV3),
    GeneratorEvidence(SignedEvidenceError),
    AdmissionEvidence(SignedEvidenceError),
    CoverageEvidence(SignedEvidenceError),
    Evaluation(SignedEvaluationError),
    Ineligible(IndependentEvaluationDispositionV1),
    MissingEvaluation(String),
    DuplicateEvaluation(String),
    UnexpectedEvaluation(String),
    EvaluatorMismatch,
    NoUpdateCandidate,
    MissingNoChangeAttestation,
    UnexpectedNoChangeAttestation,
    AnchorPersistenceFailed,
    Proposal(codex_hepta_plasticity::Error),
    Registry(DurableProposalRegistryError),
}

impl fmt::Display for ParameterPlasticityProductErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ParameterPlasticityProductErrorV1 {}

impl From<ParameterGeneratorErrorV3> for ParameterPlasticityProductErrorV1 {
    fn from(value: ParameterGeneratorErrorV3) -> Self {
        Self::Generator(value)
    }
}
impl From<codex_hepta_plasticity::Error> for ParameterPlasticityProductErrorV1 {
    fn from(value: codex_hepta_plasticity::Error) -> Self {
        Self::Proposal(value)
    }
}
impl From<DurableProposalRegistryError> for ParameterPlasticityProductErrorV1 {
    fn from(value: DurableProposalRegistryError) -> Self {
        Self::Registry(value)
    }
}

#[derive(Debug)]
pub enum AnchoredPlasticityWriterErrorV1 {
    Registry(DurableProposalRegistryError),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PlasticityWriterStateV1 {
    Healthy,
    AppendPendingAnchor,
    Poisoned,
}
impl fmt::Display for AnchoredPlasticityWriterErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for AnchoredPlasticityWriterErrorV1 {}
impl From<DurableProposalRegistryError> for AnchoredPlasticityWriterErrorV1 {
    fn from(value: DurableProposalRegistryError) -> Self {
        Self::Registry(value)
    }
}

/// Host-owned sink for an independently retained rollback anchor.
///
/// Returning `true` means the anchor is durably committed in a rollback domain
/// independent from the proposal registry file. A `false` result poisons the
/// product writer and prevents any further append through that handle.
pub trait PlasticityAnchorCommitterV1 {
    fn persist_anchor(
        &mut self,
        registry_scope_digest: Digest32,
        writer_fence: u64,
        anchor: DurableRegistryAnchorV1,
    ) -> bool;
}

/// Product writer that cannot reopen acknowledged history without a host-retained
/// external anchor. Raw `DurableProposalRegistry::open` remains available to the
/// proposal crate for isolated/bootstrap use, but cannot enter this product path.
pub struct AnchoredPlasticityWriterV1 {
    registry: DurableProposalRegistry,
    registry_scope_digest: Digest32,
    writer_fence: u64,
    state: PlasticityWriterStateV1,
}

impl AnchoredPlasticityWriterV1 {
    /// Enroll a brand-new empty registry. After the first append the caller cannot
    /// observe success unless the newly acknowledged anchor is also committed via
    /// [`PlasticityAnchorCommitterV1`].
    pub fn bootstrap_new(
        file: File,
        registry_scope_digest: Digest32,
        writer_fence: u64,
        maximum_records: usize,
    ) -> Result<Self, AnchoredPlasticityWriterErrorV1> {
        Ok(Self {
            registry: DurableProposalRegistry::open_bootstrap_empty(
                file,
                registry_scope_digest,
                writer_fence,
                maximum_records,
            )?,
            registry_scope_digest,
            writer_fence,
            state: PlasticityWriterStateV1::Healthy,
        })
    }

    /// Resume a newly enrolled generation only while no complete proposal frame
    /// exists. Complete unacknowledged history requires explicit reconciliation.
    pub fn resume_unacknowledged_bootstrap(
        file: File,
        registry_scope_digest: Digest32,
        writer_fence: u64,
        maximum_records: usize,
    ) -> Result<Self, AnchoredPlasticityWriterErrorV1> {
        Ok(Self {
            registry: DurableProposalRegistry::resume_unacknowledged_bootstrap(
                file,
                registry_scope_digest,
                writer_fence,
                maximum_records,
            )?,
            registry_scope_digest,
            writer_fence,
            state: PlasticityWriterStateV1::Healthy,
        })
    }

    /// Reopen any non-bootstrap registry only with independently retained history.
    pub fn reopen_anchored(
        file: File,
        registry_scope_digest: Digest32,
        writer_fence: u64,
        maximum_records: usize,
        anchor: DurableRegistryAnchorV1,
    ) -> Result<Self, AnchoredPlasticityWriterErrorV1> {
        Ok(Self {
            registry: DurableProposalRegistry::open_anchored(
                file,
                registry_scope_digest,
                writer_fence,
                maximum_records,
                anchor,
            )?,
            registry_scope_digest,
            writer_fence,
            state: PlasticityWriterStateV1::Healthy,
        })
    }

    /// Cached writer health, including sticky integrity failures discovered by
    /// registry reads. This observation does not authenticate current file bytes.
    pub fn state(&self) -> PlasticityWriterStateV1 {
        if self.registry.is_poisoned() {
            PlasticityWriterStateV1::Poisoned
        } else {
            self.state
        }
    }

    pub fn current_anchor(
        &self,
    ) -> Result<Option<DurableRegistryAnchorV1>, DurableProposalRegistryError> {
        if self.state() != PlasticityWriterStateV1::Healthy {
            return Err(DurableProposalRegistryError::Poisoned);
        }
        self.registry.current_anchor()
    }

    pub fn record_count(&self) -> Result<usize, DurableProposalRegistryError> {
        if self.state() != PlasticityWriterStateV1::Healthy {
            return Err(DurableProposalRegistryError::Poisoned);
        }
        self.registry.record_count()
    }
}

/// Canonical bytes attested by the trusted Observer evidence role. The verifier's
/// own validity/revocation window provides freshness; the payload binds the exact
/// artifact/evidence frontiers and all proposal lineage digests.
pub fn plasticity_admission_signing_payload_v1(
    evidence: &PlasticityAdmissionEvidenceV1,
) -> Vec<u8> {
    let mut bytes = b"hepta.intelligence.plasticity-admission.v1\0".to_vec();
    push_id(&mut bytes, &evidence.baseline_id);
    for digest in [
        evidence.objective_digest,
        evidence.selected_artifact_digest,
        evidence.artifact_registry_binding,
        evidence.artifact_registry_head_digest,
        evidence.qualification_evidence_head_digest,
        evidence.owner_evidence_set_digest,
        evidence.generator_coverage_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    push_id(&mut bytes, &evidence.window.window_id);
    bytes.extend_from_slice(evidence.window.window_digest.as_array());
    bytes.extend_from_slice(&evidence.baseline_generation.get().to_be_bytes());
    bytes.extend_from_slice(&evidence.candidate_generation.get().to_be_bytes());
    for digest in [
        evidence.dataset_digest,
        evidence.update_rule_digest,
        evidence.modulator_digest,
        evidence.modulator_broadcast_digest,
        evidence.eligibility_digest,
        evidence.generator_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes
}

/// Canonical terminal payload used only when the deterministic V3 generator
/// produces the explicit no-change candidate and no admissible update candidate.
/// Signing this payload is an independent evaluation of the terminal disposition;
/// it is not selection, activation or authority to mutate the current artifact.
pub fn no_change_disposition_signing_payload_v1(
    generated: &GeneratedParameterCandidateSetV3,
    admission: &PlasticityAdmissionEvidenceV1,
    disposition: ParameterPlasticityDispositionV1,
) -> Result<Vec<u8>, ParameterPlasticityProductErrorV1> {
    let no_change = generated
        .candidates
        .iter()
        .find(|candidate| candidate.kind == ParameterCandidateKindV2::NoChange)
        .ok_or(ParameterPlasticityProductErrorV1::NoUpdateCandidate)?;
    let mut bytes = b"hepta.intelligence.plasticity-no-admissible-update.v2\0".to_vec();
    bytes.extend_from_slice(generated.generator_digest.as_array());
    bytes.extend_from_slice(admission.owner_evidence_set_digest.as_array());
    bytes.extend_from_slice(admission.generator_coverage_digest.as_array());
    bytes.extend_from_slice(admission.selected_artifact_digest.as_array());
    push_id(&mut bytes, &admission.window.window_id);
    bytes.extend_from_slice(admission.window.window_digest.as_array());
    bytes.extend_from_slice(&admission.baseline_generation.get().to_be_bytes());
    bytes.extend_from_slice(&admission.candidate_generation.get().to_be_bytes());
    bytes.push(disposition.tag());
    push_id(&mut bytes, &no_change.candidate_id);
    Ok(bytes)
}

/// Pure, snapshot-bound validation of a complete parameter product request.
///
/// This value records validation at the supplied admission time. It is not a
/// registry receipt, a durable acknowledgement, or authority to append, apply,
/// activate, promote or release a proposal. Product writes still validate their
/// own request while retaining the writer's health and persistence checks.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterPlasticityProductBindingV1 {
    proposal: ParameterProposalV2,
    generator_authentication_digest: Digest32,
    admission_authentication_digest: Digest32,
    coverage_authentication_digest: Digest32,
    coverage_digest: Digest32,
    evaluation_digest: Digest32,
    disposition: ParameterPlasticityDispositionV1,
}

impl ParameterPlasticityProductBindingV1 {
    #[must_use]
    pub fn proposal(&self) -> &ParameterProposalV2 {
        &self.proposal
    }

    /// Compare the complete pre-append result, including every authenticated
    /// Evaluator input through the product's existing evaluation digest.
    /// Registry and external-anchor correspondence remains the caller's check.
    #[must_use]
    pub fn matches_product(&self, product: &ParameterPlasticityProductReceiptV1) -> bool {
        product.proposal == self.proposal
            && product.generator_authentication_digest == self.generator_authentication_digest
            && product.admission_authentication_digest == self.admission_authentication_digest
            && product.coverage_authentication_digest == self.coverage_authentication_digest
            && product.coverage_digest == self.coverage_digest
            && product.evaluation_digest == self.evaluation_digest
            && product.disposition == self.disposition
    }
}

/// Authenticate and construct the exact canonical proposal without performing I/O.
///
/// The verifier is the same host-owned trust snapshot used for admission and
/// `now` is that admission's timestamp. Rechecking a historical request does not
/// establish current authority or prove a registry/anchor write.
pub fn validate_authenticated_parameter_plasticity_v1(
    request: ParameterPlasticityProductRequestV1,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<ParameterPlasticityProductBindingV1, ParameterPlasticityProductErrorV1> {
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

    Ok(ParameterPlasticityProductBindingV1 {
        proposal,
        generator_authentication_digest,
        admission_authentication_digest,
        coverage_authentication_digest,
        coverage_digest: request.coverage.coverage_digest,
        evaluation_digest,
        disposition,
    })
}

pub fn propose_authenticated_parameter_plasticity_v1(
    request: ParameterPlasticityProductRequestV1,
    verifier: &LearningEvidenceVerifierV1,
    writer: &mut AnchoredPlasticityWriterV1,
    anchor_committer: &mut impl PlasticityAnchorCommitterV1,
    now: u64,
) -> Result<ParameterPlasticityProductReceiptV1, ParameterPlasticityProductErrorV1> {
    propose_authenticated_parameter_plasticity_with_final_time_v1(
        request,
        verifier,
        writer,
        anchor_committer,
        now,
        || Ok(now),
    )
}

/// Authenticate and prepare the proposal, then obtain host-controlled final
/// verification time after registry integrity/preflight work, immediately before
/// changing writer state or appending.
/// The callback must fail closed if host admission is no longer valid.
pub fn propose_authenticated_parameter_plasticity_with_final_time_v1(
    request: ParameterPlasticityProductRequestV1,
    verifier: &LearningEvidenceVerifierV1,
    writer: &mut AnchoredPlasticityWriterV1,
    anchor_committer: &mut impl PlasticityAnchorCommitterV1,
    now: u64,
    final_time: impl FnOnce() -> Result<u64, ParameterPlasticityProductErrorV1>,
) -> Result<ParameterPlasticityProductReceiptV1, ParameterPlasticityProductErrorV1> {
    use ParameterPlasticityProductErrorV1 as E;

    if writer.state() != PlasticityWriterStateV1::Healthy {
        return Err(E::Registry(DurableProposalRegistryError::Poisoned));
    }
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
    if request.evaluations.len() > request.generated.candidates.len() {
        return Err(E::Binding("candidate evaluation limit"));
    }
    let mut temporal_evidence = vec![
        request.generator_attestation.clone(),
        request.admission_attestation.clone(),
        request.coverage_attestation.clone(),
    ];
    temporal_evidence.extend(request.no_change_attestation.iter().cloned());
    for evaluation in &request.evaluations {
        temporal_evidence.extend([
            evaluation.evidence.generator_plan.clone(),
            evaluation.evidence.evaluator_bundle.clone(),
        ]);
    }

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

    let writer_state = &mut writer.state;
    let registry = match writer.registry.append_v2_with_final_admission(
        request.expected_registry_predecessor,
        proposal.clone(),
        || {
            let final_now = final_time()?;
            if final_now < now {
                return Err(E::Binding("final verification clock regressed"));
            }
            for evidence in &temporal_evidence {
                verifier
                    .revalidate_authenticated_evidence_time(evidence, final_now)
                    .map_err(|error| E::Evaluation(SignedEvaluationError::Evidence(error)))?;
            }
            *writer_state = PlasticityWriterStateV1::AppendPendingAnchor;
            Ok(())
        },
    ) {
        Ok(receipt) => receipt,
        Err(error) => {
            writer.state = if matches!(
                error,
                E::Registry(
                    DurableProposalRegistryError::Corrupt
                        | DurableProposalRegistryError::Indeterminate
                        | DurableProposalRegistryError::Poisoned
                        | DurableProposalRegistryError::Io(_)
                )
            ) {
                PlasticityWriterStateV1::Poisoned
            } else {
                PlasticityWriterStateV1::Healthy
            };
            return Err(error);
        }
    };
    let committed_registry_anchor = match writer.registry.current_anchor() {
        Ok(Some(anchor)) => anchor,
        Ok(None) => {
            writer.state = PlasticityWriterStateV1::Poisoned;
            return Err(E::Registry(DurableProposalRegistryError::Corrupt));
        }
        Err(error) => {
            writer.state = PlasticityWriterStateV1::Poisoned;
            return Err(E::Registry(error));
        }
    };
    if !anchor_committer.persist_anchor(
        writer.registry_scope_digest,
        writer.writer_fence,
        committed_registry_anchor,
    ) {
        writer.state = PlasticityWriterStateV1::Poisoned;
        return Err(E::AnchorPersistenceFailed);
    }
    writer.state = PlasticityWriterStateV1::Healthy;

    let mut composition = b"hepta.intelligence.plasticity-composition.v1\0".to_vec();
    composition.push(disposition.tag());
    for digest in [
        proposal.proposal_digest,
        registry.frame_digest,
        committed_registry_anchor.frame_digest,
        request.generated.generator_digest,
        generator_authentication_digest,
        admission_authentication_digest,
        coverage_authentication_digest,
        request.coverage.coverage_digest,
        evaluation_digest,
    ] {
        composition.extend_from_slice(digest.as_array());
    }
    Ok(ParameterPlasticityProductReceiptV1 {
        proposal,
        registry,
        generator_authentication_digest,
        admission_authentication_digest,
        coverage_authentication_digest,
        coverage_digest: request.coverage.coverage_digest,
        evaluation_digest,
        disposition,
        committed_registry_anchor,
        composition_digest: Digest32::of_bytes(&composition),
    })
}

fn validate_admission_binding(
    request: &ParameterPlasticityProductRequestV1,
) -> Result<(), ParameterPlasticityProductErrorV1> {
    use ParameterPlasticityProductErrorV1 as E;
    let evidence = &request.admission;
    for (label, digest) in [
        ("objective", evidence.objective_digest),
        ("selected artifact", evidence.selected_artifact_digest),
        (
            "artifact registry binding",
            evidence.artifact_registry_binding,
        ),
        (
            "artifact registry head",
            evidence.artifact_registry_head_digest,
        ),
        (
            "qualification evidence head",
            evidence.qualification_evidence_head_digest,
        ),
        ("owner evidence set", evidence.owner_evidence_set_digest),
        ("generator coverage", evidence.generator_coverage_digest),
        ("dataset", evidence.dataset_digest),
        ("update rule", evidence.update_rule_digest),
        ("modulator", evidence.modulator_digest),
        ("modulator broadcast", evidence.modulator_broadcast_digest),
        ("eligibility", evidence.eligibility_digest),
        ("generator", evidence.generator_digest),
    ] {
        if digest.is_zero() {
            return Err(E::Binding(label));
        }
    }
    if evidence.baseline_generation.next() != Ok(evidence.candidate_generation) {
        return Err(E::Binding("generation successor"));
    }
    if evidence.selected_artifact_digest != request.generated.selected_artifact_digest
        || evidence.window != request.generated.window
        || evidence.generator_digest != request.generated.generator_digest
        || evidence.generator_coverage_digest != request.coverage.coverage_digest
        || request.coverage.owner_frontier_digest != evidence.owner_evidence_set_digest
        || request.coverage.mutation_grammar_digest
            != request
                .generator_profile
                .mutation_policy
                .mutation_grammar_digest
        || request.coverage.selected_artifact_digest != evidence.selected_artifact_digest
        || request.coverage.window != evidence.window
        || request.generator_profile.selected_artifact_digest
            != request.generated.selected_artifact_digest
        || request.generator_profile.window != request.generated.window
    {
        return Err(E::Binding("generator/admission"));
    }
    Ok(())
}

fn attestation_digest(evidence: &SignedLearningEvidenceV1) -> Digest32 {
    let mut bytes = evidence.signing_bytes();
    bytes.extend_from_slice(&evidence.signature);
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Seek;
    use std::io::SeekFrom;
    use std::io::Write;
    use tempfile::tempfile;

    #[test]
    fn product_writer_refuses_unanchored_nonempty_bootstrap() {
        let mut file = tempfile().expect("tempfile");
        file.write_all(b"history").expect("write");
        file.seek(SeekFrom::Start(0)).expect("seek");
        let result = AnchoredPlasticityWriterV1::bootstrap_new(
            file,
            Digest32::of_bytes(b"scope"),
            /*writer_fence*/ 1,
            /*maximum_records*/ 8,
        );
        assert!(matches!(
            result,
            Err(AnchoredPlasticityWriterErrorV1::Registry(
                DurableProposalRegistryError::BootstrapRequiresEmptyFile
            ))
        ));
    }

    #[test]
    fn admission_payload_binds_current_frontiers_and_generator() {
        let id = |value: &str| StableId::new(value).expect("id");
        let generation = |value| Generation::new(value).expect("generation");
        let evidence = PlasticityAdmissionEvidenceV1 {
            baseline_id: id("artifact:baseline"),
            objective_digest: Digest32::of_bytes(b"objective"),
            selected_artifact_digest: Digest32::of_bytes(b"artifact"),
            artifact_registry_binding: Digest32::of_bytes(b"binding"),
            artifact_registry_head_digest: Digest32::of_bytes(b"artifact-head"),
            qualification_evidence_head_digest: Digest32::of_bytes(b"evidence-head"),
            owner_evidence_set_digest: Digest32::of_bytes(b"owner-evidence-set"),
            generator_coverage_digest: Digest32::of_bytes(b"coverage"),
            window: ProposalWindowV2 {
                window_id: id("window:1"),
                window_digest: Digest32::of_bytes(b"window"),
            },
            baseline_generation: generation(1),
            candidate_generation: generation(2),
            dataset_digest: Digest32::of_bytes(b"dataset"),
            update_rule_digest: Digest32::of_bytes(b"update"),
            modulator_digest: Digest32::of_bytes(b"modulator"),
            modulator_broadcast_digest: Digest32::of_bytes(b"broadcast"),
            eligibility_digest: Digest32::of_bytes(b"eligibility"),
            generator_digest: Digest32::of_bytes(b"generator"),
        };
        let first = plasticity_admission_signing_payload_v1(&evidence);
        let mut changed = evidence;
        changed.artifact_registry_head_digest = Digest32::of_bytes(b"new-head");
        assert_ne!(first, plasticity_admission_signing_payload_v1(&changed));
    }
}
