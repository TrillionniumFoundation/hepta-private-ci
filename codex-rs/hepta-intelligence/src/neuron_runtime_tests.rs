use super::*;

use std::fs::OpenOptions;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelOutputV1;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

#[derive(Clone, Default)]
struct Witness(Arc<Mutex<Option<JournalAnchor>>>);

impl AnchorWitnessStore for Witness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.0
            .lock()
            .map(|value| *value)
            .map_err(|_| WitnessStoreError::Unavailable)
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        let mut current = self.0.lock().map_err(|_| WitnessStoreError::Unavailable)?;
        if *current != expected {
            return Err(WitnessStoreError::Conflict);
        }
        *current = Some(next);
        Ok(())
    }
}

#[derive(Default)]
struct Control {
    calls: usize,
}

impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: Digest32::of_bytes(b"manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
                preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
                quantization_digest: Digest32::of_bytes(b"quantization"),
                runtime_digest: Digest32::of_bytes(b"runtime"),
                device_digest: Digest32::of_bytes(b"device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: vec![Q, Q / 2, 0, 0, 0],
                prediction_q24: vec![0; 5],
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                queue_age_micros: 1,
                latency_micros: 10,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

struct UnboundModel {
    called: bool,
}

impl NeuronModelPort for UnboundModel {
    fn execute(
        &mut self,
        _request: &NeuronModelRequestV1,
    ) -> Result<NeuronModelOutputV1, NeuronModelError> {
        self.called = true;
        Err(NeuronModelError::Rejected)
    }
}

fn native() -> SparseConfig {
    SparseConfig {
        model_digest: Digest32::of_bytes(b"head"),
        normalization_digest: Digest32::of_bytes(b"normalization"),
        generation: checked(Generation::new(1)),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: Vec::new(),
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    }
}

fn config(native: &SparseConfig) -> NeuronRuntimeConfigV1 {
    NeuronRuntimeConfigV1 {
        config_id: checked(StableId::new("config.product")),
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
            expires_after_sequence: 16,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 10_000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 2_000,
            maximum_false_acceptance_ppm: 5_000,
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

fn subject() -> StableId {
    checked(StableId::new("subject.product"))
}

fn scope() -> JournalScope {
    let subject = subject();
    let raw = subject.as_str().as_bytes();
    let mut bytes = b"hepta.neuron.subject-scope.v1".to_vec();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
    JournalScope {
        scope_digest: Digest32::of_bytes(&bytes),
        objective_digest: Digest32::of_bytes(b"objective"),
    }
}

fn tick() -> NeuronTickInputV1 {
    let feature_vector_q24 = vec![Q / 4, Q / 8, -Q / 8];
    NeuronTickInputV1 {
        tick_id: checked(StableId::new("tick.product.1")),
        subject_id: subject(),
        logical_sequence: 1,
        monotonic_time_micros: 1_000,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(&feature_vector_q24),
        feature_vector_q24,
        objective_digest: Digest32::of_bytes(b"objective"),
        ndu_snapshot_digest: Digest32::of_bytes(b"ndu"),
        body_generation: Some(1),
        modulator_digest: None,
    }
}

#[test]
fn named_product_caller_runs_through_runtime_without_extra_authority() {
    let root = tempfile::tempdir().expect("tempdir");
    let create_file = |name: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(root.path().join(name)),
        )
    };
    let native = native();
    let binding = checked(codex_hepta_neuron::NeuronRuntimeBindingV2::new(
        native.clone(),
        config(&native),
    ));
    let witness = Witness::default();
    let mut runtime = checked(NeuronRuntime::bootstrap_durable_bound_v2(
        create_file("journal"),
        create_file("binding"),
        create_file("operations"),
        scope(),
        /*max_records*/ 8,
        binding.clone(),
        witness.clone(),
    ));
    let mut unbound = UnboundModel { called: false };
    assert_eq!(
        runtime.tick(&mut unbound, tick()),
        Err(NeuronRuntimeError::MissingFinalUseAuthorization),
    );
    assert!(!unbound.called);
    assert!(checked(runtime.current_anchor()).is_none());

    let mut control = Control::default();
    let output = {
        let mut adapter = InferenceControlModelPort::new(&mut control);
        checked(run_neuron_tick_v1(&mut runtime, &mut adapter, tick()))
    };
    assert_eq!(control.calls, 1);
    assert_eq!(output.tick.sparsity_ppm, 200_000);
    assert!(!output.tick.abstain);
    assert!(!output.signal.authority.grants_any());
    assert!(checked(runtime.current_anchor()).is_some());
    let anchor = checked(witness.current()).expect("independently retained checkpoint");
    drop(runtime);
    let open_file = |name: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(root.path().join(name)),
        )
    };
    let mut recovered = checked(NeuronRuntime::recover_durable_bound_v2(
        open_file("journal"),
        open_file("binding"),
        open_file("operations"),
        scope(),
        /*max_records*/ 8,
        binding,
        anchor,
        witness,
    ));
    let replay = {
        let mut adapter = InferenceControlModelPort::new(&mut control);
        checked(run_neuron_tick_v1(&mut recovered, &mut adapter, tick()))
    };
    assert_eq!(replay, output);
    assert_eq!(control.calls, 1);
}
