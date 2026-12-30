//! A real signed control request reaches the bounded provider worker. The
//! provider waits on a test barrier and refuses all downstream model work.

use std::sync::mpsc;
use std::thread::ThreadId;
use std::time::Duration;

use super::*;

struct ReleaseOnDrop(Option<mpsc::SyncSender<()>>);

impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        if let Some(sender) = self.0.take() {
            let _ = sender.send(());
        }
    }
}

struct BlockingProvider {
    entered: Mutex<Option<tokio::sync::oneshot::Sender<(ThreadId, RunStartRecordV1)>>>,
    release: Mutex<mpsc::Receiver<()>>,
}

impl AgentdIntelligenceInvocationProviderV1 for BlockingProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "published material required".to_string(),
        ))
    }

    fn build_published(
        &self,
        _identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        material: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        material.require_record(record)?;
        self.entered
            .lock()
            .unwrap()
            .take()
            .unwrap()
            .send((std::thread::current().id(), record.clone()))
            .unwrap();
        self.release
            .lock()
            .unwrap()
            .recv_timeout(Duration::from_secs(8))
            .unwrap();
        Err(AgentdError::Invalid(
            "downstream owners deliberately unavailable".to_string(),
        ))
    }
}

#[tokio::test]
async fn signed_objective_provider_timeout_retains_shared_slot_until_worker_really_finishes() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let (entered, observed) = tokio::sync::oneshot::channel();
    let (release, blocked) = mpsc::sync_channel(1);
    let release = ReleaseOnDrop(Some(release));
    let provider = Arc::new(BlockingProvider {
        entered: Mutex::new(Some(entered)),
        release: Mutex::new(blocked),
    });
    let owner = install(&fixture, provider);
    let runner = Arc::clone(fixture.state.intelligence_product.get().unwrap());
    let other_slots = runner.occupy_worker_slots_for_test(3).unwrap();
    let (client, cancellation, server) = attach(&fixture, owner).await;
    let mut ingress = request(&fixture, /*sequence*/ 1, &["read"]);
    // The existing client has a separate 2 s read timeout. Keep the signed
    // cutoff earlier so this test observes the host's budget rejection.
    ingress.expires_at_ms = now_ms().unwrap() + 1_000;
    sign_request(&fixture, &mut ingress);
    let run_id = ingress.body.run_id.clone();
    let test_thread = std::thread::current().id();
    let submission = tokio::spawn(async move {
        let outcome = client.objective_start(ingress).await;
        (client, outcome)
    });
    let (worker_thread, record) = tokio::time::timeout(Duration::from_secs(1), observed)
        .await
        .unwrap()
        .unwrap();
    assert_ne!(
        worker_thread, test_thread,
        "provider must leave the current-thread socket runtime"
    );
    let (client, outcome) = tokio::time::timeout(Duration::from_secs(4), submission)
        .await
        .unwrap()
        .unwrap();
    let error = outcome.unwrap_err();
    assert!(error.to_string().contains("TimedOut"), "{error}");
    assert_eq!(record.snapshot.run_id.as_str(), run_id);
    assert!(matches!(
        runner.occupy_worker_slots_for_test(1),
        Err(crate::AgentdIntelligenceProductError::Busy)
    ));
    assert!(client.run_status(run_id.clone()).await.unwrap().is_none());
    drop(other_slots);
    assert!(matches!(
        runner.occupy_worker_slots_for_test(4),
        Err(crate::AgentdIntelligenceProductError::Busy)
    ));
    drop(release);
    tokio::time::timeout(Duration::from_secs(2), async {
        loop {
            if let Ok(all) = runner.occupy_worker_slots_for_test(4) {
                drop(all);
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("the real provider worker has released its permit");
    assert!(client.run_status(run_id).await.unwrap().is_none());
    cancellation.cancel();
    server.await.unwrap().unwrap();
}
