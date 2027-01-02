use super::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;

const MODEL: &[u8] = include_bytes!("../../hepta-neuron/fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/gaussian_pairwise_v1/native_seed.bin");
const FIRST: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/gaussian_pairwise_v1/native_t1.bin");

struct Clock(Instant);

impl CellGaussianHostClockV1 for Clock {
    fn now_micros(&self) -> Result<u64, CellExecutionError> {
        u64::try_from(self.0.elapsed().as_micros())
            .ok()
            .and_then(|n| n.checked_add(1_000_000))
            .ok_or(CellExecutionError::OwnerUnavailable)
    }
}

fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}

fn scope() -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("agent"),
        cell_id: id("cell"),
        run_id: id("run"),
        principal_digest: d("principal"),
    }
}

fn worker() -> GaussianPairwiseWorkerV1 {
    let path = std::env::var_os("HEPTA_TEST_GAUSSIAN_WORKER_EXE")
        .expect("explicit same-source worker required");
    let pin = std::env::var("HEPTA_TEST_GAUSSIAN_WORKER_SHA256")
        .expect("same-source worker digest required")
        .parse::<Digest32>()
        .unwrap();
    GaussianPairwiseWorkerV1::prepare(Path::new(&path), pin).unwrap()
}

fn archive_pin() -> Digest32 {
    std::env::var("HEPTA_TEST_GAUSSIAN_ARCHIVE_SHA256")
        .expect("actual same-source admitted static archive SHA256 required")
        .parse::<Digest32>()
        .unwrap()
}

fn definition(binding: CellGaussianWorkerBindingV1) -> CellDefinitionV1<CellGaussianKernelV1> {
    const Q: i64 = 1 << 24;
    let generation = Generation::new(/*value*/ 7).unwrap();
    let native =
        CellGaussianKernelV1::capture(MODEL, generation, d("normalizer"), d("runtime"), binding)
            .unwrap();
    let model = native.complete_model_digest();
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation,
        model_id: id("model"),
        model_manifest_digest: d("manifest"),
        encoder_digest: d("encoder"),
        head_digest: model,
        weights_digest: model,
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: d("normalizer"),
        native_config_digest: native.digest(),
        input_feature_dimension: 1,
        state_width: 2,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16_384,
            checkpoint_bytes: 19_512,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: d("bundle"),
        state_schema_digest: d("full-gaussian-state-schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 1,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 1,
        max_queue_age_micros: 1_000_000,
        max_resident_bytes: 1024 * 1024,
    }
}

fn file(dir: &Path, name: &str) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(dir.join(name))
        .unwrap()
}

