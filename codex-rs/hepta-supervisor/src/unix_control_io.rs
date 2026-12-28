//! One bounded Unix control exchange. Readiness waits, partial frames, and
//! interrupted calls all consume the deadline established before connect.

use std::io;
use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::os::unix::net::SocketAddr;
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

use rustix::event::PollFd;
use rustix::event::PollFlags;
use rustix::event::Timespec;
use rustix::io::Errno;
use rustix::net::AddressFamily;
use rustix::net::SocketAddrUnix;
use rustix::net::SocketFlags;
use rustix::net::SocketType;

pub(super) struct ControlStream {
    stream: UnixStream,
    deadline: Instant,
}

impl ControlStream {
    pub(super) fn connect(path: &Path, timeout: Duration) -> io::Result<Self> {
        let deadline = Instant::now().checked_add(timeout).ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "Unix control deadline overflow",
            )
        })?;
        // Preserve std's pathname validation before constructing the same
        // filesystem address for the nonblocking connect operation.
        let _ = SocketAddr::from_pathname(path)?;
        let address = SocketAddrUnix::new(path)?;
        #[cfg(any(target_os = "linux", target_os = "android"))]
        let flags = SocketFlags::CLOEXEC | SocketFlags::NONBLOCK;
        #[cfg(not(any(target_os = "linux", target_os = "android")))]
        let flags = SocketFlags::empty();
        let fd = rustix::net::socket_with(
            AddressFamily::UNIX,
            SocketType::STREAM,
            flags,
            /*protocol*/ None,
        )?;
        #[cfg(not(any(target_os = "linux", target_os = "android")))]
        rustix::io::fcntl_setfd(&fd, rustix::io::FdFlags::CLOEXEC)?;
        let stream = UnixStream::from(fd);
        #[cfg(not(any(target_os = "linux", target_os = "android")))]
        stream.set_nonblocking(/*nonblocking*/ true)?;
        #[cfg(target_vendor = "apple")]
        rustix::net::sockopt::set_socket_nosigpipe(&stream, /*value*/ true)?;
        let control = Self { stream, deadline };
        control.remaining()?;
        match rustix::net::connect(&control.stream, &address) {
            Ok(()) => {}
            Err(Errno::INPROGRESS) => {
                control.wait(PollFlags::OUT)?;
                if let Some(error) = control.stream.take_error()? {
                    return Err(error);
                }
                control.stream.peer_addr()?;
            }
            // AF_UNIX reports a full listen backlog as EAGAIN on Linux.
            // This socket has no pending connection: preserve that error
            // instead of polling it or retrying an unbounded blocking call.
            Err(error) => return Err(error.into()),
        }
        control.remaining()?;
        Ok(control)
    }

    pub(super) fn shutdown(&self, how: Shutdown) -> io::Result<()> {
        self.remaining()?;
        self.stream.shutdown(how)
    }

    fn remaining(&self) -> io::Result<Duration> {
        self.deadline
            .checked_duration_since(Instant::now())
            .filter(|remaining| !remaining.is_zero())
            .ok_or_else(deadline_elapsed)
    }

    fn wait(&self, events: PollFlags) -> io::Result<()> {
        loop {
            let timeout = Timespec::try_from(self.remaining()?)
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidInput, error))?;
            let mut descriptors = [PollFd::new(&self.stream, events)];
            match rustix::event::poll(&mut descriptors, Some(&timeout)) {
                Ok(0) => return Err(deadline_elapsed()),
                Ok(_) => {
                    if descriptors[0].revents().contains(PollFlags::NVAL) {
                        return Err(Errno::BADF.into());
                    }
                    self.remaining()?;
                    // HUP and ERR are consumed by the actual read/write or
                    // SO_ERROR check, including a complete reply before EOF.
                    return Ok(());
                }
                Err(Errno::INTR) => {}
                Err(error) => return Err(error.into()),
            }
        }
    }
}

impl Read for ControlStream {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        loop {
            self.remaining()?;
            match self.stream.read(bytes) {
                Ok(count) => {
                    self.remaining()?;
                    return Ok(count);
                }
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    self.wait(PollFlags::IN)?;
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                Err(error) => return Err(error),
            }
        }
    }
}

impl Write for ControlStream {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        loop {
            self.remaining()?;
            match self.stream.write(bytes) {
                Ok(count) => {
                    self.remaining()?;
                    return Ok(count);
                }
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    self.wait(PollFlags::OUT)?;
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                Err(error) => return Err(error),
            }
        }
    }

    fn flush(&mut self) -> io::Result<()> {
        self.remaining()?;
        self.stream.flush()
    }
}

fn deadline_elapsed() -> io::Error {
    io::Error::new(
        io::ErrorKind::TimedOut,
        "Unix control exchange deadline elapsed",
    )
}

#[cfg(test)]
#[path = "unix_control_io_tests.rs"]
mod tests;
