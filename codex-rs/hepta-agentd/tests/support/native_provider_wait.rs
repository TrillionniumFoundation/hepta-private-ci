//! Controlled cooperative wait and late successful return in the real provider.
use crate::TestResult;
use crate::owners;
use codex_hepta_agentd::AgentdError;
use codex_hepta_learning_ledger::RunStartRecordV1;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::sync::Notify;

#[derive(Clone, Copy)]
pub enum WaitMode {
    Cooperative,
    SuccessfulLateReturn,
}

pub struct ProviderWait {
    mode: WaitMode,
    entered: Notify,
    release: Notify,
    finished: AtomicBool,
    completion: Notify,
    constructed_at_ms: AtomicU64,
    returned_at_ms: AtomicU64,
    record: Mutex<Option<RunStartRecordV1>>,
}

struct FinishOnDrop<'a>(&'a ProviderWait);

impl Drop for FinishOnDrop<'_> {
    fn drop(&mut self) {
        self.0.finished.store(/*val*/ true, Ordering::SeqCst);
        self.0.completion.notify_one();
    }
}

impl ProviderWait {
    pub fn new(mode: WaitMode) -> Self {
        Self {
            mode,
            entered: Notify::new(),
            release: Notify::new(),
            finished: AtomicBool::new(/*v*/ false),
            completion: Notify::new(),
            constructed_at_ms: AtomicU64::new(/*v*/ 0),
            returned_at_ms: AtomicU64::new(/*v*/ 0),
            record: Mutex::new(/*t*/ None),
        }
    }

    pub fn cooperative(&self) -> bool {
        matches!(self.mode, WaitMode::Cooperative)
    }

    fn capture(&self, record: &RunStartRecordV1) -> Result<(), AgentdError> {
        *self
            .record
            .lock()
            .map_err(|_| AgentdError::Protocol("fixture wait record lock".into()))? =
            Some(record.clone());
        self.entered.notify_one();
        Ok(())
    }

    pub async fn suspend(&self, record: &RunStartRecordV1) -> Result<(), AgentdError> {
        let _finished = FinishOnDrop(self);
        self.capture(record)?;
        self.release.notified().await;
        // Cleanup returns no invocation and performs no owner computation or append.
        Err(AgentdError::Protocol(
            "fixture.provider.released_without_invocation".into(),
        ))
    }

    pub fn return_after_expiry(&self, record: &RunStartRecordV1) -> Result<(), AgentdError> {
        let _finished = FinishOnDrop(self);
        let now = owners::now_ms().map_err(|error| AgentdError::Protocol(error.to_string()))?;
        self.constructed_at_ms.store(now, Ordering::SeqCst);
        self.capture(record)?;
        let until = record
            .authentication
            .expires_at_ms
            .min(record.admission.deadline_unix_micros.div_ceil(1_000));
        // Deliberately do not yield: timeout_at cannot preempt a ready result
        // in this poll. The actual ingress must recheck the original clock.
        std::thread::sleep(Duration::from_millis(until.saturating_sub(now) + 5));
        let returned =
            owners::now_ms().map_err(|error| AgentdError::Protocol(error.to_string()))?;
        self.returned_at_ms.store(returned, Ordering::SeqCst);
        Ok(())
    }

    pub fn returned_times(&self) -> (u64, u64) {
        (
            self.constructed_at_ms.load(Ordering::SeqCst),
            self.returned_at_ms.load(Ordering::SeqCst),
        )
    }

    pub async fn entered(&self) -> TestResult<RunStartRecordV1> {
        self.entered.notified().await;
        self.record
            .lock()
            .map_err(|_| "fixture wait record lock")?
            .clone()
            .ok_or_else(|| "provider did not retain the actual RunStart".into())
    }

    pub fn finished(&self) -> bool {
        self.finished.load(Ordering::SeqCst)
    }

    // One waiter. notify_one retains its permit across the check/await gap.
    pub async fn wait_finished(&self) {
        if !self.finished() {
            self.completion.notified().await;
        }
    }

    pub fn release_for_cleanup(&self) {
        self.release.notify_one();
    }
}
