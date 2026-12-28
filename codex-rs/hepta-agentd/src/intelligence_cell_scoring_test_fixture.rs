//! Shared test-only scorer: no Generator/Observer qualification is claimed.
use super::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;

pub(crate) struct Scorer(
    pub(crate) Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    pub(crate) CanonicalRiskRuleV1,
);
impl AgentdCellScoringPortV1 for Scorer {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        request: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        self.score_for_state(
            features,
            request,
            crate::AgentdCellPolicyStateBindingV2::Committed,
        )
    }

    fn score_committed_v2(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        request: CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        self.score_for_state(features, request, policy_state)
    }
}

impl Scorer {
    fn score_for_state(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        mut request: CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        let checkpoint = features.checkpoint();
        self.0.lock().expect("capture").push(checkpoint.clone());
        let activation = checkpoint.activation_q24().expect("committed activation")[0];
        request.state_digest = policy_state.required_state(
            checkpoint.receipt.checkpoint_after,
            features.feature_snapshot_digest(),
        )?;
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
            expires_after_sequence: 10,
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
        })
    }
}

pub(crate) fn definition(fixture: &Fixture) -> CellDefinitionV1 {
    let native = fixture.inputs.neural_config.clone();
    CellDefinitionV1 {
        cell_id: id("cell.agentd"),
        bundle_digest: digest("bundle"),
        state_schema_digest: digest("cell-schema"),
        runtime: NeuronRuntimeConfigV1 {
            config_id: id("cell-config"),
            generation: native.generation,
            model_id: id("model"),
            model_manifest_digest: digest("manifest"),
            encoder_digest: digest("encoder"),
            head_digest: native.model_digest,
            weights_digest: digest("weights"),
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            quantization_digest: digest("quantization"),
            runtime_digest: digest("runtime"),
            device_digest: digest("device"),
            normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("native digest"),
            input_feature_dimension: 2,
            state_width: 5,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("cell-calibration"),
                ood_artifact_digest: digest("cell-ood"),
                generation: native.generation,
                valid_from_sequence: 1,
                expires_after_sequence: 32,
                zero_confidence_error_q24: 16 * Q24,
                maximum_in_domain_error_q24: 8 * Q24,
                minimum_confidence_ppm: 500_000,
                maximum_ood_ppm: 500_000,
                minimum_active_ppm: 100_000,
                maximum_active_ppm: 300_000,
                maximum_projection_count: 8,
                measured_ece_ppm: 1000,
                maximum_ece_ppm: 50_000,
                measured_false_acceptance_ppm: 1000,
                maximum_false_acceptance_ppm: 20_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 1000,
                p99_latency_micros: 2000,
                transient_allocation_bytes: 16384,
                checkpoint_bytes: 8192,
                write_amplification_ppm: 4_000_000,
            },
        },
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("action.read"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 64,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    }
}
