//! Exercise the actual bounded owner scheduling and original executor permits.

use std::sync::atomic::AtomicUsize;
use std::sync::mpsc;

use super::*;

async fn poll_pending_once<F: std::future::Future>(mut future: std::pin::Pin<&mut F>) {
    std::future::poll_fn(|context| {
        assert!(future.as_mut().poll(context).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
}

#[tokio::test]
async fn abandoned_learning_owner_retains_bounded_admission_and_allows_independent_core_work() {
    let plans = Arc::new(ContextPlanningHostV1::default());
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let running = Arc::clone(&plans);
    let first = tokio::spawn(async move {
        let execution = crate::NeuralCognitiveExecutionV1::bounded_read();
        let request = running.begin_execution(&execution);
        running
            .run_learning(&request, &execution, move || {
                let _ = entered_tx.send(());
                release_rx
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|error| error.to_string())?;
                Ok(17)
            })
            .await
    });
    entered_rx.await.unwrap();
    first.abort();
    assert!(first.await.unwrap_err().is_cancelled());
    assert_eq!(plans.learning_admissions.available_permits(), 1);
    assert!(plans.learning_turn.try_lock().is_err());
    let second_execution = crate::NeuralCognitiveExecutionV1::bounded_read();
    let second_work = plans.begin_execution(&second_execution);
    let calls = Arc::new(AtomicUsize::new(0));
    let second_calls = Arc::clone(&calls);
    let second = plans.run_learning(&second_work, &second_execution, move || {
        second_calls.fetch_add(1, Ordering::SeqCst);
        Ok(23)
    });
    tokio::pin!(second);
    poll_pending_once(second.as_mut()).await;
    assert_eq!(plans.learning_admissions.available_permits(), 0);
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    let third_execution = crate::NeuralCognitiveExecutionV1::bounded_read();
    let third_work = plans.begin_execution(&third_execution);
    let rejected_calls = Arc::clone(&calls);
    assert_eq!(
        plans
            .run_learning(&third_work, &third_execution, move || {
                rejected_calls.fetch_add(1, Ordering::SeqCst);
                Ok(29)
            })
            .await
            .unwrap_err(),
        "context learning admission capacity exhausted",
    );
    assert_eq!(
        plans
            .executor
            .run(&third_work, RetrievalBlockingKind::Core, |_| Ok(31))
            .await
            .unwrap(),
        31,
    );
    release_tx.send(()).unwrap();
    assert_eq!(second.await.unwrap(), 23);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(plans.learning_admissions.available_permits(), 2);
    assert!(plans.learning_turn.try_lock().is_ok());
}

#[tokio::test]
async fn queued_learning_cancellation_never_starts_the_operation_or_releases_the_real_owner() {
    let plans = Arc::new(ContextPlanningHostV1::default());
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let running = Arc::clone(&plans);
    let first = tokio::spawn(async move {
        let execution = crate::NeuralCognitiveExecutionV1::bounded_read();
        let request = running.begin_execution(&execution);
        running
            .run_learning(&request, &execution, move || {
                let _ = entered_tx.send(());
                release_rx
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|error| error.to_string())?;
                Ok(17)
            })
            .await
    });
    entered_rx.await.unwrap();
    let cancellation = tokio_util::sync::CancellationToken::new();
    let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
        Instant::now() + Duration::from_secs(2),
        cancellation.clone(),
    );
    let work = plans.begin_execution(&execution);
    let calls = Arc::new(AtomicUsize::new(0));
    let observed_calls = Arc::clone(&calls);
    let queued = plans.run_learning(&work, &execution, move || {
        observed_calls.fetch_add(1, Ordering::SeqCst);
        Ok(23)
    });
    tokio::pin!(queued);
    poll_pending_once(queued.as_mut()).await;
    assert_eq!(plans.learning_admissions.available_permits(), 0);
    cancellation.cancel();
    assert_eq!(
        queued.await.unwrap_err(),
        "retrieval caller execution cancelled",
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(plans.learning_admissions.available_permits(), 1);
    assert!(plans.learning_turn.try_lock().is_err());
    release_tx.send(()).unwrap();
    assert_eq!(first.await.unwrap().unwrap(), 17);
    assert_eq!(plans.learning_admissions.available_permits(), 2);
}

#[tokio::test]
async fn queued_learning_cannot_extend_the_original_caller_deadline() {
    let plans = Arc::new(ContextPlanningHostV1::default());
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let running = Arc::clone(&plans);
    let first = tokio::spawn(async move {
        let execution = crate::NeuralCognitiveExecutionV1::bounded_read();
        let request = running.begin_execution(&execution);
        running
            .run_learning(&request, &execution, move || {
                let _ = entered_tx.send(());
                release_rx
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|error| error.to_string())?;
                Ok(17)
            })
            .await
    });
    entered_rx.await.unwrap();
    let deadline = Instant::now() + Duration::from_millis(40);
    let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
        deadline,
        tokio_util::sync::CancellationToken::new(),
    );
    let work = plans.begin_execution(&execution);
    assert_eq!(work.deadline(), deadline);
    let calls = Arc::new(AtomicUsize::new(0));
    let observed_calls = Arc::clone(&calls);
    let queued = plans.run_learning(&work, &execution, move || {
        observed_calls.fetch_add(1, Ordering::SeqCst);
        Ok(23)
    });
    tokio::pin!(queued);
    poll_pending_once(queued.as_mut()).await;
    assert_eq!(
        queued.await.unwrap_err(),
        "retrieval request deadline exceeded",
    );
    assert!(Instant::now() >= deadline);
    assert_eq!(work.deadline(), deadline);
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(plans.learning_admissions.available_permits(), 1);
    assert!(plans.learning_turn.try_lock().is_err());
    release_tx.send(()).unwrap();
    assert_eq!(first.await.unwrap().unwrap(), 17);
    assert_eq!(plans.learning_admissions.available_permits(), 2);
}
