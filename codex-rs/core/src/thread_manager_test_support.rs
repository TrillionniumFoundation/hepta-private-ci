use super::ThreadManager;
use super::ThreadManagerState;
use codex_protocol::ThreadId;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use tokio::sync::Notify;

#[cfg(test)]
const STARTUP_DIAGNOSTIC_CAPACITY: usize = 16;

#[cfg(test)]
type ThreadStartupProgress = (
    &'static str,
    std::time::Duration,
    Option<ThreadId>,
    Option<ThreadId>,
);

#[cfg(test)]
#[derive(Debug)]
pub(crate) struct ThreadStartupTestHook {
    entered: AtomicBool,
    entered_notify: Notify,
    released: AtomicBool,
    released_notify: Notify,
    observed_since: std::time::Instant,
    progress: std::sync::Mutex<Vec<ThreadStartupProgress>>,
    dropped_observations: std::sync::atomic::AtomicUsize,
}

#[cfg(test)]
impl Default for ThreadStartupTestHook {
    fn default() -> Self {
        Self {
            entered: AtomicBool::default(),
            entered_notify: Notify::default(),
            released: AtomicBool::default(),
            released_notify: Notify::default(),
            observed_since: std::time::Instant::now(),
            progress: std::sync::Mutex::new(Vec::with_capacity(STARTUP_DIAGNOSTIC_CAPACITY)),
            dropped_observations: std::sync::atomic::AtomicUsize::default(),
        }
    }
}

#[cfg(test)]
impl ThreadStartupTestHook {
    async fn pause(&self) {
        self.entered.store(true, Ordering::Release);
        self.entered_notify.notify_waiters();
        loop {
            if self.released.load(Ordering::Acquire) {
                return;
            }
            let released = self.released_notify.notified();
            if self.released.load(Ordering::Acquire) {
                return;
            }
            released.await;
        }
    }

    pub(crate) async fn wait_until_entered(&self) {
        loop {
            if self.entered.load(Ordering::Acquire) {
                return;
            }
            let entered = self.entered_notify.notified();
            if self.entered.load(Ordering::Acquire) {
                return;
            }
            entered.await;
        }
    }

    pub(crate) fn release(&self) {
        self.released.store(true, Ordering::Release);
        self.released_notify.notify_waiters();
    }
}

impl ThreadManager {
    #[cfg(test)]
    pub(crate) fn pause_next_startup_before_finalize(&self) -> Arc<ThreadStartupTestHook> {
        let hook = Arc::new(ThreadStartupTestHook::default());
        *self
            .state
            .startup_before_finalize_hook
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = Some(Arc::clone(&hook));
        hook
    }

    #[cfg(test)]
    pub(crate) fn pause_next_startup_before_delivery(&self) -> Arc<ThreadStartupTestHook> {
        let hook = Arc::new(ThreadStartupTestHook::default());
        *self
            .state
            .startup_before_delivery_hook
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = Some(Arc::clone(&hook));
        hook
    }

    #[cfg(test)]
    pub(crate) fn pause_next_startup_cleanup_after_fence(&self) -> Arc<ThreadStartupTestHook> {
        let hook = Arc::new(ThreadStartupTestHook::default());
        *self
            .state
            .startup_cleanup_after_fence_hook
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = Some(Arc::clone(&hook));
        hook
    }
}

impl ThreadManagerState {
    #[cfg(test)]
    pub(crate) fn record_startup_before_delivery_for_tests(
        &self,
        phase: &'static str,
        parent_thread_id: Option<ThreadId>,
        thread_id: Option<ThreadId>,
    ) {
        // Observation must never block or print on the timed startup path.
        let hook = match self.startup_before_delivery_hook.try_lock() {
            Ok(hook) => hook.clone(),
            Err(_) => return,
        };
        if let Some(hook) = hook {
            if let Ok(mut progress) = hook.progress.try_lock()
                && progress.len() < STARTUP_DIAGNOSTIC_CAPACITY
            {
                progress.push((
                    phase,
                    hook.observed_since.elapsed(),
                    parent_thread_id,
                    thread_id,
                ));
            } else {
                hook.dropped_observations
                    .fetch_add(/*val*/ 1, Ordering::Relaxed);
            }
        }
    }

    #[cfg(test)]
    pub(super) async fn pause_startup_before_finalize_for_tests(&self) {
        let hook = self
            .startup_before_finalize_hook
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .take();
        if let Some(hook) = hook {
            hook.pause().await;
        }
    }

    #[cfg(test)]
    pub(super) async fn pause_startup_before_delivery_for_tests(&self) {
        let hook = self
            .startup_before_delivery_hook
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .take();
        if let Some(hook) = hook {
            hook.pause().await;
        }
    }

    #[cfg(test)]
    pub(super) async fn pause_startup_cleanup_after_fence_for_tests(&self) {
        let hook = self
            .startup_cleanup_after_fence_hook
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .take();
        if let Some(hook) = hook {
            hook.pause().await;
        }
    }

}
