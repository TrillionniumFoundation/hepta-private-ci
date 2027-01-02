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

use super::process_ref::ProcessRef;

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
    fn connect_until(path: &Path, deadline: Instant) -> io::Result<Self> {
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
            Err(Errno::INPROGRESS | Errno::ALREADY) => {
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
        remaining(self.deadline)
    }

    fn wait(&self, events: PollFlags) -> io::Result<()> {
        wait_for(&self.stream, events, self.deadline)
    }
}

impl Read for ControlStream {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        read_with_deadline(&mut self.stream, self.deadline, bytes)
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

fn remaining(deadline: Instant) -> io::Result<Duration> {
    deadline
        .checked_duration_since(Instant::now())
        .filter(|remaining| !remaining.is_zero())
        .ok_or_else(deadline_elapsed)
}

fn wait_for(stream: &UnixStream, events: PollFlags, deadline: Instant) -> io::Result<()> {
    loop {
        let timeout = Timespec::try_from(remaining(deadline)?)
            .map_err(|error| io::Error::new(io::ErrorKind::InvalidInput, error))?;
        let mut descriptors = [PollFd::new(stream, events)];
        match rustix::event::poll(&mut descriptors, Some(&timeout)) {
            Ok(0) => return Err(deadline_elapsed()),
            Ok(_) => {
                if descriptors[0].revents().contains(PollFlags::NVAL) {
                    return Err(Errno::BADF.into());
                }
                remaining(deadline)?;
                // HUP and ERR are consumed by the actual read/write or
                // SO_ERROR check, including a complete reply before EOF.
                return Ok(());
            }
            Err(Errno::INTR) => {}
            Err(error) => return Err(error.into()),
        }
    }
}

fn read_with_deadline(
    stream: &mut UnixStream,
    deadline: Instant,
    bytes: &mut [u8],
) -> io::Result<usize> {
    loop {
        remaining(deadline)?;
        match stream.read(bytes) {
            Ok(count) => {
                remaining(deadline)?;
                return Ok(count);
            }
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                wait_for(stream, PollFlags::IN, deadline)?;
            }
            Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
            Err(error) => return Err(error),
        }
    }
}

#[derive(Clone, Copy)]
enum RequestMode {
    HalfClose,
    Drain,
}

impl RequestMode {
    fn error(self, stage: &'static str, source: io::Error) -> io::Error {
        match self {
            Self::HalfClose => source,
            Self::Drain => super::drain_io_error(stage, source),
        }
    }
}

pub(super) fn exchange_frame(
    path: &Path,
    expected_pid: u32,
    reference: Option<&ProcessRef>,
    request: &[u8],
    maximum: u64,
    budget: Duration,
) -> io::Result<Vec<u8>> {
    exchange_frame_with_mode(
        path,
        expected_pid,
        reference,
        request,
        maximum,
        budget,
        RequestMode::HalfClose,
    )
}

pub(super) fn exchange_drain_frame(
    path: &Path,
    expected_pid: u32,
    reference: Option<&ProcessRef>,
    request: &[u8],
    maximum: u64,
    budget: Duration,
) -> io::Result<Vec<u8>> {
    exchange_frame_with_mode(
        path,
        expected_pid,
        reference,
        request,
        maximum,
        budget,
        RequestMode::Drain,
    )
}

fn exchange_frame_with_mode(
    path: &Path,
    expected_pid: u32,
    reference: Option<&ProcessRef>,
    request: &[u8],
    maximum: u64,
    budget: Duration,
    mode: RequestMode,
) -> io::Result<Vec<u8>> {
    let deadline = Instant::now().checked_add(budget).ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "invalid control exchange budget",
        )
    })?;
    let limit = maximum
        .checked_add(1)
        .and_then(|value| usize::try_from(value).ok())
        .ok_or_else(|| {
            io::Error::new(io::ErrorKind::InvalidInput, "invalid control frame bound")
        })?;
    let mut control = ControlStream::connect_until(path, deadline)
        .map_err(|error| mode.error("connect", error))?;
    super::peer_identity::ensure_process_peer(&control.stream, expected_pid)
        .map_err(|error| mode.error("peer_identity", error))?;
    // Match the actual connected peer before using an adopted lifetime.
    if let Some(reference) = reference
        && reference
            .exited()
            .map_err(|error| mode.error("process_lifetime", error))?
    {
        return Err(mode.error("process_lifetime", io::Error::from(io::ErrorKind::NotFound)));
    }
    control
        .remaining()
        .map_err(|error| mode.error("write_request", error))?;
    control
        .write_all(request)
        .map_err(|error| mode.error("write_request", error))?;
    control
        .remaining()
        .map_err(|error| mode.error("write_request", error))?;
    if let RequestMode::HalfClose = mode {
        super::finish_control_request(control.shutdown(Shutdown::Write))?;
    }
    // Drain responses use the same deadline and keep the request half open.
    read_response(&mut control.stream, limit, deadline)
        .map_err(|error| mode.error("read_response", error))
}

pub(super) fn read_response(
    stream: &mut UnixStream,
    limit: usize,
    deadline: Instant,
) -> io::Result<Vec<u8>> {
    remaining(deadline)?;
    let mut response = Vec::new();
    let mut chunk = [0_u8; 4096];
    while response.len() < limit {
        let bound = chunk.len().min(limit - response.len());
        let count = read_with_deadline(stream, deadline, &mut chunk[..bound])?;
        if count == 0 {
            break;
        }
        if let Some(end) = chunk[..count].iter().position(|byte| *byte == b'\n') {
            response.extend_from_slice(&chunk[..=end]);
            break;
        }
        response.extend_from_slice(&chunk[..count]);
    }
    remaining(deadline)?;
    Ok(response)
}

#[cfg(all(test, any(target_os = "linux", target_os = "macos")))]
#[path = "unix_control_io_tests.rs"]
mod tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "unix_control_io_linux_tests.rs"]
mod linux_tests;
