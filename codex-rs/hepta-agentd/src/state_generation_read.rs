//! Bounded fresh filesystem observations for async Agentd control paths.

use std::sync::Arc;

use tokio::sync::Semaphore;

// Match the existing control connection bound. Timed-out readers retain their
// permit inside the worker, so cancellation cannot create an unbounded backlog.
pub(super) const CAPACITY: usize = 32;

#[derive(Debug)]
pub(super) enum ObservationError {
    Closed,
    Worker,
}

pub(super) async fn observe<T, F>(permits: Arc<Semaphore>, read: F) -> Result<T, ObservationError>
where
    T: Send + 'static,
    F: FnOnce() -> T + Send + 'static,
{
    let permit = permits
        .acquire_owned()
        .await
        .map_err(|_| ObservationError::Closed)?;
    tokio::task::spawn_blocking(move || {
        let _permit = permit;
        read()
    })
    .await
    .map_err(|_| ObservationError::Worker)
}

#[cfg(test)]
#[path = "state_generation_read_tests.rs"]
mod tests;
