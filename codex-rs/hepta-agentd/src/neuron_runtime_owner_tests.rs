//! Agentd's real owner, feature-receipt adapter, journal and file witness.
//!
//! The inference-control implementation below is a protocol fixture. These tests
//! exercise the product caller and durable recovery, not a deployed model worker
//! or automatic activation from daemon startup.

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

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
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::AgentdNeuronOwner;

const Q: i64 = 1 << 24;
const MAX_RECORDS: usize = 16;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("Agentd Neuron fixture failed: {error:?}"),
    }
}

#[derive(Clone, Copy, Debug)]
enum FeatureFault {
    Rejected,
    CorruptReceipt,
}

struct ProtocolFixture {
    calls: Arc<AtomicUsize>,
    fault: Option<FeatureFault>,
}

impl NeuronInferenceControlPort for ProtocolFixture {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        assert_eq!(request.feature_vector_q24, vec![Q / 4, Q / 8, -Q / 8]);
        assert_eq!(request.expected_output_width, 5);
        assert_eq!(request.model_id, checked(StableId::new("model.1")));
        assert_eq!(request.encoder_digest, Digest32::of_bytes(b"encoder"));
        assert_eq!(request.head_digest, Digest32::of_bytes(b"head"));
        assert_eq!(request.weights_digest, Digest32::of_bytes(b"weights"));
        if matches!(self.fault, Some(FeatureFault::Rejected)) {
            return Err(NeuronModelError::Rejected);
        }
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
                drive_q24: vec![Q, 0, 0, 0, 0],
                prediction_q24: vec![0; 5],
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 2048,
                queue_age_micros: 3,
                latency_micros: 17,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        ));
        if matches!(self.fault, Some(FeatureFault::CorruptReceipt)) {
            receipt.receipt_digest = Digest32::of_bytes(b"corrupt feature receipt");
        }
        Ok(receipt)
    }
}

