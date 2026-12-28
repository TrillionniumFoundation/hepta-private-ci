//! One fixed native process group, bounded stdin/stdout/stderr and one deadline.

use std::io;
use std::io::Read;
use std::io::Write;
use std::os::fd::AsFd;
use std::os::unix::process::CommandExt;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use rustix::fs::OFlags;
use rustix::process::Pid;
use rustix::process::Signal;
use rustix::process::WaitId;
use rustix::process::WaitIdOptions;

use super::config::NativeProfile;

const MAX_CAPTURE_BYTES: usize = 128 * 1024;
const POLL_INTERVAL: Duration = Duration::from_millis(2);

pub(crate) struct Capture {
    pub(crate) stdout: Vec<u8>,
    pub(crate) success: bool,
}

struct Cancellation(Arc<AtomicBool>);
impl Drop for Cancellation {
    fn drop(&mut self) {
        self.0.store(true, Ordering::Release);
    }
}

pub(super) async fn invoke(
    profile: Arc<NativeProfile>,
    operation: &'static str,
    packet: Vec<u8>,
) -> Option<Capture> {
    // Freeze the one budget before queueing: worker scheduling and preflight
    // cannot renew a deadline or cause a late native process to be spawned.
    let deadline = Instant::now().checked_add(profile.timeout())?;
    invoke_before(profile, operation, packet, deadline).await
}

/// A dispatch preflight and submit share this deadline; the second process
/// cannot renew time already spent checking the original closed namespace.
pub(super) async fn invoke_before(
    profile: Arc<NativeProfile>,
    operation: &'static str,
    packet: Vec<u8>,
    deadline: Instant,
) -> Option<Capture> {
    pon_qualification_phase!("native.queue.enter operation={operation}");
    // Own the one slot before enqueueing. A cancelled control future must not
    // release it while its blocking closure still occupies the global queue.
    let admission = match Arc::clone(&profile.gate).try_acquire_owned() {
        Ok(admission) => admission,
        Err(_) => {
            pon_qualification_phase!("native.queue.admission.refused operation={operation}");
            return None;
        }
    };
    let cancelled = Cancellation(Arc::new(AtomicBool::new(false)));
    let flag = Arc::clone(&cancelled.0);
    // Cancelling this await signals the owning blocking worker. That worker
    // signals its process group and reaps its direct child, including when pipe
    // writers are blocked. Reparented descendants are not children we can reap.
    tokio::task::spawn_blocking(move || {
        // This guard lasts through process reaping and private-temp cleanup,
        // including early exits when the queued caller has been cancelled.
        let _admission = admission;
        pon_qualification_phase!("native.worker.enter operation={operation}");
        check_budget(deadline, &flag).ok()?;
        pon_qualification_phase!("native.worker.admission.held operation={operation}");
        profile.check_closed().ok()?;
        pon_qualification_phase!("native.worker.closed_namespace.checked operation={operation}");
        check_budget(deadline, &flag).ok()?;
        let temporary = tempfile::Builder::new()
            .prefix("hepta-pon-call-")
            .tempdir_in(&profile.configuration.observation_temp_root)
            .ok()?;
        pon_qualification_phase!("native.worker.private_temp.created operation={operation}");
        check_budget(deadline, &flag).ok()?;
        #[cfg(test)]
        profile.run_entries.fetch_add(1, Ordering::Relaxed);
        let result = run(
            profile.command(operation, temporary.path()),
            &packet,
            deadline,
            &flag,
        );
        pon_qualification_phase!(
            "native.worker.run.end operation={operation} ok={} error_kind={:?}",
            result.is_ok(),
            result.as_ref().err().map(io::Error::kind)
        );
        // The worker owns this outer directory. After signalling the group and
        // reaping its direct child, clean only this call's snapshots, even on
        // deadline or cancellation. Filesystem cleanup itself is cooperative.
        let cleaned = temporary.close();
        pon_qualification_phase!(
            "native.worker.private_temp.cleaned operation={operation} ok={}",
            cleaned.is_ok()
        );
        profile.check_identity().ok()?;
        pon_qualification_phase!("native.worker.identity.checked operation={operation}");
        check_budget(deadline, &flag).ok()?;
        cleaned.ok()?;
        result.ok()
    })
    .await
    .ok()
    .flatten()
}

struct ProcessGroup {
    child: Child,
    pid: Pid,
    reaped: bool,
}

impl ProcessGroup {
    fn stop_and_reap(&mut self) -> io::Result<std::process::ExitStatus> {
        // The direct child has never been reaped. Its PID therefore cannot be
        // reused for an unrelated process group between this signal and wait.
        pon_qualification_phase!("native.child.reap.begin pid={}", self.child.id());
        let _ = rustix::process::kill_process_group(self.pid, Signal::KILL);
        let _ = self.child.kill();
        let result = self.child.wait();
        self.reaped = result.is_ok();
        pon_qualification_phase!("native.child.reap.end reaped={}", self.reaped);
        result
    }
}

