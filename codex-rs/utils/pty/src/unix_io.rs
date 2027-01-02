use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::fd::BorrowedFd;
use std::os::fd::RawFd;
use std::sync::Arc;

use tokio::io::Interest;
use tokio::io::unix::AsyncFd;
use tokio::sync::mpsc;
use tokio::task::JoinHandle;

#[cfg(test)]
#[path = "unix_io_diagnostics.rs"]
mod diagnostics;
#[cfg(test)]
pub(crate) use diagnostics::PtyIoDiagnostics;
#[cfg(test)]
use diagnostics::ReaderEvent;
#[cfg(test)]
use diagnostics::WriterEvent;

#[cfg(all(test, target_os = "linux"))]
#[path = "unix_io_tests.rs"]
mod tests;

pub(crate) enum StdinCloseBehavior {
    SendEof,
    NoEof,
}

pub(crate) struct PtyIo {
    fd: Arc<AsyncFd<File>>,
    #[cfg(test)]
    diagnostics: Arc<PtyIoDiagnostics>,
}

impl PtyIo {
    pub(crate) fn new(master_fd: RawFd) -> io::Result<Self> {
        // The PTY owner remains alive while its descriptor is duplicated.
        let fd = unsafe { BorrowedFd::borrow_raw(master_fd) }.try_clone_to_owned()?;
        let flags = unsafe { libc::fcntl(fd.as_raw_fd(), libc::F_GETFL) };
        if flags == -1
            || unsafe { libc::fcntl(fd.as_raw_fd(), libc::F_SETFL, flags | libc::O_NONBLOCK) } == -1
        {
            return Err(io::Error::last_os_error());
        }
        // Duplicates share O_NONBLOCK, so both reads and writes must use readiness.
        // Async tasks can be aborted even when a detached child keeps the PTY open
        // or the output channel is full; blocking read/send tasks cannot.
        // AsyncFd panics if the current runtime has no I/O driver.
        let fd = std::panic::catch_unwind(move || {
            // SAFETY: this owned duplicate remains valid and is never replaced
            // or closed while the AsyncFd (including its Arc users) owns it.
            unsafe { AsyncFd::register(File::from(fd)) }
        })
        .map_err(|_| io::Error::other("PTY I/O requires a Tokio runtime with I/O enabled"))??;
        let fd = Arc::new(fd);
        #[cfg(test)]
        let diagnostics = Arc::new(PtyIoDiagnostics::new(Arc::downgrade(&fd)));
        Ok(Self {
            fd,
            #[cfg(test)]
            diagnostics,
        })
    }

    #[cfg(test)]
    pub(crate) fn diagnostics(&self) -> Arc<PtyIoDiagnostics> {
        Arc::clone(&self.diagnostics)
    }

