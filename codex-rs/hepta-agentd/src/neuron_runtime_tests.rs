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
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

const Q: i64 = 1 << 24;
static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-agentd-neuron-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&root));
        Self(root)
    }

    fn file(&self) -> File {
        self.named_file("journal")
    }

    fn named_file(&self, name: &str) -> File {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.0.join(name)),
        )
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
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
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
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
}

fn snapshot<W: AnchorWitnessStore, P: NeuronInferenceControlPort>(
    owner: &mut AgentdNeuronOwner<W, P>,
) -> (Vec<u8>, Vec<u8>) {
    checked(
        owner
            .runtime
            .qualification_file_bytes(/*max_bytes*/ 1 << 20),
    )
}

#[test]
fn agentd_preparation_is_unpublished_and_commit_reuses_the_receipt() {
    let fixture = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let mut owner = fixture.owner(control.clone());
    let before = snapshot(&mut owner);
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
    let prepared = checked(owner.prepare(tick.clone()));
    assert_eq!(prepared.input(), &tick);
    assert_eq!(snapshot(&mut owner), before);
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
    let after = snapshot(&mut owner);
    assert_ne!(after.0, before.0);
    assert_ne!(after.1, before.1);
    assert_eq!(control.calls.load(Ordering::SeqCst), 1);
}

#[test]
fn agentd_dropped_preparation_keeps_files_unchanged_after_model_work() {
    let fixture = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let mut owner = fixture.owner(control.clone());
    let before = snapshot(&mut owner);
    drop(checked(
        owner.prepare(input(/*sequence*/ 1, Digest32::ZERO)),
    ));
    assert_eq!(snapshot(&mut owner), before);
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
    let foreign = checked(a.prepare(input(/*sequence*/ 1, Digest32::ZERO)));
    let before = snapshot(&mut b);
    assert_eq!(
        b.commit(foreign),
        Err(NeuronRuntimeError::CheckpointMismatch)
    );
    assert_eq!(snapshot(&mut b), before);
    let prepared = checked(a.prepare(input(/*sequence*/ 1, Digest32::ZERO)));
    let stale = checked(a.prepare(input(/*sequence*/ 1, Digest32::ZERO)));
    checked(a.commit(prepared));
    let committed = snapshot(&mut a);
    assert_eq!(a.commit(stale), Err(NeuronRuntimeError::CheckpointMismatch));
    assert_eq!(snapshot(&mut a), committed);
    assert_eq!(control.calls.load(Ordering::SeqCst), 3);
}

#[test]
fn agentd_reopened_owner_cannot_commit_a_prior_incarnation_token() {
    let fixture = Fixture::new();
    let control = ProtocolFixtureControl::default();
    let mut owner = fixture.owner(control.clone());
    checked(owner.tick(input(/*sequence*/ 1, Digest32::ZERO)));
    let anchor = checked(owner.runtime().current_anchor()).expect("first tick committed");
    let prepared = checked(owner.prepare(input(/*sequence*/ 2, anchor.checkpoint_digest)));
    let before = snapshot(&mut owner);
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
    assert_eq!(snapshot(&mut reopened), before);
    assert_eq!(control.calls.load(Ordering::SeqCst), 2);
}

struct FailOnceWitness {
    inner: FileAnchorWitnessStore,
    fail_next: Arc<AtomicBool>,
}

