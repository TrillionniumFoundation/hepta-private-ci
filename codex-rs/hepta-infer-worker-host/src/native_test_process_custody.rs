//! Test-process ownership. A failed wait never means the original child exited.
//! Reserve a retained slot before spawn. Early-return cleanup waits off the
//! async thread while that slot still owns every original input.

use std::io;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::sync::Arc;
use std::sync::Mutex;

type SharedChild<R> = Arc<Mutex<OwnedChild<R>>>;
type StopOriginalChild = fn(&mut Child) -> io::Result<()>;

struct OwnedChild<R> {
    child: Option<Child>,
    terminal: Option<ExitStatus>,
    wait_unknown: bool,
    cleanup_started: bool,
    // Drop original inputs after the original Child handle.
    _resources: Box<R>,
}

pub(super) struct ChildCustodyTable<R, const N: usize> {
    slots: Mutex<[Option<SharedChild<R>>; N]>,
}

impl<R, const N: usize> ChildCustodyTable<R, N> {
    pub(super) const fn new() -> Self {
        Self {
            slots: Mutex::new([const { None }; N]),
        }
    }
}

pub(super) struct ChildCustody<R: Send + 'static, const N: usize> {
    table: &'static ChildCustodyTable<R, N>,
    slot: usize,
    state: SharedChild<R>,
    stop: StopOriginalChild,
}

impl<R: Send + 'static, const N: usize> ChildCustody<R, N> {
    pub(super) fn reserve(
        table: &'static ChildCustodyTable<R, N>,
        resources: R,
        stop: StopOriginalChild,
    ) -> io::Result<Self> {
        let state = Arc::new(Mutex::new(OwnedChild {
            child: None,
            terminal: None,
            wait_unknown: false,
            cleanup_started: false,
            _resources: Box::new(resources),
        }));
        let slot = {
            let mut slots = table
                .slots
                .lock()
                .map_err(|_| io::Error::other("test child custody table is poisoned"))?;
            let index = slots
                .iter()
                .position(Option::is_none)
                .ok_or_else(|| io::Error::other("test child retained capacity is exhausted"))?;
            slots[index] = Some(Arc::clone(&state));
            index
        };
        Ok(Self {
            table,
            slot,
            state,
            stop,
        })
    }

    pub(super) fn spawn(&mut self, command: &mut Command) -> io::Result<()> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| io::Error::other("test child state is poisoned"))?;
        if state.child.is_some() || state.wait_unknown || state.cleanup_started {
            return Err(io::Error::other(
                "test child reservation was already consumed",
            ));
        }
        state.child = Some(command.spawn()?);
        Ok(())
    }

    pub(super) fn id(&self) -> io::Result<u32> {
        let state = self
            .state
            .lock()
            .map_err(|_| io::Error::other("test child state is poisoned"))?;
        state
            .child
            .as_ref()
            .map(Child::id)
            .ok_or_else(|| io::Error::other("test child has not started"))
    }

    fn record_observation(
        state: &mut OwnedChild<R>,
        result: io::Result<Option<ExitStatus>>,
    ) -> io::Result<Option<ExitStatus>> {
        match &result {
            Ok(Some(status)) => state.terminal = Some(*status),
            Ok(None) => {}
            Err(_) => state.wait_unknown = true,
        }
        result
    }

    pub(super) fn try_wait(&mut self) -> io::Result<Option<ExitStatus>> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| io::Error::other("test child state is poisoned"))?;
        if let Some(status) = state.terminal {
            return Ok(Some(status));
        }
        if state.wait_unknown || state.cleanup_started {
            return Err(io::Error::other("test child wait identity is unconfirmed"));
        }
        let result = state
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("test child has not started"))?
            .try_wait();
        Self::record_observation(&mut state, result)
    }

    pub(super) fn terminate_and_wait(&mut self) -> io::Result<ExitStatus> {
        if let Some(status) = self.try_wait()? {
            return Ok(status);
        }
        let mut state = self
            .state
            .lock()
            .map_err(|_| io::Error::other("test child state is poisoned"))?;
        state.cleanup_started = true;
        let child = state
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("test child has not started"))?;
        let result = (self.stop)(child).and_then(|()| child.wait()).map(Some);
        Self::record_observation(&mut state, result)?
            .ok_or_else(|| io::Error::other("test child terminal observation is absent"))
    }

    fn release_observed(table: &ChildCustodyTable<R, N>, slot: usize, original: &SharedChild<R>) {
        // The caller proved either no spawn or an actual terminal result.
        // Exact Arc equality keeps a stale guard from removing a later slot.
        let removed = {
            let mut slots = table
                .slots
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            if slots[slot]
                .as_ref()
                .is_some_and(|state| Arc::ptr_eq(state, original))
            {
                slots[slot].take()
            } else {
                None
            }
        };
        drop(removed);
    }

    fn wait_retained(
        table: &'static ChildCustodyTable<R, N>,
        slot: usize,
        original: SharedChild<R>,
    ) {
        let terminal = {
            let Ok(mut state) = original.lock() else {
                return;
            };
            if state.wait_unknown {
                return;
            }
            let Some(child) = state.child.as_mut() else {
                return;
            };
            let result = child.wait().map(Some);
            Self::record_observation(&mut state, result).is_ok()
        };
        if terminal {
            Self::release_observed(table, slot, &original);
        }
    }

    fn finish_with_reaper(
        &mut self,
        start_reaper: impl FnOnce(
            &'static ChildCustodyTable<R, N>,
            usize,
            SharedChild<R>,
        ) -> io::Result<()>,
    ) {
        {
            let Ok(mut state) = self.state.lock() else {
                // Poisoned child state stays retained; no old PID is signalled.
                return;
            };
            if state.child.is_none() || state.terminal.is_some() {
                drop(state);
                Self::release_observed(self.table, self.slot, &self.state);
                return;
            }
            if state.wait_unknown || state.cleanup_started {
                return;
            }
            let result = match state.child.as_mut() {
                Some(child) => child.try_wait(),
                None => return,
            };
            match Self::record_observation(&mut state, result) {
                Ok(Some(_)) => {
                    drop(state);
                    Self::release_observed(self.table, self.slot, &self.state);
                    return;
                }
                Err(_) => return,
                Ok(None) => {}
            }
            state.cleanup_started = true;
            let stopped = match state.child.as_mut() {
                Some(child) => (self.stop)(child),
                None => return,
            };
            if stopped.is_err() {
                state.wait_unknown = true;
                return;
            }
        }
        let table = self.table;
        let slot = self.slot;
        let retained = Arc::clone(&self.state);
        // The thread never owns the only copy: spawn failure leaves the original
        // Child and resources in the fixed table. No allocation is needed to
        // hand the resources to a fallback container after a child has started.
        if start_reaper(table, slot, retained).is_err() {
            let mut state = self
                .state
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            state.wait_unknown = true;
        }
    }
}

impl<R: Send + 'static, const N: usize> Drop for ChildCustody<R, N> {
    fn drop(&mut self) {
        self.finish_with_reaper(|table, slot, retained| {
            std::thread::Builder::new()
                .spawn(move || Self::wait_retained(table, slot, retained))
                .map(|_| ())
        });
    }
}

#[cfg(test)]
#[path = "native_test_process_custody_tests.rs"]
mod tests;
