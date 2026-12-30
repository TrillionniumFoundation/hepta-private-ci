//! Write the original Unix service pipe inside its caller's authority scope.
//!
//! No worker owns the remainder of a frame after this function returns. A
//! deadline cannot retract bytes already accepted by the pipe, so every
//! uncertain outcome remains indeterminate and the transport closes its input.

use std::io;
use std::io::Write;
use std::process::ChildStdin;
use std::time::Duration;
use std::time::Instant;

use rustix::event::PollFd;
use rustix::event::PollFlags;
use rustix::event::Timespec;
use rustix::event::poll;
use rustix::fs::OFlags;
use rustix::fs::fcntl_getfl;
use rustix::fs::fcntl_setfl;

use super::BrowserServoError;

pub(super) fn write_frame_until(
    stdin: &mut ChildStdin,
    bytes: &[u8],
    deadline: Instant,
) -> Result<(), BrowserServoError> {
    remaining(deadline)?;
    // Preserve all existing status flags on this exact pipe description. No
    // descriptor is reopened, cloned, or handed to a background writer.
    let flags = fcntl_getfl(&*stdin).map_err(|error| {
        BrowserServoError::Indeterminate(format!(
            "Browser private-channel status read failed: {error}"
        ))
    })?;
    remaining(deadline)?;
    fcntl_setfl(&*stdin, flags | OFlags::NONBLOCK).map_err(|error| {
        BrowserServoError::Indeterminate(format!(
            "Browser private-channel nonblocking setup failed: {error}"
        ))
    })?;

    let mut written = 0;
    while written < bytes.len() {
        remaining(deadline)?;
        match stdin.write(&bytes[written..]) {
            Ok(0) => {
                return Err(BrowserServoError::Indeterminate(
                    "Browser private-channel write made no progress".into(),
                ));
            }
            Ok(count) => written += count,
            Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                wait_writable(stdin, deadline)?;
            }
            Err(error) => {
                return Err(BrowserServoError::Indeterminate(format!(
                    "Browser private-channel write failed: {error}"
                )));
            }
        }
    }
    remaining(deadline)?;
    // ChildStdin is unbuffered: the pinned standard-library flush is a no-op.
    // Keep the original write-all-then-flush sequence on the original handle.
    stdin.flush().map_err(|error| {
        BrowserServoError::Indeterminate(format!("Browser private-channel flush failed: {error}"))
    })?;
    remaining(deadline)?;
    Ok(())
}

fn wait_writable(stdin: &ChildStdin, deadline: Instant) -> Result<(), BrowserServoError> {
    loop {
        let timeout = Timespec::try_from(remaining(deadline)?).map_err(|error| {
            BrowserServoError::Indeterminate(format!(
                "Browser private-channel write timeout is not representable: {error}"
            ))
        })?;
        let mut descriptors = [PollFd::new(stdin, PollFlags::OUT)];
        match poll(&mut descriptors, Some(&timeout)) {
            Ok(0) => {}
            Ok(_) => {
                let events = descriptors[0].revents();
                if events.intersects(PollFlags::ERR | PollFlags::HUP)
                    || !events.contains(PollFlags::OUT)
                {
                    return Err(BrowserServoError::Indeterminate(
                        "Browser private-channel pipe is no longer writable".into(),
                    ));
                }
                // Readiness is not permission to extend the original cutoff.
                // The caller checks it again before the next write syscall.
                return Ok(());
            }
            Err(rustix::io::Errno::INTR) => {}
            Err(error) => {
                return Err(BrowserServoError::Indeterminate(format!(
                    "Browser private-channel write readiness failed: {error}"
                )));
            }
        }
    }
}

fn remaining(deadline: Instant) -> Result<Duration, BrowserServoError> {
    deadline
        .checked_duration_since(Instant::now())
        .filter(|duration| !duration.is_zero())
        .ok_or_else(|| {
            BrowserServoError::Indeterminate(
                "Browser private-channel write deadline exceeded".into(),
            )
        })
}
