//! Keep an exact precreated pidfd when handoff or terminal observation is unknown.
//!
//! A slot is reserved before the bound child can enter a handoff. Drop neither
//! signals nor waits: it retains the original descriptor unless waitid actually
//! observed that child's exit. A failed wait is never retried or signalled.

use super::ProcessDriverError;
use super::ProcessExit;
use std::io;
use std::os::fd::AsRawFd;
use std::os::fd::OwnedFd;
use std::sync::Mutex;

static CUSTODY: Mutex<Vec<Slot>> = Mutex::new(Vec::new());

enum Slot {
    Vacant,
    Reserved,
    Retained {
        fd: OwnedFd,
        pid: u32,
        wait_failed: bool,
    },
}

pub(crate) struct PinnedChild {
    fd: Option<OwnedFd>,
    pub(crate) pid: u32,
    exit: Option<ProcessExit>,
    wait_failed: bool,
    table: &'static Mutex<Vec<Slot>>,
    slot: Option<usize>,
}

impl PinnedChild {
    pub(super) fn new(fd: OwnedFd, pid: u32) -> Result<Self, ProcessDriverError> {
        Self::from_table(&CUSTODY, fd, pid)
    }

    fn from_table(
        table: &'static Mutex<Vec<Slot>>,
        fd: OwnedFd,
        pid: u32,
    ) -> Result<Self, ProcessDriverError> {
        let slot = reserve(table)?;
        Ok(Self {
            fd: Some(fd),
            pid,
            exit: None,
            wait_failed: false,
            table,
            slot: Some(slot),
        })
    }

    pub(crate) fn signal(&self, signal: i32) -> Result<(), ProcessDriverError> {
        if self.exit.is_some() {
            return Ok(());
        }
        if self.wait_failed {
            return Err(ProcessDriverError::new(
                "precreated child wait identity is unconfirmed",
            ));
        }
        let fd = self
            .fd
            .as_ref()
            .ok_or_else(|| ProcessDriverError::new("precreated child descriptor is absent"))?;
        // SAFETY: the protected channel bound this retained pidfd to the actual
        // original child. No numeric PID is used and no siginfo is supplied.
        let result = unsafe {
            libc::syscall(
                libc::SYS_pidfd_send_signal,
                fd.as_raw_fd(),
                signal,
                std::ptr::null::<libc::siginfo_t>(),
                0,
            )
        };
        if result != 0 {
            return Err(io::Error::last_os_error().into());
        }
        Ok(())
    }

    pub(crate) fn poll(&mut self) -> Result<Option<ProcessExit>, ProcessDriverError> {
        if self.exit.is_some() {
            return Ok(self.exit);
        }
        if self.wait_failed {
            return Err(ProcessDriverError::new(
                "precreated child wait identity is unconfirmed",
            ));
        }
        let fd = self
            .fd
            .as_ref()
            .ok_or_else(|| ProcessDriverError::new("precreated child descriptor is absent"))?;
        let result = poll_pidfd(fd, self.pid);
        self.observe(result)
    }

    fn observe(
        &mut self,
        result: Result<Option<ProcessExit>, ProcessDriverError>,
    ) -> Result<Option<ProcessExit>, ProcessDriverError> {
        match &result {
            Ok(Some(exit)) => self.exit = Some(*exit),
            Ok(None) => {}
            Err(_) => self.wait_failed = true,
        }
        result
    }
}

impl Drop for PinnedChild {
    fn drop(&mut self) {
        let Some(index) = self.slot.take() else {
            return;
        };
        let replacement = match self.fd.take() {
            Some(fd) if self.exit.is_none() => Slot::Retained {
                fd,
                pid: self.pid,
                wait_failed: self.wait_failed,
            },
            Some(_) | None => Slot::Vacant,
        };
        // The storage already exists. Poison cannot discard an unknown owner;
        // future reservations still reject poison and no poison is cleared.
        let mut slots = self
            .table
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        slots[index] = replacement;
    }
}

fn reserve(table: &Mutex<Vec<Slot>>) -> Result<usize, ProcessDriverError> {
    let mut retired = Vec::new();
    let reservation = (|| {
        let mut slots = table
            .lock()
            .map_err(|_| ProcessDriverError::new("precreated child custody is poisoned"))?;
        retired
            .try_reserve(slots.len())
            .map_err(|error| ProcessDriverError::new(error.to_string()))?;
        for slot in slots.iter_mut() {
            if let Slot::Retained {
                fd,
                pid,
                wait_failed,
            } = slot
                && !*wait_failed
            {
                match poll_pidfd(fd, *pid) {
                    Ok(Some(_)) => retired.push(std::mem::replace(slot, Slot::Vacant)),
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
                .map_err(|error| ProcessDriverError::new(error.to_string()))?;
            let index = slots.len();
            slots.push(Slot::Reserved);
            Ok(index)
        }
    })();
    // Closing terminal descriptors never runs under the custody mutex.
    drop(retired);
    reservation
}

fn poll_pidfd(fd: &OwnedFd, pid: u32) -> Result<Option<ProcessExit>, ProcessDriverError> {
    // SAFETY: siginfo_t is initialized C output storage. The actual retained
    // pidfd is passed to nonblocking waitid; no numeric PID fallback exists.
    let mut info: libc::siginfo_t = unsafe { std::mem::zeroed() };
    let result = unsafe {
        libc::waitid(
            libc::P_PIDFD,
            fd.as_raw_fd() as libc::id_t,
            &mut info,
            libc::WEXITED | libc::WNOHANG,
        )
    };
    if result != 0 {
        return Err(io::Error::last_os_error().into());
    }
    // SAFETY: a successful waitid initialized the standard SIGCHLD record.
    let observed = unsafe { info.si_pid() };
    if observed == 0 {
        return Ok(None);
    }
    if observed != pid as i32 {
        return Err(ProcessDriverError::new(
            "pidfd wait returned a foreign process",
        ));
    }
    let code = match info.si_code {
        // SAFETY: CLD_EXITED selects the standard child status member.
        libc::CLD_EXITED => Some(unsafe { info.si_status() }),
        libc::CLD_KILLED | libc::CLD_DUMPED => None,
        _ => return Err(ProcessDriverError::new("pidfd wait did not observe exit")),
    };
    Ok(Some(ProcessExit {
        success: code == Some(0),
        code,
    }))
}

#[cfg(test)]
#[path = "precreated_custody_tests.rs"]
mod tests;
