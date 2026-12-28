//! Same-parent Darwin recovery keeps the original exclusive Child wait owner.
//! PID-only adoption never creates an owned-child lease. Active/parked children
//! count against a process-wide bound reserved before the spawn side effect.

use std::io;
use std::process::Child;
use std::process::ChildStderr;
use std::process::ChildStdout;
use std::process::Command;
use std::process::ExitStatus;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::MutexGuard;
use std::sync::OnceLock;
use std::sync::TryLockError;

use super::HealthProbeIdentity;
use crate::ProcessDriverError;

const CHILD_CAPACITY: usize = 4_096;
static CHILDREN: OnceLock<Arc<Pool>> = OnceLock::new();

#[derive(Clone, Copy, Eq, PartialEq)]
enum Phase {
    Vacant,
    Reserved,
    Owned,
    Parked,
    PendingAdoption,
    Quarantined,
}

struct Entry {
    epoch: u64,
    phase: Phase,
    identity: Option<HealthProbeIdentity>,
    child: Option<Child>,
    reaped: bool,
}

struct Pool {
    slots: Vec<Mutex<Entry>>,
}

struct Ticket {
    pool: Arc<Pool>,
    index: usize,
    epoch: u64,
}

pub(super) struct Reservation {
    ticket: Ticket,
    armed: bool,
}

/// Pins a parked Child during fallible verification; grants no process control.
pub(super) struct PendingAdoption {
    ticket: Ticket,
    armed: bool,
}

/// Unique control lease; the actual Child stays in the preallocated slot.
pub(super) struct OwnedChild {
    ticket: Ticket,
    pid: u32,
}

pub(super) fn reserve(identity: HealthProbeIdentity) -> io::Result<Reservation> {
    CHILDREN
        .get_or_init(|| Pool::new(CHILD_CAPACITY))
        .reserve(identity)
}

pub(super) fn prepare(identity: &HealthProbeIdentity) -> io::Result<Option<PendingAdoption>> {
    CHILDREN
        .get_or_init(|| Pool::new(CHILD_CAPACITY))
        .prepare(identity)
}

impl Pool {
    fn new(capacity: usize) -> Arc<Self> {
        Arc::new(Self {
            slots: (0..capacity)
                .map(|_| {
                    Mutex::new(Entry {
                        epoch: 0,
                        phase: Phase::Vacant,
                        identity: None,
                        child: None,
                        reaped: false,
                    })
                })
                .collect(),
        })
    }

    fn reserve(self: &Arc<Self>, identity: HealthProbeIdentity) -> io::Result<Reservation> {
        // Prefer a free slot. Only reclaim parked entries when admission needs
        // capacity; active or verification-pinned children are never reaped here.
        for reclaim in [false, true] {
            for (index, mutex) in self.slots.iter().enumerate() {
                let mut entry = match mutex.try_lock() {
                    Ok(entry) => entry,
                    Err(TryLockError::WouldBlock) => continue,
                    Err(TryLockError::Poisoned(_)) => {
                        return Err(io::Error::other("owned-child slot is poisoned"));
                    }
                };
                if reclaim && entry.phase == Phase::Parked {
                    match entry.child.as_mut().map(Child::try_wait).transpose() {
                        Ok(Some(Some(_))) => {
                            entry.child = None;
                            entry.identity = None;
                            entry.phase = Phase::Vacant;
                        }
                        Ok(Some(None)) => {}
                        Ok(None) => {
                            entry.phase = Phase::Quarantined;
                        }
                        Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                        Err(_) => {
                            // Preserve ownership after an unexpected wait error;
                            // do not turn that error into a reusable PID slot.
                            entry.phase = Phase::Quarantined;
                        }
                    }
                }
                if entry.phase == Phase::Vacant {
                    let epoch = entry
                        .epoch
                        .checked_add(1)
                        .ok_or_else(|| io::Error::other("owned-child lease epoch exhausted"))?;
                    entry.epoch = epoch;
                    entry.identity = Some(identity);
                    entry.reaped = false;
                    entry.phase = Phase::Reserved;
                    return Ok(Reservation {
                        ticket: Ticket {
                            pool: Arc::clone(self),
                            index,
                            epoch,
                        },
                        armed: true,
                    });
                }
            }
        }
        Err(io::Error::new(
            io::ErrorKind::WouldBlock,
            "macOS owned-child capacity exhausted before spawn",
        ))
    }

    fn prepare(
        self: &Arc<Self>,
        identity: &HealthProbeIdentity,
    ) -> io::Result<Option<PendingAdoption>> {
        let mut unresolved_busy_slot = false;
        for (index, mutex) in self.slots.iter().enumerate() {
            let mut entry = match mutex.try_lock() {
                Ok(entry) => entry,
                Err(TryLockError::WouldBlock) => {
                    unresolved_busy_slot = true;
                    continue;
                }
                Err(TryLockError::Poisoned(_)) => {
                    return Err(io::Error::other("owned-child slot is poisoned"));
                }
            };
            if entry.reaped {
                continue;
            }
            let Some(stored) = entry.identity.as_ref() else {
                continue;
            };
            if stored.process_id() != identity.process_id() {
                continue;
            }
            if stored != identity {
                return Err(io::Error::new(
                    io::ErrorKind::PermissionDenied,
                    "retained child identity does not match the adoption binding",
                ));
            }
            if entry.phase != Phase::Parked {
                return Err(io::Error::new(
                    io::ErrorKind::WouldBlock,
                    "retained child already has an owner or is quarantined",
                ));
            }
            let epoch = entry
                .epoch
                .checked_add(1)
                .ok_or_else(|| io::Error::other("owned-child lease epoch exhausted"))?;
            entry.epoch = epoch;
            entry.phase = Phase::PendingAdoption;
            return Ok(Some(PendingAdoption {
                ticket: Ticket {
                    pool: Arc::clone(self),
                    index,
                    epoch,
                },
                armed: true,
            }));
        }
        if unresolved_busy_slot {
            Err(io::Error::new(
                io::ErrorKind::WouldBlock,
                "a busy owned-child slot prevents proving ownership absence",
            ))
        } else {
            Ok(None)
        }
    }
}

