use super::*;

use std::collections::BTreeSet;
use std::fs::OpenOptions;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture(std::path::PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        Self(std::env::temp_dir().join(format!(
            "hepta-neuron-worker-microbatch-{}-{serial}",
            std::process::id()
        )))
    }

    fn open(&self) -> std::fs::File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&self.0)
            .expect("file")
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

fn id(s: &str) -> StableId {
    StableId::new(s).expect("id")
}

fn generation() -> Generation {
    Generation::new(1).expect("generation")
}

fn scope() -> Digest32 {
    Digest32::of_bytes(b"scope")
}

fn snapshot() -> Arc<NeuronFrozenFeatureV1> {
    Arc::new(
        NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: id("test.neuron"),
                scope_digest: scope(),
                ndu_snapshot_digest: Digest32::of_bytes(b"ndu"),
                generation: generation(),
                authority_epoch: 1,
                encoder_digest: Digest32::of_bytes(b"encoder"),
                tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
                normalizer_digest: Digest32::of_bytes(b"normalizer"),
                source_digest: Digest32::of_bytes(b"source"),
            },
            vec![11, 22, 33],
        )
        .expect("snapshot"),
    )
}

fn heads() -> Vec<NeuronBatchHeadV1> {
    (0..4)
        .map(|i| NeuronBatchHeadV1 {
            request_id: id(&format!("request.{i}")),
            reservation_id: id(&format!("reservation.{i}")),
            head_digest: Digest32::of_bytes(&[i]),
            expected_width: 3,
        })
        .collect()
}

fn plan() -> NeuronMicrobatchPlanV1 {
    NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), 2_000, heads()).expect("plan")
}

fn make_worker(fixture: &Fixture) -> NeuronMicrobatchWorkerV1 {
    NeuronMicrobatchWorkerV1::new(
        id("worker.1"),
        generation(),
        scope(),
        NeuronMetricsGroupCommitWriterV1::open(fixture.open(), scope(), generation())
            .expect("metrics"),
    )
    .expect("worker")
}

fn make_authorized_worker(
    fixture: &Fixture,
    authority: &FinalUseAuthority,
) -> NeuronMicrobatchWorkerV1 {
    NeuronMicrobatchWorkerV1::new_authorized(
        id("worker.1"),
        generation(),
        scope(),
        NeuronMetricsGroupCommitWriterV1::open(fixture.open(), scope(), generation())
            .expect("metrics"),
        authority.clone(),
    )
    .expect("authorized worker")
}

