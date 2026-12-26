//! Retain the original HCSN RPC Child and both exchange files until actual exit.
//! A wait failure closes this supervisor instance. It never authorizes another
//! signal to the old PID, removal of the files, or a successful effect result.

use std::io;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use super::ExchangeFiles;

static CUSTODY: Mutex<Vec<Slot>> = Mutex::new(Vec::new());

enum Slot {
    Vacant,
    Reserved,
    Retained {
        child: Child,
        wait_failed: bool,
        _resources: Box<ExchangeFiles>,
    },
}

enum ProcessState {
    Reserved(Box<ExchangeFiles>),
    Running {
        child: Child,
        wait_failed: bool,
        terminal: Option<ExitStatus>,
        kill_attempted: bool,
        resources: Box<ExchangeFiles>,
    },
    Empty,
}

pub(super) struct HcsnRpcCustody<'a> {
    table: &'a Mutex<Vec<Slot>>,
    slot: Option<usize>,
    closed: Arc<AtomicBool>,
    state: ProcessState,
}

impl HcsnRpcCustody<'static> {
    pub(super) fn reserve(
        closed: &Arc<AtomicBool>,
        resources: ExchangeFiles,
    ) -> Result<Self, String> {
        Self::from_table(&CUSTODY, closed, resources)
    }
}

impl<'a> HcsnRpcCustody<'a> {
    fn from_table(
        table: &'a Mutex<Vec<Slot>>,
        closed: &Arc<AtomicBool>,
        resources: ExchangeFiles,
    ) -> Result<Self, String> {
        if closed.load(Ordering::Acquire) {
            return Err("HCSN RPC custody is closed".into());
        }
        let resources = Box::new(resources);
        let mut reaped = Vec::new();
        let reservation: Result<usize, String> = (|| {
            let mut slots = table.lock().map_err(|_| {
                closed.store(true, Ordering::Release);
                "HCSN RPC custody is poisoned".to_owned()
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
        // Exchange file destructors never run while the custody mutex is held.
        drop(reaped);
        let index = reservation?;
        Ok(Self {
            table,
            slot: Some(index),
            closed: Arc::clone(closed),
            state: ProcessState::Reserved(resources),
        })
    }

    pub(super) fn output(&mut self) -> io::Result<&mut std::fs::File> {
        let resources = match &mut self.state {
            ProcessState::Reserved(resources) | ProcessState::Running { resources, .. } => {
                resources
            }
            ProcessState::Empty => {
                return Err(io::Error::other("HCSN RPC resources are unavailable"));
            }
        };
        resources
            .output
            .as_mut()
            .ok_or_else(|| io::Error::other("HCSN RPC output is unavailable"))
    }

    pub(super) fn spawn(&mut self, command: &mut Command) -> Result<(), String> {
        if self.slot.is_none() || self.closed.load(Ordering::Acquire) {
            return Err("HCSN RPC reservation is unavailable".into());
        }
        match std::mem::replace(&mut self.state, ProcessState::Empty) {
            ProcessState::Reserved(resources) => match command.spawn() {
                Ok(child) => {
                    // Actual reserved storage and every input precede spawn.
                    self.state = ProcessState::Running {
                        child,
                        wait_failed: false,
                        terminal: None,
                        kill_attempted: false,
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
                Err("HCSN RPC reservation was already consumed".into())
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

    pub(super) fn try_wait(&mut self) -> io::Result<Option<ExitStatus>> {
        let result = match &mut self.state {
            ProcessState::Running {
                terminal: Some(status),
                ..
            } => return Ok(Some(*status)),
            ProcessState::Running {
                wait_failed: true, ..
            } => {
                return Err(io::Error::other(
                    "HCSN RPC child wait identity is unconfirmed",
                ));
            }
            ProcessState::Running { child, .. } => child.try_wait(),
            ProcessState::Reserved(_) | ProcessState::Empty => {
                return Err(io::Error::other("HCSN RPC child has not started"));
            }
        };
        self.observe(result)
    }

    pub(super) fn terminate_and_wait(&mut self) -> io::Result<ExitStatus> {
        if let Some(status) = self.try_wait()? {
            return Ok(status);
        }
        let result = match &mut self.state {
            ProcessState::Running {
                child,
                kill_attempted,
                ..
            } => {
                // Only this original, still waitable child may be signalled.
                // Failed wait identity never authorizes a signal to its old PID.
                // Drop must not retry an uncertain cancellation either.
                if *kill_attempted {
                    return Err(io::Error::other("HCSN RPC cancellation already attempted"));
                }
                *kill_attempted = true;
                child.kill()?;
                child.wait().map(Some)
            }
            ProcessState::Reserved(_) | ProcessState::Empty => {
                return Err(io::Error::other("HCSN RPC child has not started"));
            }
        };
        self.observe(result)?
            .ok_or_else(|| io::Error::other("HCSN RPC child terminal observation is absent"))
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
                ..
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

impl Drop for HcsnRpcCustody<'_> {
    fn drop(&mut self) {
        self.finish();
    }
}

#[cfg(all(test, unix))]
#[path = "hcsn_supervisor_custody_tests.rs"]
mod tests;