impl Ticket {
    fn lock(&self, phase: Phase) -> io::Result<MutexGuard<'_, Entry>> {
        let entry = self.pool.slots[self.index]
            .lock()
            .map_err(|_| io::Error::other("owned-child slot is poisoned"))?;
        if entry.epoch != self.epoch || entry.phase != phase {
            return Err(io::Error::other("owned-child lease is no longer current"));
        }
        Ok(entry)
    }

    fn release(&self, phase: Phase) {
        // Drop only changes already allocated state. Even a poisoned mutex
        // keeps the actual Child in place; new claims remain fail-closed.
        let mut entry = self.pool.slots[self.index]
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if entry.epoch == self.epoch && entry.phase == phase {
            entry.phase = match phase {
                Phase::Reserved => {
                    entry.identity = None;
                    Phase::Vacant
                }
                Phase::Owned if entry.reaped => {
                    entry.child = None;
                    entry.identity = None;
                    Phase::Vacant
                }
                Phase::Owned | Phase::PendingAdoption => Phase::Parked,
                Phase::Vacant | Phase::Parked | Phase::Quarantined => phase,
            };
        }
    }

    fn successor(&self) -> Self {
        Self {
            pool: Arc::clone(&self.pool),
            index: self.index,
            epoch: self.epoch,
        }
    }
}

impl Reservation {
    pub(super) fn spawn(mut self, command: &mut Command) -> io::Result<OwnedChild> {
        let pid = {
            let mut entry = self.ticket.lock(Phase::Reserved)?;
            let identity = entry
                .identity
                .as_mut()
                .ok_or_else(|| io::Error::other("reserved child identity is absent"))?;
            // All fallible slot checks precede the process side effect. From
            // successful spawn until installation, no further operation fails.
            let child = command.spawn()?;
            let pid = child.id();
            identity.set_process_id(pid);
            entry.child = Some(child);
            entry.phase = Phase::Owned;
            pid
        };
        self.armed = false;
        Ok(OwnedChild {
            ticket: self.ticket.successor(),
            pid,
        })
    }
}

impl Drop for Reservation {
    fn drop(&mut self) {
        if self.armed {
            self.ticket.release(Phase::Reserved);
        }
    }
}

impl PendingAdoption {
    pub(super) fn claim(mut self) -> io::Result<OwnedChild> {
        let pid = {
            let mut entry = self.ticket.lock(Phase::PendingAdoption)?;
            let pid = entry
                .child
                .as_ref()
                .ok_or_else(|| io::Error::other("retained Child is absent"))?
                .id();
            entry.phase = Phase::Owned;
            pid
        };
        self.armed = false;
        Ok(OwnedChild {
            ticket: self.ticket.successor(),
            pid,
        })
    }
}

impl Drop for PendingAdoption {
    fn drop(&mut self) {
        if self.armed {
            self.ticket.release(Phase::PendingAdoption);
        }
    }
}

impl OwnedChild {
    pub(super) fn id(&self) -> u32 {
        self.pid
    }

    fn with_child<T>(&mut self, action: impl FnOnce(&mut Child) -> io::Result<T>) -> io::Result<T> {
        let mut entry = self.ticket.lock(Phase::Owned)?;
        let child = entry
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("owned Child is absent"))?;
        action(child)
    }

    pub(super) fn try_wait(&mut self) -> io::Result<Option<ExitStatus>> {
        let mut entry = self.ticket.lock(Phase::Owned)?;
        let status = entry
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("owned Child is absent"))?
            .try_wait()?;
        entry.reaped |= status.is_some();
        Ok(status)
    }

    pub(super) fn kill(&mut self) -> io::Result<()> {
        if self.try_wait()?.is_some() {
            return Ok(());
        }
        self.with_child(Child::kill)
    }

    pub(super) fn take_stdout(&mut self) -> io::Result<Option<ChildStdout>> {
        self.with_child(|child| Ok(child.stdout.take()))
    }

    pub(super) fn take_stderr(&mut self) -> io::Result<Option<ChildStderr>> {
        self.with_child(|child| Ok(child.stderr.take()))
    }

    pub(super) fn signal(&mut self, signal: i32) -> Result<(), ProcessDriverError> {
        let mut entry = self.ticket.lock(Phase::Owned)?;
        let child = entry
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("owned Child is absent"))?;
        if child.try_wait()?.is_some() {
            entry.reaped = true;
            return Ok(());
        }
        // Same exclusive Child wait-owner contract as the original Child arm.
        // The slot lock prevents any handoff/cleanup while this owner controls it.
        super::send_signal(child.id(), signal)
    }
}

impl Drop for OwnedChild {
    fn drop(&mut self) {
        self.ticket.release(Phase::Owned);
    }
}

impl HealthProbeIdentity {
    fn process_id(&self) -> u32 {
        match self {
            Self::Agentd(identity) => identity.process_id,
            Self::Matrixd(identity) => identity.process_id,
        }
    }

    fn set_process_id(&mut self, pid: u32) {
        match self {
            Self::Agentd(identity) => identity.process_id = pid,
            Self::Matrixd(identity) => identity.process_id = pid,
        }
    }
}

#[cfg(test)]
#[path = "unix_child_handoff_macos_tests.rs"]
mod tests;
