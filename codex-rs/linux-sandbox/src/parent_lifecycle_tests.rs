use super::*;
use pretty_assertions::assert_eq;
use std::process::Command;
use std::process::Stdio;

struct ParentDeathSignalGuard(libc::c_int);

impl ParentDeathSignalGuard {
    fn capture() -> Self {
        let mut signal = 0;
        // SAFETY: signal is a valid output pointer for PR_GET_PDEATHSIG.
        assert_eq!(
            unsafe { libc::prctl(libc::PR_GET_PDEATHSIG, &raw mut signal) },
            0
        );
        Self(signal)
    }
}

impl Drop for ParentDeathSignalGuard {
    fn drop(&mut self) {
        // SAFETY: restore this test thread's original parent-death signal.
        unsafe { libc::prctl(libc::PR_SET_PDEATHSIG, self.0, 0, 0, 0) };
    }
}

#[test]
fn launcher_lifetime_handle_is_live_and_owned() {
    let file = open_launcher_pidfd().expect("open current launcher lifetime");
    assert!(file.as_raw_fd() > libc::STDERR_FILENO);
    let mut pollfd = libc::pollfd {
        fd: file.as_raw_fd(),
        events: libc::POLLIN,
        revents: 0,
    };
    // SAFETY: pollfd is a valid single-element array.
    assert_eq!(unsafe { libc::poll(&raw mut pollfd, 1, 0) }, 0);
}

#[test]
fn reaper_closes_the_already_exited_launcher_race() {
    let _signal_guard = ParentDeathSignalGuard::capture();
    let mut child = Command::new("sh")
        .args(["-c", "read ignored"])
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("spawn owned lifetime fixture");
    // SAFETY: the child is ours and remains blocked on its owned stdin pipe.
    let fd = unsafe { libc::syscall(libc::SYS_pidfd_open, child.id(), 0) };
    if fd < 0 {
        let error = io::Error::last_os_error();
        drop(child.stdin.take());
        child.wait().expect("reap fixture after pidfd failure");
        panic!("open owned fixture lifetime: {error}");
    }
    // SAFETY: the syscall returned a new uniquely owned descriptor.
    let file = unsafe { File::from_raw_fd(fd as libc::c_int) };
    drop(child.stdin.take());
    child.wait().expect("reap completed lifetime fixture");
    let error = bind_to_launcher(file).expect_err("an exited launcher must stop startup");
    assert_eq!(error.kind(), io::ErrorKind::BrokenPipe);
}
