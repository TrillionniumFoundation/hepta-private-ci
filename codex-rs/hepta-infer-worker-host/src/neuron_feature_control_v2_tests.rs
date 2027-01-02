use super::super::NeuronMicrobatchPlanV1;
use super::super::NeuronSnapshotIdentityV1;
use super::*;
use crate::tests::FixtureError as _;
use crate::tests::FixtureValue as _;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::sync::Arc;

const Q: i64 = 1 << 24;
const WEIGHTS: [i64; 4] = [Q, Q / 2, -Q / 4, Q];
const MAX_FIXTURE_JOURNAL_BYTES: usize = 1024 * 1024;

// Duplicate the supplied file object before the production writer takes
// ownership. Fixture access is sequential and restores the shared cursor;
// it never reopens the locked pathname or unlocks the owner.
fn fixture_file_bytes(mut file: &File) -> std::io::Result<Vec<u8>> {
    let position = file.stream_position()?;
    let read = (|| {
        let length = file.metadata()?.len();
        if length > MAX_FIXTURE_JOURNAL_BYTES as u64 {
            return Err(std::io::Error::other("fixture journal exceeds byte bound"));
        }
        file.rewind()?;
        let mut bytes = vec![0; length as usize];
        file.read_exact(&mut bytes)?;
        let mut extra = [0];
        if file.read(&mut extra)? != 0 || file.metadata()?.len() != length {
            return Err(std::io::Error::other("fixture journal changed during read"));
        }
        Ok(bytes)
    })();
    file.seek(SeekFrom::Start(position))?;
    read
}

fn id(name: &str) -> StableId {
    StableId::new(name).fixture_value("id")
}
fn d(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}
fn generation() -> Generation {
    Generation::new(/*value*/ 1).fixture_value("generation")
}

fn runtime() -> NeuronModelRuntimeTupleV1 {
    NeuronModelRuntimeTupleV1 {
        model_id: id("matrix"),
        model_manifest_digest: d("matrix-manifest"),
        weights_digest: Digest32::of_bytes(
            &WEIGHTS
                .iter()
                .flat_map(|x| x.to_be_bytes())
                .collect::<Vec<_>>(),
        ),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("q24"),
        runtime_digest: d("matrix-runtime"),
        device_digest: d("cpu"),
    }
}

struct Fixture {
    root: tempfile::TempDir,
    key: SigningKey,
    now: u64,
    plan: NeuronFeaturePlanV2,
}

impl Fixture {
    fn new() -> Self {
        let now = system_unix_ms().fixture_value("clock");
        let snapshot = Arc::new(
            NeuronFrozenFeatureV1::freeze(
                NeuronSnapshotIdentityV1 {
                    subject_id: id("subject"),
                    scope_digest: d("scope"),
                    ndu_snapshot_digest: d("ndu"),
                    generation: generation(),
                    authority_epoch: 1,
                    encoder_digest: d("encoder"),
                    tokenizer_digest: d("tokenizer"),
                    normalizer_digest: d("normalizer"),
                    source_digest: d("source"),
                },
                vec![Q, -Q / 2],
            )
            .fixture_value("snapshot"),
        );
        let request = NeuronFeatureRequestV1 {
            request_id: id("request"),
            generation: generation(),
            model_id: id("matrix"),
            encoder_digest: d("encoder"),
            head_digest: d("head"),
            weights_digest: runtime().weights_digest,
            input_digest: d("input"),
            feature_vector_q24: vec![Q, -Q / 2],
            expected_output_width: 2,
        };
        Self {
            root: tempfile::tempdir().fixture_value("root"),
            key: SigningKey::from_bytes(&[23; 32]),
            now,
            plan: NeuronFeaturePlanV2::freeze(
                id("worker"),
                snapshot,
                now + 60_000,
                id("reservation"),
                request,
                runtime(),
            )
            .fixture_value("plan"),
        }
    }

    fn control(&self) -> DurableInferenceControl {
        DurableInferenceControl::open(self.root.path().join("control"), /*capacity*/ 8)
            .fixture_value("control")
    }

