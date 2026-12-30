//! Real signed ObjectiveStart crosses the bounded provider and evaluator factory.
//! No authority file or evaluator readiness is invented by these stop-boundary tests.

use super::*;
use std::sync::mpsc;
use std::thread::ThreadId;
use std::time::Duration;

#[derive(Clone, Copy)]
enum BlockingPhase {
    Provider,
    EvaluationFactory,
}

struct ReleaseOnDrop(Option<mpsc::Sender<()>>);
impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        if let Some(release) = self.0.take() {
            let _ = release.send(());
        }
    }
}

fn unready_hooks() -> HooksProvider {
    HooksProvider {
        case: Case::OpenUnavailable,
        revocation: None,
        built: Mutex::new(Vec::new()),
        opened: Mutex::new(Vec::new()),
        evaluation_calls: Arc::new(AtomicUsize::new(0)),
    }
}

struct BlockedProvider {
    phase: BlockingPhase,
    inner: HooksProvider,
    entered: Mutex<Option<tokio::sync::oneshot::Sender<ThreadId>>>,
    release: Mutex<mpsc::Receiver<()>>,
    finished: Mutex<Option<tokio::sync::oneshot::Sender<()>>>,
}

impl BlockedProvider {
    fn block(&self) {
        self.entered.lock().unwrap().take().unwrap()
            .send(std::thread::current().id()).unwrap();
        let result = self.release.lock().unwrap().recv_timeout(Duration::from_secs(6));
        if let Some(finished) = self.finished.lock().unwrap().take() {
            let _ = finished.send(());
        }
        result.expect("test releases the real worker on every exit");
    }
}

impl AgentdIntelligenceInvocationProviderV1 for BlockedProvider {
    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        objective.require_record(record)?;
        if matches!(self.phase, BlockingPhase::Provider) {
            self.block();
        }
        self.inner.build_published(identity, record, objective)
    }

    fn selected_evaluation(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Option<Box<dyn AgentdSelectedEvaluationPortV1>>, AgentdError> {
        if matches!(self.phase, BlockingPhase::EvaluationFactory) {
            self.block();
        }
        self.inner.selected_evaluation(identity, record)
    }
}

#[tokio::test(flavor = "current_thread")]
async fn signed_provider_and_factory_timeouts_keep_the_slot_until_actual_exit() {
    for phase in [BlockingPhase::Provider, BlockingPhase::EvaluationFactory] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let owner = input_owner(&fixture);
        attach_runner(&fixture);
        let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
        let (finished_tx, finished_rx) = tokio::sync::oneshot::channel();
        let (release_tx, release_rx) = mpsc::channel();
        let release = ReleaseOnDrop(Some(release_tx));
        let provider = Arc::new(BlockedProvider {
            phase,
            inner: unready_hooks(),
            entered: Mutex::new(Some(entered_tx)),
            release: Mutex::new(release_rx),
            finished: Mutex::new(Some(finished_tx)),
        });
        assert!(fixture.state.intelligence_invocation.set(provider.clone()).is_ok());
        let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
        let mut submission = request(&fixture, 1, &["read"]);
        submission.expires_at_ms = now_ms().unwrap() + 1_000;
        sign_request(&fixture, &mut submission);
        let host_thread = std::thread::current().id();
        {
            let start = client.objective_start(submission.clone());
            tokio::pin!(start);
            let actual_thread = tokio::select! {
                result = &mut start => panic!("blocked phase returned early: {result:?}"),
                entered = tokio::time::timeout(Duration::from_secs(3), entered_rx) =>
                    entered.unwrap().unwrap(),
            };
            assert_ne!(actual_thread, host_thread);
            let error = tokio::time::timeout(Duration::from_secs(3), &mut start)
                .await.unwrap().unwrap_err();
            assert!(error.to_string().contains("TimedOut"), "{error}");
        }
        let runner = fixture.state.intelligence_product.get().unwrap();
        assert_eq!(runner.available_slots_for_test(), 3);
        let observed = owner.get(&id(&submission.body.run_id)).unwrap().unwrap();
        assert_eq!(observed.record().authentication.expires_at_ms, submission.expires_at_ms);
        assert!(client.run_status(submission.body.run_id.clone()).await.unwrap().is_none());
        drop(release);
        tokio::time::timeout(Duration::from_secs(2), finished_rx).await.unwrap().unwrap();
        tokio::time::timeout(Duration::from_secs(2), async {
            while runner.available_slots_for_test() != 4 {
                tokio::task::yield_now().await;
            }
        }).await.unwrap();
        assert_eq!(provider.inner.built.lock().unwrap().as_slice(), &[observed.record().clone()]);
        let expected_opened = if matches!(phase, BlockingPhase::EvaluationFactory) { 1 } else { 0 };
        assert_eq!(provider.inner.opened.lock().unwrap().len(), expected_opened);
        assert_eq!(provider.inner.evaluation_calls.load(Ordering::SeqCst), 0);
        assert!(client.run_status(submission.body.run_id.clone()).await.unwrap().is_none());
        assert_eq!(owner.get(&id(&submission.body.run_id)).unwrap(), Some(observed));
        cancellation.cancel();
        task.await.unwrap().unwrap();
    }
}

struct TinyReturnedBudget(HooksProvider);
impl AgentdIntelligenceInvocationProviderV1 for TinyReturnedBudget {
    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let mut value = self.0.build_published(identity, record, objective)?;
        std::thread::sleep(Duration::from_millis(2));
        value.request.budget = codex_hepta_intelligence::CanonicalBudgetV1 {
            total_micros: 7,
            objective_micros: 1,
            utility_micros: 1,
            neural_micros: 1,
            prompt_micros: 1,
            intuition_micros: 1,
            context_micros: 1,
            evaluation_micros: 1,
        };
        Ok(value)
    }

    fn selected_evaluation(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Option<Box<dyn AgentdSelectedEvaluationPortV1>>, AgentdError> {
        self.0.selected_evaluation(identity, record)
    }
}

#[tokio::test]
async fn returned_total_includes_real_publication_and_provider_time_before_factory() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let owner = input_owner(&fixture);
    attach_runner(&fixture);
    let provider = Arc::new(TinyReturnedBudget(unready_hooks()));
    assert!(fixture.state.intelligence_invocation.set(provider.clone()).is_ok());
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let submission = request(&fixture, 1, &["read"]);
    let error = client.objective_start(submission.clone()).await.unwrap_err();
    assert!(error.to_string().contains("TimedOut"), "{error}");
    assert_eq!(provider.0.built.lock().unwrap().len(), 1);
    assert!(provider.0.opened.lock().unwrap().is_empty());
    assert!(owner.get(&id(&submission.body.run_id)).unwrap().is_some());
    assert!(client.run_status(submission.body.run_id).await.unwrap().is_none());
    assert_eq!(fixture.state.intelligence_product.get().unwrap().available_slots_for_test(), 4);
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