impl Drop for ProcessGroup {
    fn drop(&mut self) {
        if !self.reaped {
            let _ = self.stop_and_reap();
        }
    }
}

pub(crate) fn run(
    mut command: Command,
    packet: &[u8],
    deadline: Instant,
    cancelled: &AtomicBool,
) -> io::Result<Capture> {
    pon_qualification_phase!("native.child.spawn.preflight");
    check_budget(deadline, cancelled)?;
    command
        .process_group(0)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    let child = command.spawn()?;
    pon_qualification_phase!("native.child.spawned pid={}", child.id());
    let pid = Pid::from_raw(
        i32::try_from(child.id()).map_err(|_| io::Error::other("native pid overflow"))?,
    )
    .ok_or_else(|| io::Error::other("invalid native pid"))?;
    let mut group = ProcessGroup {
        child,
        pid,
        reaped: false,
    };
    let mut input = group.child.stdin.take();
    let mut stdout = group
        .child
        .stdout
        .take()
        .ok_or_else(|| io::Error::other("missing native stdout"))?;
    let mut stderr = group
        .child
        .stderr
        .take()
        .ok_or_else(|| io::Error::other("missing native stderr"))?;
    nonblocking(
        input
            .as_ref()
            .ok_or_else(|| io::Error::other("missing native stdin"))?,
    )?;
    nonblocking(&stdout)?;
    nonblocking(&stderr)?;
    let mut output = Vec::new();
    let mut discarded = Vec::new();
    let mut written = 0;
    let mut stdout_closed = false;
    let mut stderr_closed = false;
    loop {
        check_budget(deadline, cancelled)?;
        if let Some(stdin) = input.as_mut() {
            match stdin.write(&packet[written..]) {
                Ok(count) => {
                    written += count;
                    if written == packet.len() {
                        input.take();
                    }
                }
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {}
                Err(error) if error.kind() == io::ErrorKind::BrokenPipe => {
                    input.take();
                }
                Err(error) => return Err(error),
            }
        }
        if !stdout_closed {
            stdout_closed = drain(&mut stdout, &mut output, discarded.len())?;
        }
        if !stderr_closed {
            stderr_closed = drain(&mut stderr, &mut discarded, output.len())?;
        }
        // Observe termination without reaping, so the group identity remains
        // reserved until pipe draining and descendant cleanup have completed.
        let exited = rustix::process::waitid(
            WaitId::Pid(pid),
            WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
        )
        .map_err(io::Error::from)?
        .is_some();
        if exited && stdout_closed && stderr_closed {
            let status = group.stop_and_reap()?;
            pon_qualification_phase!(
                "native.child.complete success={} sent={} stdout={} stderr={}",
                status.success(),
                written,
                output.len(),
                discarded.len()
            );
            return Ok(Capture {
                stdout: output,
                success: status.success() && written == packet.len(),
            });
        }
        thread::sleep(POLL_INTERVAL.min(deadline.saturating_duration_since(Instant::now())));
    }
}

fn check_budget(deadline: Instant, cancelled: &AtomicBool) -> io::Result<()> {
    if Instant::now() >= deadline || cancelled.load(Ordering::Acquire) {
        pon_qualification_phase!(
            "native.budget.rejected expired={} cancelled={}",
            Instant::now() >= deadline,
            cancelled.load(Ordering::Acquire)
        );
        return Err(io::Error::new(
            io::ErrorKind::TimedOut,
            "native call deadline or cancellation",
        ));
    }
    Ok(())
}

fn nonblocking(fd: impl AsFd) -> io::Result<()> {
    let flags = rustix::fs::fcntl_getfl(&fd).map_err(io::Error::from)?;
    rustix::fs::fcntl_setfl(fd, flags | OFlags::NONBLOCK).map_err(io::Error::from)
}

fn drain(reader: &mut impl Read, output: &mut Vec<u8>, other_bytes: usize) -> io::Result<bool> {
    let mut buffer = [0; 8192];
    for _ in 0..4 {
        match reader.read(&mut buffer) {
            Ok(0) => return Ok(true),
            Ok(count) => {
                if count > MAX_CAPTURE_BYTES.saturating_sub(output.len() + other_bytes) {
                    return Err(io::Error::other("native combined output bound exceeded"));
                }
                output.extend_from_slice(&buffer[..count]);
            }
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => return Ok(false),
            Err(error) => return Err(error),
        }
    }
    Ok(false)
}

#[cfg(test)]
#[path = "process_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "process_admission_tests.rs"]
mod admission_tests;
