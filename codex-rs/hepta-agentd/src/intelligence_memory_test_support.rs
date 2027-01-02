//! Qualification fixtures: real HMCELL3 arithmetic and original locked runtime.
//! Model selection, calibration and the six other canonical owner inputs here
//! are explicitly test fixtures, not production CURRENT or activation evidence.

use super::*;

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::MEMORY_CELL_Q12_PROFILE_V1;
use codex_hepta_neuron::MemoryCellArtifactV1;
use codex_hepta_neuron::MemoryCellModelPortV1;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeBindingV2;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;

pub(super) enum CalibrationFixture {
    InDomain,
    AlwaysAbstain,
}

struct WitnessReadGate {
    call: usize,
    entered: tokio::sync::oneshot::Sender<std::thread::ThreadId>,
    release: std::sync::mpsc::Receiver<()>,
    finished: tokio::sync::oneshot::Sender<()>,
}

pub(super) struct BlockingWitnessRead {
    pub(super) entered: Option<tokio::sync::oneshot::Receiver<std::thread::ThreadId>>,
    pub(super) finished: Option<tokio::sync::oneshot::Receiver<()>>,
    release: Option<std::sync::mpsc::SyncSender<()>>,
}

impl BlockingWitnessRead {
    pub(super) fn release(&mut self) {
        self.release
            .take()
            .expect("one release")
            .send(())
            .expect("release blocked witness");
    }
}

impl Drop for BlockingWitnessRead {
    fn drop(&mut self) {
        if let Some(release) = self.release.take() {
            let _ = release.try_send(());
        }
    }
}

pub(super) struct WitnessProbe {
    inner: FileAnchorWitnessStore,
    reads: Arc<AtomicUsize>,
    fail_read_at: Arc<AtomicUsize>,
    fail_cas: Arc<AtomicBool>,
    read_gate: Arc<Mutex<Option<WitnessReadGate>>>,
}

impl AnchorWitnessStore for WitnessProbe {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        let call = self.reads.fetch_add(1, Ordering::SeqCst) + 1;
        if call >= self.fail_read_at.load(Ordering::SeqCst) {
            return Err(WitnessStoreError::Unavailable);
        }
        let gate = {
            let mut slot = self
                .read_gate
                .lock()
                .map_err(|_| WitnessStoreError::Unavailable)?;
            if slot.as_ref().is_some_and(|gate| gate.call == call) {
                slot.take()
            } else {
                None
            }
        };
        if let Some(gate) = gate {
            let _ = gate.entered.send(std::thread::current().id());
            let result = if gate.release.recv_timeout(Duration::from_secs(15)).is_ok() {
                self.inner.current()
            } else {
                Err(WitnessStoreError::Unavailable)
            };
            let _ = gate.finished.send(());
            return result;
        }
        self.inner.current()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if self.fail_cas.load(Ordering::SeqCst) {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.inner.compare_and_swap(expected, next)
    }
}

pub(super) struct ModelFixture {
    directory: tempfile::TempDir,
    views: Vec<File>,
    scope: JournalScope,
    binding: NeuronRuntimeBindingV2,
    config: NeuronRuntimeConfigV1,
    artifact: Vec<u8>,
    manifest: Vec<u8>,
    reads: Arc<AtomicUsize>,
    fail_read_at: Arc<AtomicUsize>,
    fail_cas: Arc<AtomicBool>,
    read_gate: Arc<Mutex<Option<WitnessReadGate>>>,
}

