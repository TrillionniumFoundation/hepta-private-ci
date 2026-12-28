//! Bounded ownership of explicit previous-receipt helper processes.
//!
//! Reserve storage before spawn. Closing an unconfirmed helper permanently
//! closes that channel and retains the sole Child handle without a waiter
//! thread, a detached task, or a signal sent to an unconfirmed numeric PID.

use std::io;
use std::process::Child;
use std::process::ChildStdout;
use std::process::Command;
use std::process::ExitStatus;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

const MAX_RETAINED_HELPERS: usize = 16;

static CUSTODY: Mutex<Vec<Slot>> = Mutex::new(Vec::new());

enum Slot {
    Vacant,
    Reserved,
    Retained { child: Child, wait_failed: bool },
}

pub(crate) struct RecoveryProcess<'a> {
    table: &'a Mutex<Vec<Slot>>,
    slot: Option<usize>,
    child: Option<Child>,
    closed: Arc<AtomicBool>,
    wait_failed: bool,
}

impl RecoveryProcess<'static> {
    pub(crate) fn reserve(closed: &Arc<AtomicBool>) -> io::Result<Self> {
        Self::from_table(&CUSTODY, closed)
    }
}

impl<'a> RecoveryProcess<'a> {
    fn from_table(table: &'a Mutex<Vec<Slot>>, closed: &Arc<AtomicBool>) -> io::Result<Self> {
        if closed.load(Ordering::Acquire) {
            return Err(io::Error::other(
                "previous-receipt helper custody is closed",
            ));
        }
        let mut slots = table.lock().map_err(|_| {
            closed.store(true, Ordering::Release);
            io::Error::other("previous-receipt helper custody is poisoned")
        })?;
        // try_wait never blocks. Failed wait identity is never signalled or
        // polled again; a later reservation does not reopen its old channel.
        for slot in slots.iter_mut() {
            if let Slot::Retained { child, wait_failed } = slot
                && !*wait_failed
            {
                match child.try_wait() {
                    Ok(Some(_)) => *slot = Slot::Vacant,
                    Ok(None) => {}
                    Err(_) => *wait_failed = true,
                }
            }
        }
        let index = if let Some(index) = slots.iter().position(|slot| matches!(slot, Slot::Vacant))
        {
            slots[index] = Slot::Reserved;
            index
        } else {
            if slots.len() >= MAX_RETAINED_HELPERS {
                return Err(io::Error::other(
                    "previous-receipt helper custody capacity is exhausted",
                ));
            }
            slots.try_reserve(1).map_err(io::Error::other)?;
            let index = slots.len();
            slots.push(Slot::Reserved);
            index
        };
        Ok(Self {
            table,
            slot: Some(index),
            child: None,
            closed: Arc::clone(closed),
            wait_failed: false,
        })
    }

    pub(crate) fn spawn(&mut self, command: &mut Command) -> io::Result<()> {
        if self.slot.is_none() || self.child.is_some() || self.closed.load(Ordering::Acquire) {
            return Err(io::Error::other(
                "previous-receipt helper reservation is unavailable",
            ));
        }
        self.child = Some(command.spawn()?);
        Ok(())
    }

    pub(crate) fn take_stdout(&mut self) -> io::Result<ChildStdout> {
        self.child
            .as_mut()
            .and_then(|child| child.stdout.take())
            .ok_or_else(|| io::Error::other("previous-receipt helper readiness pipe is absent"))
    }

    pub(crate) fn try_wait(&mut self) -> io::Result<Option<ExitStatus>> {
        if self.wait_failed {
            return Err(io::Error::other(
                "previous-receipt helper wait identity is unconfirmed",
            ));
        }
        let result = self
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("previous-receipt helper has not started"))?
            .try_wait();
        if result.is_err() {
            self.wait_failed = true;
            self.closed.store(true, Ordering::Release);
        }
        result
    }

    #[cfg(test)]
    pub(crate) fn terminate_and_reap_for_test(
        &mut self,
        budget: std::time::Duration,
    ) -> io::Result<()> {
        if self.try_wait()?.is_some() {
            return Ok(());
        }
        self.child
            .as_mut()
            .ok_or_else(|| io::Error::other("previous-receipt helper has not started"))?
            .kill()?;
        let end = std::time::Instant::now() + budget;
        loop {
            if self.try_wait()?.is_some() {
                return Ok(());
            }
            if std::time::Instant::now() >= end {
                self.closed.store(true, Ordering::Release);
                return Err(io::Error::new(
                    io::ErrorKind::TimedOut,
                    "helper reap deadline",
                ));
            }
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
    }

    fn finish(&mut self) {
        let Some(index) = self.slot.take() else {
            return;
        };
        let replacement = match self.child.take() {
            None => Slot::Vacant,
            Some(mut child) => {
                drop(child.stdin.take());
                drop(child.stdout.take());
                drop(child.stderr.take());
                let observed = if self.wait_failed {
                    Err(io::Error::other(
                        "previous-receipt helper wait identity is unconfirmed",
                    ))
                } else {
                    child.try_wait()
                };
                match observed {
                    Ok(Some(_)) => Slot::Vacant,
                    pending => {
                        self.closed.store(true, Ordering::Release);
                        match pending {
                            Ok(None) => {
                                // The same unreaped owned child is still waitable.
                                // No process-group or descendant signal is sent.
                                if let Err(error) = child.kill() {
                                    tracing::warn!(%error, "previous-receipt helper termination is unconfirmed");
                                }
                            }
                            Err(_) => self.wait_failed = true,
                            Ok(Some(_)) => unreachable!("reaped child handled above"),
                        }
                        Slot::Retained {
                            child,
                            wait_failed: self.wait_failed,
                        }
                    }
                }
            }
        };
        // Even a poisoned table must keep its already reserved child's custody.
        // Poison is not cleared; future admission fails closed.
        let mut slots = self
            .table
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        slots[index] = replacement;
    }
}

impl Drop for RecoveryProcess<'_> {
    fn drop(&mut self) {
        self.finish();
    }
}

#[cfg(test)]
#[path = "recovery_process_custody_tests.rs"]
mod tests;
