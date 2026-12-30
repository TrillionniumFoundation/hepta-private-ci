//! Unix endpoints keep the existing piped-stdio + fcntl behavior.

use std::os::fd::AsFd;
use std::process::Child;
use std::process::ChildStderr;
use std::process::ChildStdin;
use std::process::ChildStdout;
use std::process::Command;
use std::process::Stdio;

use rustix::fs::OFlags;
use rustix::fs::fcntl_getfl;
use rustix::fs::fcntl_setfl;

pub(super) struct Pipes;

impl Pipes {
    pub(super) fn configure(command: &mut Command) -> Self {
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        Self
    }

    pub(super) fn into_io(
        self,
        child: &mut Child,
    ) -> Result<(ChildStdin, ChildStdout, ChildStderr), String> {
        let (Some(stdin), Some(stdout), Some(stderr)) =
            (child.stdin.take(), child.stdout.take(), child.stderr.take())
        else {
            return Err("worker pipe absent".to_string());
        };
        for fd in [stdin.as_fd(), stdout.as_fd(), stderr.as_fd()] {
            fcntl_getfl(fd)
                .and_then(|flags| fcntl_setfl(fd, flags | OFlags::NONBLOCK))
                .map_err(|error| format!("worker pipe nonblocking setup failed: {error}"))?;
        }
        Ok((stdin, stdout, stderr))
    }
}
