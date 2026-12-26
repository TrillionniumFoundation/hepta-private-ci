//! Request-bound consumption of independently signed evaluation evidence.
//!
//! These are in-process host inputs, not a new wire protocol or trust issuer.
//! The host supplies already activated learning trust; request data never does.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence_eval::EvaluationRequest;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_intelligence_eval::IndependentEvaluationBundleV1;
use codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1;
use codex_hepta_intelligence_eval::MetricRoleContractV2;
use codex_hepta_intelligence_eval::ProductEvaluationError;
use codex_hepta_intelligence_eval::ProductQualificationReceiptV1;
use codex_hepta_intelligence_eval::ProductTimingEvidenceV1;
use codex_hepta_intelligence_eval::SignedEvaluationError;
use codex_hepta_intelligence_eval::SignedEvaluationEvidenceV1;
use codex_hepta_intelligence_eval::revalidate_product_qualification_v1;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Data supplied by the evaluator. Every field is checked again at its use site.
#[derive(Clone, Debug)]
pub struct AgentdSignedEvaluationV1 {
    pub qualification: ProductQualificationReceiptV1,
    pub bundle: IndependentEvaluationBundleV1,
    pub roles: Vec<MetricRoleContractV2>,
    pub evidence: SignedEvaluationEvidenceV1,
    pub use_attestation: SignedLearningEvidenceV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdEvaluationBindingV1 {
    pub run_id: StableId,
    pub objective_digest: Digest32,
    pub snapshot_digest: Digest32,
    pub context_receipt_digest: Digest32,
    pub candidate_set_digest: Digest32,
    pub selected_candidate_id: StableId,
}

/// Host-owned access to independently qualified, selected-candidate evidence.
/// Called only after the actual context is compiled. Implementations obtain an
/// evaluator's attestation for this exact use, within the remaining budget;
/// they must not relabel another candidate's qualification or repeat holdout
/// evaluation for each online use. Returned evidence still passes the existing
/// activated-trust, current-owner and qualification checks.
pub trait AgentdSelectedEvaluationPortV1: Send {
    fn material_for_use(
        &mut self,
        binding: &AgentdEvaluationBindingV1,
        remaining_micros: u64,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1>;
}

pub(super) enum AgentdEvaluationMaterialV1 {
    Prebuilt(Box<AgentdSignedEvaluationV1>),
    ForSelected(Box<dyn AgentdSelectedEvaluationPortV1>),
}

pub(super) struct AgentdEvaluationSourceV1 {
    pub run_id: StableId,
    pub current_owner: CurrentOwnerStateV1,
    pub trust: Arc<ActivatedLearningTrustV1>,
    pub material: AgentdEvaluationMaterialV1,
}

impl AgentdEvaluationSourceV1 {
    pub(super) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        legacy_request: EvaluationRequest,
    ) -> Result<Digest32, CanonicalPortFailureV1> {
        let started = Instant::now();
        let reject = |label| super::AgentdOwnerPortsV1::reject(input.stage, label);
        let timed_out = || CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::TimedOut,
            evidence_digest: Digest32::of_bytes(b"hepta.agentd.selected-evaluation-timeout.v1"),
        };
        let budget = Duration::from_micros(input.budget_micros);
        let signed = match self.material {
            AgentdEvaluationMaterialV1::Prebuilt(signed) => {
                if legacy_request.objective_digest != input.objective_digest
                    || &legacy_request.candidate_id != candidate
                {
                    return Err(reject("evaluation binding"));
                }
                *signed
            }
            AgentdEvaluationMaterialV1::ForSelected(mut port) => {
                if self.run_id != input.run_id
                    || input.stage != CanonicalStageV1::EvaluationAdmitted
                {
                    return Err(reject("selected evaluation binding"));
                }
                let binding = AgentdEvaluationBindingV1 {
                    run_id: self.run_id.clone(),
                    objective_digest: input.objective_digest,
                    snapshot_digest: input.snapshot_digest,
                    context_receipt_digest: input.predecessor_digest,
                    candidate_set_digest: input.candidate_set_digest,
                    selected_candidate_id: candidate.clone(),
                };
                let remaining_micros = budget
                    .checked_sub(started.elapsed())
                    .and_then(|remaining| u64::try_from(remaining.as_micros()).ok())
                    .filter(|remaining| *remaining > 0)
                    .ok_or_else(timed_out)?;
                port.material_for_use(&binding, remaining_micros)?
            }
        };
        if started.elapsed() >= budget {
            return Err(timed_out());
        }
        let now = super::wall_clock_ms().map_err(|_| reject("evaluation clock"))?;
        let session = AgentdEvaluationSessionV1 {
            run_id: self.run_id,
            current_owner: self.current_owner,
            trust: self.trust,
            signed,
        };
        let receipt = session
            .evaluate(input, candidate, now)
            .map_err(|_| reject("signed evaluation binding or evidence"))?;
        if started.elapsed() >= budget {
            return Err(timed_out());
        }
        Ok(receipt)
    }
}

