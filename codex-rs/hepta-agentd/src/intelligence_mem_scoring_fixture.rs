//! Test-only MEM value scorer; its placeholder product is not V3 qualified.
use super::*;
use codex_hepta_intuition::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;

#[derive(Clone, Copy, Debug)]
pub(super) enum ScoreMode {
    Exact,
    WrongState,
    ChangedIdentity,
    ChangedAssignment,
    ChangedTemplate,
    WrongFeature,
}

pub(super) struct MemScorer {
    pub capture: Arc<Mutex<Vec<CellMemWitnessedCheckpointV1>>>,
    pub mode: ScoreMode,
}

impl crate::AgentdMemCellScoringPortV1 for MemScorer {
    fn score_committed(
        &mut self,
        features: &crate::AgentdCommittedMemFeaturesV1,
        request: CalibratedDecisionRequestV1,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        self.score_for_state(
            features,
            request,
            crate::AgentdCellPolicyStateBindingV2::Committed,
        )
    }

    fn score_committed_v2(
        &mut self,
        features: &crate::AgentdCommittedMemFeaturesV1,
        request: CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        self.score_for_state(features, request, policy_state)
    }
}

impl MemScorer {
    fn score_for_state(
        &mut self,
        features: &crate::AgentdCommittedMemFeaturesV1,
        mut request: CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        let checkpoint = features.checkpoint();
        self.capture
            .lock()
            .expect("capture")
            .push(checkpoint.clone());
        let [first, latest] = checkpoint
            .partition_snapshot
            .checkpoint
            .registers()
            .expect("committed MEM registers");
        if !first.present
            || !latest.present
            || !(0..=MEM_Q24).contains(&first.value_q24)
            || !(0..=MEM_Q24).contains(&latest.value_q24)
        {
            return Err(CanonicalPortFailureV1 {
                class: CanonicalPortFailureClassV1::Rejected,
                evidence_digest: digest("MEM fixture score domain"),
            });
        }
        // Both actual Q24 values determine the Q32 confidence via their mean.
        // No expected decision is supplied to the real v4 selector.
        let confidence = u64::try_from(first.value_q24 + latest.value_q24)
            .expect("nonnegative fixture sum")
            << 7;
        request.state_digest = policy_state.required_state(
            checkpoint.partition_snapshot.checkpoint.digest(),
            features.feature_snapshot_digest(),
        )?;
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
            canonical_candidate_set_digest_v1(&request.candidates).expect("fresh candidate digest");
        let profile = CanonicalPolicyProfileV1 {
            profile_id: id("test-mem-profile"),
            policy_digest: request.policy_digest,
            objective_class_digest: request.objective_class_digest,
            generation: request.policy_generation,
            valid_from_sequence: 1,
            expires_after_sequence: 10,
            minimum_confidence: request.minimum_confidence,
            maximum_ece_ppm: request.maximum_ece_ppm,
            maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
            maximum_in_domain_score: request.ood.maximum_in_domain_score,
            risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
            scorer: LearnedScorerContractV1 {
                model_digest: digest("fixture-mem-scorer"),
                feature_schema_digest: digest("fixture-mem-first-latest"),
                output_schema_digest: digest("fixture-mem-outputs"),
                score_semantics_digest: digest("fixture-mem-mean"),
                scorer_contract_digest: digest("fixture-mem-contract"),
            },
            calibration_dataset_digest: digest("fixture-mem-calibration"),
            ood_dataset_digest: digest("fixture-mem-ood"),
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
            scored_outputs_digest: canonical_scored_outputs_digest_v2(&request).expect("outputs"),
            policy_digest: request.policy_digest,
            policy_generation: PolicyGeneration::new(request.policy_generation)
                .expect("generation"),
        };
        let assignment = AssignmentCommitmentV2::Deterministic {
            distribution_digest: canonical_assignment_distribution_digest_v2(&request)
                .expect("assignment"),
        };
        let evidence = SignedLearningEvidenceV1 {
            evidence_id: id("untrusted-mem-fixture"),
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
        let mut policy = crate::AgentdCellScoredPolicyV1 {
            request,
            product: crate::AgentdIntuitionProductInvocationV1 {
                profile,
                scoring,
                assignment,
                completeness_evidence: evidence.clone(),
                profile_qualification_evidence: evidence.clone(),
                runtime_evidence: evidence,
                expected_ledger_head: Digest32::ZERO,
                decision_evidence: None,
            },
        };
        match self.mode {
            ScoreMode::Exact => {}
            ScoreMode::WrongState => policy.request.state_digest = digest("uncommitted-MEM-state"),
            ScoreMode::ChangedIdentity => {
                policy.request.candidates[0].candidate_id = id("changed-candidate")
            }
            ScoreMode::ChangedAssignment => {
                policy.request.candidates[0].assignment_probability = ProbabilityQ32::ONE
            }
            ScoreMode::ChangedTemplate => {
                policy.request.objective_class_digest = digest("changed-template")
            }
            ScoreMode::WrongFeature => {
                policy.product.scoring.feature_snapshot_digest = digest("wrong-feature")
            }
        }
        Ok(policy)
    }
}
