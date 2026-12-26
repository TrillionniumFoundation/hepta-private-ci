//! Bounded custody of the original Child and its already-held resources.
//! A failed wait is not an exit and never permits signalling a reused PID.

use std::io;
use std::process::Child;
use std::process::ChildStderr;
use std::process::ChildStdin;
use std::process::ChildStdout;
use std::process::Command;
use std::process::ExitStatus;
use std::sync::Arc;
use std::sync::Mutex;

type SharedChild = Arc<Mutex<OriginalChild>>;

struct OriginalChild {
    child: Option<Child>,
    terminal: Option<ExitStatus>,
    wait_unknown: bool,
    stop_requested: bool,
    reaper_started: bool,
    // Field order drops the original Child before its actual owner/resources.
    _resources: Arc<dyn Send + Sync>,
}

pub(super) struct ChildCustodyTable<const N: usize> {
    slots: Mutex<[Option<SharedChild>; N]>,
}

impl<const N: usize> ChildCustodyTable<N> {
    pub(super) const fn new() -> Self {
        Self {
            slots: Mutex::new([const { None }; N]),
        }
    }
}

pub(super) struct ChildCustody<const N: usize> {
    table: &'static ChildCustodyTable<N>,
    slot: usize,
    state: SharedChild,
}

impl<const N: usize> ChildCustody<N> {
    pub(super) fn reserve(
        table: &'static ChildCustodyTable<N>,
        resources: Arc<dyn Send + Sync>,
    ) -> io::Result<Self> {
        let state = Arc::new(Mutex::new(OriginalChild {
            child: None,
            terminal: None,
            wait_unknown: false,
            stop_requested: false,
            reaper_started: false,
            _resources: resources,
        }));
        let slot = {
            let mut slots = table
                .slots
                .lock()
                .map_err(|_| io::Error::other("V13 child custody table is poisoned"))?;
            let slot = slots.iter().position(Option::is_none).ok_or_else(|| {
                io::Error::new(
                    io::ErrorKind::WouldBlock,
                    "V13 retained child capacity exhausted",
                )
            })?;
            slots[slot] = Some(Arc::clone(&state));
            slot
        };
        Ok(Self { table, slot, state })
    }

    pub(super) fn spawn(&mut self, command: &mut Command) -> io::Result<()> {
        let mut state = self.state.lock().map_err(|_| poisoned())?;
        if state.child.is_some()
            || state.wait_unknown
            || state.stop_requested
            || state.reaper_started
        {
            return Err(io::Error::other("V13 child reservation already consumed"));
        }
        state.child = Some(command.spawn()?);
        Ok(())
    }

    pub(super) fn take_pipes(&mut self) -> io::Result<(ChildStdin, ChildStdout, ChildStderr)> {
        let mut state = self.state.lock().map_err(|_| poisoned())?;
        let child = state.child.as_mut().ok_or_else(not_started)?;
        Ok((
            child
                .stdin
                .take()
                .ok_or_else(|| io::Error::other("V13 child stdin absent"))?,
            child
                .stdout
                .take()
                .ok_or_else(|| io::Error::other("V13 child stdout absent"))?,
            child
                .stderr
                .take()
                .ok_or_else(|| io::Error::other("V13 child stderr absent"))?,
        ))
    }

    fn observe(
        state: &mut OriginalChild,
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
        let mut state = self.state.lock().map_err(|_| poisoned())?;
        if let Some(status) = state.terminal {
            return Ok(Some(status));
        }
        if state.wait_unknown || state.reaper_started {
            return Err(unconfirmed());
        }
        let result = state.child.as_mut().ok_or_else(not_started)?.try_wait();
        Self::observe(&mut state, result)
    }

    pub(super) fn request_stop(&mut self) -> io::Result<()> {
        self.stop_original(Child::kill)
    }

    fn stop_original(&mut self, stop: fn(&mut Child) -> io::Result<()>) -> io::Result<()> {
        let mut state = self.state.lock().map_err(|_| poisoned())?;
        if state.terminal.is_some() {
            return Ok(());
        }
        if state.wait_unknown || state.reaper_started {
            return Err(unconfirmed());
        }
        if state.stop_requested {
            return Ok(());
        }
        let result = state.child.as_mut().ok_or_else(not_started)?.try_wait();
        if Self::observe(&mut state, result)?.is_some() {
            return Ok(());
        }
        state.stop_requested = true;
        let result = stop(state.child.as_mut().ok_or_else(not_started)?);
        if result.is_err() {
            state.wait_unknown = true;
        }
        result
    }

