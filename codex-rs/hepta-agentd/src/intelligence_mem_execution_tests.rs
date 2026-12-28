//! The real bounded worker holds its permit until a blocked original read ends.
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdMemResultReadbackPortV1;
use tokio::time::timeout;

struct BlockingResult {
    original: crate::AgentdMemFileResultV1,
    entered: Option<tokio::sync::oneshot::Sender<()>>,
    release: std::sync::mpsc::Receiver<()>,
    finished: Arc<AtomicUsize>,
}

impl AgentdMemResultReadbackPortV1 for BlockingResult {
    fn read_original(&mut self) -> Result<Option<CellMemResultMaterialV1>, CellExecutionError> {
        self.entered
            .take()
            .expect("one original read")
            .send(())
            .expect("announce read");
        self.release
            .recv_timeout(Duration::from_secs(10))
            .expect("bounded fixture release");
        let result = self.original.read_original();
        self.finished.fetch_add(1, Ordering::SeqCst);
        result
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn timed_out_mem_readback_holds_permit_and_never_scores_its_late_commit() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let retained = retain_with_deadline(
        path.path(),
        &value,
        [0, MEM_Q24 / 2],
        &mut LiteralMemPort::default(),
        /*deadline_micros*/ 500_000,
    );
    let authority = path.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let mut runner = fixture_runner(authority, authority_verifier()).expect("runner");
    runner.worker_slots = Arc::new(tokio::sync::Semaphore::new(1));
    let runner = Arc::new(runner);
    let mut record = cell::live_record(&value);
    record.admission.deadline_unix_micros = (wall_clock_ms().expect("clock") + 1000) * 1000;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros / 1000;
    let (entered, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel(1);
    let finished = Arc::new(AtomicUsize::new(0));
    let capture = Arc::new(Mutex::new(Vec::new()));
    let stage = boxed_stage(
        path.path(),
        &retained,
        retained.operation.clone(),
        BlockingResult {
            original: original_file(path.path()),
            entered: Some(entered),
            release: finish,
            finished: Arc::clone(&finished),
        },
        fixed_clock,
        MemScorer {
            capture: Arc::clone(&capture),
            mode: ScoreMode::Exact,
        },
    );
    let first_runner = Arc::clone(&runner);
    let scope = retained.operation.scope.clone();
    let first = tokio::spawn(async move {
        first_runner
            .prepare_canonical_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                scope,
                crate::AgentdCanonicalCellStageV2::MemPair(stage),
                /*selected_evaluation*/ None,
            )
            .await
    });
    timeout(Duration::from_secs(5), ready)
        .await
        .expect("read began")
        .expect("entered");
    assert!(matches!(
        timeout(Duration::from_secs(3), first)
            .await
            .expect("outer deadline")
            .expect("request"),
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(finished.load(Ordering::SeqCst), 0);
    assert_eq!(runner.worker_slots.available_permits(), 0);
    let next = fixture();
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), next.request, next.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Busy)
    ));
    release.send(()).expect("release original read");
    timeout(Duration::from_secs(5), async {
        while runner.worker_slots.available_permits() != 1 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("physical work returned");
    assert_eq!(finished.load(Ordering::SeqCst), 1);
    assert!(capture.lock().expect("capture").is_empty());
    assert_eq!(
        open_owner(path.path(), &retained)
            .pending_mem(&retained.operation.scope)
            .expect("late original commit retained"),
        None
    );
    assert_eq!(
        runner
            .spawn_owner_work(|| 7_u32)
            .expect("new admission after terminal")
            .await
            .expect("worker"),
        7
    );
}