/// Legacy V1 signing preimage retained for existing format consumers.
/// Canonical Agentd evaluation consumption requires the V2 qualification-bound payload.
pub fn intelligence_evaluation_binding_payload_v1(
    binding: &AgentdEvaluationBindingV1,
    evidence: &SignedEvaluationEvidenceV1,
) -> Result<Vec<u8>, AgentdIntelligenceEvaluationError> {
    let digests = [
        binding.objective_digest,
        binding.snapshot_digest,
        binding.context_receipt_digest,
        binding.candidate_set_digest,
    ];
    if digests.iter().any(|digest| digest.is_zero()) {
        return Err(AgentdIntelligenceEvaluationError::Binding);
    }
    let mut bytes = b"hepta.agentd.evaluation-use.v1\0".to_vec();
    for id in [&binding.run_id, &binding.selected_candidate_id] {
        let length = u64::try_from(id.as_str().len())
            .map_err(|_| AgentdIntelligenceEvaluationError::Binding)?;
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    for signed in [&evidence.generator_plan, &evidence.evaluator_bundle] {
        bytes.extend_from_slice(Digest32::of_bytes(&signed.signing_bytes()).as_array());
        bytes.extend_from_slice(&signed.signature);
    }
    Ok(bytes)
}

/// Canonical bytes the existing evaluator signs for this one actual prepared use.
/// A generic qualification signature cannot be replayed for a different context.
pub fn intelligence_evaluation_binding_payload_v2(
    binding: &AgentdEvaluationBindingV1,
    evidence: &SignedEvaluationEvidenceV1,
    qualification: &ProductQualificationReceiptV1,
) -> Result<Vec<u8>, AgentdIntelligenceEvaluationError> {
    qualification
        .validate_integrity()
        .map_err(AgentdIntelligenceEvaluationError::Qualification)?;
    let digests = [
        binding.objective_digest,
        binding.snapshot_digest,
        binding.context_receipt_digest,
        binding.candidate_set_digest,
    ];
    if digests.iter().any(|digest| digest.is_zero()) {
        return Err(AgentdIntelligenceEvaluationError::Binding);
    }
    let mut bytes = b"hepta.agentd.evaluation-use.v2\0".to_vec();
    for id in [&binding.run_id, &binding.selected_candidate_id] {
        let length = u64::try_from(id.as_str().len())
            .map_err(|_| AgentdIntelligenceEvaluationError::Binding)?;
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(qualification.evidence_digest.as_array());
    bytes.extend_from_slice(qualification.publication_digest.as_array());
    for signed in [&evidence.generator_plan, &evidence.evaluator_bundle] {
        bytes.extend_from_slice(Digest32::of_bytes(&signed.signing_bytes()).as_array());
        bytes.extend_from_slice(&signed.signature);
    }
    Ok(bytes)
}

pub(super) struct AgentdEvaluationSessionV1 {
    pub run_id: StableId,
    pub current_owner: CurrentOwnerStateV1,
    pub trust: Arc<ActivatedLearningTrustV1>,
    pub signed: AgentdSignedEvaluationV1,
}

impl AgentdEvaluationSessionV1 {
    pub(super) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> Result<Digest32, AgentdIntelligenceEvaluationError> {
        if input.run_id != self.run_id
            || input.stage != CanonicalStageV1::EvaluationAdmitted
            || self.current_owner.owner_id.as_str() != "learning.eval"
            || self.signed.bundle.objective_digest != input.objective_digest
            || &self.signed.bundle.candidate_id != candidate
            || self.signed.use_attestation.authority_epoch != self.current_owner.authority_epoch
        {
            return Err(AgentdIntelligenceEvaluationError::Binding);
        }
        let binding = AgentdEvaluationBindingV1 {
            run_id: self.run_id,
            objective_digest: input.objective_digest,
            snapshot_digest: input.snapshot_digest,
            context_receipt_digest: input.predecessor_digest,
            candidate_set_digest: input.candidate_set_digest,
            selected_candidate_id: candidate.clone(),
        };
        let payload = intelligence_evaluation_binding_payload_v2(
            &binding,
            &self.signed.evidence,
            &self.signed.qualification,
        )?;
        let verified = self
            .trust
            .verifier()
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &self.signed.use_attestation,
                &payload,
                now,
            )
            .map_err(AgentdIntelligenceEvaluationError::Evidence)?;
        if verified.principal() != &self.signed.bundle.evaluator
            || verified.principal().signing_key_digest != self.current_owner.key_digest
        {
            return Err(AgentdIntelligenceEvaluationError::Binding);
        }
        let result = revalidate_product_qualification_v1(
            &self.signed.qualification,
            self.signed.bundle,
            self.signed.roles,
            &self.signed.evidence,
            ProductTimingEvidenceV1::Qualification,
            self.trust.verifier(),
            now,
        )
        .map_err(|error| match error {
            ProductEvaluationError::Signed(error) => {
                AgentdIntelligenceEvaluationError::Evaluation(error)
            }
            error => AgentdIntelligenceEvaluationError::Qualification(error),
        })?;
        if result.decision.authority.grants_any()
            || result.decision.disposition
                != IndependentEvaluationDispositionV1::EligibleForIndependentSelection
        {
            return Err(AgentdIntelligenceEvaluationError::Ineligible);
        }
        let mut receipt = b"hepta.agentd.evaluation-consumption.v2\0".to_vec();
        receipt.extend_from_slice(Digest32::of_bytes(&payload).as_array());
        receipt.extend_from_slice(self.signed.qualification.evidence_digest.as_array());
        receipt.extend_from_slice(self.signed.qualification.publication_digest.as_array());
        receipt.extend_from_slice(result.authentication_digest.as_array());
        receipt.extend_from_slice(self.trust.distribution_digest().as_array());
        receipt.extend_from_slice(&self.signed.use_attestation.signature);
        Ok(Digest32::of_bytes(&receipt))
    }
}

#[derive(Debug)]
pub enum AgentdIntelligenceEvaluationError {
    Binding,
    Ineligible,
    Evidence(SignedEvidenceError),
    Evaluation(SignedEvaluationError),
    Qualification(ProductEvaluationError),
    Product(codex_hepta_intelligence_eval::product_source16d_v1::ProductEvaluationError),
}

impl fmt::Display for AgentdIntelligenceEvaluationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for AgentdIntelligenceEvaluationError {}
