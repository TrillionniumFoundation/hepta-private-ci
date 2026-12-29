//! Numerical/issuer selection is a fixture. Journal, witness, Cell state and
//! canonical composition are real; this does not install a production source.
use super::*;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_neuron::*;
use std::collections::BTreeMap;
use std::fs::OpenOptions;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

struct Encoder;
impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![Q24, Q24 / 2],
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

struct Model {
    calls: Arc<AtomicUsize>,
    receipts: BTreeMap<StableId, NeuronFeatureReceiptV1>,
}

impl NeuronInferenceControlPort for Model {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let receipt = build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: digest("manifest"),
                weights_digest: digest("weights"),
                tokenizer_digest: digest("tokenizer"),
                preprocessor_digest: digest("preprocessor"),
                quantization_digest: digest("quantization"),
                runtime_digest: digest("runtime"),
                device_digest: digest("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: vec![Q24, Q24 / 2, 0, 0, 0],
                prediction_q24: vec![0; 5],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)?;
        self.receipts
            .insert(request.request_id.clone(), receipt.clone());
        Ok(receipt)
    }
}

impl CellInferenceReadbackPortV1 for Model {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        Ok(self.receipts.get(&request.request_id).cloned())
    }
}

pub(super) struct CellOwnerFixture {
    state: tokio::sync::Mutex<(CellPopulationRunV1<FileAnchorWitnessStore>, Model)>,
    pub(super) input: CellStepInputV1,
    pub(super) observed: std::sync::Mutex<Option<CellWitnessedCheckpointV1>>,
    pub(super) model_calls: Arc<AtomicUsize>,
}

impl CellOwnerFixture {
    pub(super) fn new(path: &std::path::Path, fixture: &Fixture) -> Self {
        let native = fixture.inputs.neural_config.clone();
        let runtime = NeuronRuntimeConfigV1 {
            config_id: id("cell.runtime"),
            generation: native.generation,
            model_id: id("cell.model"),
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
            native_config_digest: native.digest().expect("native configuration"),
            input_feature_dimension: 2,
            state_width: 5,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("calibration"),
                ood_artifact_digest: digest("ood"),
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
        };
        let definition = CellDefinitionV1 {
            cell_id: id("cell.actual"),
            bundle_digest: digest("bundle"),
            state_schema_digest: digest("schema"),
            runtime,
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
            principal_digest: digest("fixture admitted principal"),
        };
        let input = CellStepInputV1 {
            operation_id: id("neural.actual.operation"),
            scope: scope.clone(),
            source_frontier: digest("fixture admitted frontier"),
            objective_digest: fixture.request.snapshot.objective_digest(),
            ndu_snapshot_digest: fixture.inputs.neural_tick.ndu_digest,
            monotonic_micros: 10,
            deadline_micros: 1_000_000,
            observation: b"fixture admitted source".to_vec(),
            candidates: definition
                .candidates
                .iter()
                .map(|candidate| CellCandidateMaskV1 {
                    candidate_id: candidate.candidate_id.clone(),
                    allowed: true,
                })
                .collect(),
        };
        let file = |name| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(path.join(name))
                .expect("original fixture file")
        };
        let witness = FileAnchorWitnessStore::open(
            file("cell.witness"),
            JournalScope {
                scope_digest: scope.digest(),
                objective_digest: input.objective_digest,
            },
            generation(1),
            /*max_records*/ 64,
        )
        .expect("real independent witness");
        let run = CellPopulationRunV1::open(
            file("cell.journal"),
            witness,
            vec![CellJournalPartitionV1 {
                scope,
                definition,
                source_frontier: input.source_frontier,
                writer_epoch: 1,
            }],
            /*max_records*/ 64,
        )
        .expect("original Cell writer");
        let model_calls = Arc::new(AtomicUsize::new(0));
        Self {
            state: tokio::sync::Mutex::new((
                run,
                Model {
                    calls: Arc::clone(&model_calls),
                    receipts: BTreeMap::new(),
                },
            )),
            input,
            observed: std::sync::Mutex::new(None),
            model_calls,
        }
    }

    pub(super) async fn snapshot(&self) -> CellOwnerSnapshotV1 {
        self.state
            .lock()
            .await
            .0
            .snapshot(&self.input.scope)
            .expect("same writer state")
    }
}

impl AgentdCanonicalNeuralOwnerV1 for CellOwnerFixture {
    fn execute<'a>(
        &'a self,
        request: &'a AgentdCanonicalNeuralRequestV1,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<CellPopulationCommittedStepV1, AgentdCanonicalNeuralErrorV1>>
                + Send
                + 'a,
        >,
    > {
        Box::pin(async move {
            let mut guard = self.state.lock().await;
            request.require_prepared(&self.input, &[id("action.read")])?;
            let (run, model) = &mut *guard;
            if run
                .snapshot(&self.input.scope)
                .map_err(AgentdCanonicalNeuralErrorV1::Cell)?
                .revision
                == 0
            {
                let mut now = self.input.monotonic_micros;
                run.step(&Encoder, model, self.input.clone(), || {
                    let value = now;
                    now += 1;
                    value
                })
                .map_err(AgentdCanonicalNeuralErrorV1::Cell)?;
            } else {
                run.recover_step(&Encoder, model, self.input.clone(), || {
                    panic!("exact committed recovery must not sample a new clock")
                })
                .map_err(AgentdCanonicalNeuralErrorV1::Cell)?;
            }
            let committed = run
                .observe_current_commit(&self.input)
                .map_err(AgentdCanonicalNeuralErrorV1::Cell)?;
            *self.observed.lock().expect("observation") = Some(committed.witnessed().clone());
            Ok(committed)
        })
    }
}
