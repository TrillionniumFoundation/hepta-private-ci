//! Public Owner lifecycle over the real file journal and witness.
//! Inference uses the existing labelled feature-receipt protocol fixture.
//! These tests do not run a deployed model or establish learning capability.

use crate::AgentdNeuronOwner;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

const Q: i64 = 1 << 24;
static NEXT: AtomicU64 = AtomicU64::new(0);

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

struct Fixture {
    root: PathBuf,
    snapshot_files: RefCell<BTreeMap<&'static str, File>>,
}

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-agentd-neuron-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&root));
        Self {
            root,
            snapshot_files: RefCell::default(),
        }
    }

    fn file(&self) -> File {
        self.named_file("journal")
    }

    fn named_file(&self, name: &'static str) -> File {
        // A reopened owner must not inherit a lock kept alive by its observer.
        self.snapshot_files.borrow_mut().remove(name);
        let file = checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.root.join(name)),
        );
        // Duplicate this open file object; a fresh open cannot read through a
        // Windows exclusive byte-range lock held by the owner.
        self.snapshot_files
            .borrow_mut()
            .insert(name, checked(file.try_clone()));
        file
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        self.snapshot_files.get_mut().clear();
        let _ = fs::remove_dir_all(&self.root);
    }
}

#[derive(Clone, Default)]
struct ProtocolFixtureControl {
    calls: Arc<AtomicUsize>,
    corrupt: bool,
}

impl NeuronInferenceControlPort for ProtocolFixtureControl {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let mut drive = vec![0; request.expected_output_width];
        drive[0] = 4 * request.feature_vector_q24[0];
        let mut receipt = checked(build_neuron_feature_receipt_v1(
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
                drive_q24: drive,
                prediction_q24: vec![0; request.expected_output_width],
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 2048,
                queue_age_micros: 3,
                latency_micros: 17,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ));
        if self.corrupt {
            receipt.receipt_digest = Digest32::of_bytes(b"corrupt model receipt");
        }
        Ok(receipt)
    }
}