#[test]
fn reference_worker_executes_exactly_one_batch_and_commits_metrics() {
    let fixture = Fixture::new();
    let mut worker = make_worker(&fixture);
    let mut backend = ReferenceNeuronBatchBackendV1::default();
    let plan = plan();
    let result = worker
        .run_reference(
            1_000,
            &plan,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("execute");
    assert_eq!(backend.batch_invocations, 1);
    assert_eq!(result.results.len(), 4);
    assert_eq!(result.metric_sequence, 1);
    assert!(!result.authority.grants_any());
    assert!(matches!(
        worker.run_reference(
            1_000,
            &plan,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    ));
    assert_eq!(backend.batch_invocations, 1);
    drop(worker);
    let mut reopened = make_worker(&fixture);
    let mut after_restart_backend = ReferenceNeuronBatchBackendV1::default();
    assert!(matches!(
        reopened.run_reference(
            1_000,
            &plan,
            &mut after_restart_backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    ));
    assert_eq!(after_restart_backend.batch_invocations, 0);
}

#[test]
fn rejects_generation_deadline_and_duplicate_reservations_before_backend() {
    let fixture = Fixture::new();
    let mut worker = make_worker(&fixture);
    let mut backend = ReferenceNeuronBatchBackendV1::default();
    let p = plan();
    assert!(matches!(
        worker.run_reference(
            2_000,
            &p,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::DeadlineExpired)
    ));
    assert_eq!(backend.batch_invocations, 0);
    let mut duplicate = heads();
    duplicate[1].reservation_id = duplicate[0].reservation_id.clone();
    assert!(matches!(
        NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), 3_000, duplicate),
        Err(NeuronMicrobatchErrorV1::DuplicateReservation)
    ));
    let mut other_identity = snapshot().identity().clone();
    other_identity.generation = Generation::new(2).expect("gen2");
    let different = NeuronFrozenFeatureV1::freeze(other_identity, vec![11, 22, 33])
        .expect("new generation snapshot");
    let alternate =
        NeuronMicrobatchPlanV1::freeze(id("worker.1"), Arc::new(different), 3_000, heads())
            .expect("plan");
    assert!(matches!(
        worker.run_reference(
            1_000,
            &alternate,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::GenerationMismatch)
    ));
}

struct BadBackend {
    invocations: usize,
}

impl NeuronMicrobatchBackendV1 for BadBackend {
    fn execute_batch(
        &mut self,
        _snapshot: &NeuronFrozenFeatureV1,
        heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        self.invocations += 1;
        let mut results = heads
            .iter()
            .map(|head| NeuronBatchHeadResultV1 {
                request_id: head.request_id.clone(),
                head_digest: head.head_digest,
                drive_q24: vec![0; head.expected_width],
                prediction_q24: vec![0; head.expected_width],
                elapsed_micros: 1,
            })
            .collect::<Vec<_>>();
        results.swap(0, 1);
        Ok(results)
    }
}

#[test]
fn adversarial_backend_reordering_fails_closed_and_never_commits_metric() {
    let fixture = Fixture::new();
    let mut worker = make_worker(&fixture);
    let mut backend = BadBackend { invocations: 0 };
    let p = plan();
    assert!(matches!(
        worker.execute(
            1_000,
            &p,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::BackendOutputMismatch)
    ));
    assert_eq!(backend.invocations, 1);
    assert!(matches!(
        worker.execute(
            1_000,
            &p,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    ));
    drop(worker);
    let mut reopened = make_worker(&fixture);
    let mut fixture_backend = ReferenceNeuronBatchBackendV1::default();
    assert_eq!(
        reopened
            .run_reference(
                1_000,
                &p,
                &mut fixture_backend,
                NeuronHostResourceSampleV1::default()
            )
            .expect("metric not acknowledged")
            .metric_sequence,
        1
    );
}

#[test]
fn native_batch_authority_claims_exact_ndu_and_prevents_unauthorized_backend_use() {
    let root = tempfile::tempdir().expect("authority directory");
    let fixture = Fixture::new();
    let signing = SigningKey::from_bytes(&[12_u8; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &root.path().join("authority"),
        "neuron.batch.issuer".to_owned(),
        signing.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("trusted verifier");
    let now = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("epoch")
            .as_millis(),
    )
    .expect("millis");
    let plan = NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), now + 60_000, heads())
        .expect("plan");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "neuron.batch.issuer".into(),
        authority_epoch: 1,
        grant_id: "neuron.batch.grant.1".into(),
        nonce: [27; 32],
        binding: plan.final_use_binding(),
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now + 30_000,
    };
    let signed = SignedFinalUseGrant {
        signature: signing
            .sign(&grant.signing_bytes().expect("bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    };
    let mut reference = make_worker(&fixture);
    assert!(matches!(
        reference.run_authorized(
            now,
            &plan,
            &signed,
            &mut ReferenceNeuronBatchBackendV1::default(),
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::MissingAuthority)
    ));
    assert_eq!(reference.metrics.recorded_sequence(), 0);
    drop(reference);
    let mut owner = make_authorized_worker(&fixture, &authority);
    let mut backend = ReferenceNeuronBatchBackendV1::default();

    let mut altered = snapshot().identity().clone();
    altered.ndu_snapshot_digest = Digest32::of_bytes(b"ndu.tampered");
    let altered_snapshot =
        NeuronFrozenFeatureV1::freeze(altered, vec![11, 22, 33]).expect("altered snapshot");
    let tampered = NeuronMicrobatchPlanV1::freeze(
        id("worker.1"),
        Arc::new(altered_snapshot),
        now + 60_000,
        heads(),
    )
    .expect("altered plan");
    assert!(
        owner
            .run_authorized(
                now,
                &tampered,
                &signed,
                &mut backend,
                NeuronHostResourceSampleV1::default()
            )
            .is_err()
    );
    assert_eq!(backend.batch_invocations, 0);

    let output = owner
        .run_authorized(
            now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("signed final-use");
    assert_eq!(backend.batch_invocations, 1);
    assert_eq!(output.metric_sequence, 2);
    assert!(!output.authority.grants_any());

    assert!(
        owner
            .run_authorized(
                now,
                &plan,
                &signed,
                &mut backend,
                NeuronHostResourceSampleV1::default()
            )
            .is_err()
    );
    assert_eq!(backend.batch_invocations, 1);
}

#[test]
fn signed_backend_failure_fences_the_owner_and_freezes_the_plan_on_reopen() {
    let root = tempfile::tempdir().expect("authority directory");
    let fixture = Fixture::new();
    let signing = SigningKey::from_bytes(&[15; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &root.path().join("authority"),
        "neuron.batch.issuer".to_owned(),
        signing.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("verifier");
    let now = system_unix_ms().expect("clock");
    let plan = NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), now + 60_000, heads())
        .expect("plan");
    let grant = |plan: &NeuronMicrobatchPlanV1, label: &str, nonce: u8| {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "neuron.batch.issuer".into(),
            authority_epoch: 1,
            grant_id: label.to_owned(),
            nonce: [nonce; 32],
            binding: plan.final_use_binding(),
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now + 30_000,
        };
        SignedFinalUseGrant {
            signature: signing
                .sign(&grant.signing_bytes().expect("bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        }
    };
    let resources = NeuronHostResourceSampleV1::default();
    let mut worker = make_authorized_worker(&fixture, &authority);
    let mut broken = ExtremeOutputBackend {
        value: i64::MAX,
        corrupt_prediction: false,
        invocations: 0,
    };
    assert!(matches!(
        worker.run_authorized(
            now,
            &plan,
            &grant(&plan, "neuron.failed", 30),
            &mut broken,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::BackendOutputMismatch)
    ));
    assert_eq!(broken.invocations, 1);
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(worker.metrics.completed_execution_count(), 0);

    let changed_plan =
        NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), now + 70_000, heads())
            .expect("another plan");
    let mut backend = ReferenceNeuronBatchBackendV1::default();
    assert!(matches!(
        worker.run_authorized(
            now,
            &changed_plan,
            &grant(&changed_plan, "neuron.after.failure", 31),
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::Poisoned)
    ));
    drop(worker);

    let mut reopened = make_authorized_worker(&fixture, &authority);
    assert!(matches!(
        reopened.run_authorized(
            now,
            &plan,
            &grant(&plan, "neuron.retry", 32),
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    ));
    assert_eq!(backend.batch_invocations, 0);
    assert_eq!(reopened.metrics.recorded_sequence(), 1);
    assert!(!reopened.metrics.contains_committed_plan(plan.digest()));
}

#[test]
fn signed_batch_expiry_must_not_outlive_plan_deadline() {
    let root = tempfile::tempdir().expect("authority");
    let fixture = Fixture::new();
    let signing = SigningKey::from_bytes(&[13_u8; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &root.path().join("authority"),
        "neuron.batch.issuer".to_owned(),
        signing.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("verifier");
    let now = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("epoch")
            .as_millis(),
    )
    .expect("millis");
    let plan = NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), now + 10_000, heads())
        .expect("plan");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "neuron.batch.issuer".into(),
        authority_epoch: 1,
        grant_id: "neuron.batch.late".into(),
        nonce: [28; 32],
        binding: plan.final_use_binding(),
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now + 20_000,
    };
    let signed = SignedFinalUseGrant {
        signature: signing
            .sign(&grant.signing_bytes().expect("bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    };
    let mut owner = make_authorized_worker(&fixture, &authority);
    let mut backend = ReferenceNeuronBatchBackendV1::default();
    assert!(matches!(
        owner.run_authorized(
            now,
            &plan,
            &signed,
            &mut backend,
            NeuronHostResourceSampleV1::default()
        ),
        Err(NeuronMicrobatchErrorV1::InvalidPlan)
    ));
    assert_eq!(backend.batch_invocations, 0);
}

#[test]
fn snapshot_freeze_rejects_non_q24_features_and_accepts_exact_boundaries() {
    let identity = snapshot().identity().clone();
    for invalid in [
        i64::MIN,
        -Q24_STATE_LIMIT - 1,
        Q24_STATE_LIMIT + 1,
        i64::MAX,
    ] {
        assert!(matches!(
            NeuronFrozenFeatureV1::freeze(identity.clone(), vec![invalid]),
            Err(NeuronMicrobatchErrorV1::InvalidSnapshot)
        ));
    }
    assert!(
        NeuronFrozenFeatureV1::freeze(identity, vec![-Q24_STATE_LIMIT, 0, Q24_STATE_LIMIT],)
            .is_ok()
    );
}

struct ExtremeOutputBackend {
    value: i64,
    corrupt_prediction: bool,
    invocations: u32,
}

impl NeuronMicrobatchBackendV1 for ExtremeOutputBackend {
    fn execute_batch(
        &mut self,
        _snapshot: &NeuronFrozenFeatureV1,
        heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        self.invocations += 1;
        let mut outputs = heads
            .iter()
            .map(|head| NeuronBatchHeadResultV1 {
                request_id: head.request_id.clone(),
                head_digest: head.head_digest,
                drive_q24: vec![0; head.expected_width],
                prediction_q24: vec![0; head.expected_width],
                elapsed_micros: 1,
            })
            .collect::<Vec<_>>();
        if self.corrupt_prediction {
            outputs[0].prediction_q24[0] = self.value;
        } else {
            outputs[0].drive_q24[0] = self.value;
        }
        Ok(outputs)
    }
}

#[test]
fn backend_output_extremes_fail_closed_without_metrics_ack() {
    for (value, prediction) in [
        (i64::MIN, false),
        (-Q24_STATE_LIMIT - 1, true),
        (Q24_STATE_LIMIT + 1, false),
        (i64::MAX, true),
    ] {
        let fixture = Fixture::new();
        let mut worker = make_worker(&fixture);
        let mut backend = ExtremeOutputBackend {
            value,
            corrupt_prediction: prediction,
            invocations: 0,
        };
        let frozen = plan();
        assert!(matches!(
            worker.execute(
                1_000,
                &frozen,
                &mut backend,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::BackendOutputMismatch)
        ));
        assert_eq!(backend.invocations, 1);
        assert_eq!(worker.metrics.recorded_sequence(), 0);
        assert!(matches!(
            worker.execute(
                1_000,
                &frozen,
                &mut backend,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::PlanReplayed)
        ));
        assert_eq!(backend.invocations, 1);
    }
}

#[test]
fn full_metrics_wal_rejects_batch_before_backend() {
    let fixture = Fixture::new();
    let mut metrics = NeuronMetricsGroupCommitWriterV1::open(fixture.open(), scope(), generation())
        .expect("metrics");
    let mut sequence = 0_u64;
    // Fill the real ledger through its public, durable group-append API.
    // Large groups keep fsync bounded; single events fill the final tail.
    for group_size in [256_usize, 1] {
        loop {
            let events = (0..group_size)
                .map(|index| NeuronBatchMetricV1 {
                    plan_digest: Digest32::of_bytes(&(sequence + index as u64 + 1).to_be_bytes()),
                    execution_digest: Digest32::of_bytes(b"capacity-test-observed-execution"),
                    request_count: 1,
                    elapsed_micros: 1,
                    observed_cpu_micros: 0,
                    observed_rss_bytes: 0,
                    p95_micros: 1,
                    p99_micros: 1,
                    lock_wait_micros: 0,
                    measurements_mask: 0,
                })
                .collect::<Vec<_>>();
            match metrics.append_group(&events) {
                Ok(commit) => {
                    sequence += group_size as u64;
                    assert_eq!(commit.final_sequence, sequence);
                }
                Err(NeuronMetricsErrorV1::Capacity) => break,
                Err(error) => panic!("unexpected ledger failure: {error:?}"),
            }
        }
    }
    assert!(sequence > 256, "fixture did not fill the production ledger");
    assert_eq!(metrics.recorded_sequence(), sequence);
    // Release the ledger lock before reading the raw fixture through another handle.
    drop(metrics);
    let length_before = std::fs::metadata(&fixture.0).expect("metadata").len();
    let digest_before = Digest32::of_bytes(&std::fs::read(&fixture.0).expect("durable bytes"));
    let metrics = NeuronMetricsGroupCommitWriterV1::open(fixture.open(), scope(), generation())
        .expect("reopen metrics");
    assert_eq!(metrics.recorded_sequence(), sequence);
    let mut worker = NeuronMicrobatchWorkerV1::new(id("worker.1"), generation(), scope(), metrics)
        .expect("worker");
    let mut backend = ReferenceNeuronBatchBackendV1::default();
    let rejected = worker.run_reference(
        1_000,
        &plan(),
        &mut backend,
        NeuronHostResourceSampleV1::default(),
    );

    assert_eq!(
        backend.batch_invocations, 0,
        "full WAL dispatched a backend batch"
    );
    assert!(matches!(
        rejected,
        Err(NeuronMicrobatchErrorV1::Metrics(
            NeuronMetricsErrorV1::Capacity
        ))
    ));
    assert!(
        worker.attempted.is_empty(),
        "capacity denial consumed the plan"
    );
    assert!(
        !worker.poisoned,
        "known capacity denial became an unknown effect"
    );
    assert_eq!(worker.metrics.recorded_sequence(), sequence);
    drop(worker);
    assert_eq!(
        std::fs::metadata(&fixture.0).expect("metadata").len(),
        length_before
    );
    assert_eq!(
        Digest32::of_bytes(&std::fs::read(&fixture.0).expect("durable bytes")),
        digest_before,
    );
}

struct FailedCallFixture {
    _authority_dir: tempfile::TempDir,
    metrics: Fixture,
    authority: FinalUseAuthority,
    now: u64,
    plan: NeuronMicrobatchPlanV1,
    signed: SignedFinalUseGrant,
}

impl FailedCallFixture {
    fn new() -> Self {
        let directory = tempfile::tempdir().expect("authority directory");
        let signing = SigningKey::from_bytes(&[19; 32]);
        let authority = FinalUseAuthority::open_state_dir(
            &directory.path().join("authority"),
            "neuron.batch.observation".to_owned(),
            signing.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("real verifier");
        let now = system_unix_ms().expect("clock");
        let plan =
            NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), now + 60_000, heads())
                .expect("plan");
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "neuron.batch.observation".into(),
            authority_epoch: 1,
            grant_id: "neuron.batch.observation.1".into(),
            nonce: [39; 32],
            binding: plan.final_use_binding(),
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now + 30_000,
        };
        let signed = SignedFinalUseGrant {
            signature: signing
                .sign(&grant.signing_bytes().expect("signing bytes"))
                .to_bytes()
                .to_vec(),
            grant,
        };
        Self {
            _authority_dir: directory,
            metrics: Fixture::new(),
            authority,
            now,
            plan,
            signed,
        }
    }
}

struct RejectingObservedBackend {
    calls: usize,
}

impl NeuronMicrobatchBackendV1 for RejectingObservedBackend {
    fn execute_batch(
        &mut self,
        _snapshot: &NeuronFrozenFeatureV1,
        _heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        self.calls += 1;
        Err(NeuronMicrobatchErrorV1::BackendRejected)
    }
}

#[test]
fn backend_error_observation_survives_owner_error_without_authorizing_replay() {
    let setup = FailedCallFixture::new();
    let mut backend = RejectingObservedBackend { calls: 0 };
    let resources = NeuronHostResourceSampleV1::default();
    let mut unsigned = make_worker(&setup.metrics);
    assert_eq!(
        unsigned.run_authorized(
            setup.now,
            &setup.plan,
            &setup.signed,
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::MissingAuthority),
    );
    assert!(
        unsigned
            .failed_backend_observation(setup.plan.digest())
            .is_none()
    );
    assert_eq!(backend.calls, 0);
    drop(unsigned);
    let mut worker = make_authorized_worker(&setup.metrics, &setup.authority);
    assert_eq!(
        worker.run_authorized(
            setup.now,
            &setup.plan,
            &setup.signed,
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::BackendRejected),
    );
    let observation = worker
        .failed_backend_observation(setup.plan.digest())
        .expect("returned call retained");
    assert_eq!(
        observation.returned(),
        &Err(NeuronMicrobatchErrorV1::BackendRejected)
    );
    assert_eq!(
        observation.worker_error(),
        NeuronMicrobatchErrorV1::BackendRejected
    );
    assert_eq!(observation.host_sample(), resources);
    assert_eq!(observation.proposed_metric(), None);
    assert!(observation.backend_call_elapsed_micros().is_some());
    assert_eq!(
        observation.plan().final_use_binding(),
        setup.plan.final_use_binding()
    );
    assert!(!observation.authority().grants_any());
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(worker.metrics.completed_execution_count(), 0);
    assert_eq!(
        worker.run_authorized(
            setup.now,
            &setup.plan,
            &setup.signed,
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::Poisoned),
    );
    assert!(Arc::ptr_eq(
        &observation,
        &worker
            .failed_backend_observation(setup.plan.digest())
            .unwrap(),
    ));
    drop(worker);
    let mut reopened = make_authorized_worker(&setup.metrics, &setup.authority);
    assert!(
        reopened
            .failed_backend_observation(setup.plan.digest())
            .is_none()
    );
    assert_eq!(
        reopened.run_authorized(
            setup.now,
            &setup.plan,
            &setup.signed,
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed),
    );
    assert_eq!(backend.calls, 1);
    assert_eq!(
        observation.returned(),
        &Err(NeuronMicrobatchErrorV1::BackendRejected)
    );
}

#[test]
fn rejected_backend_values_remain_unvalidated_and_bound_to_the_original_plan() {
    let setup = FailedCallFixture::new();
    let mut worker = make_authorized_worker(&setup.metrics, &setup.authority);
    let mut backend = ExtremeOutputBackend {
        value: i64::MAX,
        corrupt_prediction: false,
        invocations: 0,
    };
    let resources = NeuronHostResourceSampleV1 {
        process_cpu_micros: None,
        resident_bytes: Some(8192),
        lock_wait_micros: None,
    };
    assert_eq!(
        worker.run_authorized(
            setup.now,
            &setup.plan,
            &setup.signed,
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::BackendOutputMismatch),
    );
    let observation = worker
        .failed_backend_observation(setup.plan.digest())
        .expect("raw values retained");
    let mut expected = heads()
        .into_iter()
        .map(|head| NeuronBatchHeadResultV1 {
            request_id: head.request_id,
            head_digest: head.head_digest,
            drive_q24: vec![0; 3],
            prediction_q24: vec![0; 3],
            elapsed_micros: 1,
        })
        .collect::<Vec<_>>();
    expected[0].drive_q24[0] = i64::MAX;
    assert_eq!(observation.returned(), &Ok(expected));
    assert_eq!(observation.host_sample(), resources);
    assert_eq!(observation.proposed_metric(), None);
    assert_eq!(
        observation.worker_error(),
        NeuronMicrobatchErrorV1::BackendOutputMismatch
    );
    assert!(!observation.authority().grants_any());
    let other =
        NeuronMicrobatchPlanV1::freeze(id("worker.1"), snapshot(), setup.now + 70_000, heads())
            .expect("different plan");
    assert!(worker.failed_backend_observation(other.digest()).is_none());
    assert_eq!(backend.invocations, 1);
    assert_eq!(worker.metrics.completed_execution_count(), 0);
}

#[cfg(unix)]
struct MetricsDriftObservedBackend {
    path: std::path::PathBuf,
    calls: usize,
}

#[cfg(unix)]
impl NeuronMicrobatchBackendV1 for MetricsDriftObservedBackend {
    fn execute_batch(
        &mut self,
        _snapshot: &NeuronFrozenFeatureV1,
        heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        use std::io::Write as _;
        self.calls += 1;
        let observed = heads
            .iter()
            .map(|head| NeuronBatchHeadResultV1 {
                request_id: head.request_id.clone(),
                head_digest: head.head_digest,
                drive_q24: vec![11; head.expected_width],
                prediction_q24: vec![22; head.expected_width],
                elapsed_micros: 7,
            })
            .collect();
        // Controlled fixture fault after the real signed intent was synced:
        // a physically incomplete tail makes the completion length check fail.
        let mut file = OpenOptions::new()
            .append(true)
            .open(&self.path)
            .expect("fault handle");
        file.write_all(&[0]).expect("incomplete fixture tail");
        file.sync_data().expect("fixture tail sync");
        Ok(observed)
    }
}

#[cfg(unix)]
#[test]
fn metrics_failure_preserves_return_and_unacknowledged_proposal_across_read_only_inspection() {
    let setup = FailedCallFixture::new();
    let mut worker = make_authorized_worker(&setup.metrics, &setup.authority);
    let mut backend = MetricsDriftObservedBackend {
        path: setup.metrics.0.clone(),
        calls: 0,
    };
    let resources = NeuronHostResourceSampleV1 {
        process_cpu_micros: Some(123),
        resident_bytes: None,
        lock_wait_micros: None,
    };
    assert_eq!(
        worker.run_authorized(
            setup.now,
            &setup.plan,
            &setup.signed,
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::Metrics(
            NeuronMetricsErrorV1::Poisoned
        )),
    );
    let observation = worker
        .failed_backend_observation(setup.plan.digest())
        .expect("retained");
    let before_read = std::fs::read(&setup.metrics.0).expect("raw fixture");
    let expected = heads()
        .into_iter()
        .map(|head| NeuronBatchHeadResultV1 {
            request_id: head.request_id,
            head_digest: head.head_digest,
            drive_q24: vec![11; 3],
            prediction_q24: vec![22; 3],
            elapsed_micros: 7,
        })
        .collect::<Vec<_>>();
    assert_eq!(observation.returned(), &Ok(expected));
    assert_eq!(observation.host_sample(), resources);
    let metric = observation.proposed_metric().expect("not acknowledged");
    assert_eq!(
        (
            metric.plan_digest,
            metric.request_count,
            metric.p95_micros,
            metric.p99_micros
        ),
        (setup.plan.digest(), 4, 7, 7)
    );
    assert_eq!(
        (
            metric.observed_cpu_micros,
            metric.observed_rss_bytes,
            metric.measurements_mask
        ),
        (123, 0, 1)
    );
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert_eq!(worker.metrics.completed_execution_count(), 0);
    assert_eq!(
        std::fs::read(&setup.metrics.0).expect("read unchanged"),
        before_read
    );
    drop(worker);
    let mut reopened = make_authorized_worker(&setup.metrics, &setup.authority);
    assert!(reopened.metrics.recovered_partial_tail());
    assert!(
        reopened
            .failed_backend_observation(setup.plan.digest())
            .is_none()
    );
    assert!(
        !reopened
            .metrics
            .contains_committed_plan(setup.plan.digest())
    );
    assert_eq!(
        reopened.run_authorized(
            setup.now,
            &setup.plan,
            &setup.signed,
            &mut backend,
            resources
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed),
    );
    assert_eq!(backend.calls, 1);
    assert_eq!(
        observation.worker_error(),
        NeuronMicrobatchErrorV1::Metrics(NeuronMetricsErrorV1::Poisoned)
    );
}
