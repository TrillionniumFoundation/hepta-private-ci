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
static NEXT: AtomicU64 = AtomicU64::new(0);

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
        (
            checked(fs::read(self.0.join("journal"))),
            checked(fs::read(self.0.join("witness"))),
        )
    }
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
        generation: Generation::new(3).unwrap(),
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
mod authorized_entry {
    use super::*;
    use crate::neuron_ndu_read::NduReadFrontierPortV1;
    use crate::neuron_ndu_read::NduReadVerificationErrorV1;
    use crate::neuron_ndu_read::NduReadVerifierV1;
    use crate::neuron_ndu_read::SignedNduSnapshotReadV1;
    use codex_hepta_contracts::AuthorityClock;
    use codex_hepta_contracts::AuthorityTrustError;
    use codex_hepta_contracts::FinalUseAuthority;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::FinalUseRevocations;
    use codex_hepta_contracts::SignedFinalUseGrant;
    use codex_hepta_types::NduSnapshotRefV1;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use std::collections::BTreeSet;
    use std::os::unix::fs::PermissionsExt;

    #[derive(Debug)]
    struct FixtureClock;

    impl AuthorityClock for FixtureClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            Ok(1000)
        }
    }

    // Local signed-admission fixture only. The default publication methods
    // remain unavailable; these tests do not emulate a CNS publisher.
    #[derive(Debug)]
    struct FixtureFrontier {
        snapshot: NduSnapshotRefV1,
        reads: AtomicUsize,
        change_after_first: AtomicBool,
    }

    impl NduReadFrontierPortV1 for FixtureFrontier {
        fn latest(&self, scope: &StableId) -> Result<NduSnapshotRefV1, NduReadVerificationErrorV1> {
            if scope != &self.snapshot.scope_id {
                return Err(NduReadVerificationErrorV1::FrontierUnavailable);
            }
            let ordinal = self.reads.fetch_add(1, Ordering::SeqCst);
            let mut current = self.snapshot.clone();
            if ordinal > 0 && self.change_after_first.load(Ordering::SeqCst) {
                current.route_fence += 1;
            }
            Ok(current)
        }
    }

    struct AuthorizedFixture {
        owner: AgentdNeuronOwner<FileAnchorWitnessStore, ProtocolFixtureControl>,
        control: ProtocolFixtureControl,
        authority: FinalUseAuthority,
        frontier: Arc<FixtureFrontier>,
        read: SignedNduSnapshotReadV1,
        grant: SignedFinalUseGrant,
        issuer: SigningKey,
        files: Fixture,
    }

    impl AuthorizedFixture {
        fn new() -> Self {
            let files = Fixture::new();
            checked(fs::set_permissions(
                &files.0,
                fs::Permissions::from_mode(0o700),
            ));
            let state_dir = files.0.join("authority");
            checked(fs::create_dir(&state_dir));
            checked(fs::set_permissions(
                &state_dir,
                fs::Permissions::from_mode(0o700),
            ));
            let issuer = SigningKey::from_bytes(&[71; 32]);
            let ndu_key = SigningKey::from_bytes(&[72; 32]);
            let authority = checked(FinalUseAuthority::open_state_dir_with_clock(
                &state_dir,
                "fixture-final-use-issuer".to_owned(),
                issuer.verifying_key().to_bytes(),
                FinalUseRevocations {
                    authority_epoch: 7,
                    revision: 1,
                    revoked_grant_ids: BTreeSet::new(),
                },
                Arc::new(FixtureClock),
            ));
            let tick = input(1, Digest32::ZERO);
            let snapshot = NduSnapshotRefV1 {
                scope_id: tick.subject_id.clone(),
                owner_id: checked(StableId::new("fixture-ndu-owner")),
                generation: native_config().generation,
                route_fence: 9,
                revocation_epoch: 7,
                policy_digest: Digest32::of_bytes(b"policy"),
                snapshot_digest: tick.ndu_snapshot_digest,
                projection_head_digest: Digest32::of_bytes(b"projection-head"),
            };
            let mut read = SignedNduSnapshotReadV1 {
                snapshot: snapshot.clone(),
                read_id: checked(StableId::new("fixture-signed-read")),
                read_receipt_digest: Digest32::of_bytes(b"independent-read"),
                issued_at_unix_ms: 900,
                expires_at_unix_ms: 1100,
                signature: [0; 64],
            };
            read.signature = ndu_key.sign(&checked(read.signing_bytes())).to_bytes();
            let frontier = Arc::new(FixtureFrontier {
                snapshot,
                reads: AtomicUsize::new(0),
                change_after_first: AtomicBool::new(false),
            });
            let verifier = checked(NduReadVerifierV1::new(
                read.snapshot.owner_id.clone(),
                ndu_key.verifying_key().to_bytes(),
                Arc::new(FixtureClock),
                frontier.clone(),
            ));
            let verified_read = checked(verifier.verify(&read));
            frontier.reads.store(0, Ordering::SeqCst);
            let owner_id = checked(StableId::new("fixture-neuron-owner"));
            let binding = checked(crate::neuron_runtime::neuron_ndu_final_use_binding_v1(
                &owner_id,
                &tick,
                &read.snapshot,
                verified_read,
            ));
            let unsigned = FinalUseGrant {
                schema_version: 1,
                signer_id: "fixture-final-use-issuer".to_owned(),
                authority_epoch: 7,
                grant_id: "fixture-neuron-grant".to_owned(),
                nonce: [91; 32],
                binding,
                not_before_unix_ms: 900,
                expires_at_unix_ms: 1100,
            };
            let grant = SignedFinalUseGrant {
                signature: issuer
                    .sign(&checked(unsigned.signing_bytes()))
                    .to_bytes()
                    .to_vec(),
                grant: unsigned,
            };
            let control = ProtocolFixtureControl::default();
            let owner = AgentdNeuronOwner::new_authorized(
                files.runtime(files.witness()),
                control.clone(),
                owner_id,
                authority.clone(),
                verifier,
            );
            Self {
                owner,
                control,
                authority,
                frontier,
                read,
                grant,
                issuer,
                files,
            }
        }

        fn sign_changed_grant(&self, grant: FinalUseGrant) -> SignedFinalUseGrant {
            SignedFinalUseGrant {
                signature: self
                    .issuer
                    .sign(&checked(grant.signing_bytes()))
                    .to_bytes()
                    .to_vec(),
                grant,
            }
        }
    }

    #[test]
    fn authorized_owner_requires_bound_entry_and_consumes_one_nonce() {
        let mut fixture = AuthorizedFixture::new();
        let before = fixture.files.snapshot();
        let tick = input(1, Digest32::ZERO);
        assert_eq!(
            fixture.owner.tick(tick.clone()),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        );
        assert!(matches!(
            fixture.owner.prepare(tick.clone()),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        ));
        let foreign = Fixture::new();
        let mut foreign_owner = foreign.owner(ProtocolFixtureControl::default());
        let prepared = checked(foreign_owner.prepare(tick.clone()));
        assert_eq!(
            fixture.owner.commit(prepared),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        );
        assert_eq!(fixture.files.snapshot(), before);
        assert_eq!(fixture.control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(checked(fixture.authority.capacity()).used_nonces, 0);

        let output = checked(
            fixture
                .owner
                .tick_bound(tick.clone(), &fixture.read, &fixture.grant),
        );
        assert_eq!(fixture.control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.frontier.reads.load(Ordering::SeqCst), 2);
        assert_eq!(checked(fixture.authority.capacity()).used_nonces, 1);
        assert_eq!(
            checked(fixture.owner.runtime().current_anchor()),
            Some(JournalAnchor {
                sequence: 1,
                checkpoint_digest: output.tick.checkpoint_after,
            })
        );
        let committed = fixture.files.snapshot();
        assert_ne!(committed, before);
        assert_eq!(
            fixture
                .owner
                .tick_bound(tick, &fixture.read, &fixture.grant),
            Err(NeuronRuntimeError::InvalidInput)
        );
        assert_eq!(fixture.files.snapshot(), committed);
        assert_eq!(fixture.control.calls.load(Ordering::SeqCst), 1);
        assert_eq!(checked(fixture.authority.capacity()).used_nonces, 1);
    }

    #[test]
    fn authorized_owner_rejects_read_epoch_and_binding_before_claim() {
        let mut fixture = AuthorizedFixture::new();
        let before = fixture.files.snapshot();
        let tick = input(1, Digest32::ZERO);
        let mut bad_read = fixture.read.clone();
        bad_read.signature[0] ^= 1;
        assert_eq!(
            fixture
                .owner
                .tick_bound(tick.clone(), &bad_read, &fixture.grant),
            Err(NeuronRuntimeError::InvalidInput)
        );
        let mut wrong_epoch = fixture.grant.grant.clone();
        wrong_epoch.authority_epoch += 1;
        let wrong_epoch = fixture.sign_changed_grant(wrong_epoch);
        assert_eq!(
            fixture
                .owner
                .tick_bound(tick.clone(), &fixture.read, &wrong_epoch),
            Err(NeuronRuntimeError::InvalidInput)
        );
        let mut wrong_binding = fixture.grant.grant.clone();
        wrong_binding.binding.destination_id = "different-owner".to_owned();
        let wrong_binding = fixture.sign_changed_grant(wrong_binding);
        assert_eq!(
            fixture
                .owner
                .tick_bound(tick, &fixture.read, &wrong_binding),
            Err(NeuronRuntimeError::InvalidInput)
        );
        assert_eq!(fixture.files.snapshot(), before);
        assert_eq!(fixture.control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(checked(fixture.authority.capacity()).used_nonces, 0);
    }

    #[test]
    fn changed_live_frontier_after_claim_burns_nonce_without_model_effect() {
        let mut fixture = AuthorizedFixture::new();
        fixture
            .frontier
            .change_after_first
            .store(true, Ordering::SeqCst);
        let before = fixture.files.snapshot();
        assert_eq!(
            fixture
                .owner
                .tick_bound(input(1, Digest32::ZERO), &fixture.read, &fixture.grant,),
            Err(NeuronRuntimeError::InvalidInput)
        );
        assert_eq!(fixture.frontier.reads.load(Ordering::SeqCst), 2);
        assert_eq!(checked(fixture.authority.capacity()).used_nonces, 1);
        assert_eq!(fixture.control.calls.load(Ordering::SeqCst), 0);
        assert_eq!(fixture.files.snapshot(), before);
        assert_eq!(checked(fixture.owner.runtime().current_anchor()), None);
    }
}
