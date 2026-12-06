//! Restore bubblewrap parent ownership after the inner helper crosses exec.
//!
//! A security-label transition can clear PR_SET_PDEATHSIG. In a new PID
//! namespace the real parent can also be invisible to getppid(). Keep an open
//! proc task file from the actual bubblewrap process so restoring the signal
//! can be followed by a task-bound liveness check, without a PID-reuse race.

use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::os::fd::AsRawFd;
use std::os::fd::FromRawFd;
use std::os::unix::fs::MetadataExt;

pub(crate) const PENDING_PARENT_LIFETIME: &str = "pending";
const PARENT_LIFETIME_FLAG: &str = "--parent-lifetime";
const MAX_PARENT_STAT_BYTES: u64 = 8_192;

/// Called in the process that will exec bubblewrap, after any cleanup fork.
pub(crate) fn bind_parent_lifetime(
    argv: &mut Vec<String>,
    preserved_files: &mut Vec<File>,
) -> io::Result<()> {
    let separator = argv
        .iter()
        .position(|argument| argument == "--")
        .ok_or_else(|| io::Error::other("bubblewrap command separator is missing"))?;
    if argv.get(separator + 1).is_none() {
        return Err(io::Error::other("bubblewrap inner command is missing"));
    }
    let arguments_start = separator + 2;
    let arguments_end = argv[arguments_start..]
        .iter()
        .position(|argument| argument == "--")
        .map_or(argv.len(), |index| arguments_start + index);
    let arguments = &argv[arguments_start..arguments_end];
    let has_inner_stage = arguments
        .iter()
        .any(|argument| argument == "--apply-seccomp-then-exec");
    let placeholders: Vec<_> = arguments
        .iter()
        .enumerate()
        .filter_map(|(index, argument)| {
            (argument == PARENT_LIFETIME_FLAG).then_some(arguments_start + index)
        })
        .collect();
    if !has_inner_stage && placeholders.is_empty() {
        // The proc-mount preflight executes /bin/true directly.
        return Ok(());
    }
    if !has_inner_stage || placeholders.len() != 1 {
        return Err(io::Error::other(
            "parent lifetime requires exactly one trusted inner-stage placeholder",
        ));
    }
    let placeholder = placeholders[0] + 1;
    if placeholder >= arguments_end || argv[placeholder] != PENDING_PARENT_LIFETIME {
        return Err(io::Error::other("invalid parent lifetime placeholder"));
    }

    // Anchor both lookups in the same proc mount. Its "self" link identifies
    // this process in that mount's PID namespace, which can differ from getpid
    // when the caller inherited an ancestor namespace's /proc.
    let proc_root = File::open("/proc")?;
    verify_procfs(&proc_root)?;
    let proc_metadata = proc_root.metadata()?;
    if !proc_metadata.is_dir() {
        return Err(io::Error::other("proc root descriptor is not a directory"));
    }
    // Opening here, rather than in the outer command builder, also covers the
    // synthetic-mount cleanup wrapper's separate bubblewrap child. No caller
    // supplies this task descriptor or substitutes another live task.
    let descriptor = unsafe {
        libc::openat(
            proc_root.as_raw_fd(),
            c"self/stat".as_ptr(),
            libc::O_RDONLY | libc::O_CLOEXEC | libc::O_NOFOLLOW,
        )
    };
    if descriptor < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: successful openat returned a new owned descriptor.
    let mut parent = unsafe { File::from_raw_fd(descriptor) };
    if descriptor <= libc::STDERR_FILENO {
        return Err(io::Error::other(
            "parent lifetime cannot use a standard descriptor",
        ));
    }
    if parent.metadata()?.dev() != proc_metadata.dev() {
        return Err(io::Error::other("parent task crossed the bound proc mount"));
    }
    let mut self_link = [0_u8; 64];
    let length = unsafe {
        libc::readlinkat(
            proc_root.as_raw_fd(),
            c"self".as_ptr(),
            self_link.as_mut_ptr().cast(),
            self_link.len(),
        )
    };
    if length < 0 {
        return Err(io::Error::last_os_error());
    }
    if length == 0 || length as usize == self_link.len() {
        return Err(io::Error::other(
            "proc self identity is missing or truncated",
        ));
    }
    let expected_pid = std::str::from_utf8(&self_link[..length as usize])
        .ok()
        .and_then(|value| value.parse::<libc::pid_t>().ok())
        .filter(|pid| *pid > 0)
        .ok_or_else(|| io::Error::other("proc self identity is not a process ID"))?;
    let stat = read_parent_stat(&mut parent)?;
    verify_parent_stat(&stat, expected_pid)?;
    parent.rewind()?;
    // Only the task file crosses exec; the host proc directory never does.
    drop(proc_root);
    argv[placeholder] = format!("{descriptor}:{expected_pid}");
    // --as-pid-1 preserves this descriptor into the trusted helper instead of
    // assigning it to an extra bubblewrap reaper.
    argv.splice(
        separator..separator,
        ["--sync-fd".to_string(), descriptor.to_string()],
    );
    preserved_files.push(parent);
    Ok(())
}

