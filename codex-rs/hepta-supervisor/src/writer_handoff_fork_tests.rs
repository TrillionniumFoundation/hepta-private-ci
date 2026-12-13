use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io;
use std::time::Duration;
use std::time::Instant;

use super::acquire_handoff_lock;

fn wait_for_exact_fork_child(pid: libc::pid_t) -> anyhow::Result<()> {
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 2);
    loop {
        let mut status = 0;
        // SAFETY: pid names the still-unreaped child returned by this test's
        // fork, and status points to writable storage for this call.
        let result = unsafe {
            libc::waitpid(
                /*pid*/ pid,
                /*status*/ &mut status,
                /*options*/ libc::WNOHANG,
            )
        };
        if result == pid {
            anyhow::ensure!(libc::WIFEXITED(status), "fork child did not exit normally");
            anyhow::ensure!(
                libc::WEXITSTATUS(status) == 0,
                "fork child reported failure"
            );
            return Ok(());
        }
        if result < 0 {
            let error = io::Error::last_os_error();
            if error.kind() != io::ErrorKind::Interrupted {
                return Err(error.into());
            }
        }
        anyhow::ensure!(
            Instant::now() < deadline,
            "fork child exit was not observed within two seconds"
        );
        std::thread::sleep(Duration::from_millis(/*millis*/ 1));
    }
}

#[test]
fn dropping_inherited_guard_preserves_parent_writer_lock() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("handoff.journal");
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)?;
    let owner = acquire_handoff_lock(file)?;

    // SAFETY: the child only drops this File-backed guard and immediately uses
    // _exit. It does not allocate, unwind, run test cleanup, or access other
    // Rust state that could hold a lock inherited from another thread.
    let pid = unsafe { libc::fork() };
    if pid < 0 {
        return Err(io::Error::last_os_error().into());
    }
    if pid == 0 {
        drop(owner);
        // SAFETY: terminate the fork child without inherited Rust destructors.
        unsafe {
            libc::_exit(/*status*/ 0)
        };
    }
    wait_for_exact_fork_child(pid)?;

    let contender = OpenOptions::new().read(true).write(true).open(&path)?;
    assert!(matches!(
        contender.try_lock(),
        Err(TryLockError::WouldBlock)
    ));
    drop(owner);
    assert!(contender.try_lock().is_ok());
    contender.unlock()?;
    Ok(())
}
