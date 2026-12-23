//! Explicitly test-only model/scorer fixtures; no learned-model qualification.
use super::*;
use codex_hepta_infer_core::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use std::fs::OpenOptions;
use std::path::Path;

struct Encoder;
impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        input: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 {
            encoder_digest: input.encoder_digest,
            feature_vector_q24: vec![i64::from(input.observation[0]) * Q24 / 4, 0],
            consumed_bytes: input.observation.len(),
            truncated_bytes: 0,
        })
    }
}

#[derive(Default)]
pub(in crate::intelligence_product::tests) struct ControlState {
    pub(super) executions: usize,
    pub(super) reads: usize,
    pub(super) failure: Option<NeuronModelError>,
    pub(super) now_micros: Option<u64>,
    pub(super) risk_rule: Option<CanonicalRiskRuleV1>,
    receipt: Option<NeuronFeatureReceiptV1>,
}
struct Control(Arc<Mutex<ControlState>>);
impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let mut state = self.0.lock().expect("control lock");
        state.executions += 1;
        let receipt = build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: digest("manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: digest("tokenizer"),
                preprocessor_digest: digest("preprocessor"),
                quantization_digest: digest("quantization"),
                runtime_digest: digest("runtime"),
                device_digest: digest("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: vec![request.feature_vector_q24[0], 0, 0, 0, 0],
                prediction_q24: vec![0; 5],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .expect("model receipt");
        state.receipt = Some(receipt.clone());
        state.failure.map_or(Ok(receipt), Err)
    }
}
impl CellInferenceReadbackPortV1 for Control {
    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        let mut state = self.0.lock().expect("control lock");
        state.reads += 1;
        Ok(state.receipt.clone())
    }
}

struct Scorer(
    Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    CanonicalRiskRuleV1,
);
impl AgentdCellScoringPortV1 for Scorer {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        mut request: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        let checkpoint = features.checkpoint();
        self.0.lock().expect("capture").push(checkpoint.clone());
        let activation = checkpoint.activation_q24().expect("committed activation")[0];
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

pub(in crate::intelligence_product::tests) fn stage(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
) -> Box<dyn AgentdCellStageV1> {
    let native = fixture.inputs.neural_config.clone();
    let definition = CellDefinitionV1 {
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
    };
    let scope = CellScopeV1 {
        agent_id: id("agent.product"),
        cell_id: definition.cell_id.clone(),
        run_id: fixture.request.run_id.clone(),
        principal_digest: fixture.inputs.objective_profile.principal_scope_digest,
    };
    let operation_id =
        canonical_agentd_cell_operation_id_v1(&neural_input(fixture), &scope, digest("source"))
            .expect("bound operation");
    let step = CellStepInputV1 {
        operation_id,
        scope: scope.clone(),
        source_frontier: digest("source"),
        objective_digest: fixture.request.snapshot.objective_digest(),
        ndu_snapshot_digest: fixture.inputs.neural_tick.ndu_digest,
        monotonic_micros: 10,
        deadline_micros: 1000,
        observation: vec![observation],
        candidates: definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let open = |name| {
        OpenOptions::new()
            .create(true)
            .truncate(false)
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("file")
    };
    let witness = FileAnchorWitnessStore::open(
        open("witness"),
        JournalScope {
            scope_digest: scope.digest(),
            objective_digest: step.objective_digest,
        },
        definition.native.generation,
        /*max_records*/ 32,
    )
    .expect("witness");
    let run = CellPopulationRunV1::open(
        open("journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope,
            definition,
            source_frontier: step.source_frontier,
            writer_epoch: 1,
        }],
        /*max_records*/ 32,
    )
    .expect("population");
    let profile_rule = control
        .lock()
        .expect("control")
        .risk_rule
        .unwrap_or(CanonicalRiskRuleV1::HighOnlySlowPath);
    let clock = Arc::clone(&control);
    Box::new(
        AgentdCellPopulationStageV1::new(
            run,
            Encoder,
            Control(control),
            move || clock.lock().expect("clock").now_micros.unwrap_or(11),
            step,
            Scorer(capture, profile_rule),
        )
        .expect("stage"),
    )
}

pub(super) fn neural_input(fixture: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: fixture.request.run_id.clone(),
        snapshot_digest: fixture.request.snapshot.digest(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        )
        .expect("legal set")
        .candidate_set_digest,
        predecessor_digest: fixture.inputs.neural_tick.ndu_digest,
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::NeuralSignalCollected,
    }
}