    fn authority(&self) -> FinalUseAuthority {
        FinalUseAuthority::open_state_dir(
            &self.root.path().join("authority"),
            "test.issuer".into(),
            self.key.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .fixture_value("fixture verifier")
    }

    fn metrics_file(&self) -> fs::File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.root.path().join("metrics"))
            .fixture_value("metrics file")
    }

    fn worker(&self, authority: &FinalUseAuthority) -> NeuronMicrobatchWorkerV1 {
        self.worker_from_file(authority, self.metrics_file())
    }

    fn worker_from_file(
        &self,
        authority: &FinalUseAuthority,
        file: fs::File,
    ) -> NeuronMicrobatchWorkerV1 {
        NeuronMicrobatchWorkerV1::new_authorized(
            id("worker"),
            generation(),
            d("scope"),
            NeuronMetricsGroupCommitWriterV1::open(file, d("scope"), generation())
                .fixture_value("metrics"),
            authority.clone(),
        )
        .fixture_value("worker")
    }

    fn assign(&self, control: &mut DurableInferenceControl) {
        let submitted = control
            .submit(
                self.now,
                InferenceRequest {
                    request_id: "request".into(),
                    principal_id: "subject".into(),
                    model_digest: self.plan.runtime().model_manifest_digest.to_string(),
                    payload_digest: neuron_feature_request_digest_v1(self.plan.request())
                        .fixture_value("digest")
                        .to_string(),
                    maximum_tokens: 1,
                    deadline_ms: self.now + 60_000,
                    semantic_digest: self.plan.digest().to_string(),
                },
            )
            .fixture_value("submit");
        let reserved = control
            .reserve(
                self.now,
                "request",
                submitted.revision,
                Reservation {
                    reservation_id: "reservation".into(),
                    quota_units: 1,
                    maximum_tokens: 1,
                    authority_epoch: 1,
                    valid_until_ms: self.now + 60_000,
                },
            )
            .fixture_value("reserve");
        control
            .assign(
                "request",
                reserved.revision,
                Assignment {
                    worker_id: "worker".into(),
                    worker_generation: 1,
                    assignment_digest: d("assignment").to_string(),
                },
            )
            .fixture_value("assign");
    }

    fn signed(&self, binding: FinalUseBinding) -> SignedFinalUseGrant {
        self.signed_with_identity(binding, "test.grant", [29; 32])
    }

    fn signed_with_identity(
        &self,
        binding: FinalUseBinding,
        grant_id: &str,
        nonce: [u8; 32],
    ) -> SignedFinalUseGrant {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "test.issuer".into(),
            authority_epoch: 1,
            grant_id: grant_id.into(),
            nonce,
            binding,
            not_before_unix_ms: self.now.saturating_sub(1000),
            expires_at_unix_ms: self.now + 30_000,
        };
        SignedFinalUseGrant {
            signature: self
                .key
                .sign(&grant.signing_bytes().fixture_value("bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        }
    }

    fn run<B: NeuronFeatureBackendV2>(
        &self,
        control: &mut DurableInferenceControl,
        worker: &mut NeuronMicrobatchWorkerV1,
        backend: &mut B,
        signed: &SignedFinalUseGrant,
    ) -> Result<NeuronFeatureReceiptV1, NeuronFeatureControlErrorV2> {
        worker.run_authorized_feature_v2(
            NeuronFeatureDispatchV2 {
                control,
                plan: &self.plan,
                signed,
            },
            backend,
            NeuronHostResourceSampleV1::default(),
        )
    }
}

#[derive(Default)]
enum Fault {
    #[default]
    None,
    Runtime,
    Numeric,
    MetricsTail(File),
    #[cfg(unix)]
    ReceiptPermission(std::path::PathBuf),
}

#[derive(Default)]
struct MatrixBackend {
    calls: u64,
    fault: Fault,
}

impl NeuronFeatureBackendV2 for MatrixBackend {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        _selected: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        self.calls += 1;
        let began = std::time::Instant::now();
        let mut drive = WEIGHTS
            .as_chunks::<2>()
            .0
            .iter()
            .map(|row| {
                row.iter()
                    .zip(&request.feature_vector_q24)
                    .map(|(w, x)| i128::from(*w) * i128::from(*x))
                    .sum::<i128>()
                    / i128::from(Q)
            })
            .map(|value| i64::try_from(value).fixture_value("bounded matrix"))
            .collect::<Vec<_>>();
        let mut actual_runtime = runtime();
        match &mut self.fault {
            Fault::None => (),
            Fault::Runtime => actual_runtime.device_digest = d("different-device"),
            Fault::Numeric => drive[0] = i64::MAX,
            Fault::MetricsTail(file) => {
                use std::io::Seek;
                use std::io::SeekFrom;
                use std::io::Write;

                let mut file = file.try_clone().fixture_value("fixture metrics handle");
                let position = file
                    .stream_position()
                    .fixture_value("fixture metrics position");
                let append = (|| -> std::io::Result<()> {
                    file.seek(SeekFrom::End(0))?;
                    file.write_all(&[0])?;
                    file.sync_all()
                })();
                let restored = file.seek(SeekFrom::Start(position));
                restored.fixture_value("restore fixture metrics position");
                append.fixture_value("partial trailing frame");
            }
            #[cfg(unix)]
            Fault::ReceiptPermission(path) => {
                use std::os::unix::fs::PermissionsExt;
                fs::set_permissions(path, fs::Permissions::from_mode(0o644))
                    .fixture_value("change fixture permission");
            }
        }
        Ok(NeuronFeatureObservedV2 {
            runtime: actual_runtime,
            observation: NeuronFeatureObservationV1 {
                encoder_digest: d("encoder"),
                head_digest: d("head"),
                drive_q24: drive,
                prediction_q24: vec![0; 2],
                observed_memory_bytes: 32,
                transient_allocation_bytes: 32,
                queue_age_micros: 0,
                latency_micros: u64::try_from(began.elapsed().as_micros()).fixture_value("elapsed"),
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        })
    }
}

#[test]
fn signed_matrix_fixture_recovers_from_both_journals_without_execution_or_budget_release() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let original = control.get("request").cloned();
    let mut worker = fixture.worker(&authority);
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let mut backend = MatrixBackend::default();
    let receipt = fixture
        .run(&mut control, &mut worker, &mut backend, &signed)
        .fixture_value("authorized result");
    assert_eq!(receipt.drive_q24, vec![3 * Q / 4, -3 * Q / 4]);
    assert_eq!(backend.calls, 1);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert_eq!(control.get("request").cloned(), original);
    assert!(!receipt.authority.grants_any());
    drop(worker);
    drop(control);
    drop(authority);
    let bytes = fs::read(fixture.root.path().join("control")).fixture_value("bytes");
    let authority = fixture.authority();
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan).fixture_value("readback"),
        Some(receipt)
    );
    let mut after = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut after, &signed),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(after.calls, 0);
    assert_eq!(
        authority
            .claim(&signed, &fixture.plan.final_use_binding())
            .fixture_error("called `Result::unwrap_err()` on an `Ok` value"),
        FinalUseError::AlreadyClaimed
    );
    drop(worker);
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("control")).fixture_value("bytes"),
        bytes
    );
}