/// Re-arm first, then reject a parent that died before the signal was restored.
pub(crate) fn restore_parent_lifetime(binding: Option<&str>) -> io::Result<()> {
    let (descriptor, expected_pid) = binding
        .and_then(|binding| binding.split_once(':'))
        .ok_or_else(|| io::Error::other("inner sandbox parent lifetime binding is missing"))?;
    let descriptor = descriptor
        .parse::<libc::c_int>()
        .map_err(|_| io::Error::other("invalid parent lifetime descriptor"))?;
    let expected_pid = expected_pid
        .parse::<libc::pid_t>()
        .map_err(|_| io::Error::other("invalid parent lifetime process ID"))?;
    if descriptor <= libc::STDERR_FILENO || expected_pid <= 0 {
        return Err(io::Error::other("invalid parent lifetime binding"));
    }
    let flags = unsafe { libc::fcntl(descriptor, libc::F_GETFD) };
    if flags < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: the launcher transfers this live descriptor only once; this
    // function consumes it and closes it before any sandboxed command is forked.
    let mut parent = unsafe { File::from_raw_fd(descriptor) };
    if unsafe { libc::fcntl(descriptor, libc::F_SETFD, flags | libc::FD_CLOEXEC) } < 0 {
        return Err(io::Error::last_os_error());
    }
    if unsafe { libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL, 0, 0, 0) } < 0 {
        return Err(io::Error::last_os_error());
    }

    let stat = read_parent_stat(&mut parent)?;
    verify_parent_stat(&stat, expected_pid)?;
    // Do not expose a host proc descriptor to bridge workers or user commands.
    drop(parent);
    Ok(())
}

fn verify_procfs(file: &File) -> io::Result<()> {
    let mut file_system = std::mem::MaybeUninit::<libc::statfs>::uninit();
    if unsafe { libc::fstatfs(file.as_raw_fd(), file_system.as_mut_ptr()) } < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: successful fstatfs initialized the whole structure.
    let file_system = unsafe { file_system.assume_init() };
    if file_system.f_type != libc::PROC_SUPER_MAGIC {
        return Err(io::Error::other(
            "parent lifetime descriptor is not a proc task file",
        ));
    }
    Ok(())
}

fn read_parent_stat(parent: &mut File) -> io::Result<Vec<u8>> {
    verify_procfs(parent)?;
    if !parent.metadata()?.is_file() {
        return Err(io::Error::other(
            "parent lifetime descriptor is not a proc task file",
        ));
    }
    // Reset any inherited seq-file position. The open proc inode remains bound
    // to the original task; a recycled numeric PID cannot retarget this read.
    parent.rewind()?;
    let mut stat = Vec::new();
    parent
        .take(MAX_PARENT_STAT_BYTES + 1)
        .read_to_end(&mut stat)?;
    if stat.len() as u64 > MAX_PARENT_STAT_BYTES {
        return Err(io::Error::other("parent task stat exceeds its size limit"));
    }
    Ok(stat)
}

fn verify_parent_stat(stat: &[u8], expected_pid: libc::pid_t) -> io::Result<()> {
    let prefix = format!("{expected_pid} (");
    if !stat.starts_with(prefix.as_bytes()) {
        return Err(io::Error::other(
            "parent task identity is missing or mismatched",
        ));
    }
    // comm may contain whitespace, parentheses, and non-UTF-8 bytes. The
    // closing delimiter is the last ") "; fields after comm contain no ')'.
    let close = stat
        .windows(2)
        .rposition(|window| window == b") ")
        .filter(|index| *index >= prefix.len())
        .ok_or_else(|| io::Error::other("parent task stat is malformed"))?;
    let state = &stat[close + 2..];
    if state.len() < 4 || state[1] != b' ' || !state[2].is_ascii_digit() {
        return Err(io::Error::other("parent task state is malformed"));
    }
    if !matches!(
        state[0],
        b'R' | b'S' | b'D' | b'T' | b't' | b'W' | b'P' | b'I'
    ) {
        return Err(io::Error::other("sandbox parent has exited"));
    }
    Ok(())
}

#[cfg(test)]
#[path = "parent_lifetime_unit_tests.rs"]
mod tests;
