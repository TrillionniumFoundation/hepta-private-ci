//! A different purpose from CandidateAdoption/IndependentSelection.
//! This signed finite readiness fact permits the canonical computation to
//! prepare a registered fixture run. It grants no effect or learning authority.

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::SlowPathReasonV1;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_intuition::decide_calibrated_v2;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::sync::Arc;

use crate::BoundedExecutionQualificationV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdEvaluationPurposeV1 {
    IndependentCandidateSelection,
    BoundedRegisteredSoftwareExecution { qualification_digest: Digest32 },
}

pub struct BoundedExecutionUseContextV1<'a> {
    pub run: &'a CanonicalIntelligenceRunRequestV1,
    pub policy: &'a CalibratedDecisionRequestV1,
    pub prediction: &'a SoftwarePredictionObservationV1,
    pub evaluator_generation: u64,
    pub context_receipt_digest: Digest32,
    pub legal_candidate_set_digest: Digest32,
    pub issued_at: u64,
    pub expires_at: u64,
}

/// Descriptive signing material derived from the actual live prediction and
/// frozen reports. Private fields cannot be filled by a daemon wire request.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum BoundedPolicyDispositionV1 {
    Selected,
    LowConfidenceSlowPath,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BoundedExecutionUseBindingV1 {
    qualification_digest: Digest32,
    objective_class: Digest32,
    registered_episode: String,
    run_id: StableId,
    objective_digest: Digest32,
    snapshot_digest: Digest32,
    context_digest: Digest32,
    candidate_set_digest: Digest32,
    selected_candidate: StableId,
    policy_disposition: BoundedPolicyDispositionV1,
    policy_request_digest: Digest32,
    prediction_digest: Digest32,
    policy_generation: u64,
    body_generation: u64,
    evaluator_generation: u64,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
}

#[derive(Clone, Debug)]
pub struct SignedBoundedExecutionReadinessV1 {
    pub binding: BoundedExecutionUseBindingV1,
    pub evaluator_evidence: SignedLearningEvidenceV1,
}

impl BoundedExecutionQualificationV1 {
    pub fn bind_use(
        &self,
        context: BoundedExecutionUseContextV1<'_>,
    ) -> SemanticPredictionResultV1<BoundedExecutionUseBindingV1> {
        self.require_selected_policy_calibration()?;
        let BoundedExecutionUseContextV1 {
            run,
            policy,
            prediction,
            evaluator_generation,
            context_receipt_digest,
            legal_candidate_set_digest,
            issued_at,
            expires_at,
        } = context;
        let selected_candidate = self.require_selected_policy_input(prediction, policy)?;
        let episode = self.registered_episode(prediction.request())?;
        let detector = self
            .source_pins()
            .get(&std::path::PathBuf::from(
                "experiments/verification_cell_verify1/software_membership.py",
            ))
            .ok_or("actual support detector missing")?;
        if policy.objective_class_digest != self.objective_class_digest()
            || prediction.encoder() != self.encoder()
            || prediction.checkpoint_digest() != self.pins().checkpoint
            || prediction.implementation_digest() != self.implementation_digest()
            || policy.calibration.artifact_digest != self.pins().qualification
            || policy.calibration.measured_ece_ppm != self.measured_ece_ppm()
            || policy.maximum_ece_ppm > 100000
            || policy.ood.artifact_digest != self.pins().membership
            || policy.ood.support_digest != self.pins().workload
            || &policy.ood.detector_digest != detector
            || policy.ood.measured_false_acceptance_ppm != 0
            || policy
                .candidates
                .iter()
                .any(|candidate| candidate.ood_score.raw() != 0)
            || policy.risk_class != RiskClass::Low
        {
            return Err(
                "bounded readiness actual scope, predictor, qualification or input score mismatch"
                    .into(),
            );
        }
        let decision = decide_calibrated_v2(policy.clone())?;
        let policy_disposition = match decision.disposition {
            CalibratedDispositionV1::Selected(ref actual) if actual == &selected_candidate => BoundedPolicyDispositionV1::Selected,
            CalibratedDispositionV1::SlowPath(SlowPathReasonV1::LowConfidence) => BoundedPolicyDispositionV1::LowConfidenceSlowPath,
            _ => return Err("original policy did not select the qualified winner or request its low-confidence slow path".into()),
        };
        let binding = BoundedExecutionUseBindingV1 {
            qualification_digest: self.source_digest(),
            objective_class: self.objective_class_digest(),
            registered_episode: episode.to_owned(),
            run_id: run.run_id.clone(),
            objective_digest: policy.objective_digest,
            snapshot_digest: run.snapshot.digest(),
            context_digest: context_receipt_digest,
            candidate_set_digest: legal_candidate_set_digest,
            selected_candidate,
            policy_disposition,
            policy_request_digest: canonical_calibrated_request_digest_v1(policy)?,
            prediction_digest: prediction.source_digest(),
            policy_generation: policy.policy_generation,
            body_generation: run.snapshot.body_generation().get(),
            evaluator_generation,
            authority_epoch: run.snapshot.authority_epoch(),
            issued_at,
            expires_at,
        };
        binding.require_invocation(run, policy)?;
        binding.signing_bytes()?;
        Ok(binding)
    }
}

