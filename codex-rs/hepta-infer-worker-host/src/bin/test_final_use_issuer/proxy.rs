//! Test-only raw stream relay. It owns no key and makes no authority decision.
//! A separate small executable is pinned; the parent fixture supplies responses.

use std::io;
use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::net::UnixListener;
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::thread;
use std::time::Duration;

fn connection(mut frontend: UnixStream, mut backend: UnixStream) -> io::Result<()> {
    let mut frontend_reader = frontend.try_clone()?;
    let mut backend_writer = backend.try_clone()?;
    thread::scope(|scope| {
        let upstream = scope.spawn(move || -> io::Result<()> {
            io::copy(&mut frontend_reader, &mut backend_writer)?;
            backend_writer.shutdown(Shutdown::Write)
        });
        let downstream = io::copy(&mut backend, &mut frontend);
        let shutdown = frontend.shutdown(Shutdown::Write);
        upstream
            .join()
            .map_err(|_| io::Error::other("relay thread panicked"))??;
        downstream?;
        shutdown
    })
}

pub(super) fn run(frontend: PathBuf, backend: PathBuf) -> io::Result<()> {
    let listener = UnixListener::bind(&frontend)?;
    std::fs::set_permissions(&frontend, std::fs::Permissions::from_mode(0o660))?;
    listener.set_nonblocking(true)?;
    let stop = Arc::new(AtomicBool::new(false));
    let listener_stop = stop.clone();
    let server = thread::spawn(move || -> io::Result<()> {
        let mut sessions = Vec::new();
        while !listener_stop.load(Ordering::Acquire) {
            match listener.accept() {
                Ok((stream, _)) => {
                    if sessions.len() >= 64 {
                        return Err(io::Error::other("test relay connection limit"));
                    }
                    let destination = backend.clone();
                    sessions.push(thread::spawn(move || {
                        connection(stream, UnixStream::connect(destination)?)
                    }));
                }
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(2));
                }
                Err(error) => return Err(error),
            }
        }
        for session in sessions {
            session
                .join()
                .map_err(|_| io::Error::other("relay session panicked"))??;
        }
        Ok(())
    });
    let mut output = io::stdout().lock();
    output.write_all(b"ready\n")?;
    output.flush()?;
    // Control EOF comes only after the caller has finished the post-response pin.
    let mut control = [0_u8; 1];
    let read = io::stdin().read(&mut control);
    stop.store(true, Ordering::Release);
    server
        .join()
        .map_err(|_| io::Error::other("relay accept loop panicked"))??;
    if read? != 0 {
        return Err(io::Error::other("unexpected relay control byte"));
    }
    Ok(())
}
