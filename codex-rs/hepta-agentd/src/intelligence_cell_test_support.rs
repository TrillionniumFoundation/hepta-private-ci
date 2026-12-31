//! Explicitly test-only model/scorer fixtures; no learned-model qualification.
use super::*;
use codex_hepta_infer_core::*;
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
    pub(in crate::intelligence_product::tests) executions: usize,
    pub(in crate::intelligence_product::tests) reads: usize,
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

#[path = "intelligence_cell_scoring_test_fixture.rs"]
mod scoring_fixture;
pub(in crate::intelligence_product::tests) use scoring_fixture::Scorer;
pub(in crate::intelligence_product::tests) use scoring_fixture::definition;

pub(in crate::intelligence_product::tests) fn stage(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
) -> Box<dyn AgentdCellStageV1> {
    stage_for_agent(
        path,
        fixture,
        observation,
        control,
        capture,
        "agent.product",
    )
}

pub(in crate::intelligence_product::tests) fn stage_for_agent(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    agent_id: &str,
) -> Box<dyn AgentdCellStageV1> {
    let profile_rule = control
        .lock()
        .expect("control")
        .risk_rule
        .unwrap_or(CanonicalRiskRuleV1::HighOnlySlowPath);
    stage_with_scorer(
        path,
        fixture,
        observation,
        control,
        Scorer(capture, profile_rule),
        agent_id,
    )
}

pub(in crate::intelligence_product::tests) fn stage_with_scorer(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    scorer: impl AgentdCellScoringPortV1 + 'static,
    agent_id: &str,
) -> Box<dyn AgentdCellStageV1> {
    let (step, definition, file, witness) = components(path, fixture, observation, agent_id);
    let scope = step.scope.clone();
    let run = CellPopulationRunV1::open(
        file,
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
    let clock = Arc::clone(&control);
    Box::new(
        AgentdCellPopulationStageV1::new(
            run,
            Encoder,
            Control(control),
            move || clock.lock().expect("clock").now_micros.unwrap_or(11),
            step,
            scorer,
        )
        .expect("stage"),
    )
}

pub(in crate::intelligence_product::tests) fn neural_input(
    fixture: &Fixture,
) -> CanonicalPortInputV1 {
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

/// Reuse the explicit Sparse model fixture inside an already opened mixed
/// owner. This helper does not install a model or replace a production port.
pub(in crate::intelligence_product::tests) fn produce_in_owner(
    journal: &mut CellOwnerJournalV1<impl AnchorWitnessStore>,
    definition: &CellDefinitionV1,
    input: CellStepInputV1,
    control: Arc<Mutex<ControlState>>,
) -> CellDecisionReceiptV1 {
    let prepared = prepare_cell_step(definition, journal, &Encoder, input, /*now_micros*/ 10)
        .expect("original Sparse prepare");
    let inferred = infer_cell_with_clock(prepared, journal, &mut Control(control), || 11)
        .expect("explicit Sparse fixture output");
    let proposed = decide_cell(inferred, /*now_micros*/ 12).expect("actual Sparse transition");
    commit_cell_step(journal, proposed, /*now_micros*/ 13).expect("actual Sparse commit")
}

fn components(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    agent_id: &str,
) -> (
    CellStepInputV1,
    CellDefinitionV1,
    std::fs::File,
    FileAnchorWitnessStore,
) {
    let definition = definition(fixture);
    let scope = CellScopeV1 {
        agent_id: id(agent_id),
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
    (step, definition, open("journal"), witness)
}

#[path = "intelligence_cell_role_tests.rs"]
pub(in crate::intelligence_product::tests) mod role;

#[path = "intelligence_cell_history_tests.rs"]
mod history;
