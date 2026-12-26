//! Research-only fixed half-threshold scorer. It receives only the actual
//! owner-committed axis zero, never a label, expected action or training trace.
//! No Generator/Observer product qualification is claimed.
use super::canonical::digest;
use super::canonical::id;
use super::canonical::probability;
use super::canonical::rejected;
use super::contract::Q;
use codex_hepta_agentd::*;
use codex_hepta_intelligence::*;
use codex_hepta_intuition::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use codex_hepta_types::*;
use std::sync::Arc;
use std::sync::Mutex;

pub struct Scorer(
    pub Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    pub CanonicalRiskRuleV1,
);
impl AgentdCellScoringPortV1 for Scorer {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        mut request: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        let checkpoint = features.checkpoint();
        self.0.lock().expect("capture").push(checkpoint.clone());
        let values = checkpoint
            .activation_q24()
            .ok_or_else(|| rejected("actual sparse state missing"))?;
        if values.len() != 5
            || values[1..].iter().any(|v| *v != 0)
            || !(0..=Q).contains(&values[0])
            || request.minimum_confidence.raw() != (Q as u64) << 7
        {
            return Err(rejected("fixed axis zero and half-threshold profile"));
        }
        let activation = values[0];
        request.state_digest = checkpoint.receipt.checkpoint_after;
        // Actual committed activation causally determines calibrated confidence.
        let confidence = (activation as u64) << 8;
        for candidate in &mut request.candidates {
            match candidate.candidate_id.as_str() {
                "action.read" => candidate.calibrated_confidence = probability(confidence),
                "action.read.alternate" => {
                    candidate.calibrated_confidence =
                        probability(ProbabilityQ32::ONE.raw() - confidence)
                }
                _ => {}
            }
        }
        request.completeness.candidate_set_digest =
            canonical_candidate_set_digest_v1(&request.candidates).expect("fresh completeness");
        let profile = CanonicalPolicyProfileV1 {
            profile_id: id("test-profile"),
            policy_digest: request.policy_digest,
            objective_class_digest: request.objective_class_digest,
            generation: request.policy_generation,
            valid_from_sequence: 1,
            expires_after_sequence: 64,
            minimum_confidence: request.minimum_confidence,
            maximum_ece_ppm: request.maximum_ece_ppm,
            maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
            maximum_in_domain_score: request.ood.maximum_in_domain_score,
            risk_rule: self.1,
            scorer: LearnedScorerContractV1 {
                model_digest: digest("scorer"),
                feature_schema_digest: digest("features"),
                output_schema_digest: digest("outputs"),
                score_semantics_digest: digest("semantics"),
                scorer_contract_digest: digest("contract"),
            },
            calibration_dataset_digest: digest("calibration-data"),
            ood_dataset_digest: digest("ood-data"),
            calibration_artifact_digest: request.calibration.artifact_digest,
            ood_artifact_digest: request.ood.artifact_digest,
        };
        let scoring = ScoringCommitmentV2 {
            model_artifact_digest: profile.scorer.model_digest,
            feature_snapshot_digest: features.feature_snapshot_digest(),
            feature_schema_digest: profile.scorer.feature_schema_digest,
            scorer_contract_digest: profile.scorer.scorer_contract_digest,
            candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)
                .expect("identity"),
            scored_outputs_digest: canonical_scored_outputs_digest_v2(&request).expect("scores"),
            policy_digest: request.policy_digest,
            policy_generation: PolicyGeneration::new(request.policy_generation)
                .expect("generation"),
        };
        let assignment = AssignmentCommitmentV2::Deterministic {
            distribution_digest: canonical_assignment_distribution_digest_v2(&request)
                .expect("assignment"),
        };
        // Unauthenticated placeholders: tests stop before the separate V3 host
        // gate. They cannot be used to demonstrate qualified product admission.
        let evidence = SignedLearningEvidenceV1 {
            evidence_id: id("untrusted-test-evidence"),
            principal_id: id("test-only"),
            role: LearningEvidenceRoleV1::Observer,
            trust_digest: digest("untrusted"),
            scope_digest: digest("untrusted"),
            objective_digest: request.objective_digest,
            authority_epoch: 1,
            issued_at: 1,
            expires_at: 2,
            payload_digest: digest("untrusted"),
            signature: [0; 64],
        };
        Ok(AgentdCellScoredPolicyV1 {
            request,
            product: AgentdIntuitionProductInvocationV1 {
                profile,
                scoring,
                assignment,
                completeness_evidence: evidence.clone(),
                profile_qualification_evidence: evidence.clone(),
                runtime_evidence: evidence,
                expected_ledger_head: Digest32::ZERO,
                decision_evidence: None,
            },
        })
    }
}