fn open(
    dir: &Path,
    binding: CellGaussianWorkerBindingV1,
) -> CellOwnerJournalV1<FileAnchorWitnessStore, CellGaussianKernelV1> {
    let witness = FileAnchorWitnessStore::open(
        file(dir, "witness"),
        JournalScope {
            scope_digest: d("journal"),
            objective_digest: d("journal-owner"),
        },
        Generation::new(/*value*/ 1).unwrap(),
        /*max_records*/ 64,
    )
    .unwrap();
    CellOwnerJournalV1::open(
        file(dir, "journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope(),
            definition: definition(binding),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
    .unwrap()
}

fn input(
    clock: &Clock,
    operation: &str,
    transition: CellGaussianTransitionV1,
) -> CellGaussianInputV1 {
    let now = clock.now_micros().unwrap();
    CellGaussianInputV1 {
        scope: scope(),
        operation_id: id(operation),
        source_frontier: d("frontier"),
        objective_digest: d("objective"),
        ndu_digest: d("ndu"),
        transition,
        monotonic_micros: now,
        deadline_micros: now + 5_000_000,
    }
}

#[tokio::test]
async fn actual_worker_advances_original_journal_and_cold_reopen_feeds_next_observe() {
    let clock = Arc::new(Clock(Instant::now()));
    let mut port = GaussianPairwiseCellPortV1::new(
        worker(),
        archive_pin(),
        clock.clone(),
        CancellationToken::new(),
    )
    .unwrap();
    let binding = port.binding();
    let dir = tempfile::tempdir().unwrap();
    let mut journal = open(dir.path(), binding);
    let seeded = journal
        .execute_gaussian_with_worker(
            input(&clock, "seed", CellGaussianTransitionV1::Seed),
            &mut port,
        )
        .await
        .unwrap();
    assert_eq!(seeded.worker_release_error, None);
    assert_eq!(
        seeded.receipt.disposition(),
        CellGaussianDispositionV1::Committed
    );
    assert_eq!(seeded.receipt.returned_frame(), SEED);
    let seed_state = journal.snapshot(&scope()).unwrap();
    let first_input = input(
        &clock,
        "first",
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
    );
    let first = journal
        .execute_gaussian_with_worker(first_input, &mut port)
        .await
        .unwrap();
    assert_eq!(first.worker_release_error, None);
    assert_eq!(first.receipt.authority(), AuthorityPosture::DENY_ALL);
    let current = journal.snapshot(&scope()).unwrap();
    let frame = current.checkpoint.as_ref().unwrap().numeric_frame();
    assert_eq!(frame.as_bytes(), first.receipt.returned_frame());
    assert_eq!(&frame.as_bytes()[..88], &FIRST[..88]);
    assert_eq!(&frame.as_bytes()[120..], &FIRST[120..]);
    assert_eq!(
        &frame.as_bytes()[88..120],
        Digest32::of_bytes(SEED).as_array()
    );
    assert_eq!(frame.cursor(), 1);
    assert_eq!(current.checkpoint.as_ref().unwrap().sequence(), 2);
    assert_eq!(current.revision, seed_state.revision + 1);
    drop(journal);

    let mut journal = open(dir.path(), binding);
    let reopened = journal.snapshot(&scope()).unwrap();
    assert_eq!(reopened, current);
    let expected = GaussianPairwiseRequestV1::step(
        MODEL,
        reopened.checkpoint.as_ref().unwrap().numeric_frame(),
        GaussianPairwiseObservationV1::Positive,
    )
    .unwrap();
    let next_input = input(
        &clock,
        "second",
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Positive),
    );
    let second = journal
        .execute_gaussian_with_worker(next_input, &mut port)
        .await
        .unwrap();
    assert_eq!(second.worker_release_error, None);
    assert_eq!(
        second.receipt.request_digest(),
        Digest32::of_bytes(expected.as_bytes())
    );
    assert_eq!(
        second.receipt.disposition(),
        CellGaussianDispositionV1::Committed
    );
    let final_state = journal.snapshot(&scope()).unwrap();
    let frame = final_state.checkpoint.as_ref().unwrap().numeric_frame();
    assert_eq!(frame.cursor(), 2);
    assert_eq!(expected.decode_output(frame.as_bytes()).as_ref(), Ok(frame));
    assert_eq!(final_state.checkpoint.as_ref().unwrap().sequence(), 3);
    assert_eq!(journal.pending_gaussian(&scope()).unwrap(), None);
    let recovered = journal
        .reconcile_gaussian_with_worker(
            &scope(),
            &id("second"),
            second.receipt.semantic_digest(),
            &mut port,
        )
        .await
        .unwrap();
    assert_eq!(recovered.receipt, second.receipt);
    assert_eq!(journal.snapshot(&scope()).unwrap(), final_state);
}

struct ResumeOnDrop(Arc<ReturnTestEvents>);
impl Drop for ResumeOnDrop {
    fn drop(&mut self) {
        self.0.resume_publication.notify_one();
    }
}

#[tokio::test]
async fn dropped_original_owner_waiter_retains_normal_frame_and_cancelled_journal_fact() {
    let clock = Arc::new(Clock(Instant::now()));
    let mut worker = worker();
    let events = Arc::new(ReturnTestEvents::default());
    Arc::get_mut(&mut worker.prepared)
        .unwrap()
        .return_test_events = Some(events.clone());
    let mut port = GaussianPairwiseCellPortV1::new(
        worker,
        archive_pin(),
        clock.clone(),
        CancellationToken::new(),
    )
    .unwrap();
    let binding = port.binding();
    let dir = tempfile::tempdir().unwrap();
    let mut journal = open(dir.path(), binding);
    let before = journal.snapshot(&scope()).unwrap();
    let request = input(&clock, "cancelled-seed", CellGaussianTransitionV1::Seed);
    let deadline = request.deadline_micros;
    let release = ResumeOnDrop(events.clone());
    let mut future = Box::pin(journal.execute_gaussian_with_worker(request, &mut port));
    tokio::time::timeout(MAX_WALL, async {
        tokio::select! {
            _ = events.captured.notified() => {}
            result = &mut future => panic!("owner returned before original capture: {result:?}"),
        }
    })
    .await
    .unwrap();
    assert!(clock.now_micros().unwrap() < deadline);
    drop(future);
    drop(release);
    tokio::time::timeout(CLEANUP_WALL, events.stored.notified())
        .await
        .unwrap();
    let pending = journal.pending_gaussian(&scope()).unwrap().unwrap();
    let process = port
        .read_original_process(pending.invocation_digest())
        .await
        .unwrap()
        .unwrap();
    assert_eq!(process.invocation_digest, pending.invocation_digest());
    assert_eq!(
        process.observation.request_digest,
        Digest32::of_bytes(pending.request().as_bytes())
    );
    assert_eq!(process.observation.exit_code, Some(0));
    assert_eq!(process.observation.stdout_digest, Digest32::of_bytes(SEED));
    assert!(process.observation.reaped && process.normal_frame_retained);
    assert!(matches!(
        process.delivery_error,
        Some(GaussianPairwiseWorkerErrorV1::Cancelled)
    ));
    assert_eq!(
        journal.snapshot(&scope()).unwrap().checkpoint,
        before.checkpoint
    );
    let settled = journal
        .reconcile_gaussian_with_worker(
            &scope(),
            &id("cancelled-seed"),
            pending.semantic_digest(),
            &mut port,
        )
        .await
        .unwrap();
    assert_eq!(settled.worker_release_error, None);
    assert_eq!(
        settled.receipt.disposition(),
        CellGaussianDispositionV1::Cancelled
    );
    assert_eq!(settled.receipt.returned_frame(), SEED);
    assert_eq!(
        settled.receipt.invocation_digest(),
        pending.invocation_digest()
    );
    assert_eq!(settled.receipt.authority(), AuthorityPosture::DENY_ALL);
    let after = journal.snapshot(&scope()).unwrap();
    assert_eq!(after.checkpoint, before.checkpoint);
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(
        events
            .captured_count
            .load(std::sync::atomic::Ordering::SeqCst),
        1
    );
    drop(journal);
    let journal = open(dir.path(), binding);
    assert_eq!(journal.snapshot(&scope()).unwrap(), after);
    assert_eq!(
        journal
            .gaussian_receipt(&scope(), &id("cancelled-seed"), pending.semantic_digest(),)
            .unwrap(),
        Some(settled.receipt)
    );
    assert_eq!(journal.pending_gaussian(&scope()).unwrap(), None);
}

#[path = "gaussian_pairwise_cell_failure_tests.rs"]
mod failure;
