//! Bind the inner namespace init to the original bubblewrap launcher.

use std::fs::File;
use std::io;
use std::io::BufRead;
use std::io::BufReader;
use std::os::fd::AsRawFd;
use std::os::fd::FromRawFd;
use std::os::fd::RawFd;

pub(crate) const PARENT_STATUS_FD_ARG: &str = "--sandbox-parent-status-fd";

pub(crate) fn preserve_parent_status(
    argv: &mut Vec<String>,
    preserved_files: &mut Vec<File>,
) -> io::Result<()> {
    let command_separator = argv
        .iter()
        .position(|argument| argument == "--")
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "missing bubblewrap command"))?;
    let inner_command = command_separator + 1;
    let inner_options = argv
        .get(inner_command + 1..)
        .unwrap_or_default()
        .iter()
        .take_while(|argument| argument.as_str() != "--");
    if !inner_options
        .clone()
        .any(|argument| argument == "--apply-seccomp-then-exec")
    {
        return Ok(());
    }
    if inner_options
        .clone()
        .any(|argument| argument == PARENT_STATUS_FD_ARG)
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "sandbox parent status descriptor is already set",
        ));
    }

    let parent_status = open_parent_status()?;
    argv.splice(
        inner_command + 1..inner_command + 1,
        [
            PARENT_STATUS_FD_ARG.to_string(),
            parent_status.as_raw_fd().to_string(),
        ],
    );
    preserved_files.push(parent_status);
    Ok(())
}

fn open_parent_status() -> io::Result<File> {
    // This descriptor remains bound to this process across the new PID and
    // mount namespaces. A numeric getppid() there can be zero even while this
    // process is alive, and reopening a host PID would be vulnerable to reuse.
    let status = File::open("/proc/self/status")?;
    let descriptor = unsafe {
        libc::fcntl(status.as_raw_fd(), libc::F_DUPFD_CLOEXEC, /*min_fd*/ 3)
    };
    if descriptor < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: fcntl returned a new descriptor owned by this function.
    Ok(unsafe { File::from_raw_fd(descriptor) })
}

pub(crate) fn restore_parent_lifetime(parent_status_fd: RawFd) -> io::Result<()> {
    if parent_status_fd <= libc::STDERR_FILENO {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "sandbox parent status descriptor must not use standard descriptors",
        ));
    }
    if unsafe { libc::fcntl(parent_status_fd, libc::F_GETFD) } < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: the launcher transfers this open descriptor across exec. The
    // inner helper is single-threaded and consumes it before forking a command.
    let parent_status = unsafe { File::from_raw_fd(parent_status_fd) };
    let mut file_system: libc::statfs = unsafe { std::mem::zeroed() };
    if unsafe { libc::fstatfs(parent_status.as_raw_fd(), &mut file_system) } < 0 {
        return Err(io::Error::last_os_error());
    }
    if file_system.f_type as u64 != libc::PROC_SUPER_MAGIC as u64 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "sandbox parent status descriptor must refer to procfs",
        ));
    }

    // Credential changes across exec can clear bubblewrap's parent-death
    // signal. Arm it before checking the original parent's state so death
    // before registration is rejected and death afterward kills the namespace.
    if unsafe { libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL) } < 0 {
        return Err(io::Error::last_os_error());
    }
    for line in BufReader::new(parent_status).lines() {
        let line = line?;
        let Some(state) = line.strip_prefix("State:") else {
            continue;
        };
        return match state.split_whitespace().next() {
            Some("R" | "S" | "D" | "T" | "t" | "I" | "K" | "W" | "P") => Ok(()),
            Some("Z" | "X" | "x") => Err(io::Error::new(
                io::ErrorKind::BrokenPipe,
                "sandbox launcher exited before the inner stage was ready",
            )),
            _ => Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "invalid sandbox launcher state",
            )),
        };
    }
    Err(io::Error::new(
        io::ErrorKind::InvalidData,
        "sandbox parent status is missing its process state",
    ))
}

#[cfg(test)]
#[path = "parent_lifecycle_tests.rs"]
mod tests;
