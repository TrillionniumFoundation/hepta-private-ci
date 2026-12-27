//! Real signed ingress stays responsive while its single provider call blocks.

use super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::thread::ThreadId;
use std::time::Duration;

struct ReleaseOnDrop(Option<mpsc::Sender<()>>);
impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        if let Some(release) = self.0.take() {
            let _ = release.send(());
        }
    }
}

struct BlockedProvider {
    entered: Mutex<Option<tokio::sync::oneshot::Sender<ThreadId>>>,
    release: Mutex<mpsc::Receiver<()>>,
    finished: Mutex<Option<tokio::sync::oneshot::Sender<()>>>,
    calls: AtomicUsize,
}

impl AgentdIntelligenceInvocationProviderV1 for BlockedProvider {
    fn build_published(
        &self,
        _identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        objective.require_record(record)?;
        self.calls.fetch_add(1, Ordering::SeqCst);
        self.entered
            .lock()
            .unwrap()
            .take()
            .unwrap()
            .send(std::thread::current().id())
            .expect("host observes actual provider entry");
        let result = self
            .release
            .lock()
            .unwrap()
            .recv_timeout(Duration::from_secs(6));
        if let Some(finished) = self.finished.lock().unwrap().take() {
            let _ = finished.send(());
        }
        result.expect("test releases its actual worker even on failure");
        Err(AgentdError::Protocol(
            "late provider remains unready".to_string(),
        ))
    }
}

#[derive(Clone, Copy)]
enum DeadlineOrder {
    AuthenticationFirst,
    ClientFirst,
    EqualIntervals,
}

#[tokio::test(flavor = "current_thread")]
async fn signed_objective_provider_timeout_retains_publication_without_admitting_late_work() {
    blocked_provider(DeadlineOrder::AuthenticationFirst).await;
}

#[tokio::test(flavor = "current_thread")]
async fn signed_objective_client_timeout_preserves_publication_and_refuses_late_work() {
    blocked_provider(DeadlineOrder::ClientFirst).await;
}

#[tokio::test(flavor = "current_thread")]
async fn signed_objective_equal_timeouts_preserve_publication_and_refuse_late_work() {
    blocked_provider(DeadlineOrder::EqualIntervals).await;
}

async fn blocked_provider(order: DeadlineOrder) {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let owner = input_owner(&fixture);
    attach_runner(&fixture);
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (finished_tx, finished_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let release = ReleaseOnDrop(Some(release_tx));
    let provider = Arc::new(BlockedProvider {
        entered: Mutex::new(Some(entered_tx)),
        release: Mutex::new(release_rx),
        finished: Mutex::new(Some(finished_tx)),
        calls: AtomicUsize::new(0),
    });
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(crate::intelligence_run_binding::InvocationSource::Provider(
                provider.clone()
            ))
            .is_ok()
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let mut submission = request(&fixture, /*sequence*/ 1, &["read"]);
    // The signed expiry starts before the client starts its 2s read.
    // With two equal intervals, a response must still cross the socket.
    // Check both orderings separately and preserve the equal-interval case.
    let interval = match order {
        DeadlineOrder::AuthenticationFirst => 1_000,
        DeadlineOrder::ClientFirst => 3_000,
        DeadlineOrder::EqualIntervals => 2_000,
    };
    submission.expires_at_ms = now_ms().unwrap() + interval;
    sign_request(&fixture, &mut submission);
    let host_thread = std::thread::current().id();
    {
        let start = client.objective_start(submission.clone());
        tokio::pin!(start);
        let provider_thread = tokio::select! {
            result = &mut start => panic!("provider completed before release: {result:?}"),
            entered = tokio::time::timeout(Duration::from_secs(3), entered_rx) =>
                entered.expect("provider enters").expect("actual thread observed"),
        };
        assert_ne!(provider_thread, host_thread);
        let error = tokio::time::timeout(Duration::from_secs(4), &mut start)
            .await
            .expect("signed expiry remains effective on a current-thread host")
            .expect_err("blocked provider cannot admit")
            .to_string();
        let server_expired = error.contains("TimedOut");
        let read_expired = error == "agentd protocol error: agentd control read timed out";
        match order {
            DeadlineOrder::AuthenticationFirst => assert!(server_expired, "{error}"),
            DeadlineOrder::ClientFirst => assert!(read_expired, "{error}"),
            DeadlineOrder::EqualIntervals => assert!(server_expired || read_expired, "{error}"),
        }
        if server_expired {
            assert!(now_ms().unwrap() >= submission.expires_at_ms);
        }
    }
    assert_eq!(provider.calls.load(Ordering::SeqCst), 1);
    let observed = owner.get(&id(&submission.body.run_id)).unwrap().unwrap();
    assert_eq!(
        observed.record().authentication.expires_at_ms,
        submission.expires_at_ms
    );
    assert!(
        client
            .run_status(submission.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    drop(release);
    tokio::time::timeout(Duration::from_secs(2), finished_rx)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(provider.calls.load(Ordering::SeqCst), 1);
    assert!(
        client
            .run_status(submission.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    assert_eq!(
        owner.get(&id(&submission.body.run_id)).unwrap(),
        Some(observed)
    );
    assert!(
        !fixture
            .state
            .identity()
            .home_root
            .join("unprovisioned-canonical-authority.json")
            .exists()
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