impl ModelFixture {
    pub(super) fn create(
        request: &CanonicalIntelligenceRunRequestV1,
        calibration: CalibrationFixture,
    ) -> (Self, AgentdMemoryNeuronOwnerV1<WitnessProbe>) {
        // The original memory-model test format and tensor shape. Numerical
        // zeros are actual stored parameters, never a substituted output stub.
        let mut artifact_bytes = b"HMCELL3\0".to_vec();
        for value in [1_u16, 2, 2, 2] {
            artifact_bytes.extend_from_slice(&value.to_le_bytes());
        }
        artifact_bytes.extend_from_slice(&4_096_u32.to_le_bytes());
        artifact_bytes.extend_from_slice(&12_u32.to_le_bytes());
        for _ in 0..12 {
            artifact_bytes.extend_from_slice(&0_i16.to_le_bytes());
        }
        let artifact = MemoryCellArtifactV1::from_bytes(&artifact_bytes).expect("actual HMCELL3");
        let generation = request.snapshot.body_generation();
        let encoder = digest("qualification.numeric.encoder");
        let preprocessing = digest("qualification.numeric.preprocessing");
        let manifest = serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.memory.native-model.v1",
            "model_id":"memory.fixture",
            "generation":generation.get(),
            "weights_sha256":artifact.digest().to_string(),
            "encoder_sha256":encoder.to_string(),
            "preprocessor_sha256":preprocessing.to_string(),
            "source_set_sha256":digest("qualification.source-cut").to_string(),
            "input_dimension":artifact.input_dimension(),
            "hidden_width":artifact.hidden_width(),
            "output_bits":artifact.output_bits()
        }))
        .expect("original manifest schema");
        let native = SparseConfig {
            model_digest: artifact.head_digest(),
            normalization_digest: preprocessing,
            generation,
            width: artifact.output_width(),
            top_k: 1,
            temporal_decay_q24: Q24 / 2,
            inhibition_gain_q24: 0,
            inhibition: vec![],
            activity_decay_q24: 0,
            target_activity_q24: 0,
            threshold_rate_q24: 0,
            threshold_min_q24: 0,
            threshold_max_q24: Q24,
            eligibility_decay_q24: Q24 / 2,
        };
        let config = NeuronRuntimeConfigV1 {
            config_id: id("qualification.memory.config"),
            generation,
            model_id: id("memory.fixture"),
            model_manifest_digest: Digest32::of_bytes(&manifest),
            encoder_digest: encoder,
            head_digest: artifact.head_digest(),
            weights_digest: artifact.digest(),
            tokenizer_digest: digest("qualification.numeric.no-tokenizer"),
            preprocessor_digest: preprocessing,
            quantization_digest: Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
            runtime_digest: digest("qualification.memory.runtime"),
            device_digest: digest("qualification.memory.device"),
            normalization_digest: preprocessing,
            native_config_digest: native.digest().expect("native config"),
            input_feature_dimension: artifact.input_dimension(),
            state_width: native.width,
            modulator_dimension: 1,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: digest("qualification.memory.calibration"),
                ood_artifact_digest: digest("qualification.memory.ood"),
                generation,
                valid_from_sequence: match calibration {
                    CalibrationFixture::InDomain => 1,
                    CalibrationFixture::AlwaysAbstain => 100,
                },
                expires_after_sequence: 101,
                zero_confidence_error_q24: 16 * Q24,
                maximum_in_domain_error_q24: 16 * Q24,
                minimum_confidence_ppm: 1_000_000,
                maximum_ood_ppm: 0,
                minimum_active_ppm: 0,
                maximum_active_ppm: 1_000_000,
                maximum_projection_count: 256,
                measured_ece_ppm: 0,
                maximum_ece_ppm: 0,
                measured_false_acceptance_ppm: 0,
                maximum_false_acceptance_ppm: 0,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 1_000_000,
                p99_latency_micros: 10_000_000,
                transient_allocation_bytes: 1 << 20,
                checkpoint_bytes: 1 << 20,
                write_amplification_ppm: 4_000_000,
            },
        };
        // Frozen original subject-scope encoding, only for this fixture.
        let scope = JournalScope {
            scope_digest: Digest32::of_bytes(
                b"hepta.neuron.subject-scope.v1\x00\x00\x00\x09subject.1",
            ),
            objective_digest: request.snapshot.objective_digest(),
        };
        let binding = NeuronRuntimeBindingV2::new(native, config.clone()).expect("V2 binding");
        let mut fixture = Self {
            directory: tempfile::tempdir().expect("private model directory"),
            views: Vec::new(),
            scope,
            binding,
            config,
            artifact: artifact_bytes,
            manifest,
            reads: Arc::new(AtomicUsize::new(0)),
            fail_read_at: Arc::new(AtomicUsize::new(usize::MAX)),
            fail_cas: Arc::new(AtomicBool::new(false)),
            read_gate: Arc::new(Mutex::new(None)),
        };
        let journal = fixture.file("journal");
        let witness = fixture.file("witness");
        let binding_file = fixture.file("binding");
        fixture.views = vec![
            journal.try_clone().expect("journal probe"),
            witness.try_clone().expect("witness probe"),
            binding_file.try_clone().expect("binding probe"),
        ];
        let runtime = NeuronRuntime::bootstrap_bound_v2(
            journal,
            binding_file,
            scope,
            /*max_records*/ 8,
            fixture.binding.clone(),
            fixture.witness(witness),
        )
        .expect("original bound runtime");
        let model = fixture.model();
        let owner = AgentdMemoryNeuronOwnerV1::new(runtime, model).expect("actual model owner");
        (fixture, owner)
    }

    fn file(&self, name: &str) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.directory.path().join(name))
            .expect("private owner file")
    }

    fn witness(&self, file: File) -> WitnessProbe {
        WitnessProbe {
            inner: FileAnchorWitnessStore::open(
                file,
                self.scope,
                self.config.generation,
                /*max_records*/ 8,
            )
            .expect("independent original file witness"),
            reads: Arc::clone(&self.reads),
            fail_read_at: Arc::clone(&self.fail_read_at),
            fail_cas: Arc::clone(&self.fail_cas),
            read_gate: Arc::clone(&self.read_gate),
        }
    }

    fn model(&self) -> MemoryCellModelPortV1 {
        MemoryCellModelPortV1::from_bytes(&self.artifact, &self.manifest, &self.config)
            .expect("exact stored weights and manifest")
    }

    pub(super) fn input(
        &self,
        request: &CanonicalIntelligenceRunRequestV1,
        ndu_digest: Digest32,
        sequence: u64,
        checkpoint_digest: Digest32,
    ) -> NeuronTickInputV1 {
        let features = vec![0, 0];
        NeuronTickInputV1 {
            tick_id: id(&format!("memory.tick.{sequence}")),
            subject_id: id("subject.1"),
            logical_sequence: sequence,
            monotonic_time_micros: sequence * 1_000,
            checkpoint_digest,
            input_feature_digest: canonical_feature_vector_digest_v1(&features),
            feature_vector_q24: features,
            objective_digest: request.snapshot.objective_digest(),
            ndu_snapshot_digest: ndu_digest,
            body_generation: Some(request.snapshot.body_generation().get()),
            modulator_digest: None,
        }
    }

    pub(super) fn snapshot(&mut self) -> Vec<Vec<u8>> {
        self.views
            .iter_mut()
            .map(|file| {
                // Probe only the actual idle owner's open descriptions. No second
                // path-open bypasses its Windows range lock; its cursor is restored.
                let position = file.stream_position().expect("probe cursor");
                file.rewind().expect("probe rewind");
                let mut bytes = Vec::new();
                file.read_to_end(&mut bytes).expect("probe all bytes");
                file.seek(SeekFrom::Start(position))
                    .expect("restore probe cursor");
                bytes
            })
            .collect()
    }

    pub(super) fn close_probes(&mut self) {
        self.views.clear();
    }

    pub(super) fn reopen(
        &mut self,
        anchor: JournalAnchor,
    ) -> AgentdMemoryNeuronOwnerV1<WitnessProbe> {
        assert!(
            self.views.is_empty(),
            "close duplicate descriptions before the owner"
        );
        let journal = self.file("journal");
        let witness = self.file("witness");
        let binding_file = self.file("binding");
        self.views = vec![
            journal.try_clone().expect("new journal probe"),
            witness.try_clone().expect("new witness probe"),
            binding_file.try_clone().expect("new binding probe"),
        ];
        let runtime = NeuronRuntime::recover_bound_v2(
            journal,
            binding_file,
            self.scope,
            /*max_records*/ 8,
            self.binding.clone(),
            anchor,
            self.witness(witness),
        )
        .expect("independently anchored actual recovery");
        AgentdMemoryNeuronOwnerV1::new(runtime, self.model()).expect("new owner incarnation")
    }

    pub(super) fn fail_second_read(&self) {
        self.reads.store(0, Ordering::SeqCst);
        self.fail_read_at.store(2, Ordering::SeqCst);
    }

    pub(super) fn block_second_read(&self) -> BlockingWitnessRead {
        self.reads.store(0, Ordering::SeqCst);
        let (entered, entry) = tokio::sync::oneshot::channel();
        let (release, released) = std::sync::mpsc::sync_channel(1);
        let (finished, completion) = tokio::sync::oneshot::channel();
        let mut slot = self.read_gate.lock().expect("witness read gate");
        assert!(slot.is_none(), "only one deliberate read block");
        *slot = Some(WitnessReadGate {
            call: 2,
            entered,
            release: released,
            finished,
        });
        BlockingWitnessRead {
            entered: Some(entry),
            finished: Some(completion),
            release: Some(release),
        }
    }

    pub(super) fn fail_cas(&self) {
        self.fail_cas.store(true, Ordering::SeqCst);
    }

    pub(super) fn restore_cas(&self) {
        self.fail_cas.store(false, Ordering::SeqCst);
    }
}

