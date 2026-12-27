//! A bounded command queue with a separate acknowledgement of each delivery.
//!
//! Completing a native call does not imply that its caller received the result.
//! Dropping the offered result closes the reverse channel on the owner thread.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::mpsc;
use std::task::Context;
use std::task::Poll;

use futures::channel::oneshot;

use super::protocol::Action;
use super::protocol::Reply;

/// Delivery errors do not replace an already observed native result.
#[derive(Debug)]
pub(super) enum DeliveryError {
    NotQueued,
    OwnerExited,
    AlreadyConsumed,
    AcknowledgementLost(Arc<Reply>),
}

/// The actor alone consumes commands. Drop rollback has no result receiver.
pub(super) struct Message {
    pub action: Action,
    pub reply: Option<oneshot::Sender<Offer>>,
}

pub(super) struct Offer {
    value: Arc<Reply>,
    acknowledgement: mpsc::SyncSender<()>,
}

/// This blocks only the native owner, after the native call has returned.
/// A capacity of one avoids blocking the receiving task while it acknowledges.
pub(super) fn deliver(sender: oneshot::Sender<Offer>, value: Arc<Reply>) -> bool {
    let (acknowledgement, receiver) = mpsc::sync_channel(/*bound*/ 1);
    if sender
        .send(Offer {
            value,
            acknowledgement,
        })
        .is_err()
    {
        return false;
    }
    receiver.recv().is_ok()
}

type Offered = Result<Offer, DeliveryError>;
type RequestFuture = Pin<Box<dyn Future<Output = Offered> + Send>>;

/// The future owns both channel endpoints until delivery or cancellation.
/// Construction alone never enqueues a command or starts a transaction.
pub(super) struct Request {
    future: Option<RequestFuture>,
    offered: Option<Offer>,
    consumed: bool,
}

impl Request {
    pub(super) fn new(sender: flume::Sender<Message>, action: Action) -> Self {
        let future = async move {
            let (reply, receiver) = oneshot::channel();
            sender
                .send_async(Message {
                    action,
                    reply: Some(reply),
                })
                .await
                .map_err(|_| DeliveryError::NotQueued)?;
            receiver.await.map_err(|_| DeliveryError::OwnerExited)
        };
        Self {
            future: Some(Box::pin(future)),
            offered: None,
            consumed: false,
        }
    }

    pub(super) fn startup(receiver: oneshot::Receiver<Offer>) -> Self {
        let future = async move { receiver.await.map_err(|_| DeliveryError::OwnerExited) };
        Self {
            future: Some(Box::pin(future)),
            offered: None,
            consumed: false,
        }
    }

    /// Observing an offered value deliberately does not acknowledge it.
    /// The containing pending handle still owns the lifetime borrow and ACK.
    pub(super) fn poll_offer(
        &mut self,
        context: &mut Context<'_>,
    ) -> Poll<Result<Arc<Reply>, DeliveryError>> {
        if let Some(offered) = &self.offered {
            return Poll::Ready(Ok(Arc::clone(&offered.value)));
        }
        if self.consumed {
            return Poll::Ready(Err(DeliveryError::AlreadyConsumed));
        }
        let Some(future) = self.future.as_mut() else {
            return Poll::Ready(Err(DeliveryError::AlreadyConsumed));
        };
        let offered = match future.as_mut().poll(context) {
            Poll::Pending => return Poll::Pending,
            Poll::Ready(offered) => offered,
        };
        // Never poll a completed oneshot future again, including its error path.
        self.future.take();
        match offered {
            Ok(offered) => {
                let value = Arc::clone(&offered.value);
                self.offered = Some(offered);
                Poll::Ready(Ok(value))
            }
            Err(error) => {
                self.consumed = true;
                Poll::Ready(Err(error))
            }
        }
    }

    pub(super) fn accept_ready(&mut self) -> Result<Arc<Reply>, DeliveryError> {
        let Some(Offer {
            value,
            acknowledgement,
        }) = self.offered.take()
        else {
            return Err(DeliveryError::AlreadyConsumed);
        };
        self.consumed = true;
        acknowledgement
            .send(())
            .map_err(|_| DeliveryError::AcknowledgementLost(Arc::clone(&value)))?;
        Ok(value)
    }

    pub(super) fn poll_accept(
        &mut self,
        context: &mut Context<'_>,
    ) -> Poll<Result<Arc<Reply>, DeliveryError>> {
        match self.poll_offer(context) {
            Poll::Pending => Poll::Pending,
            Poll::Ready(Err(error)) => Poll::Ready(Err(error)),
            Poll::Ready(Ok(_)) => Poll::Ready(self.accept_ready()),
        }
    }
}
