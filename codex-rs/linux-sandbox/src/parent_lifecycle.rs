//! Keep the namespace reaper bound to the outer launcher's lifetime across exec.

use std::fs::File;
use std::io;
use std::os::fd::AsRawFd;
use std::os::fd::FromRawFd;

pub(crate) fn open_launcher_pidfd() -> io::Result<File> {
    // SAFETY: pidfd_open receives our own live PID and its defined zero flags.
    let fd = unsafe { libc::syscall(libc::SYS_pidfd_open, libc::getpid(), 0) };
    if fd < 0 {
        let error = io::Error::last_os_error();
        if error.raw_os_error() == Some(libc::ENOSYS) {
            return Err(io::Error::new(
                io::ErrorKind::Unsupported,
                "Bubblewrap sandbox lifetime tracking requires pidfd_open (Linux 5.3 or newer)",
            ));
        }
        return Err(error);
    }
    // SAFETY: the syscall returned a new owned descriptor.
    let file = unsafe { File::from_raw_fd(fd as libc::c_int) };
    if file.as_raw_fd() > libc::STDERR_FILENO {
        return Ok(file);
    }
    // Keep internal inherited handles separate from possibly closed stdio.
    // SAFETY: file owns a live fd; F_DUPFD_CLOEXEC returns a new descriptor.
    let fd = unsafe { libc::fcntl(file.as_raw_fd(), libc::F_DUPFD_CLOEXEC, 3) };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: the duplicated descriptor is uniquely owned here.
    Ok(unsafe { File::from_raw_fd(fd) })
}

pub(crate) fn bind_to_launcher(launcher_pidfd: File) -> io::Result<()> {
    // An AppArmor exec transition can clear Bubblewrap's inherited PDEATHSIG.
    // Re-arm it in the permanent namespace reaper, after that transition and
    // before the user command is forked. A pidfd closes the race in which the
    // outer launcher has already died; getppid() cannot do this across namespaces.
    // SAFETY: PR_SET_PDEATHSIG takes a valid signal and no pointer arguments.
    if unsafe { libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL, 0, 0, 0) } < 0 {
        return Err(io::Error::last_os_error());
    }
    let mut pollfd = libc::pollfd {
        fd: launcher_pidfd.as_raw_fd(),
        events: libc::POLLIN,
        revents: 0,
    };
    loop {
        // SAFETY: pollfd is a live, single-element poll array. A zero timeout
        // checks the pinned process identity without blocking sandbox startup.
        let result = unsafe { libc::poll(&raw mut pollfd, 1, 0) };
        if result == 0 {
            return Ok(());
        }
        if result > 0 {
            return Err(io::Error::new(
                io::ErrorKind::BrokenPipe,
                "bubblewrap launcher exited or its lifetime handle is invalid",
            ));
        }
        let error = io::Error::last_os_error();
        if error.kind() != io::ErrorKind::Interrupted {
            return Err(error);
        }
    }
}

#[cfg(test)]
#[path = "parent_lifecycle_tests.rs"]
mod tests;
