//! One elapsed-time budget for an exact-peer control exchange. Successful
//! partial progress never renews the budget or grants process authority.

use std::io;
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

use super::process_ref::ProcessRef;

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

#[cfg(any(target_os = "linux", target_os = "macos"))]
mod platform {
    use std::io;
    use std::io::Read;
    use std::net::Shutdown;
    use std::os::fd::AsRawFd;
    use std::os::unix::net::UnixStream;
    use std::path::Path;
    use std::time::Duration;
    use std::time::Instant;

    use super::ProcessRef;
    use super::RequestMode;

    fn remaining(deadline: Instant) -> io::Result<Duration> {
        deadline
            .checked_duration_since(Instant::now())
            .filter(|remaining| !remaining.is_zero())
            .ok_or_else(|| io::Error::new(io::ErrorKind::TimedOut, "control exchange timed out"))
    }

    fn wait(stream: &UnixStream, events: i16, deadline: Instant) -> io::Result<()> {
        loop {
            let duration = remaining(deadline)?;
            let millis =
                duration.as_millis() + u128::from(duration.subsec_nanos() % 1_000_000 != 0);
            let timeout = millis.min(i32::MAX as u128) as i32;
            let mut descriptor = libc::pollfd {
                fd: stream.as_raw_fd(),
                events,
                revents: 0,
            };
            // SAFETY: one initialized descriptor and a finite remaining timeout.
            let result = unsafe {
                libc::poll(&mut descriptor, /*nfds*/ 1, timeout)
            };
            let error = (result < 0).then(io::Error::last_os_error);
            remaining(deadline)?;
            if let Some(error) = error {
                if error.kind() == io::ErrorKind::Interrupted {
                    continue;
                }
                return Err(error);
            }
            if descriptor.revents & libc::POLLNVAL != 0 {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidInput,
                    "invalid control socket",
                ));
            }
            if descriptor.revents & (events | libc::POLLERR | libc::POLLHUP) != 0 {
                // Nonblocking I/O consumes buffered bytes before EOF and reports
                // the actual socket error. A HUP is not itself an empty frame.
                return Ok(());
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
            .and_then(|bound| usize::try_from(bound).ok())
            .ok_or_else(|| {
                io::Error::new(io::ErrorKind::InvalidInput, "invalid control frame bound")
            })?;
        let mut stream = super::super::connect::connect_before_deadline(path, deadline)
            .map_err(|error| mode.error("connect", error))?;
        stream
            .set_nonblocking(/*nonblocking*/ true)
            .map_err(|error| mode.error("connect", error))?;
        super::super::peer_identity::ensure_process_peer(&stream, expected_pid)
            .map_err(|error| mode.error("peer_identity", error))?;
        // Binding the connected peer precedes the retained lifetime check.
        // An ended adopted lifetime must never send another control frame.
        if let Some(reference) = reference
            && reference
                .exited()
                .map_err(|error| mode.error("process_lifetime", error))?
        {
            return Err(mode.error("process_lifetime", io::Error::from(io::ErrorKind::NotFound)));
        }
        remaining(deadline).map_err(|error| mode.error("write_request", error))?;
        let mut unsent = request;
        while !unsent.is_empty() {
            remaining(deadline).map_err(|error| mode.error("write_request", error))?;
            // SAFETY: live nonblocking socket and the readable request slice.
            let count = unsafe {
                libc::send(
                    stream.as_raw_fd(),
                    unsent.as_ptr().cast(),
                    unsent.len(),
                    libc::MSG_NOSIGNAL,
                )
            };
            let error = (count < 0).then(io::Error::last_os_error);
            remaining(deadline).map_err(|error| mode.error("write_request", error))?;
            if let Some(error) = error {
                match error.kind() {
                    io::ErrorKind::Interrupted => continue,
                    io::ErrorKind::WouldBlock => wait(&stream, libc::POLLOUT, deadline)
                        .map_err(|error| mode.error("write_request", error))?,
                    _ => return Err(mode.error("write_request", error)),
                }
            } else if count == 0 {
                return Err(mode.error(
                    "write_request",
                    io::Error::new(io::ErrorKind::WriteZero, "control socket write stopped"),
                ));
            } else {
                unsent = &unsent[count as usize..];
            }
        }
        remaining(deadline).map_err(|error| mode.error("write_request", error))?;
        if let RequestMode::HalfClose = mode {
            super::super::finish_control_request(stream.shutdown(Shutdown::Write))?;
        }
        // Agentd answers a complete newline frame. Drain keeps the write half
        // open and reads with the original exchange deadline and peer binding.
        super::read_response(&mut stream, limit, deadline)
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
            remaining(deadline)?;
            let bound = chunk.len().min(limit - response.len());
            let result = stream.read(&mut chunk[..bound]);
            remaining(deadline)?;
            match result {
                Ok(0) => break,
                Ok(count) => {
                    if let Some(end) = chunk[..count].iter().position(|byte| *byte == b'\n') {
                        response.extend_from_slice(&chunk[..=end]);
                        break;
                    }
                    response.extend_from_slice(&chunk[..count]);
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    wait(stream, libc::POLLIN, deadline)?;
                }
                Err(error) => return Err(error),
            }
        }
        remaining(deadline)?;
        Ok(response)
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
    #[cfg(any(target_os = "linux", target_os = "macos"))]
    {
        platform::exchange_frame(
            path,
            expected_pid,
            reference,
            request,
            maximum,
            budget,
            mode,
        )
    }
    #[cfg(not(any(target_os = "linux", target_os = "macos")))]
    {
        let _ = (
            path,
            expected_pid,
            reference,
            request,
            maximum,
            budget,
            mode,
        );
        Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "bounded control transport is unsupported",
        ))
    }
}

pub(super) fn read_response(
    stream: &mut UnixStream,
    limit: usize,
    deadline: Instant,
) -> io::Result<Vec<u8>> {
    #[cfg(any(target_os = "linux", target_os = "macos"))]
    {
        platform::read_response(stream, limit, deadline)
    }
    #[cfg(not(any(target_os = "linux", target_os = "macos")))]
    {
        let _ = (stream, limit, deadline);
        Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "bounded control transport is unsupported",
        ))
    }
}

#[cfg(all(test, any(target_os = "linux", target_os = "macos")))]
#[path = "unix_control_io_tests.rs"]
mod tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "unix_control_io_linux_tests.rs"]
mod linux_tests;