fn native_config() -> SparseConfig {
    SparseConfig {
        model_digest: Digest32::of_bytes(b"head"),
        normalization_digest: Digest32::of_bytes(b"normalization"),
        generation: checked(Generation::new(/*value*/ 1)),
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

fn subject() -> StableId {
    checked(StableId::new("subject.1"))
}

fn objective() -> Digest32 {
    Digest32::of_bytes(b"objective")
}

fn scope() -> JournalScope {
    // V1 canonical subject encoding for this labelled component fixture.
    let id = subject();
    let raw = id.as_str().as_bytes();
    let mut bytes = b"hepta.neuron.subject-scope.v1".to_vec();
    bytes.extend_from_slice(&checked(u32::try_from(raw.len())).to_be_bytes());
    bytes.extend_from_slice(raw);
    JournalScope {
        scope_digest: Digest32::of_bytes(&bytes),
        objective_digest: objective(),
    }
}

fn input(sequence: u64, checkpoint_digest: Digest32) -> NeuronTickInputV1 {
    let feature_vector_q24 = vec![Q / 4, Q / 8, -Q / 8];
    NeuronTickInputV1 {
        tick_id: checked(StableId::new(format!("tick.{sequence}"))),
        subject_id: subject(),
        logical_sequence: sequence,
        monotonic_time_micros: sequence * 1000,
        checkpoint_digest,
        input_feature_digest: canonical_feature_vector_digest_v1(&feature_vector_q24),
        feature_vector_q24,
        objective_digest: objective(),
        ndu_snapshot_digest: Digest32::of_bytes(b"ndu"),
        body_generation: Some(1),
        modulator_digest: None,
    }
}

impl Fixture {
    fn witness(&self) -> FileAnchorWitnessStore {
        checked(FileAnchorWitnessStore::open(
            self.named_file("witness"),
            scope(),
            native_config().generation,
            /*max_records*/ 16,
        ))
    }

    fn runtime<W: AnchorWitnessStore>(&self, witness: W) -> NeuronRuntime<W> {
        let native = native_config();
        checked(NeuronRuntime::bootstrap(
            self.file(),
            native.clone(),
            scope(),
            /*max_records*/ 16,
            runtime_config(&native),
            witness,
        ))
    }

    fn owner(
        &self,
        control: ProtocolFixtureControl,
    ) -> AgentdNeuronOwner<FileAnchorWitnessStore, ProtocolFixtureControl> {
        AgentdNeuronOwner::new(self.runtime(self.witness()), control)
    }

    fn snapshot(&self) -> (Vec<u8>, Vec<u8>) {
        let mut files = self.snapshot_files.borrow_mut();
        let journal = snapshot_file(files.get_mut("journal").expect("journal owner opened"));
        let witness = snapshot_file(files.get_mut("witness").expect("witness owner opened"));
        (journal, witness)
    }
}

fn snapshot_file(file: &mut File) -> Vec<u8> {
    let position = checked(file.stream_position());
    checked(file.seek(SeekFrom::Start(0)));
    let mut bytes = Vec::new();
    let read = file.read_to_end(&mut bytes);
    // The observer shares its cursor with the owner; restore it even on error.
    let restore = file.seek(SeekFrom::Start(position));
    checked(read);
    checked(restore);
    bytes
}

#[test]
fn agentd_preparation_is_unpublished_and_commit_reuses_the_receipt() {
    let fixture = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let mut owner = fixture.owner(control.clone());
    let before = fixture.snapshot();
    let tick = input(1, Digest32::ZERO);
    let prepared = checked(owner.prepare(tick.clone()));
    assert_eq!(prepared.input(), &tick);
    assert_eq!(fixture.snapshot(), before);
    assert_eq!(checked(owner.runtime().current_anchor()), None);
    let mut expected = prepared.preview().clone();
    let output = checked(owner.commit(prepared));
    expected.tick.resource_receipt.execution_micros = output.tick.resource_receipt.execution_micros;
    assert_eq!(output, expected);
    assert_eq!(
        checked(owner.runtime().current_anchor()),
        Some(JournalAnchor {
            sequence: 1,
            checkpoint_digest: output.tick.checkpoint_after
        })
    );
    let after = fixture.snapshot();
    assert_ne!(after.0, before.0);
    assert_ne!(after.1, before.1);
    assert_eq!(control.calls.load(Ordering::SeqCst), 1);
}

#[test]
fn agentd_dropped_preparation_keeps_files_unchanged_after_model_work() {
    let fixture = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let mut owner = fixture.owner(control.clone());
    let before = fixture.snapshot();
    drop(checked(owner.prepare(input(1, Digest32::ZERO))));
    assert_eq!(fixture.snapshot(), before);
    assert_eq!(checked(owner.runtime().current_anchor()), None);
    assert_eq!(control.calls.load(Ordering::SeqCst), 1);
}

#[test]
fn agentd_foreign_and_stale_tokens_cannot_publish() {
    let first = Fixture::new();
    let second = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let mut a = first.owner(control.clone());
    let mut b = second.owner(ProtocolFixtureControl::default());
    let foreign = checked(a.prepare(input(1, Digest32::ZERO)));
    let before = second.snapshot();
    assert_eq!(
        b.commit(foreign),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(second.snapshot(), before);
    let prepared = checked(a.prepare(input(1, Digest32::ZERO)));
    let stale = checked(a.prepare(input(1, Digest32::ZERO)));
    checked(a.commit(prepared));
    let committed = first.snapshot();
    assert_eq!(a.commit(stale), Err(NeuronRuntimeError::CheckpointMismatch));
    assert_eq!(first.snapshot(), committed);
    assert_eq!(control.calls.load(Ordering::SeqCst), 3);
}

#[test]
fn agentd_reopened_owner_cannot_commit_a_prior_incarnation_token() {
    let fixture = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let mut owner = fixture.owner(control.clone());
    checked(owner.tick(input(1, Digest32::ZERO)));
    let anchor = checked(owner.runtime().current_anchor()).expect("first tick committed");
    let prepared = checked(owner.prepare(input(2, anchor.checkpoint_digest)));
    let before = fixture.snapshot();
    drop(owner);
    let native = native_config();
    let runtime = checked(NeuronRuntime::recover(
        fixture.file(),
        native.clone(),
        scope(),
        /*max_records*/ 16,
        runtime_config(&native),
        anchor,
        fixture.witness(),
    ));
    let mut reopened = AgentdNeuronOwner::new(runtime, control.clone());
    assert_eq!(
        reopened.commit(prepared),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(checked(reopened.runtime().current_anchor()), Some(anchor));
    assert_eq!(fixture.snapshot(), before);
    assert_eq!(control.calls.load(Ordering::SeqCst), 2);
}

struct FailOnceWitness {
    inner: FileAnchorWitnessStore,
    fail_next: Arc<AtomicBool>,
}

impl AnchorWitnessStore for FailOnceWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if self.fail_next.swap(false, Ordering::SeqCst) {
            return Err(WitnessStoreError::Unavailable);
        }
        self.inner.compare_and_swap(expected, next)
    }
}

#[test]
fn agentd_prepared_commit_keeps_original_pending_tick_reconciliation() {
    let fixture = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let fail_next = Arc::new(AtomicBool::new(false));
    let witness = FailOnceWitness {
        inner: fixture.witness(),
        fail_next: fail_next.clone(),
    };
    let mut owner = AgentdNeuronOwner::new(fixture.runtime(witness), control.clone());
    let tick = input(1, Digest32::ZERO);
    let prepared = checked(owner.prepare(tick.clone()));
    fail_next.store(true, Ordering::SeqCst);
    assert!(matches!(
        owner.commit(prepared),
        Err(NeuronRuntimeError::WitnessAfterCommit {
            error: WitnessStoreError::Unavailable,
            ..
        })
    ));
    let anchor =
        checked(owner.runtime().current_anchor()).expect("journal committed before witness");
    let pending = fixture.snapshot();
    assert!(matches!(
        owner.prepare(input(2, anchor.checkpoint_digest)),
        Err(NeuronRuntimeError::PendingReconciliation)
    ));
    let recovered = checked(owner.tick(tick));
    assert_eq!(recovered.tick.checkpoint_after, anchor.checkpoint_digest);
    assert_eq!(fixture.snapshot().0, pending.0);
    assert_ne!(fixture.snapshot().1, pending.1);
    assert_eq!(control.calls.load(Ordering::SeqCst), 1);
}

struct StubWitness;

impl AnchorWitnessStore for StubWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        Ok(None)
    }

    fn compare_and_swap(
        &mut self,
        _expected: Option<JournalAnchor>,
        _next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        Ok(())
    }
}

struct StubInferenceControl;

impl NeuronInferenceControlPort for StubInferenceControl {
    fn execute_feature(
        &mut self,
        _request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        Err(NeuronModelError::Rejected)
    }
}

#[test]
fn agentd_neuron_owner_is_a_compiled_product_surface() {
    let name = std::any::type_name::<AgentdNeuronOwner<StubWitness, StubInferenceControl>>();
    assert!(name.contains("AgentdNeuronOwner"));
}

#[path = "neuron_runtime_owner_tests.rs"]
mod owner;
