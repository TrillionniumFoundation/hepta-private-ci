use std::fs::File;
use std::io;
use std::os::fd::AsRawFd;
use std::os::fd::FromRawFd;

/// Open before the identity handshake and check exit again after that handshake.
/// Failure to acquire a pidfd is an adoption error, never permission for kill(pid).
pub(in crate::unix) struct ProcessRef {
    fd: File,
}

impl ProcessRef {
    pub(in crate::unix) fn open(pid: u32) -> io::Result<Option<Self>> {
        let pid = super::checked_pid(pid)?;
        // SAFETY: positive process ID; flags zero; no caller-owned pointers.
        let fd = unsafe { libc::syscall(libc::SYS_pidfd_open, pid, 0_u32) };
        if fd == -1 {
            let error = io::Error::last_os_error();
            return if error.raw_os_error() == Some(libc::ESRCH) {
                Ok(None)
            } else {
                Err(error)
            };
        }
        let fd = i32::try_from(fd)
            .map_err(|_| io::Error::other("pidfd_open returned an invalid descriptor"))?;
        // SAFETY: successful pidfd_open transfers one new CLOEXEC descriptor.
        Ok(Some(Self {
            fd: unsafe { File::from_raw_fd(fd) },
        }))
    }

    pub(in crate::unix) fn exited(&self) -> io::Result<bool> {
        let mut event = libc::pollfd {
            fd: self.fd.as_raw_fd(),
            events: libc::POLLIN,
            revents: 0,
        };
        // SAFETY: exactly one initialized pollfd; timeout zero never blocks.
        let result = unsafe { libc::poll(&mut event, 1, 0) };
        if result < 0 {
            return Err(io::Error::last_os_error());
        }
        if event.revents & (libc::POLLERR | libc::POLLNVAL) != 0 {
            return Err(io::Error::other("adopted pidfd observation failed"));
        }
        Ok(event.revents & (libc::POLLIN | libc::POLLHUP) != 0)
    }

    /// Recover a waitable child's exact status through its retained pidfd.
    /// A recovered non-child has no wait authority; keep the original stable
    /// exit observation for that case, without any numeric-PID fallback.
    pub(in crate::unix) fn poll_exit(&self) -> io::Result<Option<crate::ProcessExit>> {
        // SAFETY: zero is a valid empty siginfo_t observation. WNOHANG can
        // return without reporting a child, which is distinguished by si_pid.
        let mut info: libc::siginfo_t = unsafe { std::mem::zeroed() };
        // SAFETY: the owned pidfd selects the exact acquired process lifetime;
        // info is writable, WEXITED excludes stops, and WNOHANG never blocks.
        let result = unsafe {
            libc::waitid(
                libc::P_PIDFD,
                self.fd.as_raw_fd() as libc::id_t,
                &mut info,
                libc::WEXITED | libc::WNOHANG,
            )
        };
        if result < 0 {
            let error = io::Error::last_os_error();
            return match error.raw_os_error() {
                Some(libc::ECHILD) => Ok(self.exited()?.then_some(crate::ProcessExit {
                    success: false,
                    code: None,
                })),
                Some(libc::EINTR) => Ok(None),
                _ => Err(error),
            };
        }
        // SAFETY: waitid supplies SIGCHLD fields or leaves the initialized zero
        // observation when no exit is waitable.
        if unsafe { info.si_pid() } == 0 {
            return Ok(None);
        }
        match info.si_code {
            libc::CLD_EXITED => {
                // SAFETY: CLD_EXITED selects the child-exit union fields.
                let code = unsafe { info.si_status() };
                Ok(Some(crate::ProcessExit {
                    success: code == 0,
                    code: Some(code),
                }))
            }
            libc::CLD_KILLED | libc::CLD_DUMPED => Ok(Some(crate::ProcessExit {
                success: false,
                code: None,
            })),
            _ => Err(io::Error::other("unexpected adopted-child wait status")),
        }
    }

    pub(in crate::unix) fn signal(&self, signal: i32) -> io::Result<()> {
        if !matches!(signal, libc::SIGTERM | libc::SIGKILL) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "unsupported control signal",
            ));
        }
        // SAFETY: live owned pidfd; null siginfo asks the kernel to construct it.
        // The kernel targets this task reference, not a subsequently reused PID.
        let result = unsafe {
            libc::syscall(
                libc::SYS_pidfd_send_signal,
                self.fd.as_raw_fd(),
                signal,
                std::ptr::null::<libc::siginfo_t>(),
                0_u32,
            )
        };
        if result == -1 {
            return Err(io::Error::last_os_error());
        }
        Ok(())
    }
}
