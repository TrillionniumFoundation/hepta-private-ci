//! Actual canonical permit retention around a blocked backend fixture.
use pretty_assertions::assert_eq;

use super::*;
use std::time::Duration;
use tokio::time::timeout;

struct BlockingBackendStage {
    scope: CellScopeV1,
    entered: Option<tokio::sync::oneshot::Sender<()>>,
    release: Option<std::sync::mpsc::Receiver<()>>,
    finished: Arc<AtomicUsize>,
}
impl AgentdCellStageV1 for BlockingBackendStage {
    fn scope(&self) -> &CellScopeV1 {
        &self.scope
    }
    fn complete(
        &mut self,
        _: &CanonicalPortInputV1,
        _: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        panic!("managed path required")
    }
    fn complete_in_worker(
        &mut self,
        _: &CanonicalPortInputV1,
        _: CalibratedDecisionRequestV1,
        execution: AgentdCellStageExecutionV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        let entered = self.entered.take().expect("single backend");
        let release = self.release.take().expect("single receiver");
        let finished = Arc::clone(&self.finished);
        execution.drive(async move {
            tokio::task::spawn_blocking(move || {
                entered.send(()).expect("announce backend");
                release
                    .recv_timeout(Duration::from_secs(10))
                    .expect("fixture release");
                finished.fetch_add(1, Ordering::SeqCst);
            })
            .await
            .expect("real blocking backend terminal");
            Ok(())
        })?;
        panic!("late backend result cannot construct or score a completion")
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn outer_timeout_retains_permit_until_original_blocked_backend_finishes() {
    let value = fixture();
    let directory = authority_test_directory().expect("directory");
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let mut runner = fixture_runner(authority, authority_verifier()).expect("runner");
    runner.worker_slots = Arc::new(tokio::sync::Semaphore::new(1));
    let runner = Arc::new(runner);
    let mut record = live_record(&value);
    record.admission.deadline_unix_micros = (wall_clock_ms().expect("clock") + 1000) * 1000;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros / 1000;
    let (entered, ready) = tokio::sync::oneshot::channel();
    let (release, finish) = std::sync::mpsc::sync_channel(1);
    let finished = Arc::new(AtomicUsize::new(0));
    let cell = BlockingBackendStage {
        scope: CellScopeV1 {
            agent_id: id("agent.product"),
            cell_id: id("cell.blocked"),
            run_id: value.request.run_id.clone(),
            principal_digest: value.inputs.objective_profile.principal_scope_digest,
        },
        entered: Some(entered),
        release: Some(finish),
        finished: Arc::clone(&finished),
    };
    let first_runner = Arc::clone(&runner);
    let first = tokio::spawn(async move {
        first_runner
            .prepare_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                cell.scope().clone(),
                Box::new(cell),
                None,
            )
            .await
    });
    timeout(Duration::from_secs(5), ready)
        .await
        .expect("backend began")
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
    release.send(()).expect("release actual backend");
    timeout(Duration::from_secs(5), async {
        while runner.worker_slots.available_permits() != 1 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("permit after backend terminal");
    assert_eq!(finished.load(Ordering::SeqCst), 1);
    assert_eq!(
        runner
            .spawn_owner_work(|| 7_u32)
            .expect("admission restored")
            .await
            .expect("worker"),
        7
    );
}