#[test]
fn fresh_valid_grant_cannot_replay_a_completed_feature_after_reopen() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let owner = control
        .get("request")
        .cloned()
        .fixture_value("assigned owner");
    let mut worker = fixture.worker(&authority);
    let signed = fixture.signed(fixture.plan.final_use_binding());
    let mut backend = MatrixBackend::default();
    let receipt = fixture
        .run(&mut control, &mut worker, &mut backend, &signed)
        .fixture_value("durable numerical result");
    assert_eq!(backend.calls, 1);
    assert!(!receipt.authority.grants_any());
    drop(worker);
    drop(control);
    drop(authority);
    let control_bytes =
        fs::read(fixture.root.path().join("control")).fixture_value("closed control");
    let metric_bytes =
        fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics");

    let authority = fixture.authority();
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    let fresh = fixture.signed_with_identity(
        fixture.plan.final_use_binding(),
        "test.grant.fresh-completed",
        [30; 32],
    );
    let mut after = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut after, &fresh),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(after.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert_eq!(control.get("request"), Some(&owner));
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan)
            .fixture_value("historical readback"),
        Some(receipt)
    );
    // The owner cut, not an already-claimed or invalid signature, stopped replay.
    drop(
        authority
            .claim(&fresh, &fixture.plan.final_use_binding())
            .fixture_value("fresh signed grant remained valid and unclaimed"),
    );
    drop(worker);
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("control")).fixture_value("closed control"),
        control_bytes
    );
    assert_eq!(
        fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics"),
        metric_bytes
    );
}

