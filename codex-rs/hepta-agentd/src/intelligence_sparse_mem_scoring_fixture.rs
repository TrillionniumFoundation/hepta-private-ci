//! Explicit two-value scorer fixture; no learned/production qualification.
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

pub(super) struct CompositeScorer {
    pub capture: Arc<Mutex<Vec<CellSparseMemWitnessedReadSetV1>>>,
    pub mode: ScoreMode,
}

impl crate::AgentdSparseMemScoringPortV1 for CompositeScorer {
    fn score_committed(
        &mut self,
        features: &crate::AgentdCommittedSparseMemFeaturesV1,
        request: CalibratedDecisionRequestV1,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        self.score_committed_v2(
            features,
            request,
            crate::AgentdCellPolicyStateBindingV2::Committed,
        )
    }

    fn score_committed_v2(
        &mut self,
        features: &crate::AgentdCommittedSparseMemFeaturesV1,
        request: CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        let readset = features.readset();
        self.capture.lock().expect("capture").push(readset.clone());
        let activation = readset
            .sparse
            .activation_q24()
            .expect("actual Sparse state")[0];
        let [first, latest] = readset
            .mem
            .partition_snapshot
            .checkpoint
            .registers()
            .expect("actual MEM pair");
        if !first.present
            || !latest.present
            || !(0..=Q24).contains(&activation)
            || !(0..=MEM_Q24).contains(&first.value_q24)
            || !(0..=MEM_Q24).contains(&latest.value_q24)
        {
            return Err(CanonicalPortFailureV1 {
                class: CanonicalPortFailureClassV1::Rejected,
                evidence_digest: digest("composite fixture score domain"),
            });
        }
        // Mean(Sparse, mean(first, latest)), exactly in Q32 on this domain.
        // Both actual states are consumed; no expected choice enters the scorer.
        let confidence = u64::try_from(
            2 * activation + i64::from(first.value_q24) + i64::from(latest.value_q24),
        )
        .expect("nonnegative bounded values")
            << 6;
        self.with_score_for_state(
            features,
            request,
            confidence,
            digest("fixture-composite-scorer"),
            digest("fixture-mean-confidence"),
            policy_state,
        )
    }
}

impl CompositeScorer {
    pub(super) fn with_score(
        &self,
        features: &crate::AgentdCommittedSparseMemFeaturesV1,
        request: CalibratedDecisionRequestV1,
        confidence: u64,
        model_digest: Digest32,
        score_semantics_digest: Digest32,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        self.with_score_for_state(
            features,
            request,
            confidence,
            model_digest,
            score_semantics_digest,
            crate::AgentdCellPolicyStateBindingV2::Committed,
        )
    }

    fn with_score_for_state(
        &self,
        features: &crate::AgentdCommittedSparseMemFeaturesV1,
        mut request: CalibratedDecisionRequestV1,
        confidence: u64,
        model_digest: Digest32,
        score_semantics_digest: Digest32,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        request.state_digest = policy_state
            .required_state(features.state_digest(), features.feature_snapshot_digest())?;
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
            profile_id: id("test-composite-profile"),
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
                model_digest,
                feature_schema_digest: digest("fixture-sparse-mem-values"),
                output_schema_digest: digest("fixture-outputs"),
                score_semantics_digest,
                scorer_contract_digest: digest("fixture-composite-contract"),
            },
            calibration_dataset_digest: digest("fixture-calibration-data"),
            ood_dataset_digest: digest("fixture-ood-data"),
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
        let evidence = SignedLearningEvidenceV1 {
            evidence_id: id("untrusted-composite-fixture"),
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
            ScoreMode::WrongState => policy.request.state_digest = digest("wrong-composite-state"),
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
