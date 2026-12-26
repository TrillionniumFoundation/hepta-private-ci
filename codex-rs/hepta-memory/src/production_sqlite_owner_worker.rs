//! Qualification-only asynchronous owner for the fixed HIA/SQLite bridge.
//!
//! The original production writer remains the authority and active route. A
//! native owner can be created here only after all five captured connections
//! returned their original successful close results and that same pool closed,
//! while retaining its actual database/lease lock. This private qualification
//! route additionally requires the physical provider ledger and admission
//! fences to exclude detached, unresolved, and separately registered handles.
//! No numeric scope is an authority, and no loader Rc is made Send.

use std::any::Any;
use std::future::Future;
use std::num::NonZeroU64;
use std::path::PathBuf;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::task::Context;
use std::task::Poll;
use std::thread::JoinHandle;

use codex_utils_hia_native::sqlite_error_capture::Artifacts;
use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use futures::channel::oneshot;

use super::DurableWriterLock;
use crate::CognitiveStore;

#[path = "production_sqlite_owner_actor.rs"]
mod actor;
#[path = "production_sqlite_owner_cleanup.rs"]
mod cleanup;
#[path = "production_sqlite_owner_protocol.rs"]
mod protocol;
#[path = "production_sqlite_owner_rendezvous.rs"]
mod rendezvous;
#[path = "production_sqlite_owner_retirement.rs"]
mod retirement;
#[path = "production_sqlite_owner_transactions.rs"]
mod transactions;

use cleanup::OwnerExit;
use protocol::Action;
use protocol::Reply;
use rendezvous::DeliveryError;
use rendezvous::Message;
use rendezvous::Request;
use transactions::Pending;
use transactions::PendingBegin;

/// Scope labels are nonzero resource identities, not production authority.
pub(super) struct Settings {
    pub artifacts: Artifacts,
    pub owner: NonZeroU64,
    pub database: NonZeroU64,
    pub queue_capacity: usize,
    pub thread_name: String,
}

/// This handoff carries all five original close results and the actual guard.
pub(super) struct RetiredDatabase {
    path: PathBuf,
    guard: UnopenedFences,
    retirement: retirement::RetirementObserver,
}

/// Only a fully acknowledged SQLx retirement can construct this value. While
/// it remains here, no native resource has been created, so abandoning the
/// unused handoff can release admission. Taking it into Resources permanently
/// ends this exception: the real owner's cleanup then controls every release.
struct UnopenedFences(Option<OwnerFences>);

impl UnopenedFences {
    fn into_owner(mut self) -> OwnerFences {
        let mut guard = self.0.take().unwrap_or_else(|| {
            std::panic::panic_any("unused handoff retains its actual fences".to_owned())
        });
        if let Some(admission) = guard.provider.as_mut() {
            admission.enter_native_owner();
        }
        guard
    }
}

impl Drop for UnopenedFences {
    fn drop(&mut self) {
        let Some(mut guard) = self.0.take() else {
            return;
        };
        if std::thread::panicking() {
            std::mem::forget(guard);
            return;
        }
        let released = guard
            .provider
            .take()
            .is_some_and(|admission| admission.release_unopened().is_ok());
        if !released {
            std::mem::forget(guard);
        }
    }
}

/// Keep both the writer locks and the exact original recovery/open fence.
/// The retained store's pool is closed before a native handoff; this clone
/// cannot acquire another connection or create a second physical writer.
pub(super) struct OwnerFences {
    writer: Arc<DurableWriterLock>,
    _store: CognitiveStore,
    provider: Option<crate::cognitive_store::provider::NativeAdmission>,
}

impl RetiredDatabase {
    pub(super) fn retire<'store>(
        store: &'store CognitiveStore,
        guard: Arc<DurableWriterLock>,
    ) -> retirement::Retirement<'store> {
        let budget = retirement::RetirementBudget::original(store);
        retirement::start(store, guard, budget)
    }

    pub(super) fn retire_with_budget<'store>(
        store: &'store CognitiveStore,
        guard: Arc<DurableWriterLock>,
        budget: retirement::RetirementBudget,
    ) -> retirement::Retirement<'store> {
        retirement::start(store, guard, budget)
    }
}

pub(super) struct JoinObservation {
    pub joined: bool,
    pub owner: Option<OwnerExit>,
    pub panic_payload: Option<Box<dyn Any + Send + 'static>>,
}

/// Joining preserves the original panic payload as well as resource retention.
#[derive(Clone)]
pub(super) struct ExitObserver(Arc<Mutex<JoinObservation>>);

impl ExitObserver {
    pub(super) fn inspect<T>(&self, inspect: impl FnOnce(&JoinObservation) -> T) -> T {
        let value = self
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        inspect(&value)
    }

    fn record_owner(&self, owner: OwnerExit) {
        self.0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .owner = Some(owner);
    }
}

#[derive(Debug)]
pub(super) enum CommandError {
    Delivery(DeliveryError),
    Native(Arc<Reply>),
}

impl From<DeliveryError> for CommandError {
    fn from(error: DeliveryError) -> Self {
        Self::Delivery(error)
    }
}

