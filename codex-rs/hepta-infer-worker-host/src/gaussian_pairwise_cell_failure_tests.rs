//! Real original-Child failure tests through the public journal/host adapter.
//! The test-only interposer changes no production argv or environment contract.

use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

struct CollectResumeOnDrop(Arc<DispatchTestEvents>);
impl Drop for CollectResumeOnDrop {
    fn drop(&mut self) {
        self.0.resume_collect.notify_one();
    }
}

fn install_fault_and_events(
    port: &mut GaussianPairwiseCellPortV1,
) -> (PathBuf, Digest32, Arc<DispatchTestEvents>) {
    let fault = PathBuf::from(
        std::env::var_os("HEPTA_TEST_GAUSSIAN_FAULT_SO").expect("pinned original C fixture"),
    );
    let pin = std::env::var("HEPTA_TEST_GAUSSIAN_FAULT_SHA256")
        .expect("pinned original C fixture SHA256")
        .parse::<Digest32>()
        .unwrap();
    assert_eq!(Digest32::of_bytes(&std::fs::read(&fault).unwrap()), pin);
    let events = Arc::new(DispatchTestEvents::default());
    let prepared = Arc::get_mut(&mut port.worker.prepared).unwrap();
    prepared.failure_test_library = Some(fault.clone());
    prepared.dispatch_test_events = Some(events.clone());
    (fault, pin, events)
}

#[tokio::test]
async fn actual_sigill_settles_original_failure_and_cold_reopen_keeps_checkpoint() {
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
        .execute_gaussian_terminal_with_worker(
            input(&clock, "seed", CellGaussianTransitionV1::Seed),
            &mut port,
        )
        .await
        .unwrap();
    let CellGaussianTerminalSettlementV1::Normal(seeded) = seeded else {
        panic!("original normal seed did not take the normal path");
    };
    assert_eq!(seeded.receipt.returned_frame(), SEED);
    let before = journal.snapshot(&scope()).unwrap();
    let (fault, fault_pin, events) = install_fault_and_events(&mut port);
    let resume = CollectResumeOnDrop(events.clone());
    let request = input(
        &clock,
        "failed-observe",
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
    );
    let mut future =
        Box::pin(journal.execute_gaussian_terminal_with_worker(request.clone(), &mut port));
    tokio::time::timeout(MAX_WALL, async {
        tokio::select! {
            _ = events.spawned.notified() => {}
            result = &mut future => panic!("settled before original child spawn: {result:?}"),
        }
    })
    .await
    .unwrap();
    let original_pid = events.child_pid.load(Ordering::SeqCst);
    assert_ne!(original_pid, 0);
    drop(resume);
    let result = tokio::time::timeout(MAX_WALL + CLEANUP_WALL, &mut future)
        .await
        .unwrap()
        .unwrap();
    drop(future);
    let CellGaussianTerminalSettlementV1::Failed(failed) = result else {
        panic!("injected allocator trap was not a failed original Child");
    };
    assert_eq!(failed.worker_release_error, None);
    let receipt = &failed.receipt;
    let facts = receipt.observation();
    assert_eq!(facts.child_pid, original_pid);
    assert_eq!(
        facts.termination,
        CellGaussianChildTerminationV1::UnixSignal(libc::SIGILL as u8)
    );
    assert_eq!(facts.reason, CellGaussianFailureReasonV1::ChildExit);
    assert!(facts.stdout_prefix.is_empty());
    assert!(String::from_utf8_lossy(&facts.stderr_prefix).contains("calloc(43560) returned NULL"));
    assert_eq!(facts.cost.cpu_micros, None);
    assert_eq!(facts.cost.peak_resident_bytes, None);
    assert!(facts.cost.elapsed_micros > 0);
    assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(receipt.checkpoint_before(), receipt.checkpoint_after());
    let after = journal.snapshot(&scope()).unwrap();
    assert_eq!(after.checkpoint, before.checkpoint);
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(journal.pending_gaussian(&scope()).unwrap(), None);
    assert!(matches!(
        journal
            .execute_gaussian_terminal_with_worker(request, &mut port)
            .await,
        Err(CellExecutionError::OperationAlreadyCommitted),
    ));
    assert_eq!(events.spawn_count.load(Ordering::SeqCst), 1);
    assert_eq!(
        Digest32::of_bytes(&std::fs::read(&fault).unwrap()),
        fault_pin
    );
    drop(journal);
    let mut journal = open(dir.path(), binding);
    assert_eq!(journal.snapshot(&scope()).unwrap(), after);
    let recovered = journal
        .reconcile_gaussian_terminal_with_worker(
            &scope(),
            &id("failed-observe"),
            receipt.semantic_digest(),
            &mut port,
        )
        .await
        .unwrap();
    let CellGaussianTerminalSettlementV1::Failed(recovered) = recovered else {
        panic!("cold replay replaced a failure with a normal frame");
    };
    assert_eq!(recovered.receipt, failed.receipt);
    assert_eq!(recovered.worker_release_error, None);
    assert_eq!(events.spawn_count.load(Ordering::SeqCst), 1);
    assert_eq!(
        journal
            .gaussian_receipt(&scope(), &id("seed"), seeded.receipt.semantic_digest(),)
            .unwrap(),
        Some(seeded.receipt)
    );
}

