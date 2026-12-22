use super::*;
use pretty_assertions::assert_eq;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

struct BlockingIssuer {
    entered: tokio::sync::Notify,
    release: Mutex<mpsc::Receiver<()>>,
}

impl AgentdFinalUseGrantProvider for BlockingIssuer {
    fn signed_grant(&self, _binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        self.entered.notify_one();
        // A failed assertion cannot leave the test runtime waiting forever.
        let _ = self
            .release
            .lock()
            .map_err(|_| AgentdError::Protocol("fixture release lock poisoned".to_string()))?
            .recv_timeout(Duration::from_secs(/*secs*/ 2));
        Err(AgentdError::Protocol(
            "isolated test issuer denial".to_string(),
        ))
    }
}

fn binding() -> FinalUseBinding {
    FinalUseBinding {
        subject_id: "test-agent".into(),
        destination_id: "test-target".into(),
        request_sha256: [1; 32],
        scope_sha256: [2; 32],
        payload_sha256: [3; 32],
    }
}

#[tokio::test]
async fn cancelled_waiter_does_not_release_capacity_held_by_the_original_worker()
-> anyhow::Result<()> {
    let (release, receiver) = mpsc::channel();
    let issuer = Arc::new(BlockingIssuer {
        entered: tokio::sync::Notify::new(),
        release: Mutex::new(receiver),
    });
    let worker = Arc::new(GrantProviderWorker::new(issuer.clone()));
    let task_worker = Arc::clone(&worker);
    let first = tokio::spawn(async move { task_worker.signed_grant(&binding()).await });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 1), issuer.entered.notified()).await?;
    // This also proves that a slow issuer did not block the current-thread
    // executor: its notification and this cancellation can run concurrently.
    first.abort();
    assert!(matches!(first.await, Err(error) if error.is_cancelled()));
    let overloaded = worker.signed_grant(&binding()).await;
    release.send(())?;
    assert!(matches!(overloaded, Err(AgentdError::Overloaded { .. })));
    let permit = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 1),
        Arc::clone(&worker.gate).acquire_owned(),
    )
    .await??;
    drop(permit);
    assert_eq!(worker.gate.available_permits(), 1);
    Ok(())
}

struct RejectingIssuer {
    calls: AtomicUsize,
}

impl AgentdFinalUseGrantProvider for RejectingIssuer {
    fn signed_grant(&self, _binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Err(AgentdError::Protocol("fixture issuer refusal".to_string()))
    }
}

#[tokio::test]
async fn cancelled_preflight_returns_capacity_without_starting_the_issuer() -> anyhow::Result<()> {
    let issuer = Arc::new(RejectingIssuer {
        calls: AtomicUsize::new(/*v*/ 0),
    });
    let worker = Arc::new(GrantProviderWorker::new(issuer.clone()));
    let reserved = Arc::new(tokio::sync::Notify::new());
    let preflight = Arc::new(tokio::sync::Notify::new());
    let task_worker = Arc::clone(&worker);
    let task_reserved = Arc::clone(&reserved);
    let task_preflight = Arc::clone(&preflight);
    let first = tokio::spawn(async move {
        let reservation = task_worker.reserve()?;
        task_reserved.notify_one();
        task_preflight.notified().await;
        reservation.signed_grant(&binding()).await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 1), reserved.notified()).await?;
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 0);
    assert!(matches!(
        worker.signed_grant(&binding()).await,
        Err(AgentdError::Overloaded { .. })
    ));
    first.abort();
    assert!(matches!(first.await, Err(error) if error.is_cancelled()));
    assert!(matches!(
        worker.signed_grant(&binding()).await,
        Err(AgentdError::Protocol(reason)) if reason == "fixture issuer refusal"
    ));
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn missing_runtime_does_not_consume_provider_capacity() -> anyhow::Result<()> {
    let issuer = Arc::new(RejectingIssuer {
        calls: AtomicUsize::new(/*v*/ 0),
    });
    let worker = GrantProviderWorker::new(issuer.clone());
    assert!(matches!(
        worker.reserve(),
        Err(AgentdError::Protocol(reason)) if reason == "grant provider requires the Agentd runtime"
    ));
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 0);
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    assert!(matches!(
        runtime.block_on(worker.signed_grant(&binding())),
        Err(AgentdError::Protocol(reason)) if reason == "fixture issuer refusal"
    ));
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 1);
    Ok(())
}

struct PanickingOnceIssuer {
    calls: AtomicUsize,
}

impl AgentdFinalUseGrantProvider for PanickingOnceIssuer {
    fn signed_grant(&self, _binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        if self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst) == 0 {
            panic!("fixture issuer worker panic");
        }
        Err(AgentdError::Protocol("fixture issuer refusal".to_string()))
    }
}

#[tokio::test]
async fn failed_blocking_worker_returns_capacity_without_a_detached_replacement()
-> anyhow::Result<()> {
    let issuer = Arc::new(PanickingOnceIssuer {
        calls: AtomicUsize::new(/*v*/ 0),
    });
    let worker = GrantProviderWorker::new(issuer.clone());
    assert!(matches!(
        worker.signed_grant(&binding()).await,
        Err(AgentdError::Protocol(reason)) if reason == "grant provider worker failed"
    ));
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 1);
    assert!(matches!(
        worker.signed_grant(&binding()).await,
        Err(AgentdError::Protocol(reason)) if reason == "fixture issuer refusal"
    ));
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 2);
    Ok(())
}

#[test]
fn closed_runtime_returns_unstarted_provider_capacity() -> anyhow::Result<()> {
    let issuer = Arc::new(RejectingIssuer {
        calls: AtomicUsize::new(/*v*/ 0),
    });
    let worker = GrantProviderWorker::new(issuer.clone());
    let closed = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    let closed_handle = closed.handle().clone();
    drop(closed);
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let reservation = {
            let _closed_context = closed_handle.enter();
            worker.reserve()?
        };
        let rejected = tokio::time::timeout(
            Duration::from_secs(/*secs*/ 1),
            reservation.signed_grant(&binding()),
        )
        .await?;
        assert!(matches!(
            rejected,
            Err(AgentdError::Protocol(reason)) if reason == "grant provider worker failed"
        ));
        assert_eq!(issuer.calls.load(Ordering::SeqCst), 0);
        assert!(matches!(
            worker.signed_grant(&binding()).await,
            Err(AgentdError::Protocol(reason)) if reason == "fixture issuer refusal"
        ));
        assert_eq!(issuer.calls.load(Ordering::SeqCst), 1);
        Ok(())
    })
}

impl GrantProviderWorker {
    async fn signed_grant(
        &self,
        binding: &FinalUseBinding,
    ) -> Result<SignedFinalUseGrant, AgentdError> {
        self.reserve()?.signed_grant(binding).await
    }
}