impl AnchorWitnessStore for FailOnceWitness {
    fn qualification_file_bytes(&mut self, max_bytes: usize) -> Result<Vec<u8>, WitnessStoreError> {
        self.inner.qualification_file_bytes(max_bytes)
    }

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
    let tick = input(/*sequence*/ 1, Digest32::ZERO);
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
    let pending = snapshot(&mut owner);
    assert!(matches!(
        owner.prepare(input(/*sequence*/ 2, anchor.checkpoint_digest)),
        Err(NeuronRuntimeError::PendingReconciliation)
    ));
    let recovered = checked(owner.tick(tick));
    assert_eq!(recovered.tick.checkpoint_after, anchor.checkpoint_digest);
    assert_eq!(snapshot(&mut owner).0, pending.0);
    assert_ne!(snapshot(&mut owner).1, pending.1);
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

#[test]
fn ndu_final_use_binding_fences_snapshot_read_and_owner() {
    use codex_hepta_neuron::NeuronTickInputV1;
    use codex_hepta_neuron::canonical_feature_vector_digest_v1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::Generation;
    use codex_hepta_types::NduSnapshotRefV1;
    use codex_hepta_types::StableId;
    let digest = |label: &[u8]| Digest32::of_bytes(label);
    let subject = StableId::new("subject").unwrap();
    let tick = NeuronTickInputV1 {
        tick_id: StableId::new("tick").unwrap(),
        subject_id: subject.clone(),
        logical_sequence: 1,
        monotonic_time_micros: 1,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(&[1 << 24]),
        feature_vector_q24: vec![1 << 24],
        objective_digest: digest(b"objective"),
        ndu_snapshot_digest: digest(b"ndu"),
        body_generation: None,
        modulator_digest: None,
    };
    let snapshot = NduSnapshotRefV1 {
        scope_id: subject,
        owner_id: StableId::new("ndu-owner").unwrap(),
        generation: Generation::new(/*value*/ 3).unwrap(),
        route_fence: 9,
        revocation_epoch: 7,
        policy_digest: digest(b"policy"),
        snapshot_digest: tick.ndu_snapshot_digest,
        projection_head_digest: digest(b"head"),
    };
    let read_receipt = digest(b"independently-verified-read");
    let owner = StableId::new("neuron-owner").unwrap();
    let baseline =
        super::neuron_ndu_final_use_binding_v1(&owner, &tick, &snapshot, read_receipt).unwrap();
    let different_fence = NduSnapshotRefV1 {
        route_fence: 10,
        ..snapshot.clone()
    };
    assert_ne!(
        baseline,
        super::neuron_ndu_final_use_binding_v1(&owner, &tick, &different_fence, read_receipt)
            .unwrap()
    );
    assert_ne!(
        baseline,
        super::neuron_ndu_final_use_binding_v1(&owner, &tick, &snapshot, digest(b"other-read"))
            .unwrap()
    );
    assert!(
        super::neuron_ndu_final_use_binding_v1(&owner, &tick, &snapshot, Digest32::ZERO).is_err()
    );
    let wrong_scope = NduSnapshotRefV1 {
        scope_id: StableId::new("wrong").unwrap(),
        ..snapshot
    };
    assert!(
        super::neuron_ndu_final_use_binding_v1(&owner, &tick, &wrong_scope, read_receipt).is_err()
    );
}

#[cfg(unix)]
mod authorized_mode {
    use super::*;
    use crate::NduReadFrontierPortV1;
    use crate::NduReadVerificationErrorV1;
    use crate::NduReadVerifierV1;
    use crate::SignedNduSnapshotReadV1;
    use codex_hepta_contracts::AuthorityClock;
    use codex_hepta_contracts::AuthorityTrustError;
    use codex_hepta_contracts::FinalUseAuthority;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::FinalUseRevocations;
    use codex_hepta_contracts::SignedFinalUseGrant;
    use codex_hepta_types::NduSnapshotRefV1;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use pretty_assertions::assert_eq;

    #[derive(Debug)]
    struct FixedClock;