#[test]
fn persisted_feature_intent_rejects_a_fresh_valid_grant_after_reopen() {
    let fixture = Fixture::new();
    let authority = fixture.authority();
    let mut control = fixture.control();
    fixture.assign(&mut control);
    let owner = control
        .get("request")
        .cloned()
        .fixture_value("assigned owner");
    let mut worker = fixture.worker(&authority);
    // Follow the real V2 durability order and stop before the backend call.
    worker
        .metrics
        .record_dispatch_intent(fixture.plan.digest(), /*request_count*/ 1)
        .fixture_value("durable worker intent");
    control
        .begin_neuron_feature_request(fixture.now, fixture.plan.request().clone(), runtime())
        .fixture_value("durable feature intent");
    drop(worker);
    drop(control);
    drop(authority);
    let control_bytes =
        fs::read(fixture.root.path().join("control")).fixture_value("closed control");
    let metric_bytes =
        fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics");

    let authority = fixture.authority();
    let mut worker = fixture.worker(&authority);
    let mut control = fixture.control();
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &fixture.plan)
            .fixture_value("unresolved intent"),
        None
    );
    let fresh = fixture.signed_with_identity(
        fixture.plan.final_use_binding(),
        "test.grant.fresh-pending",
        [31; 32],
    );
    let mut backend = MatrixBackend::default();
    assert_eq!(
        fixture.run(&mut control, &mut worker, &mut backend, &fresh),
        Err(NeuronFeatureControlErrorV2::ReconcileOnly)
    );
    assert_eq!(backend.calls, 0);
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(control.get("request"), Some(&owner));
    assert!(
        control
            .neuron_feature_request_record(fixture.plan.request())
            .fixture_value("intent lookup")
            .fixture_value("persisted intent")
            .receipt
            .is_none()
    );
    drop(
        authority
            .claim(&fresh, &fixture.plan.final_use_binding())
            .fixture_value("fresh signed grant remained valid and unclaimed"),
    );
    drop(worker);
    drop(control);
    assert_eq!(
        fs::read(fixture.root.path().join("control")).fixture_value("closed control"),
        control_bytes
    );
    assert_eq!(
        fs::read(fixture.root.path().join("metrics")).fixture_value("closed metrics"),
        metric_bytes
    );
}

#[path = "neuron_feature_control_v2_failure_tests.rs"]
mod failure;

#[path = "neuron_feature_sequence_integration_tests.rs"]
mod sequence_integration;

#[track_caller]
fn require_step<T, E: std::fmt::Debug>(result: Result<T, E>, label: &str) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("{label}: {error:?}"),
    }
}

fn recover_after_two_clean_reopens<B: NeuronFeatureBackendV2>(
    fixture: &Fixture,
    backend: &mut B,
) -> NeuronFeatureReceiptV1 {
    let read_closed_journals = || {
        let capture = |name| require_step(fs::read(fixture.root.path().join(name)), name);
        (capture("control"), capture("metrics"))
    };
    let (original, receipt) = {
        let authority = fixture.authority();
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let owner = control.get("request").cloned();
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let result = require_step(
            fixture.run(&mut control, &mut worker, backend, &signed),
            "completed feature",
        );
        assert_eq!(control.get("request").cloned(), owner);
        assert_eq!(worker.metrics.recorded_sequence(), 2);
        assert!(!result.authority.grants_any());
        (owner, result)
    };

    let committed = read_closed_journals();
    assert!(!committed.0.is_empty());
    assert!(!committed.1.is_empty());
    for _ in 0..2 {
        {
            let authority = fixture.authority();
            let worker = fixture.worker(&authority);
            let control = fixture.control();
            let recovered = require_step(
                recover_neuron_feature_v2(&control, &worker, &fixture.plan),
                "joint receipt",
            );
            assert_eq!(recovered.as_ref(), Some(&receipt));
            assert_eq!(worker.metrics.recorded_sequence(), 2);
            assert_eq!(control.get("request").cloned(), original);
        }
        assert_eq!(read_closed_journals(), committed);
    }
    receipt
}

#[test]
fn matrix_receipt_and_metrics_survive_two_clean_reopens() {
    let fixture = Fixture::new();
    let mut backend = MatrixBackend::default();
    let receipt = recover_after_two_clean_reopens(&fixture, &mut backend);
    assert_eq!(backend.calls, 1);
    assert_eq!(receipt.drive_q24, vec![3 * Q / 4, -3 * Q / 4]);
}

#[path = "neuron_feature_execution_v2_tests.rs"]
mod execution;
