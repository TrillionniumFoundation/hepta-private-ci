use super::AgentdCanonicalNeuralErrorV1;
use super::OperationSlot;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

#[tokio::test]
async fn expired_acquisition_does_not_take_a_ready_operation() {
    let slot = OperationSlot::new(17_u32);
    assert!(matches!(
        slot.acquire(Instant::now()).await,
        Err(AgentdCanonicalNeuralErrorV1::TimedOut)
    ));
    let lease = slot
        .acquire(Instant::now() + Duration::from_secs(3))
        .await
        .expect("available");
    assert_eq!(lease.operation.as_deref(), Some(&17));
}

#[tokio::test]
async fn cancelled_owner_restores_only_the_consumed_state() {
    let slot = Arc::new(OperationSlot::new((Some(23_u32), 0_u32)));
    let worker_slot = Arc::clone(&slot);
    let (sent, started) = tokio::sync::oneshot::channel();
    let worker = tokio::spawn(async move {
        let mut lease = worker_slot
            .acquire(Instant::now() + Duration::from_secs(3))
            .await
            .expect("first owner");
        let operation = lease.operation.as_deref_mut().expect("operation");
        assert_eq!(operation.0.take(), Some(23));
        operation.1 += 1;
        sent.send(()).expect("signal");
        std::future::pending::<()>().await;
    });
    started.await.expect("worker consumed the original token");
    assert!(matches!(
        slot.acquire(Instant::now() + Duration::from_millis(15))
            .await,
        Err(AgentdCanonicalNeuralErrorV1::TimedOut)
    ));
    worker.abort();
    assert!(worker.await.expect_err("cancelled").is_cancelled());
    let lease = slot
        .acquire(Instant::now() + Duration::from_secs(3))
        .await
        .expect("recovery");
    assert_eq!(lease.operation.as_deref(), Some(&(None, 1)));
}
