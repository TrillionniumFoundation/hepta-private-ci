// Tokio OwnedPermit::send returns a Sender, not evidence that a live
// receiver still accepts the turn. Keep a distinct capacity token until
// dequeue. The ordinary sink can now report disconnection at actual enqueue.
struct TurnQueue<T> {
    tx: tokio::sync::mpsc::Sender<T>,
    slots: std::sync::Arc<tokio::sync::Semaphore>,
}

impl<T> TurnQueue<T> {
    fn bounded(capacity:usize) -> (std::sync::Arc<Self>, tokio::sync::mpsc::Receiver<T>) {
        let (tx,rx)=tokio::sync::mpsc::channel(capacity);
        let slots=std::sync::Arc::new(tokio::sync::Semaphore::new(capacity));
        (std::sync::Arc::new(Self{tx,slots}),rx)
    }

    fn is_closed(&self)->bool { self.tx.is_closed() }

    fn reserve(&self)->Result<tokio::sync::OwnedSemaphorePermit,&'static str> {
        if self.is_closed() { return Err("native consumer unavailable"); }
        std::sync::Arc::clone(&self.slots).try_acquire_owned()
            .map_err(|_| "no native handoff capacity")
    }

    fn enqueue(
        &self, permit:tokio::sync::OwnedSemaphorePermit,
        turn:impl FnOnce(tokio::sync::OwnedSemaphorePermit)->T,
    )->Result<(),&'static str> {
        self.tx.try_send(turn(permit)).map_err(|error|match error {
            tokio::sync::mpsc::error::TrySendError::Closed(_) => "native consumer closed before enqueue",
            tokio::sync::mpsc::error::TrySendError::Full(_) => "native handoff capacity changed",
        })
    }
}