fn native_config() -> SparseConfig {
    SparseConfig {
        model_digest: Digest32::of_bytes(b"head"),
        normalization_digest: Digest32::of_bytes(b"normalization"),
        generation: checked(Generation::new(1)),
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

fn scope() -> JournalScope {
    // Frozen V1 subject-scope encoding for the nine-byte ID "subject.1".
    // The encoding is a fixture, not another production scope encoder.
    JournalScope {
        scope_digest: Digest32::of_bytes(b"hepta.neuron.subject-scope.v1\x00\x00\x00\x09subject.1"),
        objective_digest: Digest32::of_bytes(b"objective"),
    }
}

fn input(sequence: u64, checkpoint_digest: Digest32) -> NeuronTickInputV1 {
    let feature_vector_q24 = vec![Q / 4, Q / 8, -Q / 8];
    NeuronTickInputV1 {
        tick_id: checked(StableId::new(format!("tick.{sequence}"))),
        subject_id: checked(StableId::new("subject.1")),
        logical_sequence: sequence,
        monotonic_time_micros: sequence * 1000,
        checkpoint_digest,
        input_feature_digest: canonical_feature_vector_digest_v1(&feature_vector_q24),
        feature_vector_q24,
        objective_digest: Digest32::of_bytes(b"objective"),
        ndu_snapshot_digest: Digest32::of_bytes(b"ndu"),
        body_generation: Some(1),
        modulator_digest: None,
    }
}

#[test]
fn agentd_neuron_owner_commits_feature_output_and_reopens_durable_state() {
    let fixture = Fixture::new();
    let calls = Arc::new(AtomicUsize::new(0));
    let mut owner = fixture.owner(None, &calls, None);
    let first = checked(owner.tick(input(1, Digest32::ZERO)));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(first.tick.checkpoint_before, Digest32::ZERO);
    assert_eq!(first.tick.active_indices, vec![0]);
    assert_eq!(first.tick.sparsity_ppm, 200_000);
    assert!(!first.tick.abstain);
    assert_eq!(first.tick.resource_receipt.checkpoint_bytes, 448);
    assert_eq!(first.tick.resource_receipt.journal_bytes_written, 384);
    assert_eq!(first.tick.resource_receipt.write_amplification_ppm, 857_143);
    assert_eq!(first.tick.resource_receipt.queue_age_micros, 3);
    assert_eq!(first.signal.signals_q24, vec![Q, 0, 0, 0, 0]);
    assert_eq!(first.signal.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        first.model_runtime.model_manifest_digest,
        Digest32::of_bytes(b"manifest")
    );
    assert_eq!(first.model_runtime.latency_micros, 17);
    let first_anchor = checked(owner.runtime().current_anchor()).expect("first committed anchor");
    assert_eq!(first_anchor.sequence, 1);
    assert_eq!(first_anchor.checkpoint_digest, first.tick.checkpoint_after);
    drop(owner);

    let mut recovered = fixture.owner(Some(first_anchor), &calls, None);
    assert_eq!(
        checked(recovered.runtime().current_anchor()),
        Some(first_anchor)
    );
    // Zero is invalid after bootstrap, before checkpoint matching.
    assert_eq!(
        recovered.tick(input(2, Digest32::ZERO)),
        Err(NeuronRuntimeError::InvalidInput)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let stale_checkpoint = Digest32::of_bytes(b"stale checkpoint");
    assert_ne!(stale_checkpoint, Digest32::ZERO);
    assert_ne!(stale_checkpoint, first_anchor.checkpoint_digest);
    // A stale checkpoint must be rejected before the product inference port.
    assert_eq!(
        recovered.tick(input(2, stale_checkpoint)),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let second = checked(recovered.tick(input(2, first_anchor.checkpoint_digest)));
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(second.tick.checkpoint_before, first.tick.checkpoint_after);
    let second_anchor =
        checked(recovered.runtime().current_anchor()).expect("second committed anchor");
    assert_eq!(second_anchor.sequence, 2);
    assert_eq!(
        second_anchor.checkpoint_digest,
        second.tick.checkpoint_after
    );
    assert_ne!(
        second_anchor.checkpoint_digest,
        first_anchor.checkpoint_digest
    );
    drop(recovered);

    let witness = fixture.witness();
    assert_eq!(checked(witness.current()), Some(second_anchor));
}

fn rejected_feature_preserves_durable_state(fault: FeatureFault) {
    let fixture = Fixture::new();
    let calls = Arc::new(AtomicUsize::new(0));
    let mut owner = fixture.owner(None, &calls, None);
    checked(owner.tick(input(1, Digest32::ZERO)));
    let first_anchor = checked(owner.runtime().current_anchor()).expect("first committed anchor");
    drop(owner);
    let before = fixture.durable_bytes();

    let mut rejecting = fixture.owner(Some(first_anchor), &calls, Some(fault));
    assert_eq!(
        rejecting.tick(input(2, first_anchor.checkpoint_digest)),
        Err(NeuronRuntimeError::Model(NeuronModelError::Rejected)),
        "fault {fault:?}"
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(
        checked(rejecting.runtime().current_anchor()),
        Some(first_anchor)
    );
    drop(rejecting);
    assert_eq!(fixture.durable_bytes(), before, "fault {fault:?}");

    // Reopen both independent files, then retry the same logical successor.
    let mut recovered = fixture.owner(Some(first_anchor), &calls, None);
    let second = checked(recovered.tick(input(2, first_anchor.checkpoint_digest)));
    assert_eq!(calls.load(Ordering::SeqCst), 3);
    assert_eq!(
        second.tick.checkpoint_before,
        first_anchor.checkpoint_digest
    );
    let second_anchor =
        checked(recovered.runtime().current_anchor()).expect("second committed anchor");
    assert_eq!(second_anchor.sequence, 2);
    assert_eq!(
        second_anchor.checkpoint_digest,
        second.tick.checkpoint_after
    );
    drop(recovered);
    let witness = fixture.witness();
    assert_eq!(checked(witness.current()), Some(second_anchor));
}

#[test]
fn agentd_neuron_owner_rejected_feature_preserves_journal_and_witness() {
    rejected_feature_preserves_durable_state(FeatureFault::Rejected);
}

#[test]
fn agentd_neuron_owner_corrupt_feature_receipt_preserves_journal_and_witness() {
    rejected_feature_preserves_durable_state(FeatureFault::CorruptReceipt);
}

struct Fixture(TempDir);

impl Fixture {
    fn new() -> Self {
        Self(checked(tempfile::tempdir()))
    }

    fn file(&self, name: &str) -> File {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.0.path().join(name)),
        )
    }

    fn witness(&self) -> FileAnchorWitnessStore {
        checked(FileAnchorWitnessStore::open(
            self.file("witness"),
            scope(),
            checked(Generation::new(1)),
            MAX_RECORDS,
        ))
    }

    fn owner(
        &self,
        anchor: Option<JournalAnchor>,
        calls: &Arc<AtomicUsize>,
        fault: Option<FeatureFault>,
    ) -> AgentdNeuronOwner<FileAnchorWitnessStore, ProtocolFixture> {
        let native = native_config();
        let config = runtime_config(&native);
        let witness = self.witness();
        assert_eq!(checked(witness.current()), anchor);
        let runtime = match anchor {
            None => checked(NeuronRuntime::bootstrap(
                self.file("journal"),
                native,
                scope(),
                MAX_RECORDS,
                config,
                witness,
            )),
            Some(anchor) => checked(NeuronRuntime::recover(
                self.file("journal"),
                native,
                scope(),
                MAX_RECORDS,
                config,
                anchor,
                witness,
            )),
        };
        AgentdNeuronOwner::new(
            runtime,
            ProtocolFixture {
                calls: Arc::clone(calls),
                fault,
            },
        )
    }

    // Call only after dropping the owner, so both exclusive file locks have
    // been released on every platform before a new path-based handle is opened.
    fn durable_bytes(&self) -> (Vec<u8>, Vec<u8>) {
        (
            checked(fs::read(self.0.path().join("journal"))),
            checked(fs::read(self.0.path().join("witness"))),
        )
    }
}