    impl AuthorityClock for FixedClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            Ok(1000)
        }
    }

    #[derive(Debug)]
    struct Frontier {
        selected: NduSnapshotRefV1,
        calls: AtomicUsize,
        change_after_first: bool,
    }

    impl NduReadFrontierPortV1 for Frontier {
        fn latest(&self, scope: &StableId) -> Result<NduSnapshotRefV1, NduReadVerificationErrorV1> {
            if scope != &self.selected.scope_id {
                return Err(NduReadVerificationErrorV1::FrontierUnavailable);
            }
            let count = self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
            let mut current = self.selected.clone();
            if self.change_after_first && count > 0 {
                current.route_fence += 1;
            }
            Ok(current)
        }
    }

    struct AdmissionFixture {
        owner: AgentdNeuronOwner<FileAnchorWitnessStore, ProtocolFixtureControl>,
        authority: FinalUseAuthority,
        read: SignedNduSnapshotReadV1,
        grant: SignedFinalUseGrant,
    }

    fn admitted_owner(
        fixture: &Fixture,
        control: ProtocolFixtureControl,
        change_after_first: bool,
    ) -> AdmissionFixture {
        let request = input(/*sequence*/ 1, Digest32::ZERO);
        let selected = NduSnapshotRefV1 {
            scope_id: request.subject_id.clone(),
            owner_id: checked(StableId::new("ndu.fixture")),
            generation: native_config().generation,
            route_fence: 7,
            revocation_epoch: 9,
            policy_digest: Digest32::of_bytes(b"policy"),
            snapshot_digest: request.ndu_snapshot_digest,
            projection_head_digest: Digest32::of_bytes(b"head"),
        };
        let read_secret = [43; 32];
        let read_key = SigningKey::from_bytes(&read_secret);
        let mut read = SignedNduSnapshotReadV1 {
            snapshot: selected.clone(),
            read_id: checked(StableId::new("read.fixture")),
            read_receipt_digest: Digest32::of_bytes(b"durable read fixture"),
            issued_at_unix_ms: 900,
            expires_at_unix_ms: 1100,
            signature: [0; 64],
        };
        read.signature = read_key.sign(&checked(read.signing_bytes())).to_bytes();
        let frontier = Arc::new(Frontier {
            selected,
            calls: AtomicUsize::new(/*v*/ 0),
            change_after_first,
        });
        let verifier = checked(NduReadVerifierV1::new(
            read.snapshot.owner_id.clone(),
            read_key.verifying_key().to_bytes(),
            Arc::new(FixedClock),
            frontier.clone(),
        ));
        let verified_read = checked(verifier.verify(&read));
        frontier.calls.store(/*val*/ 0, Ordering::SeqCst);
        let neuron_owner_id = checked(StableId::new("neuron.fixture"));
        let binding = checked(super::super::neuron_ndu_final_use_binding_v1(
            &neuron_owner_id,
            &request,
            &read.snapshot,
            verified_read,
        ));
        let issuer_secret = [71; 32];
        let issuer = SigningKey::from_bytes(&issuer_secret);
        let authority = checked(FinalUseAuthority::open_state_dir_with_clock(
            &fixture.0.join("authority"),
            "issuer.fixture".to_owned(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: read.snapshot.revocation_epoch,
                revision: 1,
                revoked_grant_ids: std::collections::BTreeSet::new(),
            },
            Arc::new(FixedClock),
        ));
        let unsigned = FinalUseGrant {
            schema_version: 1,
            signer_id: "issuer.fixture".to_owned(),
            authority_epoch: read.snapshot.revocation_epoch,
            grant_id: "grant.fixture".to_owned(),
            nonce: [5; 32],
            binding,
            not_before_unix_ms: 900,
            expires_at_unix_ms: 1100,
        };
        let signature = issuer
            .sign(&checked(unsigned.signing_bytes()))
            .to_bytes()
            .to_vec();
        let grant = SignedFinalUseGrant {
            grant: unsigned,
            signature,
        };
        let owner = AgentdNeuronOwner::new_authorized(
            fixture.runtime(fixture.witness()),
            control,
            neuron_owner_id,
            authority.clone(),
            verifier,
        );
        AdmissionFixture {
            owner,
            authority,
            read,
            grant,
        }
    }

    #[test]
    fn authorized_owner_rejects_unsigned_tick_prepare_and_commit() {
        let fixture = Fixture::new();
        let control = ProtocolFixtureControl::default();
        let mut admitted =
            admitted_owner(&fixture, control.clone(), /*change_after_first*/ false);
        let before = snapshot(&mut admitted.owner);
        assert_eq!(
            admitted.owner.tick(input(/*sequence*/ 1, Digest32::ZERO)),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        );
        assert!(matches!(
            admitted
                .owner
                .prepare(input(/*sequence*/ 1, Digest32::ZERO)),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        ));
        let foreign_fixture = Fixture::new();
        let mut foreign = foreign_fixture.owner(ProtocolFixtureControl::default());
        let prepared = checked(foreign.prepare(input(/*sequence*/ 1, Digest32::ZERO)));
        assert_eq!(
            admitted.owner.commit(prepared),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        );
        assert_eq!(snapshot(&mut admitted.owner), before);
        assert_eq!(checked(admitted.owner.runtime().current_anchor()), None);
        assert_eq!(control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(checked(admitted.authority.capacity()).used_nonces, 0);
    }

    #[test]
    fn authorized_owner_executes_once_with_the_exact_signed_read() {
        let fixture = Fixture::new();
        let control = ProtocolFixtureControl::default();
        let mut admitted =
            admitted_owner(&fixture, control.clone(), /*change_after_first*/ false);
        let request = input(/*sequence*/ 1, Digest32::ZERO);
        let output = checked(admitted.owner.tick_bound(
            request.clone(),
            &admitted.read,
            &admitted.grant,
        ));
        assert_eq!(control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(checked(admitted.authority.capacity()).used_nonces, 1);
        assert_eq!(
            checked(admitted.owner.runtime().current_anchor()),
            Some(JournalAnchor {
                sequence: 1,
                checkpoint_digest: output.tick.checkpoint_after
            })
        );
        let committed = snapshot(&mut admitted.owner);
        assert!(
            admitted
                .owner
                .tick_bound(request, &admitted.read, &admitted.grant)
                .is_err()
        );
        assert_eq!(snapshot(&mut admitted.owner), committed);
        assert_eq!(control.calls.load(Ordering::SeqCst), 1);
    }

    #[test]
    fn changed_ndu_frontier_after_claim_prevents_model_and_publication() {
        let fixture = Fixture::new();
        let control = ProtocolFixtureControl::default();
        let mut admitted =
            admitted_owner(&fixture, control.clone(), /*change_after_first*/ true);
        let before = snapshot(&mut admitted.owner);
        assert!(
            admitted
                .owner
                .tick_bound(
                    input(/*sequence*/ 1, Digest32::ZERO),
                    &admitted.read,
                    &admitted.grant,
                )
                .is_err()
        );
        assert_eq!(checked(admitted.authority.capacity()).used_nonces, 1);
        assert_eq!(control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(checked(admitted.owner.runtime().current_anchor()), None);
        assert_eq!(snapshot(&mut admitted.owner), before);
    }

    fn private_fixture() -> Fixture {
        use std::os::unix::fs::PermissionsExt;
        let fixture = Fixture::new();
        checked(fs::set_permissions(
            &fixture.0,
            fs::Permissions::from_mode(/*mode*/ 0o700),
        ));
        fixture
    }

    fn durable_read_verifier(
        read: &SignedNduSnapshotReadV1,
        frontier: Arc<dyn NduReadFrontierPortV1>,
    ) -> NduReadVerifierV1 {
        let key = SigningKey::from_bytes(&[43; 32]);
        checked(NduReadVerifierV1::new(
            read.snapshot.owner_id.clone(),
            key.verifying_key().to_bytes(),
            Arc::new(FixedClock),
            frontier,
        ))
    }

    fn attach_durable_intent(
        admitted: AdmissionFixture,
        fixture: &Fixture,
        verifier: Option<NduReadVerifierV1>,
    ) -> AdmissionFixture {
        let AdmissionFixture {
            owner,
            authority,
            read,
            grant,
        } = admitted;
        let authorization = checked(owner.authorization.ok_or("authorized fixture"));
        let owner = checked(AgentdNeuronOwner::new_authorized_durable_from_path(
            owner.runtime,
            owner.inference_control,
            authorization.neuron_owner_id,
            authorization.final_use,
            verifier.unwrap_or(authorization.ndu_read_verifier),
            &fixture.0.join("effect-intent.wal"),
            /* max_records */ 16,
        ));
        AdmissionFixture {
            owner,
            authority,
            read,
            grant,
        }
    }

    fn attach_evidence(mut admitted: AdmissionFixture, fixture: &Fixture) -> AdmissionFixture {
        let (file, directory) = checked(
            crate::neuron_effect_bootstrap::open_owned_neuron_journal_v1(
                &fixture.0.join("metrics.wal"),
                true,
            ),
        );
        checked(file.sync_all());
        let sink = checked(
            codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1::open_file(
                file, /* capacity */ 16, /* group_size */ 2,
                /* flush_interval_ms */ 100,
            ),
        );
        checked(directory.sync_all());
        admitted.owner = admitted.owner.with_metric_sink(Arc::new(sink));
        admitted
    }

    #[test]
    fn explicit_durable_entry_rejects_missing_intent_without_model_or_nonce() {
        let fixture = private_fixture();
        let control = ProtocolFixtureControl::default();
        let mut admitted =
            admitted_owner(&fixture, control.clone(), /*change_after_first*/ false);
        let before = snapshot(&mut admitted.owner);
        assert_eq!(
            admitted.owner.tick_bound_durable(
                input(/*sequence*/ 1, Digest32::ZERO),
                &admitted.read,
                &admitted.grant,
            ),
            Err(NeuronRuntimeError::PendingReconciliation),
        );
        assert!(!admitted.owner.production_metrics_ready());
        assert_eq!(snapshot(&mut admitted.owner), before);
        assert_eq!(control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(checked(admitted.authority.capacity()).used_nonces, 0);
        assert!(!fixture.0.join("effect-intent.wal").exists());
    }

    #[test]
    fn durable_owner_never_falls_back_when_metrics_or_publisher_are_missing() {
        let fixture = private_fixture();
        let control = ProtocolFixtureControl::default();
        let admitted = admitted_owner(&fixture, control.clone(), /*change_after_first*/ false);
        let mut admitted = attach_durable_intent(admitted, &fixture, None);
        let before = snapshot(&mut admitted.owner);
        let intent_before = checked(fs::read(fixture.0.join("effect-intent.wal")));
        assert_eq!(
            admitted.owner.tick_bound(
                input(/*sequence*/ 1, Digest32::ZERO),
                &admitted.read,
                &admitted.grant
            ),
            Err(NeuronRuntimeError::PendingReconciliation),
        );
        assert_eq!(control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(checked(admitted.authority.capacity()).used_nonces, 0);
        admitted = attach_evidence(admitted, &fixture);
        assert!(admitted.owner.production_metrics_ready());
        // The original read-only frontier verifies the read, but cannot CAS.
        assert_eq!(
            admitted.owner.tick_bound(
                input(/*sequence*/ 1, Digest32::ZERO),
                &admitted.read,
                &admitted.grant
            ),
            Err(NeuronRuntimeError::PendingReconciliation),
        );
        assert_eq!(control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(checked(admitted.authority.capacity()).used_nonces, 0);
        assert_eq!(snapshot(&mut admitted.owner), before);
        assert_eq!(
            checked(fs::read(fixture.0.join("effect-intent.wal"))),
            intent_before
        );
        assert_eq!(
            admitted
                .owner
                .effect_intent_status()
                .unwrap()
                .attempted_ticks,
            0
        );
    }

    #[test]
    fn production_bootstrap_commits_through_real_control_and_evidence_once() {
        use crate::neuron_control_frontier::ControlNduFrontierAdapterV1;
        use codex_hepta_control_plane::NduPublicationOwnerV1;

        let fixture = private_fixture();
        let control = ProtocolFixtureControl::default();
        let AdmissionFixture {
            owner,
            authority,
            read,
            grant,
        } = admitted_owner(&fixture, control.clone(), /*change_after_first*/ false);
        let publication = Arc::new(checked(NduPublicationOwnerV1::open_production(
            &fixture.0.join("control.wal"),
            read.snapshot.clone(),
            Digest32::ZERO,
        )));
        let verifier = durable_read_verifier(
            &read,
            Arc::new(ControlNduFrontierAdapterV1::new(publication.clone())),
        );
        let authorization = owner.authorization.expect("authorized fixture");
        let mut owner = checked(
            crate::neuron_production_bootstrap::bootstrap_neuron_production_owner_v1(
                owner.runtime,
                owner.inference_control,
                authorization.neuron_owner_id,
                authorization.final_use,
                verifier,
                &fixture.0.join("effect-intent.wal"),
                &fixture.0.join("metrics.wal"),
                scope(),
                /* max_records */ 16,
            ),
        );
        assert!(owner.production_metrics_ready());
        let output =
            checked(owner.tick_bound(input(/*sequence*/ 1, Digest32::ZERO), &read, &grant));
        assert_eq!(control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(checked(authority.capacity()).used_nonces, 1);
        assert_eq!(
            checked(publication.current()).1,
            output.tick.checkpoint_after
        );
        let status = owner.effect_intent_status().expect("durable mode");
        assert_eq!(status.attempted_ticks, 1);
        assert_eq!(status.durable_records, 2);
        assert_eq!(status.unresolved_tick, None);
        assert!(owner.flush_production_metrics());
        assert!(!checked(fs::read(fixture.0.join("metrics.wal"))).is_empty());
        let bytes = snapshot(&mut owner);
        assert!(
            owner
                .tick_bound(input(/*sequence*/ 1, Digest32::ZERO), &read, &grant)
                .is_err()
        );
        assert_eq!(snapshot(&mut owner), bytes);
        assert_eq!(control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(owner.effect_intent_status().unwrap().durable_records, 2);
        // A lone sparse-journal rollover cannot change the production WAL's generation.
        assert_eq!(
            owner.rollover(fixture.named_file("next-journal"), 16),
            Err(NeuronRuntimeError::PendingReconciliation),
        );
        assert_eq!(
            owner.recover_next_segment(fixture.named_file("next-recovery"), 16),
            Err(NeuronRuntimeError::PendingReconciliation),
        );
        assert_eq!(snapshot(&mut owner), bytes);
        assert!(checked(fs::read(fixture.0.join("next-journal"))).is_empty());
        assert!(checked(fs::read(fixture.0.join("next-recovery"))).is_empty());
        assert!(owner.flush_production_metrics());
        // A replaced Evidence pathname with the same permissions is a different
        // owner. Observed loss remains sticky even if the old name is restored.
        use std::os::unix::fs::PermissionsExt;
        let metrics = fixture.0.join("metrics.wal");
        let moved_metrics = fixture.0.join("original-metrics.wal");
        let original_metrics = checked(fs::read(&metrics));
        checked(fs::rename(&metrics, &moved_metrics));
        checked(fs::write(&metrics, b""));
        checked(fs::set_permissions(
            &metrics,
            fs::Permissions::from_mode(/*mode*/ 0o600),
        ));
        assert!(!owner.production_metrics_ready());
        assert_eq!(
            owner.tick_bound(
                input(/*sequence*/ 2, output.tick.checkpoint_after),
                &read,
                &grant
            ),
            Err(NeuronRuntimeError::PendingReconciliation),
        );
        assert_eq!(control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(checked(authority.capacity()).used_nonces, 1);
        assert_eq!(checked(fs::read(&moved_metrics)), original_metrics);
        checked(fs::remove_file(&metrics));
        checked(fs::rename(&moved_metrics, &metrics));
        assert!(!owner.production_metrics_ready());
        assert!(!owner.flush_production_metrics());
        assert_eq!(checked(fs::read(&metrics)), original_metrics);
    }

    #[derive(Debug)]
    struct RejectCheckpointPublication(NduSnapshotRefV1);

    impl NduReadFrontierPortV1 for RejectCheckpointPublication {
        fn latest(&self, scope: &StableId) -> Result<NduSnapshotRefV1, NduReadVerificationErrorV1> {
            if scope != &self.0.scope_id {
                return Err(NduReadVerificationErrorV1::StaleFrontier);
            }
            Ok(self.0.clone())
        }

        fn check_checkpoint_publisher(
            &self,
            expected: &NduSnapshotRefV1,
            previous: Digest32,
        ) -> Result<(), NduReadVerificationErrorV1> {
            if expected != &self.0 || !previous.is_zero() {
                return Err(NduReadVerificationErrorV1::StaleFrontier);
            }
            Ok(())
        }

        fn compare_and_publish_checkpoint(
            &self,
            _expected: &NduSnapshotRefV1,
            _read: Digest32,
            _tick: Digest32,
            _previous: Digest32,
            _next: Digest32,
        ) -> Result<Digest32, NduReadVerificationErrorV1> {
            Err(NduReadVerificationErrorV1::CheckpointPublicationUnavailable)
        }
    }

    #[test]
    fn failed_control_cas_keeps_the_intent_pending_without_model_replay() {
        let fixture = private_fixture();
        let control = ProtocolFixtureControl::default();
        let admitted = admitted_owner(&fixture, control.clone(), /*change_after_first*/ false);
        let verifier = durable_read_verifier(
            &admitted.read,
            Arc::new(RejectCheckpointPublication(admitted.read.snapshot.clone())),
        );
        let admitted = attach_durable_intent(admitted, &fixture, Some(verifier));
        let mut admitted = attach_evidence(admitted, &fixture);
        let request = input(/*sequence*/ 1, Digest32::ZERO);
        assert_eq!(
            admitted
                .owner
                .tick_bound(request.clone(), &admitted.read, &admitted.grant),
            Err(NeuronRuntimeError::NduStaleAfterEffect),
        );
        assert_eq!(control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(checked(admitted.authority.capacity()).used_nonces, 1);
        let status = admitted
            .owner
            .effect_intent_status()
            .expect("durable intent");
        assert_eq!(status.durable_records, 1);
        assert!(status.unresolved_tick.is_some());
        let pending = snapshot(&mut admitted.owner);
        assert!(
            admitted
                .owner
                .tick_bound(request, &admitted.read, &admitted.grant)
                .is_err()
        );
        assert_eq!(control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(snapshot(&mut admitted.owner), pending);
        assert_eq!(
            admitted
                .owner
                .effect_intent_status()
                .unwrap()
                .durable_records,
            1
        );
        drop(admitted);
        let recovered = checked(
            crate::neuron_effect_bootstrap::bootstrap_durable_neuron_effect_intent_v1(
                &fixture.0.join("effect-intent.wal"),
                scope(),
                native_config().generation,
                16,
            ),
        );
        assert_eq!(recovered.status().unresolved_tick, status.unresolved_tick);
        assert_eq!(
            recovered.can_prepare(Digest32::of_bytes(b"new-business-tick-after-restart")),
            Err(codex_hepta_neuron::NeuronEffectIntentErrorV1::PendingReconciliation),
        );
    }
}

#[derive(Debug, Default)]
struct RecordingPhaseSink {
    events: std::sync::Mutex<Vec<codex_hepta_types::PhaseMetricEventV1>>,
    fail: std::sync::atomic::AtomicBool,
}

impl codex_hepta_types::PhaseMetricSinkV1 for RecordingPhaseSink {
    fn record(
        &self,
        event: codex_hepta_types::PhaseMetricEventV1,
    ) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        if self.fail.load(std::sync::atomic::Ordering::Acquire) {
            return Err(codex_hepta_types::PhaseMetricSinkErrorV1::Backpressure);
        }
        self.events
            .lock()
            .map_err(|_| codex_hepta_types::PhaseMetricSinkErrorV1::Unavailable)?
            .push(event);
        Ok(())
    }

    fn healthy(&self) -> bool {
        !self.fail.load(std::sync::atomic::Ordering::Acquire)
    }

    fn flush(&self) -> Result<(), codex_hepta_types::PhaseMetricSinkErrorV1> {
        if self.healthy() {
            Ok(())
        } else {
            Err(codex_hepta_types::PhaseMetricSinkErrorV1::Unavailable)
        }
    }
}

#[test]
fn observed_neuron_feature_is_real_and_metric_loss_is_sticky() {
    use std::sync::atomic::AtomicU64;
    use std::sync::atomic::Ordering;
    use std::time::Duration;

    use codex_hepta_types::Digest32;
    use codex_hepta_types::PhaseMetricEventV1;
    use codex_hepta_types::PhaseMetricKindV1;

    let sink = RecordingPhaseSink::default();
    let failure_count = AtomicU64::new(/*v*/ 0);
    let scope = Digest32::of_bytes(b"scope");
    let operation = Digest32::of_bytes(b"signed-neuron-tick");
    super::observe_phase_v1(
        Some(&sink),
        &failure_count,
        scope,
        operation,
        PhaseMetricKindV1::NeuronFeature,
        Duration::from_micros(/*micros*/ 42),
        true,
    );
    assert_eq!(
        sink.events.lock().expect("retained metrics").as_slice(),
        &[PhaseMetricEventV1 {
            scope_digest: scope,
            operation_digest: operation,
            phase: PhaseMetricKindV1::NeuronFeature,
            latency_micros: 42,
            succeeded: true,
        }],
    );
    assert_eq!(failure_count.load(Ordering::Acquire), 0);
    sink.fail.store(true, Ordering::Release);
    super::observe_phase_v1(
        Some(&sink),
        &failure_count,
        scope,
        operation,
        PhaseMetricKindV1::NeuronFeature,
        Duration::from_micros(/*micros*/ 43),
        false,
    );
    assert_eq!(failure_count.load(Ordering::Acquire), 1);
    sink.fail.store(false, Ordering::Release);
    assert!(codex_hepta_types::PhaseMetricSinkV1::healthy(&sink));
    assert_eq!(
        failure_count.load(Ordering::Acquire),
        1,
        "recovery of telemetry health may not erase an already lost sample"
    );
    super::observe_phase_v1(
        None,
        &failure_count,
        scope,
        operation,
        PhaseMetricKindV1::NeuronFeature,
        Duration::from_micros(/*micros*/ 10),
        false,
    );
    assert_eq!(failure_count.load(Ordering::Acquire), 1);
}
