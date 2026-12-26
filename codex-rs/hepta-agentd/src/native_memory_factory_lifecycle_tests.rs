//! Pure in-memory lifecycle controls. No source writer, model, process,
//! filesystem, issuer or authority context is constructed.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use super::ManagedNativeMemoryOwner;
use super::NativeMemoryFactoryLifecycle;
use crate::AgentdError;
use crate::RuntimeTasks;
use crate::native_memory::lifecycle::NativeMemoryLifecycle;

struct MemoryOnlyOwner {
    lifecycle: NativeMemoryLifecycle,
    reconciled: AtomicBool,
}

impl ManagedNativeMemoryOwner for MemoryOnlyOwner {
    fn lifecycle(&self) -> &NativeMemoryLifecycle {
        &self.lifecycle
    }

    fn is_reconciled(&self) -> bool {
        self.reconciled.load(Ordering::SeqCst)
    }

    fn require_reconciled(&self) -> Result<(), AgentdError> {
        if self.is_reconciled() {
            Ok(())
        } else {
            Err(AgentdError::Protocol(
                "in-memory owner still has a pending receipt".to_string(),
            ))
        }
    }
}

fn fixture() -> (
    CancellationToken,
    Arc<NativeMemoryFactoryLifecycle>,
    RuntimeTasks,
) {
    let host = CancellationToken::new();
    let factory = NativeMemoryFactoryLifecycle::new(host.child_token());
    let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_secs(/*secs*/ 3)).unwrap();
    tasks
        .spawn_required(
            "native-memory-factory",
            factory.prepare_worker(host.clone()).unwrap(),
        )
        .unwrap();
    (host, factory, tasks)
}

fn owner(factory: &NativeMemoryFactoryLifecycle, reconciled: bool) -> Arc<MemoryOnlyOwner> {
    Arc::new(MemoryOnlyOwner {
        lifecycle: NativeMemoryLifecycle::new(factory.cancellation.child_token()),
        reconciled: AtomicBool::new(reconciled),
    })
}

#[tokio::test]
async fn enrolled_owner_work_is_joined_before_factory_shutdown_acknowledgement() {
    let (host, factory, mut tasks) = fixture();
    let owner = owner(&factory, /*reconciled*/ true);
    let completed = Arc::new(AtomicUsize::new(/*v*/ 0));
    let (entered, observed) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let (finished, finished_receipt) = oneshot::channel();
    let mut enrollment = factory.acquire_enrollment().unwrap();
    enrollment.begin_admission();
    let enrolled_factory = Arc::clone(&factory);
    let enrolled_owner = Arc::clone(&owner);
    let counted = Arc::clone(&completed);
    factory
        .submit_enrollment(enrollment, async move {
            let managed: Arc<dyn ManagedNativeMemoryOwner> = enrolled_owner.clone();
            enrolled_factory.register_owner(managed).unwrap();
            let mut work = enrolled_owner.lifecycle.acquire().unwrap();
            work.begin_admission();
            enrolled_owner
                .lifecycle
                .submit(work, async move {
                    entered.send(()).unwrap();
                    released.await.unwrap();
                    counted.fetch_add(/*val*/ 1, Ordering::SeqCst);
                    finished.send(()).unwrap();
                    Ok(())
                })
                .unwrap();
            Ok(())
        })
        .unwrap();
    observed.await.unwrap();
    factory.begin_drain();
    assert!(!factory.is_drained());
    assert!(!factory.acknowledged.load(Ordering::SeqCst));
    assert_eq!(completed.load(Ordering::SeqCst), 0);
    release.send(()).unwrap();
    tasks
        .run_until(async {
            finished_receipt.await.unwrap();
            Ok(())
        })
        .await
        .unwrap();
    factory.require_shutdown_acknowledged().unwrap();
    owner.lifecycle.require_shutdown_acknowledged().unwrap();
    assert!(factory.is_drained());
    assert!(host.is_cancelled());
    assert_eq!(completed.load(Ordering::SeqCst), 1);
    assert_eq!(tasks.active_count(), 0);
}

#[tokio::test]
async fn enrollment_remains_owned_after_the_reply_receiver_is_dropped() {
    let (_, factory, mut tasks) = fixture();
    let owner = owner(&factory, /*reconciled*/ true);
    let retained = Arc::downgrade(&owner);
    let completed = Arc::new(AtomicBool::new(/*v*/ false));
    let (reply, receiver) = oneshot::channel::<()>();
    drop(receiver);
    let (entered, observed) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let (finished, finished_receipt) = oneshot::channel();
    let mut enrollment = factory.acquire_enrollment().unwrap();
    enrollment.begin_admission();
    let enrolled_factory = Arc::clone(&factory);
    let counted = Arc::clone(&completed);
    factory
        .submit_enrollment(enrollment, async move {
            entered.send(()).unwrap();
            released.await.unwrap();
            let managed: Arc<dyn ManagedNativeMemoryOwner> = owner;
            enrolled_factory.register_owner(managed).unwrap();
            counted.store(/*val*/ true, Ordering::SeqCst);
            let _ = reply.send(());
            finished.send(()).unwrap();
            Ok(())
        })
        .unwrap();
    observed.await.unwrap();
    assert!(!completed.load(Ordering::SeqCst));
    release.send(()).unwrap();
    finished_receipt.await.unwrap();
    assert!(retained.upgrade().is_some());
    assert!(completed.load(Ordering::SeqCst));
    factory.begin_drain();
    tasks.run_until(async { Ok(()) }).await.unwrap();
    factory.require_shutdown_acknowledged().unwrap();
    assert!(factory.is_drained());
    assert_eq!(tasks.active_count(), 0);
}

#[tokio::test]
async fn normal_receipt_reconciliation_precedes_graceful_factory_acknowledgement() {
    let (_, factory, mut tasks) = fixture();
    let owner = owner(&factory, /*reconciled*/ false);
    let managed: Arc<dyn ManagedNativeMemoryOwner> = owner.clone();
    factory.register_owner(managed).unwrap();
    factory.begin_drain();
    // No queue item is active, but the owner's journal outcome remains pending.
    assert!(owner.lifecycle.is_drained());
    assert!(!factory.is_drained());
    assert!(!factory.acknowledged.load(Ordering::SeqCst));
    owner.reconciled.store(/*val*/ true, Ordering::SeqCst);
    assert!(factory.is_drained());
    assert!(!factory.acknowledged.load(Ordering::SeqCst));
    tasks.run_until(async { Ok(()) }).await.unwrap();
    factory.require_shutdown_acknowledged().unwrap();
    owner.lifecycle.require_shutdown_acknowledged().unwrap();
    assert_eq!(tasks.active_count(), 0);
}