/// The handle owns the actual JoinHandle. Drop disconnects then joins; it does
/// not detach a still-running SQLite operation or claim synchronous preemption.
pub(super) struct Worker {
    commands: Option<flume::Sender<Message>>,
    owner: Option<JoinHandle<OwnerExit>>,
    observer: ExitObserver,
    startup: Option<Arc<Reply>>,
}

impl Worker {
    pub(super) fn start(
        settings: Settings,
        retired: RetiredDatabase,
    ) -> Result<Starting, BoundaryError> {
        let (commands, receiver) = flume::bounded(settings.queue_capacity);
        let (ready, ready_receiver) = oneshot::channel();
        let observer = ExitObserver(Arc::new(Mutex::new(JoinObservation {
            joined: false,
            owner: None,
            panic_payload: None,
        })));
        let actor_observer = observer.clone();
        let owner = std::thread::Builder::new()
            .name(settings.thread_name.clone())
            .spawn(move || actor::run(settings, retired, actor_observer, receiver, ready))?;
        Ok(Starting {
            request: Some(Request::startup(ready_receiver)),
            worker: Some(Self {
                commands: Some(commands),
                owner: Some(owner),
                observer,
                startup: None,
            }),
        })
    }

    pub(super) fn observer(&self) -> ExitObserver {
        self.observer.clone()
    }

    pub(super) fn startup(&self) -> &Arc<Reply> {
        self.startup.as_ref().unwrap_or_else(|| {
            std::panic::panic_any("worker returned only after accepted ready".to_owned())
        })
    }

    fn request(&self, action: Action) -> Request {
        Request::new(
            self.commands
                .as_ref()
                .unwrap_or_else(|| std::panic::panic_any("live worker handle".to_owned()))
                .clone(),
            action,
        )
    }

    fn drop_rollback(&self) {
        if let Some(commands) = &self.commands {
            // This may wait for the bounded queue. The containing pending
            // request must have been dropped first, releasing any ACK wait.
            let _ = commands.send(Message {
                action: Action::DropRollback,
                reply: None,
            });
        }
    }

    pub(super) fn begin(&mut self) -> PendingBegin<'_> {
        PendingBegin::new(self)
    }

    pub(super) fn snapshot(&mut self) -> Pending<'_> {
        Pending::new(self.request(Action::Snapshot))
    }

    pub(super) fn take_lost(&mut self) -> Pending<'_> {
        Pending::new(self.request(Action::TakeLost))
    }

    pub(super) fn dispose_quarantine(&mut self) -> Pending<'_> {
        Pending::new(self.request(Action::Dispose))
    }

    pub(super) fn join(mut self) -> ExitObserver {
        self.join_owner();
        self.observer.clone()
    }

    fn join_owner(&mut self) {
        self.commands.take();
        let Some(owner) = self.owner.take() else {
            return;
        };
        let joined = owner.join();
        let mut observation = self
            .observer
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        match joined {
            Ok(owner) => observation.owner = Some(owner),
            Err(payload) => observation.panic_payload = Some(payload),
        }
        observation.joined = true;
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        self.join_owner();
    }
}

/// Startup cancellation drops the result receiver before joining its owner.
pub(super) struct Starting {
    request: Option<Request>,
    worker: Option<Worker>,
}

impl Starting {
    pub(super) fn observer(&self) -> ExitObserver {
        self.worker
            .as_ref()
            .unwrap_or_else(|| std::panic::panic_any("starting worker".to_owned()))
            .observer()
    }

    pub(super) async fn offer(&mut self) -> Result<Arc<Reply>, DeliveryError> {
        futures::future::poll_fn(|context| match self.request.as_mut() {
            Some(request) => request.poll_offer(context),
            None => Poll::Ready(Err(DeliveryError::AlreadyConsumed)),
        })
        .await
    }
}

impl Future for Starting {
    type Output = Result<Worker, CommandError>;

    fn poll(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Self::Output> {
        let Some(request) = self.request.as_mut() else {
            return Poll::Ready(Err(DeliveryError::AlreadyConsumed.into()));
        };
        let reply = match request.poll_accept(context) {
            Poll::Pending => return Poll::Pending,
            Poll::Ready(reply) => reply,
        };
        self.request.take();
        match reply {
            Ok(reply) if reply.opened() => {
                let mut worker = self
                    .worker
                    .take()
                    .unwrap_or_else(|| std::panic::panic_any("startup owns worker".to_owned()));
                worker.startup = Some(reply);
                Poll::Ready(Ok(worker))
            }
            Ok(reply) => {
                self.worker.take();
                Poll::Ready(Err(CommandError::Native(reply)))
            }
            Err(error) => {
                self.worker.take();
                Poll::Ready(Err(error.into()))
            }
        }
    }
}

impl Drop for Starting {
    fn drop(&mut self) {
        self.request.take();
        self.worker.take();
    }
}

#[cfg(test)]
#[path = "production_sqlite_owner_worker_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "production_sqlite_owner_handoff_tests.rs"]
mod handoff_tests;
