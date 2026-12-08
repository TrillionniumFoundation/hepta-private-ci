//! Real bound journal/witness and feature adapter; explicit deterministic
//! model/signature fixtures do not represent deployed inference or measured EVAL.

use super::*;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_neuron::*;
use std::fs::File;
use std::fs::OpenOptions;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

const Q: i64 = 1 << 24;
fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    value.unwrap()
}

pub(super) struct OwnerFixture {
    pub directory: tempfile::TempDir,
    pub owner: crate::AgentdCanonicalNeuronOwnerV1,
    pub binding: NeuronRuntimeBindingV2,
    pub scope: JournalScope,
    pub calls: Arc<AtomicUsize>,
    pub fail_next: Arc<AtomicBool>,
    pub model_failure: Arc<Mutex<Option<NeuronModelError>>>,
    pub model_gate: Arc<Mutex<Option<std::sync::mpsc::Receiver<()>>>>,
    pub witness_calls: Arc<AtomicUsize>,
    pub witness_elapsed_nanos: Arc<AtomicU64>,
}

pub(super) fn file(root: &std::path::Path, name: &str) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(root.join(name))
        .unwrap()
}

struct Witness {
    actual: FileAnchorWitnessStore,
    fail_next: Arc<AtomicBool>,
    calls: Arc<AtomicUsize>,
    elapsed_nanos: Arc<AtomicU64>,
}
impl AnchorWitnessStore for Witness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.actual.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let started = std::time::Instant::now();
        let result = if self.fail_next.swap(false, Ordering::SeqCst) {
            Err(WitnessStoreError::Unavailable)
        } else {
            self.actual.compare_and_swap(expected, next)
        };
        self.elapsed_nanos.fetch_add(
            u64::try_from(started.elapsed().as_nanos()).unwrap_or(u64::MAX),
            Ordering::SeqCst,
        );
        result
    }
}

pub(super) struct Control {
    pub calls: Arc<AtomicUsize>,
    pub failure: Arc<Mutex<Option<NeuronModelError>>>,
    pub gate: Arc<Mutex<Option<std::sync::mpsc::Receiver<()>>>>,
}
impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if let Some(error) = *self.failure.lock().unwrap() {
            return Err(error);
        }
        if let Some(gate) = self.gate.lock().unwrap().take() {
            gate.recv().unwrap();
        }
        let mut drive = vec![0; request.expected_output_width];
        drive[0] = 4 * request.feature_vector_q24[0];
        Ok(build_neuron_feature_receipt_v1(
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
                drive_q24: drive,
                prediction_q24: vec![0; request.expected_output_width],
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 2048,
                queue_age_micros: 3,
                latency_micros: 17,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .unwrap())
    }
}

impl OwnerFixture {
    pub fn new(snapshot: &CanonicalIntelligenceSnapshotV1) -> Self {
        Self::with_capacity(snapshot, /*max_records*/ 16)
    }
    pub fn with_capacity(snapshot: &CanonicalIntelligenceSnapshotV1, max_records: usize) -> Self {
        let directory = tempfile::tempdir().unwrap();
        let native = native_config();
        let binding = NeuronRuntimeBindingV2::new(native.clone(), runtime_config(&native)).unwrap();
        let subject = id("canonical.neuron.subject");
        let mut bytes = b"hepta.neuron.subject-scope.v1".to_vec();
        bytes.extend_from_slice(&(subject.as_str().len() as u32).to_be_bytes());
        bytes.extend_from_slice(subject.as_str().as_bytes());
        let scope = JournalScope {
            scope_digest: Digest32::of_bytes(&bytes),
            objective_digest: snapshot.objective_digest(),
        };
        let calls = Arc::new(AtomicUsize::new(0));
        let fail_next = Arc::new(AtomicBool::new(false));
        let model_failure = Arc::new(Mutex::new(None));
        let model_gate = Arc::new(Mutex::new(None));
        let witness_calls = Arc::new(AtomicUsize::new(0));
        let witness_elapsed_nanos = Arc::new(AtomicU64::new(0));
        let witness = Witness {
            actual: FileAnchorWitnessStore::open(
                file(directory.path(), "witness"),
                scope,
                native.generation,
                /*max_records*/ 16,
            )
            .unwrap(),
            fail_next: fail_next.clone(),
            calls: witness_calls.clone(),
            elapsed_nanos: witness_elapsed_nanos.clone(),
        };
        let runtime = NeuronRuntime::bootstrap_bound_v2(
            file(directory.path(), "journal"),
            file(directory.path(), "binding"),
            scope,
            max_records,
            binding.clone(),
            witness,
        )
        .unwrap();
        let owner = crate::AgentdNeuronOwner::new(
            runtime,
            Control {
                calls: calls.clone(),
                failure: model_failure.clone(),
                gate: model_gate.clone(),
            },
        )
        .into_canonical(snapshot.clone())
        .unwrap();
        Self {
            directory,
            owner,
            binding,
            scope,
            calls,
            fail_next,
            model_failure,
            model_gate,
            witness_calls,
            witness_elapsed_nanos,
        }
    }
    pub fn bytes(&self) -> (Vec<u8>, Vec<u8>) {
        (
            std::fs::read(self.directory.path().join("journal")).unwrap(),
            std::fs::read(self.directory.path().join("witness")).unwrap(),
        )
    }
}