impl Drop for ModelFixture {
    fn drop(&mut self) {
        self.views.clear();
    }
}

pub(super) fn memory_inputs(
    value: AgentdIntelligenceOwnerInputsV1,
    source: AgentdCurrentMemoryNeuronV1,
    checkpoint: Digest32,
) -> AgentdIntelligenceMemoryInputsV1 {
    let AgentdIntelligenceOwnerInputsV1 {
        objective_envelope,
        objective_profile,
        objective_context,
        utility_contributions,
        utility_profile,
        utility_scalarization,
        utility_policy,
        neural_config: _,
        neural_tick: _,
        neural_previous: _,
        prompt_request,
        mut intuition_request,
        context_request,
        evaluation_request,
        signed_evaluation,
    } = value;
    intuition_request.state_digest = checkpoint;
    AgentdIntelligenceMemoryInputsV1 {
        objective_envelope,
        objective_profile,
        objective_context,
        utility: AgentdMemoryUtilityInputsV1::Registered {
            contributions: utility_contributions,
            profile: utility_profile,
            scalarization: utility_scalarization,
            policy: utility_policy,
        },
        neural_source: source,
        prompt_request,
        intuition_request,
        context_request,
        evaluation_request,
        signed_evaluation,
    }
}

pub(super) fn port_input(
    request: &CanonicalIntelligenceRunRequestV1,
    ndu: Digest32,
) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: request.run_id.clone(),
        snapshot_digest: request.snapshot.digest(),
        objective_digest: request.snapshot.objective_digest(),
        candidate_set_digest: digest("qualification.legal-set"),
        predecessor_digest: ndu,
        budget_micros: request.budget.neural_micros,
        stage: CanonicalStageV1::NeuralSignalCollected,
    }
}

pub(super) fn deadline(request: &CanonicalIntelligenceRunRequestV1) -> u64 {
    wall_clock_ms().expect("actual clock") + request.budget.total_micros / 1_000
}
