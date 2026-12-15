//! Explicit consumption of a published product qualification by Agentd.
//!
//! This is an in-process adapter, not a trust issuer or FinalUse authority. The
//! legacy signed-bundle entry points retain their existing signing contracts.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1;
use codex_hepta_intelligence_eval::ProductEvaluationError;
use codex_hepta_intelligence_eval::ProductQualificationReceiptV1;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::DatasetReceiptError;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdEvaluationBindingV1;
use super::AgentdEvaluationSessionV1;
use super::AgentdIntelligenceOwnerInputsV1;
use super::AgentdIntelligenceProductError;
use super::AgentdIntelligenceProductOutcomeV1;
use super::AgentdIntelligenceProductRunnerV1;
use super::AgentdOwnerPortsV1;

/// A terminal ProductRunner receipt and a fresh evaluator attestation for its
/// exact prepared use. The dataset envelope is revalidated at consumption.
#[derive(Clone, Debug)]
pub struct AgentdProductEvaluationV1 {
    pub qualification: ProductQualificationReceiptV1,
    pub dataset: DatasetSnapshotReceiptV3,
    pub use_attestation: SignedLearningEvidenceV1,
}

/// New signer contract; never reinterpret an existing evaluation-use.v1 signature.
pub fn intelligence_product_evaluation_binding_payload_v1(
    binding: &AgentdEvaluationBindingV1,
    qualification: &ProductQualificationReceiptV1,
) -> Result<Vec<u8>, AgentdProductEvaluationError> {
    qualification
        .validate_integrity()
        .map_err(AgentdProductEvaluationError::Qualification)?;
    let digests = [
        binding.objective_digest,
        binding.snapshot_digest,
        binding.context_receipt_digest,
        binding.candidate_set_digest,
    ];
    if digests.iter().any(|digest| digest.is_zero())
        || binding.objective_digest != qualification.objective_digest
        || binding.selected_candidate_id != qualification.candidate_id
    {
        return Err(AgentdProductEvaluationError::Binding);
    }
    let mut bytes = b"hepta.agentd.product-evaluation-use.v1\0".to_vec();
    for id in [&binding.run_id, &binding.selected_candidate_id] {
        let length = u64::try_from(id.as_str().len())
            .map_err(|_| AgentdProductEvaluationError::Binding)?;
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    for digest in digests.into_iter().chain([
        qualification.evidence_digest,
        qualification.publication_digest,
        qualification.decision.authentication_digest,
        qualification.decision.trust_digest,
    ]) {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(bytes)
}

pub(super) enum AgentdEvaluationModeV1 {
    Signed,
    Product(Box<AgentdProductEvaluationV1>),
}

pub(super) enum AgentdOwnerEvaluationSessionV1 {
    Signed(Box<AgentdEvaluationSessionV1>),
    Product(Box<AgentdProductEvaluationSessionV1>),
}

impl AgentdOwnerEvaluationSessionV1 {
    pub(super) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> Result<Digest32, CanonicalPortFailureV1> {
        match self {
            Self::Signed(session) => session.evaluate(input, candidate, now).map_err(|_| {
                AgentdOwnerPortsV1::reject(input.stage, "signed evaluation binding or evidence")
            }),
            Self::Product(session) => session.evaluate(input, candidate, now).map_err(|_| {
                AgentdOwnerPortsV1::reject(input.stage, "product qualification binding or evidence")
            }),
        }
    }
}

pub(super) struct AgentdProductEvaluationSessionV1 {
    pub run_id: StableId,
    pub current_owner: CurrentOwnerStateV1,
    pub trust: Arc<ActivatedLearningTrustV1>,
    pub product: AgentdProductEvaluationV1,
}

impl AgentdProductEvaluationSessionV1 {
    fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> Result<Digest32, AgentdProductEvaluationError> {
        let qualification = &self.product.qualification;
        if input.run_id != self.run_id
            || input.stage != CanonicalStageV1::EvaluationAdmitted
            || self.current_owner.owner_id.as_str() != "learning.eval"
            || &qualification.candidate_id != candidate
            || self.product.use_attestation.authority_epoch != self.current_owner.authority_epoch
            || qualification.decision.trust_digest != self.trust.verifier().trust_digest()
        {
            return Err(AgentdProductEvaluationError::Binding);
        }
        qualification
            .generator
            .validate(now)
            .map_err(|_| AgentdProductEvaluationError::Binding)?;
        verify_dataset_snapshot_receipt_v3(&self.product.dataset, now)
            .map_err(AgentdProductEvaluationError::Dataset)?;
        let dataset = &self.product.dataset.snapshot;
        if dataset.dataset_digest != qualification.dataset_digest
            || dataset.objective_digest != qualification.objective_digest
            || qualification.snapshot_ids.as_slice() != [dataset.snapshot_id.clone()]
        {
            return Err(AgentdProductEvaluationError::Binding);
        }
        let binding = AgentdEvaluationBindingV1 {
            run_id: self.run_id,
            objective_digest: input.objective_digest,
            snapshot_digest: input.snapshot_digest,
            context_receipt_digest: input.predecessor_digest,
            candidate_set_digest: input.candidate_set_digest,
            selected_candidate_id: candidate.clone(),
        };
        let payload =
            intelligence_product_evaluation_binding_payload_v1(&binding, qualification)?;
        let verified = self
            .trust
            .verifier()
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &self.product.use_attestation,
                &payload,
                now,
            )
            .map_err(AgentdProductEvaluationError::Evidence)?;
        if verified.principal() != &qualification.evaluator
            || verified.principal().signing_key_digest != self.current_owner.key_digest
        {
            return Err(AgentdProductEvaluationError::Binding);
        }
        if qualification.decision.decision.disposition
            != IndependentEvaluationDispositionV1::EligibleForIndependentSelection
        {
            return Err(AgentdProductEvaluationError::Ineligible);
        }
        let mut receipt = b"hepta.agentd.product-evaluation-consumption.v1\0".to_vec();
        receipt.extend_from_slice(Digest32::of_bytes(&payload).as_array());
        receipt.extend_from_slice(self.trust.distribution_digest().as_array());
        receipt.extend_from_slice(&self.product.use_attestation.signature);
        Ok(Digest32::of_bytes(&receipt))
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    /// Prepare through the existing owner worker, budgets and currentness fences,
    /// requiring a sealed product receipt instead of supplied V2 metric intervals.
    /// This produces an advisory envelope only; run admission and FinalUse remain
    /// separate. Legacy signed evidence must be absent to avoid implicit fallback.
    pub async fn prepare_product_qualified_for_composition(
        &self,
        composition: &crate::RuntimeComposition,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        product: AgentdProductEvaluationV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_for_composition_with_evaluation(
            composition,
            request,
            inputs,
            AgentdEvaluationModeV1::Product(Box::new(product)),
        )
        .await
    }
}

#[derive(Debug)]
pub enum AgentdProductEvaluationError {
    Binding,
    Ineligible,
    Qualification(ProductEvaluationError),
    Dataset(DatasetReceiptError),
    Evidence(SignedEvidenceError),
}

impl fmt::Display for AgentdProductEvaluationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for AgentdProductEvaluationError {}
