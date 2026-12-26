//! Lifetime-bound pending commands and transaction Drop ordering.

use std::future::Future;
use std::marker::PhantomData;
use std::pin::Pin;
use std::sync::Arc;
use std::task::Context;
use std::task::Poll;

use codex_utils_hia_native::sqlite_error_capture::Statement;

use super::CommandError;
use super::Worker;
use super::protocol::Action;
use super::protocol::OwnedBind;
use super::protocol::Reply;
use super::rendezvous::DeliveryError;
use super::rendezvous::Request;

/// The lifetime prevents dropping or using the owner while its offer is live.
pub(super) struct Pending<'owner> {
    request: Request,
    borrow: PhantomData<&'owner mut Worker>,
}

impl<'owner> Pending<'owner> {
    pub(super) fn new(request: Request) -> Self {
        Self {
            request,
            borrow: PhantomData,
        }
    }

    pub(super) async fn offer(&mut self) -> Result<Arc<Reply>, DeliveryError> {
        futures::future::poll_fn(|context| self.request.poll_offer(context)).await
    }
}

impl Future for Pending<'_> {
    type Output = Result<Arc<Reply>, DeliveryError>;

    fn poll(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Self::Output> {
        self.request.poll_accept(context)
    }
}

pub(super) struct PendingBegin<'owner> {
    request: Option<Request>,
    worker: Option<&'owner mut Worker>,
}

impl<'owner> PendingBegin<'owner> {
    pub(super) fn new(worker: &'owner mut Worker) -> Self {
        Self {
            request: Some(worker.request(Action::Begin)),
            worker: Some(worker),
        }
    }

    pub(super) async fn offer(&mut self) -> Result<Arc<Reply>, DeliveryError> {
        futures::future::poll_fn(|context| match self.request.as_mut() {
            Some(request) => request.poll_offer(context),
            None => Poll::Ready(Err(DeliveryError::AlreadyConsumed)),
        })
        .await
    }
}

impl<'owner> Future for PendingBegin<'owner> {
    type Output = Result<Transaction<'owner>, CommandError>;

    fn poll(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Self::Output> {
        let Some(request) = self.request.as_mut() else {
            return Poll::Ready(Err(DeliveryError::AlreadyConsumed.into()));
        };
        let reply = match request.poll_accept(context) {
            Poll::Pending => return Poll::Pending,
            Poll::Ready(reply) => reply,
        };
        self.request.take();
        let worker = self
            .worker
            .take()
            .unwrap_or_else(|| std::panic::panic_any("begin owns its lifetime borrow".to_owned()));
        match reply {
            Ok(reply) if reply.began() => Poll::Ready(Ok(Transaction {
                worker,
                armed: true,
            })),
            Ok(reply) => {
                // A malformed result may follow an actual ACTIVE transition.
                // No Transaction was constructed, so queue known-state cleanup.
                worker.drop_rollback();
                Poll::Ready(Err(CommandError::Native(reply)))
            }
            Err(error) => Poll::Ready(Err(error.into())),
        }
    }
}

/// Only this live borrow can enqueue a matching Drop rollback. It cannot be
/// cloned or reconstructed from resource scope numbers or a snapshot.
pub(super) struct Transaction<'owner> {
    worker: &'owner mut Worker,
    armed: bool,
}

impl<'owner> Transaction<'owner> {
    pub(super) fn prepare(
        &mut self,
        statement: Statement,
        bindings: Vec<OwnedBind>,
    ) -> Pending<'_> {
        Pending::new(self.worker.request(Action::Prepare {
            statement,
            bindings,
        }))
    }

    pub(super) fn step(&mut self) -> Pending<'_> {
        Pending::new(self.worker.request(Action::Step))
    }
    pub(super) fn finalize(&mut self) -> Pending<'_> {
        Pending::new(self.worker.request(Action::Finalize))
    }
    pub(super) fn snapshot(&mut self) -> Pending<'_> {
        Pending::new(self.worker.request(Action::Snapshot))
    }
    pub(super) fn cancel(&mut self) -> Pending<'_> {
        Pending::new(self.worker.request(Action::Cancel))
    }
    pub(super) fn dispose_quarantine(&mut self) -> Pending<'_> {
        Pending::new(self.worker.request(Action::Dispose))
    }

    pub(super) fn commit(self) -> PendingFinish<'owner> {
        let request = self.worker.request(Action::Commit);
        PendingFinish {
            request: Some(request),
            transaction: Some(self),
        }
    }

    pub(super) fn rollback(self) -> PendingFinish<'owner> {
        let request = self.worker.request(Action::Rollback);
        PendingFinish {
            request: Some(request),
            transaction: Some(self),
        }
    }
}

impl Drop for Transaction<'_> {
    fn drop(&mut self) {
        if self.armed {
            self.worker.drop_rollback();
        }
    }
}

pub(super) struct PendingFinish<'owner> {
    request: Option<Request>,
    transaction: Option<Transaction<'owner>>,
}

impl PendingFinish<'_> {
    pub(super) async fn offer(&mut self) -> Result<Arc<Reply>, DeliveryError> {
        futures::future::poll_fn(|context| match self.request.as_mut() {
            Some(request) => request.poll_offer(context),
            None => Poll::Ready(Err(DeliveryError::AlreadyConsumed)),
        })
        .await
    }
}

impl Future for PendingFinish<'_> {
    type Output = Result<Arc<Reply>, DeliveryError>;

    fn poll(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<Self::Output> {
        let Some(request) = self.request.as_mut() else {
            return Poll::Ready(Err(DeliveryError::AlreadyConsumed));
        };
        let reply = match request.poll_accept(context) {
            Poll::Pending => return Poll::Pending,
            Poll::Ready(reply) => reply,
        };
        self.request.take();
        if reply
            .as_ref()
            .is_ok_and(|value| value.committed() || value.rolled_back())
            && let Some(transaction) = self.transaction.as_mut()
        {
            transaction.armed = false;
        }
        self.transaction.take();
        Poll::Ready(reply)
    }
}

impl Drop for PendingFinish<'_> {
    fn drop(&mut self) {
        // Releasing the offered ACK must happen before a bounded Drop enqueue.
        // Otherwise a zero-capacity queue could wait on its own receiver ACK.
        self.request.take();
        self.transaction.take();
    }
}