struct OwnedBuilder {
    owner: crate::AgentdCanonicalNeuronOwnerV1,
    body_generation: u64,
    inner: Box<dyn crate::AgentdIntelligenceStageInputBuilderV1>,
    observed: Arc<Mutex<Observations>>,
    replace_ndu: bool,
}
impl crate::AgentdIntelligenceStageInputBuilderV1 for OwnedBuilder {
    fn build_neural(
        &mut self,
        _: &CanonicalPortInputV1,
        _: &codex_hepta_ndu::NduEvaluationReceiptV2,
    ) -> Result<crate::AgentdNeuralStageInputsV1, CanonicalPortFailureV1> {
        panic!("owned plan must not invoke numerical compatibility builder")
    }
    fn build_neural_plan(
        &mut self,
        input: &CanonicalPortInputV1,
        utility: &codex_hepta_ndu::NduEvaluationReceiptV2,
    ) -> Result<crate::AgentdNeuralStagePlanV1, CanonicalPortFailureV1> {
        let mut observed = self.observed.lock().unwrap();
        observed.calls.push("neural");
        observed.utility = Some(utility.clone());
        drop(observed);
        let features = vec![
            i64::try_from(utility.base.evaluated_candidates.len()).unwrap() * Q / 4,
            Q / 8,
            -Q / 8,
        ];
        let anchor = self
            .owner
            .current_anchor()
            .map_err(|_| CanonicalPortFailureV1 {
                class: CanonicalPortFailureClassV1::Unavailable,
                evidence_digest: digest("fixture owner busy"),
            })?;
        let sequence = anchor.map_or(1, |anchor| anchor.sequence + 1);
        Ok(crate::AgentdNeuralStagePlanV1::Owned(self.owner.request(
            NeuronTickInputV1 {
                tick_id: input.run_id.clone(),
                subject_id: id("canonical.neuron.subject"),
                logical_sequence: sequence,
                monotonic_time_micros: 1000 * sequence,
                checkpoint_digest: anchor.map_or(Digest32::ZERO, |anchor| anchor.checkpoint_digest),
                input_feature_digest: canonical_feature_vector_digest_v1(&features),
                feature_vector_q24: features,
                objective_digest: input.objective_digest,
                ndu_snapshot_digest: if self.replace_ndu {
                    digest("substituted NDU")
                } else {
                    utility.evaluation_digest_v2
                },
                body_generation: Some(self.body_generation),
                modulator_digest: None,
            },
        )))
    }
    fn build_evaluation(
        &mut self,
        input: &CanonicalPortInputV1,
        selection: &codex_hepta_intuition::CalibratedIntuitionReceiptV1,
        context: &codex_hepta_context_compiler::ContextCompilationReceipt,
        prediction: Option<&crate::SoftwarePredictionObservationV1>,
    ) -> Result<crate::AgentdEvaluationStageInputV1, CanonicalPortFailureV1> {
        self.inner
            .build_evaluation(input, selection, context, prediction)
    }
}

pub(super) fn owned_inputs(
    owner: &OwnerFixture,
    inputs: AgentdIntelligenceOwnerInputsV1,
    mode: Mode,
    observed: Arc<Mutex<Observations>>,
    now: u64,
    gate: Option<std::sync::mpsc::Receiver<()>>,
) -> crate::intelligence_staged::AgentdOwnerInputPlanV1 {
    let crate::intelligence_staged::AgentdOwnerInputPlanV1::Staged {
        mut inputs,
        prediction,
        has_intuition_product,
    } = staged_inputs(inputs, mode, observed.clone(), now, gate)
    else {
        unreachable!()
    };
    inputs.builder = Box::new(OwnedBuilder {
        owner: owner.owner.clone(),
        body_generation: owner.owner.snapshot.body_generation().get(),
        inner: inputs.builder,
        observed,
        replace_ndu: matches!(mode, Mode::WrongNeuralPredecessor),
    });
    crate::intelligence_staged::AgentdOwnerInputPlanV1::Staged {
        inputs,
        prediction,
        has_intuition_product,
    }
}

fn native_config() -> SparseConfig {
    SparseConfig {
        model_digest: Digest32::of_bytes(b"head"),
        normalization_digest: Digest32::of_bytes(b"normalization"),
        generation: generation(1),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    }
}

fn runtime_config(native: &SparseConfig) -> NeuronRuntimeConfigV1 {
    NeuronRuntimeConfigV1 {
        config_id: checked(StableId::new("neuron.config.1")),
        generation: native.generation,
        model_id: checked(StableId::new("model.1")),
        model_manifest_digest: Digest32::of_bytes(b"manifest"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        head_digest: native.model_digest,
        weights_digest: Digest32::of_bytes(b"weights"),
        tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
        quantization_digest: Digest32::of_bytes(b"quantization"),
        runtime_digest: Digest32::of_bytes(b"runtime"),
        device_digest: Digest32::of_bytes(b"device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: 3,
        state_width: native.width,
        modulator_dimension: 4,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: Digest32::of_bytes(b"calibration"),
            ood_artifact_digest: Digest32::of_bytes(b"ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 10_000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 5_000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1_000_000,
            p99_latency_micros: 10_000_000,
            transient_allocation_bytes: 1 << 20,
            checkpoint_bytes: 1 << 20,
            write_amplification_ppm: 4_000_000,
        },
    }
}
