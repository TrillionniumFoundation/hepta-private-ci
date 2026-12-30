//! Keep the original child and its inputs until a real terminal observation.
//! A wait failure closes the originating process instance; it never releases
//! the original writer, FinalUse owner, capacity, or scratch as if exit occurred.

use std::fs;
use std::fs::File;
use std::io;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::EnteredUseToken;
use tokio::sync::OwnedSemaphorePermit;

static CUSTODY: Mutex<Vec<Slot>> = Mutex::new(Vec::new());

enum Slot {
    Vacant,
    Reserved,
    Retained {
        child: Child,
        wait_failed: bool,
        _resources: Box<MemoryProcessResources>,
    },
}

pub(crate) struct MemoryProcessScratch(pub(crate) PathBuf);

impl Drop for MemoryProcessScratch {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

// Field order matters: actual inputs retire before the original locked File.
pub(crate) struct MemoryProcessResources {
    pub(crate) _scratch: MemoryProcessScratch,
    pub(crate) _permit: Option<OwnedSemaphorePermit>,
    pub(crate) _entered: Option<EnteredUseToken>,
    pub(crate) _writer: Option<Arc<File>>,
}

enum ProcessState {
    Reserved(Box<MemoryProcessResources>),
    Running {
        child: Child,
        wait_failed: bool,
        terminal: Option<ExitStatus>,
        resources: Box<MemoryProcessResources>,
    },
    Empty,
}

pub(crate) struct MemoryProcessCustody<'a> {
    table: &'a Mutex<Vec<Slot>>,
    slot: Option<usize>,
    closed: Arc<AtomicBool>,
    state: ProcessState,
}

impl MemoryProcessCustody<'static> {
    pub(crate) fn reserve(
        closed: &Arc<AtomicBool>,
        resources: MemoryProcessResources,
    ) -> Result<Self, String> {
        Self::from_table(&CUSTODY, closed, resources)
    }
}

impl<'a> MemoryProcessCustody<'a> {
    fn from_table(
        table: &'a Mutex<Vec<Slot>>,
        closed: &Arc<AtomicBool>,
        resources: MemoryProcessResources,
    ) -> Result<Self, String> {
        if closed.load(Ordering::Acquire) {
            return Err("memory process custody is closed".into());
        }
        let resources = Box::new(resources);
        let mut reaped = Vec::new();
        let reservation: Result<usize, String> = (|| {
            let mut slots = table.lock().map_err(|_| {
                closed.store(true, Ordering::Release);
                "memory process custody is poisoned".to_owned()
            })?;
            reaped
                .try_reserve(slots.len())
                .map_err(|error| error.to_string())?;
            for slot in slots.iter_mut() {
                if let Slot::Retained {
                    child, wait_failed, ..
                } = slot
                    && !*wait_failed
                {
                    match child.try_wait() {
                        Ok(Some(_)) => {
                            reaped.push(std::mem::replace(slot, Slot::Vacant));
                        }
                        Ok(None) => {}
                        Err(_) => *wait_failed = true,
                    }
                }
            }
            if let Some(index) = slots.iter().position(|slot| matches!(slot, Slot::Vacant)) {
                slots[index] = Slot::Reserved;
                Ok(index)
            } else {
                slots
                    .try_reserve(/*additional*/ 1)
                    .map_err(|error| error.to_string())?;
                let index = slots.len();
                slots.push(Slot::Reserved);
                Ok(index)
            }
        })();
        // File and scratch destructors never run while the custody mutex is held.
        drop(reaped);
        let index = reservation?;
        Ok(Self {
            table,
            slot: Some(index),
            closed: Arc::clone(closed),
            state: ProcessState::Reserved(resources),
        })
    }

    pub(crate) fn spawn(&mut self, command: &mut Command) -> Result<(), String> {
        if self.slot.is_none() || self.closed.load(Ordering::Acquire) {
            return Err("memory process reservation is unavailable".into());
        }
        match std::mem::replace(&mut self.state, ProcessState::Empty) {
            ProcessState::Reserved(resources) => match command.spawn() {
                Ok(child) => {
                    // Actual reserved storage and every input precede spawn.
                    self.state = ProcessState::Running {
                        child,
                        wait_failed: false,
                        terminal: None,
                        resources,
                    };
                    Ok(())
                }
                Err(error) => {
                    self.state = ProcessState::Reserved(resources);
                    Err(error.to_string())
                }
            },
            existing => {
                self.state = existing;
                Err("memory process reservation was already consumed".into())
            }
        }
    }

    fn observe(
        &mut self,
        result: io::Result<Option<ExitStatus>>,
    ) -> io::Result<Option<ExitStatus>> {
        if let ProcessState::Running {
            wait_failed,
            terminal,
            ..
        } = &mut self.state
        {
            match &result {
                Ok(Some(status)) => *terminal = Some(*status),
                Ok(None) => {}
                Err(_) => {
                    *wait_failed = true;
                    self.closed.store(true, Ordering::Release);
                }
            }
        }
        result
    }

    pub(crate) fn try_wait(&mut self) -> io::Result<Option<ExitStatus>> {
        let result = match &mut self.state {
            ProcessState::Running {
                terminal: Some(status),
                ..
            } => return Ok(Some(*status)),
            ProcessState::Running {
                wait_failed: true, ..
            } => {
                return Err(io::Error::other(
                    "memory child wait identity is unconfirmed",
                ));
            }
            ProcessState::Running { child, .. } => child.try_wait(),
            ProcessState::Reserved(_) | ProcessState::Empty => {
                return Err(io::Error::other("memory child has not started"));
            }
        };
        self.observe(result)
    }

    pub(crate) fn terminate_and_wait(&mut self) -> io::Result<ExitStatus> {
        if let Some(status) = self.try_wait()? {
            return Ok(status);
        }
        let result = match &mut self.state {
            ProcessState::Running { child, .. } => {
                // Only this original, still waitable child may be signalled.
                // Failed wait identity never authorizes a signal to its old PID.
                child.kill()?;
                child.wait().map(Some)
            }
            ProcessState::Reserved(_) | ProcessState::Empty => {
                return Err(io::Error::other("memory child has not started"));
            }
        };
        self.observe(result)?
            .ok_or_else(|| io::Error::other("memory child terminal observation is absent"))
    }

    fn finish(&mut self) {
        let Some(index) = self.slot.take() else {
            return;
        };
        if matches!(&self.state, ProcessState::Running { .. }) {
            let _ = self.terminate_and_wait();
        }
        let replacement = match std::mem::replace(&mut self.state, ProcessState::Empty) {
            ProcessState::Running {
                child,
                wait_failed,
                terminal: None,
                resources,
            } => {
                self.closed.store(true, Ordering::Release);
                Slot::Retained {
                    child,
                    wait_failed,
                    _resources: resources,
                }
            }
            ProcessState::Running {
                terminal: Some(_), ..
            }
            | ProcessState::Reserved(_)
            | ProcessState::Empty => Slot::Vacant,
        };
        // Poison never permits an already-started child to lose its storage.
        // Future admission still fails closed; no poison is cleared here.
        let mut slots = self
            .table
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        slots[index] = replacement;
    }
}

impl Drop for MemoryProcessCustody<'_> {
    fn drop(&mut self) {
        self.finish();
    }
}

#[cfg(all(test, unix))]
#[path = "memory_process_custody_tests.rs"]
mod tests;
