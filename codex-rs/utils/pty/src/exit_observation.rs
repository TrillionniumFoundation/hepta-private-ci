use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use tokio::sync::oneshot;

/// Publishes only an exit code obtained from a successful native wait.
/// An observation failure closes the original exit channel without changing
/// the fresh false/None state or the ProcessHandle's retained cleanup owner.
pub(crate) fn publish_native_exit<E>(
    observed_exit: Result<i32, E>,
    exit_status: &AtomicBool,
    exit_code: &Mutex<Option<i32>>,
    exit_tx: oneshot::Sender<i32>,
) {
    if let Ok(code) = observed_exit {
        exit_status.store(true, Ordering::SeqCst);
        if let Ok(mut guard) = exit_code.lock() {
            *guard = Some(code);
        }
        let _ = exit_tx.send(code);
    }
    // Dropping the sender on failure reports unknown; it must not invent -1.
}

#[cfg(test)]
#[path = "native_exit_observation_tests.rs"]
mod tests;