    fn release_observed(table: &ChildCustodyTable<N>, slot: usize, original: &SharedChild) {
        // Only callers holding actual terminal evidence (or no spawn) reach
        // here. A stale cleanup can never remove a replacement's slot.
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

    fn wait_retained(table: &'static ChildCustodyTable<N>, slot: usize, original: SharedChild) {
        let exited = {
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
            matches!(Self::observe(&mut state, result), Ok(Some(_)))
        };
        if exited {
            Self::release_observed(table, slot, &original);
        }
    }

    fn finish_with_reaper(
        &mut self,
        start: impl FnOnce(&'static ChildCustodyTable<N>, usize, SharedChild) -> io::Result<()>,
    ) {
        {
            let Ok(mut state) = self.state.lock() else {
                return;
            };
            if state.child.is_none() || state.terminal.is_some() {
                drop(state);
                Self::release_observed(self.table, self.slot, &self.state);
                return;
            }
            if state.wait_unknown || state.reaper_started {
                return;
            }
            let result = match state.child.as_mut() {
                Some(child) => child.try_wait(),
                None => return,
            };
            match Self::observe(&mut state, result) {
                Ok(Some(_)) => {
                    drop(state);
                    Self::release_observed(self.table, self.slot, &self.state);
                    return;
                }
                Err(_) => return,
                Ok(None) => {}
            }
            if !state.stop_requested {
                state.stop_requested = true;
                let stopped = match state.child.as_mut() {
                    Some(child) => child.kill(),
                    None => return,
                };
                if stopped.is_err() {
                    state.wait_unknown = true;
                    return;
                }
            }
            state.reaper_started = true;
        }
        // The fixed table already holds the original child and resources. The
        // reaper closure is never their only owner, even if spawn fails.
        if start(self.table, self.slot, Arc::clone(&self.state)).is_err() {
            let mut state = self
                .state
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            state.wait_unknown = true;
        }
    }
}

impl<const N: usize> Drop for ChildCustody<N> {
    fn drop(&mut self) {
        self.finish_with_reaper(|table, slot, retained| {
            std::thread::Builder::new()
                .name("v13-proposal-reaper".into())
                .spawn(move || Self::wait_retained(table, slot, retained))
                .map(|_| ())
        });
    }
}

fn poisoned() -> io::Error {
    io::Error::other("V13 child custody state is poisoned")
}
fn unconfirmed() -> io::Error {
    io::Error::other("V13 child exit is unconfirmed")
}
fn not_started() -> io::Error {
    io::Error::other("V13 child has not started")
}

#[cfg(test)]
impl<const N: usize> ChildCustody<N> {
    pub(super) fn record_wait_failure_for_test(&mut self) -> io::Result<()> {
        let mut state = self.state.lock().map_err(|_| poisoned())?;
        Self::observe(
            &mut state,
            Err(io::Error::other("injected native wait failure")),
        )
        .map(|_| ())
    }

    pub(super) fn stop_failure_for_test(&mut self) -> io::Result<()> {
        self.stop_original(|_| Err(io::Error::other("injected native kill failure")))
    }

    pub(super) fn reaper_failure_for_test(&mut self) {
        self.finish_with_reaper(|_, _, _| Err(io::Error::other("injected thread spawn failure")));
    }

    pub(super) fn poison_state_for_test(&self) {
        let original = Arc::clone(&self.state);
        let _ = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let Ok(_guard) = original.lock() else {
                panic!("child state was already poisoned before the fixture injection");
            };
            panic!("injected child state poison");
        }));
    }
}

#[cfg(test)]
impl<const N: usize> ChildCustodyTable<N> {
    pub(super) fn poison_table_for_test(&self) {
        let _ = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let Ok(_guard) = self.slots.lock() else {
                panic!("custody table was already poisoned before the fixture injection");
            };
            panic!("injected custody table poison");
        }));
    }

    // Deterministic fixture teardown only: after the child has been released by
    // its original stdin, reap that same Child and require a real exit. This is
    // deliberately unavailable to production's permanently fenced wait path.
    pub(super) fn reap_fixture_for_test(&'static self) -> io::Result<()> {
        let originals: Vec<_> = self
            .slots
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .iter()
            .enumerate()
            .filter_map(|(slot, state)| state.clone().map(|state| (slot, state)))
            .collect();
        for (slot, original) in originals {
            {
                let mut state = original
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                if let Some(child) = state.child.as_mut() {
                    let terminal = child.wait()?;
                    state.terminal = Some(terminal);
                }
            }
            ChildCustody::<N>::release_observed(self, slot, &original);
        }
        Ok(())
    }
}
