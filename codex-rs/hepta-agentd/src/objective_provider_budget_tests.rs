//! The actual signed ingress remains responsive while its provider is blocked.

use std::sync::mpsc;
use std::thread::ThreadId;
use std::time::Duration;

use super::*;
use pretty_assertions::assert_eq;

struct BlockedProvider {
    entered: Mutex<Option<tokio::sync::oneshot::Sender<ThreadId>>>,
    release: Mutex<mpsc::Receiver<()>>,
    finished: Mutex<Option<tokio::sync::oneshot::Sender<()>>>,
    calls: Arc<AtomicUsize>,
}

impl AgentdIntelligenceInvocationProviderV1 for BlockedProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the actual caller must provide the signed published Objective");
    }

    fn build_from_published_objective(
        &self,
        _identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        assert_eq!(
            objective.record().snapshot.objective_digest,
            objective.compiled_objective().objective.semantic_digest
        );
        self.entered
            .lock()
            .expect("entry slot")
            .take()
            .expect("one provider invocation")
            .send(std::thread::current().id())
            .expect("host observes provider entry");
        let released = self
            .release
            .lock()
            .expect("release slot")
            .recv_timeout(Duration::from_secs(5));
        if let Some(finished) = self.finished.lock().expect("completion slot").take() {
            let _ = finished.send(());
        }
        released.expect("the async host releases its blocked provider");
        Err(AgentdError::Invalid("late provider completion".to_string()))
    }
}

#[tokio::test(flavor = "current_thread")]
async fn signed_objective_provider_timeout_keeps_publication_and_never_admits_late_work() {
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (finished_tx, finished_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let calls = Arc::new(AtomicUsize::new(0));
    let provider_calls = Arc::clone(&calls);
    let mut test = InputFixture::start(move |_inner| {
        Arc::new(BlockedProvider {
            entered: Mutex::new(Some(entered_tx)),
            release: Mutex::new(release_rx),
            finished: Mutex::new(Some(finished_tx)),
            calls: provider_calls,
        })
    })
    .await;
    // The owner authenticates this new expiry through the original signed wire.
    test.request.expires_at_ms = now_ms().expect("clock") + 2_000;
    sign_request(&test._fixture, &mut test.request);
    // The signed submission and transport read each retain their original
    // two-second bound. Start transport later so the owner can report its
    // authenticated deadline before the independent client read expires.
    tokio::time::sleep(Duration::from_millis(250)).await;
    assert!(
        now_ms().expect("clock") < test.request.expires_at_ms,
        "the signed submission remains valid before the provider starts"
    );
    let host_thread = std::thread::current().id();
    {
        let start = test.client.objective_start(test.request.clone());
        tokio::pin!(start);
        let provider_thread = tokio::select! {
            result = &mut start => panic!("provider returned before release: {result:?}"),
            result = tokio::time::timeout(Duration::from_secs(3), entered_rx) =>
                result.expect("real provider entered").expect("entry observed"),
        };
        assert_ne!(
            provider_thread, host_thread,
            "provider work leaves the async host"
        );
        let error = tokio::time::timeout(Duration::from_secs(4), &mut start)
            .await
            .expect("authenticated submission deadline remains effective")
            .expect_err("a blocked provider cannot admit a run")
            .to_string();
        assert!(error.contains("TimedOut"), "{error}");
    }
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert!(
        test.owner
            .get(&id(&test.request.body.run_id))
            .expect("published owner read")
            .is_some()
    );
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("actual run owner")
            .is_none()
    );
    release_tx
        .send(())
        .expect("release the actual provider worker");
    tokio::time::timeout(Duration::from_secs(2), finished_rx)
        .await
        .expect("provider worker completes")
        .expect("completion observed");
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("late completion cannot admit a run")
            .is_none()
    );
    test.stop().await;
}
