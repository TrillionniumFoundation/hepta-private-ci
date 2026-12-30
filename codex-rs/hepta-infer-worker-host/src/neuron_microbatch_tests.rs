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
    let open_authority = || {
        FinalUseAuthority::open_state_dir(
            &root.path().join("authority"),
            "neuron.batch.issuer".to_owned(),
            signing.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("trusted verifier")
    };
    let authority = open_authority();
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

    // Reopen both durable owners after the successful physical dispatch. The
    // authority must retain the consumed claim independently of the Worker WAL.
    drop(owner);
    drop(authority);
    let authority = open_authority();
    assert_eq!(
        authority
            .claim(&signed, &plan.final_use_binding())
            .unwrap_err(),
        codex_hepta_contracts::FinalUseError::AlreadyClaimed
    );
    let mut reopened = make_authorized_worker(&fixture, &authority);
    let mut after_restart_backend = ReferenceNeuronBatchBackendV1::default();
    assert!(matches!(
        reopened.run_authorized(
            now,
            &plan,
            &signed,
            &mut after_restart_backend,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    ));
    assert_eq!(after_restart_backend.batch_invocations, 0);
    assert_eq!(reopened.metrics.recorded_sequence(), 2);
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

fn full_metrics_capacity_fixture(fixture: &Fixture) -> (NeuronMetricsGroupCommitWriterV1, u64) {
    const HEADER_BYTES: usize = 48;
    const BODY_BYTES: usize = 157;
    const FRAME_BYTES: usize = 4 + BODY_BYTES + 32;
    const CAPACITY_BYTES: usize = 64 * 1024 * 1024;
    let started = std::time::Instant::now();
    eprintln!("metrics capacity fixture: prefix begin");

    // Obtain the format and a complete 256-event prefix from the real writer.
    // The image below must match this physical, synced prefix byte for byte.
    let prefix_fixture = Fixture::new();
    let mut metrics =
        NeuronMetricsGroupCommitWriterV1::open(prefix_fixture.open(), scope(), generation())
            .expect("prefix metrics");
    let mut sequence = 0_u64;
    let group_size = 256_usize;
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
    let commit = metrics.append_group(&events).expect("real prefix commit");
    sequence += group_size as u64;
    assert_eq!(commit.final_sequence, sequence);
    drop(metrics);
    let physical_prefix = std::fs::read(&prefix_fixture.0).expect("synced prefix");
    assert_eq!(
        physical_prefix.len(),
        HEADER_BYTES + group_size * FRAME_BYTES
    );
    assert_eq!(&physical_prefix[..8], b"HNMTV001");
    eprintln!(
        "metrics capacity fixture: prefix complete {:?}",
        started.elapsed()
    );

    // Fill the unchanged 64 MiB byte budget using the exact current frame
    // format. Only fixture construction is batched into one physical write.
    // Production open below replays every frame and validates the complete
    // sequence, digest chain, event values, scope, and duplicate-plan rules.
    let sequence =
        u64::try_from((CAPACITY_BYTES - HEADER_BYTES) / FRAME_BYTES).expect("record count");
    let body_template = &physical_prefix[HEADER_BYTES + 4..HEADER_BYTES + 4 + BODY_BYTES];
    let body_length = u32::try_from(BODY_BYTES).expect("frame body length");
    let mut image = Vec::with_capacity(CAPACITY_BYTES);
    image.extend_from_slice(&physical_prefix[..HEADER_BYTES]);
    let mut previous = Digest32::ZERO;
    // Every frame overwrites bytes 0..72; the remaining template bytes are constant.
    let mut body = body_template.to_vec();
    eprintln!("metrics capacity fixture: image begin frames={sequence}");
    for index in 1..=sequence {
        body[..8].copy_from_slice(&index.to_be_bytes());
        body[8..40].copy_from_slice(previous.as_array());
        body[40..72].copy_from_slice(Digest32::of_bytes(&index.to_be_bytes()).as_array());
        let checksum = Digest32::of_parts(&[b"hepta.neuron.metrics.frame.v1\0", &body]);
        image.extend_from_slice(&body_length.to_be_bytes());
        image.extend_from_slice(&body);
        image.extend_from_slice(checksum.as_array());
        previous = checksum;
    }
    assert_eq!(
        &image[..physical_prefix.len()],
        physical_prefix.as_slice(),
        "fixture codec differs from the real durable group writer"
    );
    assert_eq!(
        image.len(),
        HEADER_BYTES + usize::try_from(sequence).expect("record count") * FRAME_BYTES
    );
    assert!(image.len() <= CAPACITY_BYTES && CAPACITY_BYTES - image.len() < FRAME_BYTES);
    eprintln!(
        "metrics capacity fixture: image complete {:?}",
        started.elapsed()
    );
    let mut file = fixture.open();
    assert_eq!(file.metadata().expect("new fixture metadata").len(), 0);
    std::io::Write::write_all(&mut file, &image).expect("complete fixture image");
    file.sync_data().expect("durable fixture image");
    drop(file);
    eprintln!(
        "metrics capacity fixture: durable image complete {:?}",
        started.elapsed()
    );
    eprintln!("metrics capacity fixture: replay 1 begin");

    let metrics = NeuronMetricsGroupCommitWriterV1::open(fixture.open(), scope(), generation())
        .expect("production replay of every capacity fixture frame");
    assert_eq!(metrics.recorded_sequence(), sequence);
    assert_eq!(
        metrics.completed_execution_count(),
        usize::try_from(sequence).expect("record count")
    );
    assert!(!metrics.recovered_partial_tail());
    assert!(matches!(
        metrics.preflight_group_append(/*event_count*/ 1),
        Err(NeuronMetricsErrorV1::Capacity)
    ));
    eprintln!(
        "metrics capacity fixture: replay 1 complete {:?}",
        started.elapsed()
    );
    (metrics, sequence)
}

#[test]
fn full_metrics_wal_rejects_batch_before_backend() {
    let started = std::time::Instant::now();
    let fixture = Fixture::new();
    let (metrics, sequence) = full_metrics_capacity_fixture(&fixture);
    assert!(sequence > 256, "fixture did not fill the production ledger");
    assert_eq!(metrics.recorded_sequence(), sequence);
    // Release the ledger lock before reading the raw fixture through another handle.
    drop(metrics);
    eprintln!(
        "metrics capacity test: raw bytes before begin {:?}",
        started.elapsed()
    );
    let length_before = std::fs::metadata(&fixture.0).expect("metadata").len();
    // Preserve the complete physical image for exact equality after denial.
    // This avoids two additional whole-file digest passes while retaining
    // both complete production replays and the unchanged capacity budget.
    let bytes_before = std::fs::read(&fixture.0).expect("durable bytes");
    eprintln!(
        "metrics capacity test: raw bytes before complete {:?}",
        started.elapsed()
    );
    eprintln!("metrics capacity test: replay 2 begin");
    let metrics = NeuronMetricsGroupCommitWriterV1::open(fixture.open(), scope(), generation())
        .expect("reopen metrics");
    assert_eq!(metrics.recorded_sequence(), sequence);
    eprintln!(
        "metrics capacity test: replay 2 complete {:?}",
        started.elapsed()
    );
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
    eprintln!(
        "metrics capacity test: capacity refusal complete {:?}",
        started.elapsed()
    );
    eprintln!("metrics capacity test: raw bytes after begin");
    assert_eq!(
        std::fs::metadata(&fixture.0).expect("metadata").len(),
        length_before
    );
    let bytes_after = std::fs::read(&fixture.0).expect("durable bytes");
    assert!(
        bytes_after == bytes_before,
        "capacity denial changed the complete durable image",
    );
    eprintln!(
        "metrics capacity test: raw bytes after complete {:?}",
        started.elapsed()
    );
}

#[path = "neuron_microbatch_retained_boundaries_tests.rs"]
mod retained_plan_boundary_tests;