    pub(crate) fn spawn(
        self,
        stdout_tx: mpsc::Sender<Vec<u8>>,
        mut writer_rx: mpsc::Receiver<Vec<u8>>,
        stdin_close: StdinCloseBehavior,
    ) -> (JoinHandle<()>, JoinHandle<()>) {
        let fd = self.fd;
        let reader = Arc::clone(&fd);
        #[cfg(test)]
        let diagnostics = self.diagnostics;
        #[cfg(test)]
        let reader_diagnostics = Arc::clone(&diagnostics);
        let reader_handle = tokio::spawn(async move {
            let mut buf = [0u8; 8_192];
            loop {
                #[cfg(test)]
                reader_diagnostics.observe(ReaderEvent::WaitingForRead);
                let result = reader
                    .async_io(Interest::READABLE, |mut file| {
                        #[cfg(test)]
                        reader_diagnostics.observe(ReaderEvent::ReadStarted);
                        let result = file.read(&mut buf);
                        #[cfg(test)]
                        reader_diagnostics.observe(ReaderEvent::ReadResult(&result));
                        result
                    })
                    .await;
                #[cfg(test)]
                match &result {
                    Ok(0) => reader_diagnostics.observe(ReaderEvent::Eof),
                    Err(error) if error.kind() != io::ErrorKind::Interrupted => {
                        reader_diagnostics.observe(ReaderEvent::Failed(error));
                    }
                    _ => {}
                }
                match result {
                    Ok(0) => break,
                    Ok(count) => {
                        // Output caps may close the receiver before the child exits.
                        // Keep draining without allocating a message or polling a send
                        // that can no longer succeed once the channel is closed.
                        if stdout_tx.is_closed() {
                            #[cfg(test)]
                            reader_diagnostics.observe(ReaderEvent::Discarded(count));
                            continue;
                        }
                        #[cfg(test)]
                        reader_diagnostics.observe(ReaderEvent::Sending);
                        if stdout_tx.send(buf[..count].to_vec()).await.is_err() {
                            #[cfg(test)]
                            reader_diagnostics.observe(ReaderEvent::Discarded(count));
                        }
                    }
                    Err(err) if err.kind() == io::ErrorKind::Interrupted => continue,
                    // Unix PTYs may report EIO rather than EOF when the slave closes.
                    Err(_) => break,
                }
            }
        });
        let writer_handle = tokio::spawn(async move {
            #[cfg(test)]
            diagnostics.observe_writer(WriterEvent::WaitingForMessage);
            while let Some(bytes) = writer_rx.recv().await {
                #[cfg(test)]
                diagnostics.observe_writer(WriterEvent::MessageReceived(bytes.len()));
                let result = write_all(
                    &fd,
                    &bytes,
                    #[cfg(test)]
                    &diagnostics,
                )
                .await;
                #[cfg(test)]
                if let Err(error) = &result {
                    diagnostics.observe_writer(WriterEvent::Failed(error));
                }
                if result.is_err() {
                    return;
                }
                #[cfg(test)]
                {
                    diagnostics.observe_writer(WriterEvent::MessageComplete);
                    diagnostics.observe_writer(WriterEvent::WaitingForMessage);
                }
            }
            #[cfg(test)]
            diagnostics.observe_writer(WriterEvent::QueueClosed);
            match stdin_close {
                StdinCloseBehavior::SendEof => {
                    // Preserve portable-pty's newline + current VEOF on stdin close,
                    // including when the terminal input queue requires waiting.
                    let mut termios = std::mem::MaybeUninit::<libc::termios>::uninit();
                    if unsafe { libc::tcgetattr(fd.get_ref().as_raw_fd(), termios.as_mut_ptr()) }
                        == 0
                    {
                        let termios = unsafe { termios.assume_init() };
                        let eof = termios.c_cc[libc::VEOF];
                        #[cfg(test)]
                        diagnostics.observe_writer(WriterEvent::Termios {
                            canonical: termios.c_lflag & libc::ICANON != 0,
                            eof,
                        });
                        if eof != 0 {
                            #[cfg(test)]
                            diagnostics.observe_writer(WriterEvent::EofStarted);
                            let result = write_all(
                                &fd,
                                &[b'\n', eof],
                                #[cfg(test)]
                                &diagnostics,
                            )
                            .await;
                            #[cfg(test)]
                            diagnostics.observe_writer(WriterEvent::EofResult(&result));
                            #[cfg(not(test))]
                            let _ = result;
                        } else {
                            #[cfg(test)]
                            diagnostics.observe_writer(WriterEvent::EofDisabled);
                        }
                    } else {
                        #[cfg(test)]
                        diagnostics.observe_writer(WriterEvent::TermiosFailed(
                            &io::Error::last_os_error(),
                        ));
                    }
                }
                StdinCloseBehavior::NoEof => {
                    #[cfg(test)]
                    diagnostics.observe_writer(WriterEvent::NoEofRequested);
                }
            }
            #[cfg(test)]
            diagnostics.observe_writer(WriterEvent::Finished);
        });
        (reader_handle, writer_handle)
    }
}

async fn write_all(
    fd: &AsyncFd<File>,
    mut bytes: &[u8],
    #[cfg(test)] diagnostics: &PtyIoDiagnostics,
) -> io::Result<()> {
    while !bytes.is_empty() {
        #[cfg(test)]
        diagnostics.observe_writer(WriterEvent::WaitingForWrite);
        let write = fd
            .writable()
            .await?
            .try_io(|inner| inner.get_ref().write(bytes));
        #[cfg(test)]
        match &write {
            Ok(Ok(0)) => {
                diagnostics.observe_writer(WriterEvent::Failed(&io::ErrorKind::WriteZero.into()));
            }
            Ok(Ok(count)) => diagnostics.observe_writer(WriterEvent::Written(*count)),
            Ok(Err(error)) if error.kind() == io::ErrorKind::Interrupted => {
                diagnostics.observe_writer(WriterEvent::Interrupted(error));
            }
            Ok(Err(error)) => diagnostics.observe_writer(WriterEvent::Failed(error)),
            Err(_) => {}
        }
        match write {
            Ok(Ok(0)) => return Err(io::ErrorKind::WriteZero.into()),
            Ok(Ok(count)) => {
                bytes = &bytes[count..];
                tokio::task::consume_budget().await;
            }
            Ok(Err(err)) if err.kind() != io::ErrorKind::Interrupted => return Err(err),
            // A hung-up PTY can report writable continuously while write returns EAGAIN.
            // Yield between retries so dropping the process can abort this task.
            _ => tokio::task::yield_now().await,
        }
    }
    Ok(())
}
