use std::os::fd::AsRawFd;
use std::sync::mpsc;
use std::time::Duration;

use super::PtyIo;
use super::write_all;

#[tokio::test(flavor = "current_thread")]
async fn hung_up_pty_write_remains_cancellable() -> anyhow::Result<()> {
    let pair = portable_pty::native_pty_system().openpty(Default::default())?;
    let io = PtyIo::new(
        pair.master
            .as_raw_fd()
            .ok_or_else(|| anyhow::anyhow!("PTY master has no file descriptor"))?,
    )?;
    if unsafe { libc::tcflow(io.fd.get_ref().as_raw_fd(), libc::TCOOFF) } != 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    drop(pair.slave);

    // On Linux a flow-controlled, hung-up master returns EAGAIN while readiness
    // keeps reporting the terminal's closed state. An OS-thread watchdog
    // resumes the actual terminal's input only if the old
    // write loop prevents this current-thread runtime from polling its timer.
    let recovery_fd = io.fd.get_ref().try_clone()?;
    let (settled_tx, settled_rx) = mpsc::channel();
    let watchdog = std::thread::spawn(move || {
        if settled_rx.recv_timeout(Duration::from_secs(3)).is_ok() {
            return false;
        }
        let _ = unsafe { libc::tcflow(recovery_fd.as_raw_fd(), libc::TCOON) };
        true
    });

    let bytes = vec![b'x'; 1024 * 1024];
    let result = tokio::time::timeout(
        Duration::from_millis(100),
        write_all(&io.fd, &bytes, &io.diagnostics),
    )
    .await;
    let _ = settled_tx.send(());
    let needed_recovery = watchdog
        .join()
        .map_err(|_| anyhow::anyhow!("PTY watchdog panicked"))?;

    assert!(
        !needed_recovery,
        "a hung-up PTY write prevented the runtime from cancelling the pending transfer"
    );
    assert!(
        result.is_err(),
        "the flow-controlled transfer must time out: {result:?}"
    );
    Ok(())
}
