//! Control-engineering-owned self-iteration bindings for Agentd plasticity.
//!
//! The coordinator consumes an already frozen `IterationEnvelopeV1`, exact
//! parameter/topology product requests and independent evidence. It owns no
//! proposal writer and grants no selection, activation, topology-apply,
//! promotion or release authority. Idempotency is derived from the envelope,
//! generation and proposal semantics rather than mutable coordinator state.
//!
//! Coverage uses the same generator_v3 contract as the product request. The
//! receipt helpers check data consistency; they do not authenticate public
//! receipt structs or prove that a journal write occurred. Only the runtime
//! owner may acknowledge a durable iteration after its product and journal writes.
//! Proposal identities use the V2 digest domain to include the current signed
//! admission frontiers. They are not aliases for the legacy coverage contract.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_intelligence::ParameterPlasticityDispositionV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;
use codex_hepta_intelligence::plasticity_admission_signing_payload_v1;
use codex_hepta_intelligence::topology_generation_signing_payload_v1;
use codex_hepta_intelligence::topology_admission_signing_payload_v1;
use codex_hepta_learning_artifacts::IterationEnvelopeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_plasticity::GeneratorCoverageTerminalV1;
use codex_hepta_plasticity::ParameterGeneratorErrorV3;
use codex_hepta_plasticity::ParameterProposalRequestV2;
use codex_hepta_plasticity::TopologyProposalRequestV2;
use codex_hepta_plasticity::admit_governed_topology_v1;
use codex_hepta_plasticity::propose_topology_v2;
use codex_hepta_plasticity::propose_v2;
use codex_hepta_plasticity::GeneratorCoverageReceiptV1;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::generator_coverage_signing_payload_v1;
use codex_hepta_plasticity::verify_generator_coverage_receipt_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SelfIterationParameterSubmissionV1 {
    pub envelope: IterationEnvelopeV1,
    pub coverage: GeneratorCoverageReceiptV1,
    pub coverage_attestation: SignedLearningEvidenceV1,
    pub request: ParameterPlasticityProductRequestV1,
    /// Absolute Unix-seconds deadline. It may be stricter than the envelope but
    /// can never extend the envelope's expiry.
    pub deadline_unix_seconds: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SelfIterationTopologySubmissionV1 {
    pub envelope: IterationEnvelopeV1,
    pub request: TopologyPlasticityProductRequestV1,
    pub deadline_unix_seconds: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SelfIterationPlasticityTerminalV1 {
    ParameterCandidatesAppended,
    NoAdmissibleParameterUpdate,
    ZeroEligibleSignals,
    PolicyDisabledUpdates,
    TopologyCandidatesAppended,
}

impl SelfIterationPlasticityTerminalV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::ParameterCandidatesAppended => 0,
            Self::NoAdmissibleParameterUpdate => 1,
            Self::ZeroEligibleSignals => 2,
            Self::PolicyDisabledUpdates => 3,
            Self::TopologyCandidatesAppended => 4,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SelfIterationParameterReceiptV1 {
    pub envelope_digest: Digest32,
    pub coverage_receipt_digest: Digest32,
    pub proposal_id: StableId,
    pub proposal_digest: Digest32,
    pub registry_sequence: u64,
    pub registry_frame_digest: Digest32,
    pub committed_anchor_frame_digest: Digest32,
    pub product_composition_digest: Digest32,
    pub terminal: SelfIterationPlasticityTerminalV1,
    pub receipt_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SelfIterationTopologyReceiptV1 {
    pub envelope_digest: Digest32,
    pub proposal_id: StableId,
    pub proposal_digest: Digest32,
    pub registry_sequence: u64,
    pub registry_frame_digest: Digest32,
    pub committed_anchor_frame_digest: Digest32,
    pub product_composition_digest: Digest32,
    pub terminal: SelfIterationPlasticityTerminalV1,
    pub receipt_digest: Digest32,
}

#[derive(Debug)]
pub enum SelfIterationPlasticityErrorV1 {
    InvalidEnvelope(String),
    Expired,
    InvalidDeadline,
    Binding(&'static str),
    ProposalIdentity,
    CandidateBudgetExceeded,
    Coverage(ParameterGeneratorErrorV3),
    CoverageEvidence(SignedEvidenceError),
    AdmissionEvidence(SignedEvidenceError),
    TopologyGeneration,
    Arithmetic,
}

impl fmt::Display for SelfIterationPlasticityErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for SelfIterationPlasticityErrorV1 {}
impl From<ParameterGeneratorErrorV3> for SelfIterationPlasticityErrorV1 {
    fn from(value: ParameterGeneratorErrorV3) -> Self {
        Self::Coverage(value)
    }
}

pub fn iteration_envelope_digest_v1(
    envelope: &IterationEnvelopeV1,
) -> Result<Digest32, SelfIterationPlasticityErrorV1> {
    envelope
        .validate()
        .map_err(SelfIterationPlasticityErrorV1::InvalidEnvelope)?;
    let mut bytes = b"hepta.control-engineering.iteration-envelope.v1\0".to_vec();
    push_id(&mut bytes, &envelope.envelope_id)?;
    for digest in [
        envelope.base_commit,
        envelope.base_tree,
        envelope.objective_digest,
        envelope.grammar_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&envelope.maximum_files.to_be_bytes());
    bytes.extend_from_slice(&envelope.maximum_diff_bytes.to_be_bytes());
    bytes.extend_from_slice(&envelope.maximum_candidates.to_be_bytes());
    bytes.push(envelope.maximum_parallel_sandboxes);
    bytes.extend_from_slice(&envelope.expiry_unix_seconds.to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

pub fn parameter_iteration_proposal_id_v1(
    envelope: &IterationEnvelopeV1,
    coverage: &GeneratorCoverageReceiptV1,
    request: &ParameterPlasticityProductRequestV1,
) -> Result<StableId, SelfIterationPlasticityErrorV1> {
    let mut bytes = b"hepta.control-engineering.parameter-iteration.v2\0".to_vec();
    bytes.extend_from_slice(iteration_envelope_digest_v1(envelope)?.as_array());
    bytes.extend_from_slice(
        Digest32::of_bytes(&plasticity_admission_signing_payload_v1(&request.admission)).as_array(),
    );
    bytes.extend_from_slice(coverage.coverage_digest.as_array());
    bytes.extend_from_slice(request.generated.generator_digest.as_array());
    bytes.extend_from_slice(request.generated.selected_artifact_digest.as_array());
    push_id(&mut bytes, &request.generated.window.window_id)?;
    bytes.extend_from_slice(request.generated.window.window_digest.as_array());
    bytes.extend_from_slice(&request.admission.baseline_generation.get().to_be_bytes());
    bytes.extend_from_slice(&request.admission.candidate_generation.get().to_be_bytes());
    StableId::new(format!(
        "plasticity:iteration:{}",
        Digest32::of_bytes(&bytes)
    ))
    .map_err(|_| SelfIterationPlasticityErrorV1::ProposalIdentity)
}

pub fn topology_iteration_proposal_id_v1(
    envelope: &IterationEnvelopeV1,
    request: &TopologyPlasticityProductRequestV1,
) -> Result<StableId, SelfIterationPlasticityErrorV1> {
    let generation = topology_generation_signing_payload_v1(request)
        .map_err(|_| SelfIterationPlasticityErrorV1::TopologyGeneration)?;
    let mut bytes = b"hepta.control-engineering.topology-iteration.v2\0".to_vec();
    bytes.extend_from_slice(iteration_envelope_digest_v1(envelope)?.as_array());
    bytes.extend_from_slice(
        Digest32::of_bytes(&topology_admission_signing_payload_v1(&request.admission)).as_array(),
    );
    bytes.extend_from_slice(Digest32::of_bytes(&generation).as_array());
    StableId::new(format!(
        "topology:iteration:{}",
        Digest32::of_bytes(&bytes)
    ))
    .map_err(|_| SelfIterationPlasticityErrorV1::ProposalIdentity)
}

pub fn validate_self_iteration_parameter_bindings_v1(
    submission: &SelfIterationParameterSubmissionV1,
    now: u64,
) -> Result<Digest32, SelfIterationPlasticityErrorV1> {
    validate_deadline(
        &submission.envelope,
        submission.deadline_unix_seconds,
        now,
    )?;
    validate_parameter_source_bindings(submission)
}

fn validate_parameter_source_bindings(
    submission: &SelfIterationParameterSubmissionV1,
) -> Result<Digest32, SelfIterationPlasticityErrorV1> {
    let envelope_digest = iteration_envelope_digest_v1(&submission.envelope)?;
    let request = &submission.request;
    if request.generated.candidates.len() > usize::from(submission.envelope.maximum_candidates) {
        return Err(SelfIterationPlasticityErrorV1::CandidateBudgetExceeded);
    }
    if submission.coverage != request.coverage
        || submission.coverage_attestation != request.coverage_attestation
    {
        return Err(SelfIterationPlasticityErrorV1::Binding("product coverage"));
    }
    verify_generator_coverage_receipt_v1(
        &request.generator_profile,
        &request.generated,
        &submission.coverage,
    )?;
    let coverage = &submission.coverage;
    if submission.envelope.objective_digest != request.admission.objective_digest
        || submission.envelope.grammar_digest != coverage.mutation_grammar_digest
        || submission.envelope.grammar_digest
            != request
                .generator_profile
                .mutation_policy
                .mutation_grammar_digest
        || coverage.selected_artifact_digest != request.generated.selected_artifact_digest
        || coverage.window != request.generated.window
        || coverage.owner_frontier_digest != request.admission.owner_evidence_set_digest
        || request.admission.selected_artifact_digest != request.generated.selected_artifact_digest
        || request.admission.window != request.generated.window
        || request.admission.generator_digest != request.generated.generator_digest
        || request.admission.generator_coverage_digest != coverage.coverage_digest
        || request.admission.baseline_generation.next()
            != Ok(request.admission.candidate_generation)
    {
        return Err(SelfIterationPlasticityErrorV1::Binding(
            "frozen parameter iteration",
        ));
    }
    let has_update = request
        .generated
        .candidates
        .iter()
        .any(|candidate| candidate.kind == ParameterCandidateKindV2::Update);
    if matches!(
        coverage.terminal,
        GeneratorCoverageTerminalV1::ZeroEligibleSignals
            | GeneratorCoverageTerminalV1::PolicyDisabledUpdates
            | GeneratorCoverageTerminalV1::NoAdmissibleUpdate
    ) && (has_update || request.no_change_attestation.is_none())
    {
        return Err(SelfIterationPlasticityErrorV1::Binding(
            "dedicated no-update terminal",
        ));
    }
    if request.proposal_id
        != parameter_iteration_proposal_id_v1(&submission.envelope, coverage, request)?
    {
        return Err(SelfIterationPlasticityErrorV1::ProposalIdentity);
    }
    Ok(envelope_digest)
}

pub fn authenticate_self_iteration_parameter_v1(
    submission: &SelfIterationParameterSubmissionV1,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<Digest32, SelfIterationPlasticityErrorV1> {
    let envelope_digest = validate_self_iteration_parameter_bindings_v1(submission, now)?;
    let coverage_payload = generator_coverage_signing_payload_v1(&submission.coverage);
    let coverage_observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &submission.coverage_attestation,
            &coverage_payload,
            now,
        )
        .map_err(SelfIterationPlasticityErrorV1::CoverageEvidence)?;
    let admission_payload = plasticity_admission_signing_payload_v1(&submission.request.admission);
    let admission_observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &submission.request.admission_attestation,
            &admission_payload,
            now,
        )
        .map_err(SelfIterationPlasticityErrorV1::AdmissionEvidence)?;
    if coverage_observer.principal() != admission_observer.principal()
        || submission.coverage_attestation.objective_digest
            != submission.envelope.objective_digest
        || submission.request.admission_attestation.objective_digest
            != submission.envelope.objective_digest
    {
        return Err(SelfIterationPlasticityErrorV1::Binding(
            "coverage/admission observer",
        ));
    }
    Ok(envelope_digest)
}

pub fn validate_self_iteration_topology_bindings_v1(
    submission: &SelfIterationTopologySubmissionV1,
    now: u64,
) -> Result<Digest32, SelfIterationPlasticityErrorV1> {
    validate_deadline(
        &submission.envelope,
        submission.deadline_unix_seconds,
        now,
    )?;
    validate_topology_source_bindings(submission)
}

fn validate_topology_source_bindings(
    submission: &SelfIterationTopologySubmissionV1,
) -> Result<Digest32, SelfIterationPlasticityErrorV1> {
    let envelope_digest = iteration_envelope_digest_v1(&submission.envelope)?;
    let request = &submission.request;
    // Topology V2 emits one no-change candidate and one candidate per change.
    if request.changes.len().checked_add(1).is_none_or(|count| {
        count > usize::from(submission.envelope.maximum_candidates)
    }) {
        return Err(SelfIterationPlasticityErrorV1::CandidateBudgetExceeded);
    }
    let generation = topology_generation_signing_payload_v1(request)
        .map_err(|_| SelfIterationPlasticityErrorV1::TopologyGeneration)?;
    if submission.envelope.objective_digest != request.admission.objective_digest
        || request.admission.selected_artifact_digest != request.selected_artifact_digest
        || request.admission.window != request.window
        || request.admission.baseline_generation != request.baseline_generation
        || request.admission.candidate_generation != request.candidate_generation
        || request.admission.generation_digest != Digest32::of_bytes(&generation)
        || request.rollback_predecessor_digest != request.selected_artifact_digest
        || request.baseline_generation.next() != Ok(request.candidate_generation)
    {
        return Err(SelfIterationPlasticityErrorV1::Binding(
            "frozen topology iteration",
        ));
    }
    if request.proposal_id
        != topology_iteration_proposal_id_v1(&submission.envelope, request)?
    {
        return Err(SelfIterationPlasticityErrorV1::ProposalIdentity);
    }
    Ok(envelope_digest)
}

pub fn finalize_self_iteration_parameter_receipt_v1(
    submission: &SelfIterationParameterSubmissionV1,
    product: &ParameterPlasticityProductReceiptV1,
) -> Result<SelfIterationParameterReceiptV1, SelfIterationPlasticityErrorV1> {
    let envelope_digest = validate_parameter_source_bindings(submission)?;
    validate_parameter_product_binding(submission, product)?;
    let terminal = match (submission.coverage.terminal, product.disposition) {
        (
            GeneratorCoverageTerminalV1::UpdateCandidates,
            ParameterPlasticityDispositionV1::UpdateCandidates,
        ) => SelfIterationPlasticityTerminalV1::ParameterCandidatesAppended,
        (
            GeneratorCoverageTerminalV1::NoAdmissibleUpdate,
            ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
        ) => SelfIterationPlasticityTerminalV1::NoAdmissibleParameterUpdate,
        (
            GeneratorCoverageTerminalV1::ZeroEligibleSignals,
            ParameterPlasticityDispositionV1::ZeroEligibleSignals,
        ) => SelfIterationPlasticityTerminalV1::ZeroEligibleSignals,
        (
            GeneratorCoverageTerminalV1::PolicyDisabledUpdates,
            ParameterPlasticityDispositionV1::PolicyDisabledUpdates,
        ) => SelfIterationPlasticityTerminalV1::PolicyDisabledUpdates,
        _ => return Err(SelfIterationPlasticityErrorV1::Binding("product terminal")),
    };
    let mut receipt = SelfIterationParameterReceiptV1 {
        envelope_digest,
        coverage_receipt_digest: submission.coverage.coverage_digest,
        proposal_id: product.proposal.proposal_id.clone(),
        proposal_digest: product.proposal.proposal_digest,
        registry_sequence: product.registry.sequence,
        registry_frame_digest: product.registry.frame_digest,
        committed_anchor_frame_digest: product.committed_registry_anchor.frame_digest,
        product_composition_digest: product.composition_digest,
        terminal,
        receipt_digest: Digest32::ZERO,
    };
    receipt.receipt_digest = digest_parameter_receipt(&receipt);
    Ok(receipt)
}

pub fn finalize_self_iteration_topology_receipt_v1(
    submission: &SelfIterationTopologySubmissionV1,
    product: &TopologyPlasticityProductReceiptV1,
) -> Result<SelfIterationTopologyReceiptV1, SelfIterationPlasticityErrorV1> {
    let envelope_digest = validate_topology_source_bindings(submission)?;
    validate_topology_product_binding(submission, product)?;
    let mut receipt = SelfIterationTopologyReceiptV1 {
        envelope_digest,
        proposal_id: product.governed.proposal.proposal_id.clone(),
        proposal_digest: product.governed.proposal.proposal_digest,
        registry_sequence: product.durable.sequence,
        registry_frame_digest: product.durable.frame_digest,
        committed_anchor_frame_digest: product.next_registry_anchor.frame_digest,
        product_composition_digest: product.composition_digest,
        terminal: SelfIterationPlasticityTerminalV1::TopologyCandidatesAppended,
        receipt_digest: Digest32::ZERO,
    };
    receipt.receipt_digest = digest_topology_receipt(&receipt);
    Ok(receipt)
}

fn signed_evidence_digest(evidence: &SignedLearningEvidenceV1) -> Digest32 {
    let mut bytes = evidence.signing_bytes();
    bytes.extend_from_slice(&evidence.signature);
    Digest32::of_bytes(&bytes)
}

fn validate_parameter_product_binding(
    submission: &SelfIterationParameterSubmissionV1,
    product: &ParameterPlasticityProductReceiptV1,
) -> Result<(), SelfIterationPlasticityErrorV1> {
    let request = &submission.request;
    let expected = propose_v2(ParameterProposalRequestV2 {
        proposal_id: request.proposal_id.clone(),
        proposer_id: request.generator_attestation.principal_id.clone(),
        evaluator_id: product.proposal.evaluator_id.clone(),
        selected_artifact_digest: request.generated.selected_artifact_digest,
        window: request.generated.window.clone(),
        baseline_generation: request.admission.baseline_generation,
        candidate_generation: request.admission.candidate_generation,
        dataset_digest: request.admission.dataset_digest,
        update_rule_digest: request.admission.update_rule_digest,
        modulator_digest: request.admission.modulator_digest,
        modulator_broadcast_digest: request.admission.modulator_broadcast_digest,
        eligibility_digest: request.admission.eligibility_digest,
        evaluation_digest: product.evaluation_digest,
        rollback_predecessor_digest: request.admission.selected_artifact_digest,
        norm_layers: request.generated.norm_layers.clone(),
        candidates: request.generated.candidates.clone(),
    })
    .map_err(|_| SelfIterationPlasticityErrorV1::Binding("parameter proposal"))?;
    let generator_digest = signed_evidence_digest(&request.generator_attestation);
    let admission_digest = signed_evidence_digest(&request.admission_attestation);
    let coverage_digest = signed_evidence_digest(&request.coverage_attestation);
    let evaluator_matches = match product.disposition {
        ParameterPlasticityDispositionV1::UpdateCandidates => {
            !request.evaluations.is_empty()
                && request.evaluations.iter().all(|evaluation| {
                    evaluation.bundle.evaluator.principal_id == expected.evaluator_id
                        && evaluation.evidence.evaluator_bundle.principal_id
                            == expected.evaluator_id
                })
        }
        _ => request.no_change_attestation.as_ref().is_some_and(|evidence| {
            evidence.principal_id == expected.evaluator_id
        }),
    };
    if product.proposal != expected
        || !evaluator_matches
        || product.generator_authentication_digest != generator_digest
        || product.admission_authentication_digest != admission_digest
        || product.coverage_authentication_digest != coverage_digest
        || product.coverage_digest != request.coverage.coverage_digest
        || product.registry.proposal_id != expected.proposal_id
        || product.registry.proposal_digest != expected.proposal_digest
        || product.registry.selected_artifact_digest != expected.selected_artifact_digest
        || product.registry.window_id != expected.window.window_id
        || product.registry.registry_scope_digest.is_zero()
        || product.registry.writer_fence == 0
        || product.registry.sequence == 0
        || product.registry.frame_digest.is_zero()
        || product.registry.predecessor_frame_digest != request.expected_registry_predecessor
        || product.registry.authority.grants_any()
        || product.committed_registry_anchor.sequence != product.registry.sequence
        || product.committed_registry_anchor.frame_digest != product.registry.frame_digest
    {
        return Err(SelfIterationPlasticityErrorV1::Binding("parameter product receipt"));
    }
    let mut composition = b"hepta.intelligence.plasticity-composition.v1\0".to_vec();
    composition.push(match product.disposition {
        ParameterPlasticityDispositionV1::UpdateCandidates => 0,
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate => 1,
        ParameterPlasticityDispositionV1::ZeroEligibleSignals => 2,
        ParameterPlasticityDispositionV1::PolicyDisabledUpdates => 3,
    });
    for digest in [
        expected.proposal_digest,
        product.registry.frame_digest,
        product.committed_registry_anchor.frame_digest,
        request.generated.generator_digest,
        generator_digest,
        admission_digest,
        coverage_digest,
        request.coverage.coverage_digest,
        product.evaluation_digest,
    ] {
        composition.extend_from_slice(digest.as_array());
    }
    if Digest32::of_bytes(&composition) != product.composition_digest {
        return Err(SelfIterationPlasticityErrorV1::Binding("parameter composition"));
    }
    Ok(())
}

fn validate_topology_product_binding(
    submission: &SelfIterationTopologySubmissionV1,
    product: &TopologyPlasticityProductReceiptV1,
) -> Result<(), SelfIterationPlasticityErrorV1> {
    let request = &submission.request;
    let generator_digest = signed_evidence_digest(&request.generator_attestation);
    let observer_digest = signed_evidence_digest(&request.observer_attestation);
    let evaluator_digest = signed_evidence_digest(&request.evaluator_attestation);
    let expected = propose_topology_v2(TopologyProposalRequestV2 {
        proposal_id: request.proposal_id.clone(),
        proposer_id: request.generator_attestation.principal_id.clone(),
        evaluator_id: request.evaluator_attestation.principal_id.clone(),
        selected_artifact_digest: request.selected_artifact_digest,
        window: request.window.clone(),
        baseline_generation: request.baseline_generation,
        candidate_generation: request.candidate_generation,
        evaluation_digest: evaluator_digest,
        rollback_predecessor_digest: request.rollback_predecessor_digest,
        changes: request.changes.clone(),
    })
    .map_err(|_| SelfIterationPlasticityErrorV1::Binding("topology proposal"))?;
    if expected.candidates.len() > usize::from(submission.envelope.maximum_candidates) {
        return Err(SelfIterationPlasticityErrorV1::CandidateBudgetExceeded);
    }
    let governed = admit_governed_topology_v1(
        expected,
        request.handoffs.clone(),
        observer_digest,
        evaluator_digest,
    )
    .map_err(|_| SelfIterationPlasticityErrorV1::Binding("topology governance"))?;
    if product.governed != governed
        || product.generator_authentication_digest != generator_digest
        || product.observer_authentication_digest != observer_digest
        || product.evaluator_authentication_digest != evaluator_digest
        || product.durable.proposal_id != governed.proposal.proposal_id
        || product.durable.proposal_digest != governed.proposal.proposal_digest
        || product.durable.admission_digest != governed.admission_digest
        || product.durable.sequence == 0
        || product.durable.frame_digest.is_zero()
        || product.durable.predecessor_frame_digest != request.expected_registry_predecessor
        || product.durable.authority.grants_any()
        || product.next_registry_anchor.sequence != product.durable.sequence
        || product.next_registry_anchor.frame_digest != product.durable.frame_digest
    {
        return Err(SelfIterationPlasticityErrorV1::Binding("topology product receipt"));
    }
    let mut composition = b"hepta.intelligence.topology-composition.v1\0".to_vec();
    for digest in [
        governed.admission_digest,
        product.durable.frame_digest,
        product.next_registry_anchor.frame_digest,
        generator_digest,
        observer_digest,
        evaluator_digest,
    ] {
        composition.extend_from_slice(digest.as_array());
    }
    if Digest32::of_bytes(&composition) != product.composition_digest {
        return Err(SelfIterationPlasticityErrorV1::Binding("topology composition"));
    }
    Ok(())
}


fn validate_deadline(
    envelope: &IterationEnvelopeV1,
    deadline_unix_seconds: u64,
    now: u64,
) -> Result<(), SelfIterationPlasticityErrorV1> {
    envelope
        .validate()
        .map_err(SelfIterationPlasticityErrorV1::InvalidEnvelope)?;
    if deadline_unix_seconds == 0 || deadline_unix_seconds > envelope.expiry_unix_seconds {
        return Err(SelfIterationPlasticityErrorV1::InvalidDeadline);
    }
    if now == 0 || now >= deadline_unix_seconds || now >= envelope.expiry_unix_seconds {
        return Err(SelfIterationPlasticityErrorV1::Expired);
    }
    Ok(())
}

fn digest_parameter_receipt(receipt: &SelfIterationParameterReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.control-engineering.parameter-iteration-receipt.v1\0".to_vec();
    for digest in [
        receipt.envelope_digest,
        receipt.coverage_receipt_digest,
        receipt.proposal_digest,
        receipt.registry_frame_digest,
        receipt.committed_anchor_frame_digest,
        receipt.product_composition_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(receipt.proposal_id.as_str().as_bytes());
    bytes.extend_from_slice(&receipt.registry_sequence.to_be_bytes());
    bytes.push(receipt.terminal.tag());
    Digest32::of_bytes(&bytes)
}

fn digest_topology_receipt(receipt: &SelfIterationTopologyReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.control-engineering.topology-iteration-receipt.v1\0".to_vec();
    for digest in [
        receipt.envelope_digest,
        receipt.proposal_digest,
        receipt.registry_frame_digest,
        receipt.committed_anchor_frame_digest,
        receipt.product_composition_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(receipt.proposal_id.as_str().as_bytes());
    bytes.extend_from_slice(&receipt.registry_sequence.to_be_bytes());
    bytes.push(receipt.terminal.tag());
    Digest32::of_bytes(&bytes)
}

fn push_id(
    bytes: &mut Vec<u8>,
    value: &StableId,
) -> Result<(), SelfIterationPlasticityErrorV1> {
    let raw = value.as_str().as_bytes();
    let length =
        u32::try_from(raw.len()).map_err(|_| SelfIterationPlasticityErrorV1::Arithmetic)?;
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(raw);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn id(value: &str) -> StableId {
        StableId::new(value).expect("valid id")
    }
    fn digest(value: u8) -> Digest32 {
        Digest32::from_array([value; 32])
    }

    fn envelope() -> IterationEnvelopeV1 {
        IterationEnvelopeV1 {
            envelope_id: id("iteration:envelope:1"),
            base_commit: digest(1),
            base_tree: digest(2),
            objective_digest: digest(3),
            grammar_digest: digest(4),
            maximum_files: 10,
            maximum_diff_bytes: 1_024,
            maximum_candidates: 4,
            maximum_parallel_sandboxes: 2,
            expiry_unix_seconds: 100,
        }
    }

    #[test]
    fn envelope_digest_binds_every_budget_and_expiry() {
        let mut value = envelope();
        let base = iteration_envelope_digest_v1(&value).expect("digest");
        value.maximum_diff_bytes += 1;
        assert_ne!(
            base,
            iteration_envelope_digest_v1(&value).expect("changed digest")
        );
        value.maximum_diff_bytes -= 1;
        value.expiry_unix_seconds += 1;
        assert_ne!(
            base,
            iteration_envelope_digest_v1(&value).expect("expiry digest")
        );
    }

    #[test]
    fn deadline_cannot_extend_or_outlive_envelope() {
        let value = envelope();
        assert!(validate_deadline(&value, 100, 10).is_ok());
        assert!(matches!(
            validate_deadline(&value, 101, 10),
            Err(SelfIterationPlasticityErrorV1::InvalidDeadline)
        ));
        assert!(matches!(
            validate_deadline(&value, 100, 101),
            Err(SelfIterationPlasticityErrorV1::Expired)
        ));
    }
}

#[cfg(test)]
#[path = "self_iteration_bindings_tests.rs"]
mod binding_tests;

