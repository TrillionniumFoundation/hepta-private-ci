//! Request-independent observation of an admitted worker's absolute deadline.
//!
//! The worker owns completion. Dropping its result cannot disarm this observer.
//! A host can explicitly opt in to process exit after an additional grace
//! period. The default only observes timeouts; neither mode grants authority.

use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::thread::JoinHandle;
use std::time::Duration;
use std::time::Instant;

use crate::intelligence_observability::AgentdIntelligenceTimeoutSourceV1;
use crate::intelligence_observability::AgentdIntelligenceWorkerTimeoutStateV1;

pub(super) enum HardExitPolicyV1 {
    ObserveOnly,
    ExitAfterGrace(Duration),
}

pub(super) struct WorkerCompletionV1 {
    completed: Arc<(Mutex<bool>, Condvar)>,
    observer: Option<JoinHandle<()>>,
}

impl WorkerCompletionV1 {
    pub(super) fn supervise(
        deadline: Instant,
        timeout_state: Arc<AgentdIntelligenceWorkerTimeoutStateV1>,
        hard_exit: HardExitPolicyV1,
    ) -> std::io::Result<Self> {
        let hard_deadline = match hard_exit {
            HardExitPolicyV1::ObserveOnly => None,
            HardExitPolicyV1::ExitAfterGrace(grace) => {
                if grace.is_zero() || grace > Duration::from_secs(300) {
                    return Err(std::io::Error::new(
                        std::io::ErrorKind::InvalidInput,
                        "hard timeout grace must be positive and at most 300 seconds",
                    ));
                }
                Some(deadline.checked_add(grace).ok_or_else(|| {
                    std::io::Error::new(
                        std::io::ErrorKind::InvalidInput,
                        "hard timeout deadline overflow",
                    )
                })?)
            }
        };
        let completed = Arc::new((Mutex::new(false), Condvar::new()));
        let observer_state = Arc::clone(&completed);
        let observer = std::thread::Builder::new()
            .name("hepta-intelligence-watchdog".to_string())
            .spawn(move || {
                if wait_until_complete(&observer_state, deadline) {
                    return;
                }
                timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog);
                if let Some(hard_deadline) = hard_deadline
                    && !wait_until_complete(&observer_state, hard_deadline)
                {
                    on_incomplete_hard_timeout(&observer_state, || {
                        timeout_state.record_hard_timeout_trip();
                        std::process::exit(70);
                    });
                }
            })?;
        Ok(Self {
            completed,
            observer: Some(observer),
        })
    }
}

impl Drop for WorkerCompletionV1 {
    fn drop(&mut self) {
        let (state, ready) = &*self.completed;
        let mut state = state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        *state = true;
        ready.notify_all();
        drop(state);
        if let Some(observer) = self.observer.take() {
            let _ = observer.join();
        }
    }
}

fn wait_until_complete(completed: &(Mutex<bool>, Condvar), deadline: Instant) -> bool {
    let (state, ready) = completed;
    let mut state = state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    loop {
        if *state {
            return true;
        }
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            return false;
        }
        let result = ready
            .wait_timeout(state, remaining)
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        state = result.0;
    }
}

// Completion publication and the final fatal decision share this same mutex.
// The production action does not return; keep the guard alive through both the
// trip counter and process exit so completion cannot win and then be ignored.
fn on_incomplete_hard_timeout(completed: &(Mutex<bool>, Condvar), action: impl FnOnce()) {
    let (state, _) = completed;
    let state = state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    if !*state {
        action();
    }
}

#[cfg(test)]
#[path = "intelligence_worker_watchdog_tests.rs"]
mod tests;
