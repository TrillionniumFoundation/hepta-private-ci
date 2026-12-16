//! Request-independent observation of an admitted worker's absolute deadline.
//!
//! The worker owns completion. Dropping its result cannot disarm this observer.
//! This module observes timeouts; it does not terminate a process or grant any
//! owner authority.

use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::thread::JoinHandle;
use std::time::Instant;

use crate::intelligence_observability::AgentdIntelligenceTimeoutSourceV1;
use crate::intelligence_observability::AgentdIntelligenceWorkerTimeoutStateV1;

pub(super) struct WorkerCompletionV1 {
    completed: Arc<(Mutex<bool>, Condvar)>,
    observer: Option<JoinHandle<()>>,
}

impl WorkerCompletionV1 {
    pub(super) fn supervise(
        deadline: Instant,
        timeout_state: Arc<AgentdIntelligenceWorkerTimeoutStateV1>,
    ) -> std::io::Result<Self> {
        let completed = Arc::new((Mutex::new(false), Condvar::new()));
        let observer_state = Arc::clone(&completed);
        let observer = std::thread::Builder::new()
            .name("hepta-intelligence-watchdog".to_string())
            .spawn(move || {
                if !wait_until_complete(&observer_state, deadline) {
                    timeout_state.observe_timeout(AgentdIntelligenceTimeoutSourceV1::Watchdog);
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

#[cfg(test)]
#[path = "intelligence_worker_watchdog_tests.rs"]
mod tests;
