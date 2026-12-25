//! Deterministic scheduling around the real native fit in lifecycle tests.
//! This module exists only under cfg(test). It neither replaces the fit nor
//! supplies a receipt: owner authorization and the original native code run.

use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use tokio::sync::Notify;

use super::AgentdTerminalLearningOwnerV1;
use super::JobResult;

struct GateState {
    entered: AtomicBool,
    entering: Notify,
    released: Mutex<bool>,
    release: Condvar,
    result: Mutex<Option<JobResult>>,
    completing: Notify,
}

#[derive(Clone)]
pub(super) struct NativeFitPause(Arc<GateState>);

pub(crate) struct NativeFitGate(Arc<GateState>);

impl NativeFitGate {
    pub(crate) fn install(owner: &mut AgentdTerminalLearningOwnerV1) -> Self {
        let state = Arc::new(GateState {
            entered: AtomicBool::new(false),
            entering: Notify::new(),
            released: Mutex::new(false),
            release: Condvar::new(),
            result: Mutex::new(None),
            completing: Notify::new(),
        });
        owner.native_pause = Some(NativeFitPause(Arc::clone(&state)));
        Self(state)
    }

    pub(crate) async fn entered(&self) {
        loop {
            let entering = self.0.entering.notified();
            if self.0.entered.load(Ordering::SeqCst) {
                return;
            }
            entering.await;
        }
    }

    pub(crate) fn release(&self) {
        *self.0.released.lock().unwrap() = true;
        self.0.release.notify_all();
    }

    pub(crate) async fn completed(&self) -> JobResult {
        loop {
            let completing = self.0.completing.notified();
            let result = { self.0.result.lock().unwrap().clone() };
            if let Some(result) = result {
                return result;
            }
            completing.await;
        }
    }
}

impl Drop for NativeFitGate {
    fn drop(&mut self) {
        // A failed assertion must not leave a blocking worker parked forever.
        self.release();
    }
}

impl NativeFitPause {
    pub(super) fn wait_before_fit(&self) {
        self.0.entered.store(true, Ordering::SeqCst);
        self.0.entering.notify_one();
        let mut released = self.0.released.lock().unwrap();
        while !*released {
            released = self.0.release.wait(released).unwrap();
        }
    }

    pub(super) fn record_completion(&self, result: &JobResult) {
        *self.0.result.lock().unwrap() = Some(result.clone());
        self.0.completing.notify_one();
    }
}