impl BoundedExecutionUseBindingV1 {
    pub fn registered_episode(&self) -> &str {
        &self.registered_episode
    }
    pub fn selected_candidate(&self) -> &StableId {
        &self.selected_candidate
    }
    pub fn qualification_digest(&self) -> Digest32 {
        self.qualification_digest
    }
    pub fn signing_bytes(&self) -> SemanticPredictionResultV1<Vec<u8>> {
        if self.issued_at == 0
            || self.expires_at <= self.issued_at
            || self.expires_at - self.issued_at > 300000
            || [
                self.policy_generation,
                self.body_generation,
                self.evaluator_generation,
                self.authority_epoch,
            ]
            .contains(&0)
        {
            return Err("bounded readiness generation or expiry invalid".into());
        }
        let mut bytes = b"hepta.agentd.bounded-registered-software-execution-use.v2".to_vec();
        bytes.push(match self.policy_disposition {
            BoundedPolicyDispositionV1::Selected => 1,
            BoundedPolicyDispositionV1::LowConfidenceSlowPath => 2,
        });
        for id in [
            self.registered_episode.as_str(),
            self.run_id.as_str(),
            self.selected_candidate.as_str(),
        ] {
            bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
            bytes.extend_from_slice(id.as_bytes());
        }
        for digest in [
            self.qualification_digest,
            self.objective_class,
            self.objective_digest,
            self.snapshot_digest,
            self.context_digest,
            self.candidate_set_digest,
            self.policy_request_digest,
            self.prediction_digest,
        ] {
            if digest.is_zero() {
                return Err("bounded readiness original binding missing".into());
            }
            bytes.extend_from_slice(digest.as_array());
        }
        for n in [
            self.policy_generation,
            self.body_generation,
            self.evaluator_generation,
            self.authority_epoch,
            self.issued_at,
            self.expires_at,
        ] {
            bytes.extend_from_slice(&n.to_be_bytes());
        }
        Ok(bytes)
    }

    pub(crate) fn require_invocation(
        &self,
        run: &CanonicalIntelligenceRunRequestV1,
        policy: &CalibratedDecisionRequestV1,
    ) -> SemanticPredictionResultV1<()> {
        let disposition = decide_calibrated_v2(policy.clone())?.disposition;
        let exact_disposition = match (&disposition, self.policy_disposition) {
            (CalibratedDispositionV1::Selected(id), BoundedPolicyDispositionV1::Selected) => {
                id == &self.selected_candidate
            }
            (
                CalibratedDispositionV1::SlowPath(SlowPathReasonV1::LowConfidence),
                BoundedPolicyDispositionV1::LowConfidenceSlowPath,
            ) => true,
            _ => false,
        };
        if !exact_disposition
            || self.run_id != run.run_id
            || policy.decision_id != run.run_id
            || self.objective_digest != run.snapshot.objective_digest()
            || self.objective_digest != policy.objective_digest
            || self.objective_class != policy.objective_class_digest
            || self.snapshot_digest != run.snapshot.digest()
            || self.policy_request_digest != canonical_calibrated_request_digest_v1(policy)?
            || self.policy_generation != policy.policy_generation
            || self.body_generation != run.snapshot.body_generation().get()
            || self.authority_epoch != run.snapshot.authority_epoch()
        {
            return Err(
                "bounded readiness is for a different original run or policy generation".into(),
            );
        }
        Ok(())
    }
    pub(crate) fn require_prediction(
        &self,
        prediction: &SoftwarePredictionObservationV1,
    ) -> SemanticPredictionResultV1<()> {
        if self.prediction_digest != prediction.source_digest()
            || self.run_id.as_str() != prediction.request().request_id
        {
            return Err("bounded readiness substituted its actual live prediction".into());
        }
        Ok(())
    }
}

pub(crate) struct BoundedExecutionEvaluationSessionV1 {
    pub qualification_digest: Digest32,
    pub objective_class: Digest32,
    pub current_owner: CurrentOwnerStateV1,
    pub trust: Arc<ActivatedLearningTrustV1>,
    pub signed: SignedBoundedExecutionReadinessV1,
}

impl BoundedExecutionEvaluationSessionV1 {
    pub(crate) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> SemanticPredictionResultV1<Digest32> {
        let binding = &self.signed.binding;
        if binding.policy_disposition != BoundedPolicyDispositionV1::Selected {
            return Err("low-confidence slow path cannot admit any selected program".into());
        }
        if input.stage != CanonicalStageV1::EvaluationAdmitted
            || self.current_owner.owner_id.as_str() != "learning.eval"
            || binding.qualification_digest != self.qualification_digest
            || binding.objective_class != self.objective_class
            || binding.run_id != input.run_id
            || binding.objective_digest != input.objective_digest
            || binding.snapshot_digest != input.snapshot_digest
            || binding.context_digest != input.predecessor_digest
            || binding.candidate_set_digest != input.candidate_set_digest
            || &binding.selected_candidate != candidate
            || binding.evaluator_generation != self.current_owner.generation.get()
            || binding.authority_epoch != self.current_owner.authority_epoch
            || self.signed.evaluator_evidence.objective_digest != binding.objective_digest
            || self.signed.evaluator_evidence.authority_epoch != binding.authority_epoch
            || now < binding.issued_at
            || now >= binding.expires_at
        {
            return Err(
                "bounded readiness current owner/run/context/support or expiry refused".into(),
            );
        }
        let payload = binding.signing_bytes()?;
        let verified = self.trust.verifier().verify(
            LearningEvidenceRoleV1::Evaluator,
            &self.signed.evaluator_evidence,
            &payload,
            now,
        )?;
        if verified.principal().signing_key_digest != self.current_owner.key_digest {
            return Err("bounded readiness signer is not the current evaluation owner".into());
        }
        // A separate receipt domain prevents interpreting this as the existing
        // independently-superior candidate evaluation authentication digest.
        Ok(Digest32::of_parts(&[
            b"hepta.agentd.bounded-execution-readiness-consumed.v1",
            &payload,
            self.trust.distribution_digest().as_array(),
            &self.signed.evaluator_evidence.signature,
        ]))
    }
}

#[cfg(test)]
#[path = "bounded_execution_readiness_tests.rs"]
mod tests;