struct FailableClock {
    original: Clock,
    fail: AtomicBool,
}
impl CellGaussianHostClockV1 for FailableClock {
    fn now_micros(&self) -> Result<u64, CellExecutionError> {
        if self.fail.load(Ordering::SeqCst) {
            Err(CellExecutionError::OwnerUnavailable)
        } else {
            self.original.now_micros()
        }
    }
}

#[tokio::test]
async fn actual_spawn_drop_needs_wait_and_clock_before_durable_failure_release() {
    let clock = Arc::new(FailableClock {
        original: Clock(Instant::now()),
        fail: AtomicBool::new(false),
    });
    let mut original_worker = worker();
    let events = Arc::new(DispatchTestEvents::default());
    Arc::get_mut(&mut original_worker.prepared)
        .unwrap()
        .dispatch_test_events = Some(events.clone());
    let mut port = GaussianPairwiseCellPortV1::new(
        original_worker,
        archive_pin(),
        clock.clone(),
        CancellationToken::new(),
    )
    .unwrap();
    let binding = port.binding();
    let dir = tempfile::tempdir().unwrap();
    let mut journal = open(dir.path(), binding);
    let before = journal.snapshot(&scope()).unwrap();
    let request = input(
        &clock.original,
        "cancelled-seed",
        CellGaussianTransitionV1::Seed,
    );
    let resume = CollectResumeOnDrop(events.clone());
    let mut future = Box::pin(journal.execute_gaussian_terminal_with_worker(request, &mut port));
    tokio::time::timeout(MAX_WALL, async {
        tokio::select! {
            _ = events.spawned.notified() => {}
            result = &mut future => panic!("returned before original child spawn: {result:?}"),
        }
    })
    .await
    .unwrap();
    drop(future);
    // The original child exists but no request bytes have been written. A
    // dropped caller requests cleanup; only collect's real wait proves terminal.
    drop(resume);
    tokio::time::timeout(
        CLEANUP_WALL + Duration::from_secs(1),
        events.stored.notified(),
    )
    .await
    .unwrap();
    let admission = journal.pending_gaussian(&scope()).unwrap().unwrap();
    let original = port
        .read_original_process(admission.invocation_digest())
        .await
        .unwrap()
        .unwrap();
    assert!(original.observation.reaped);
    assert!(!original.normal_frame_retained);
    assert_eq!(
        original.observation.child_pid,
        Some(events.child_pid.load(Ordering::SeqCst))
    );
    assert!(matches!(
        original.delivery_error,
        Some(GaussianPairwiseWorkerErrorV1::Cancelled)
    ));
    let file_before = std::fs::read(dir.path().join("journal")).unwrap();
    clock.fail.store(true, Ordering::SeqCst);
    assert!(matches!(
        journal
            .reconcile_gaussian_terminal_with_worker(
                &scope(),
                &id("cancelled-seed"),
                admission.semantic_digest(),
                &mut port,
            )
            .await,
        Err(CellExecutionError::OwnerUnavailable),
    ));
    assert_eq!(
        std::fs::read(dir.path().join("journal")).unwrap(),
        file_before
    );
    assert_eq!(journal.snapshot(&scope()).unwrap(), before);
    assert_eq!(
        journal.pending_gaussian(&scope()).unwrap(),
        Some(admission.clone())
    );
    assert!(
        port.read_original_process(admission.invocation_digest())
            .await
            .unwrap()
            .is_some()
    );
    clock.fail.store(false, Ordering::SeqCst);
    let settled = journal
        .reconcile_gaussian_terminal_with_worker(
            &scope(),
            &id("cancelled-seed"),
            admission.semantic_digest(),
            &mut port,
        )
        .await
        .unwrap();
    let CellGaussianTerminalSettlementV1::Failed(failed) = settled else {
        panic!("cancelled incomplete IO became a normal frame");
    };
    assert_eq!(failed.worker_release_error, None);
    assert_eq!(
        failed.receipt.observation().reason,
        CellGaussianFailureReasonV1::Cancelled
    );
    assert_eq!(
        failed.receipt.observation().child_pid,
        original.observation.child_pid.unwrap()
    );
    assert_eq!(failed.receipt.cost().cpu_micros, None);
    assert_eq!(failed.receipt.cost().peak_resident_bytes, None);
    let after = journal.snapshot(&scope()).unwrap();
    assert_eq!(after.checkpoint, before.checkpoint);
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(journal.pending_gaussian(&scope()).unwrap(), None);
    assert_eq!(events.spawn_count.load(Ordering::SeqCst), 1);
    drop(journal);
    let journal = open(dir.path(), binding);
    assert_eq!(journal.snapshot(&scope()).unwrap(), after);
    assert_eq!(
        journal
            .gaussian_failure_receipt(&scope(), &id("cancelled-seed"), admission.semantic_digest(),)
            .unwrap(),
        Some(failed.receipt)
    );
}
