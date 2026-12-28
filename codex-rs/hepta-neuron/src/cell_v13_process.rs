//! Bounded V13 phase transport. Interpreter identity is an opened ELF;
//! argv0 preserves the explicitly selected Python environment. Only the owned
//! child is interrupted; no model or owner pathname crosses the input boundary.

use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use crate::CellGenerationErrorV2;
use crate::cell_joint_process::elapsed_micros;
use crate::cell_joint_process::executable_digest;
use crate::cell_v13_protocol::MAX_PROCESS_RESULT_BYTES;

#[path = "cell_v13_process_custody.rs"]
mod custody;

use custody::ChildCustody;
use custody::ChildCustodyTable;

const MAX_STDERR_BYTES: usize = 16 * 1024;
// Unknown native operations consume their original slots. Capacity is reserved
// before spawn and never reclaimed from a timeout, kill or failed wait.
static RETAINED_CHILDREN: ChildCustodyTable<64> = ChildCustodyTable::new();

pub(crate) enum ProcessStatus {
    Succeeded,
    Failed,
    Cancelled,
    Deadline,
}

pub(crate) struct ProcessObservation {
    pub status: ProcessStatus,
    pub stdout: Vec<u8>,
    pub wall_micros: u64,
    pub communication_bytes: u64,
}

pub(crate) struct ProcessRequest<'a> {
    pub executable: &'a File,
    pub executable_digest: [u8; 32],
    pub interpreter_argv0: &'a std::path::Path,
    pub script: &'a str,
    pub payload: Vec<u8>,
    pub cancellation: &'a AtomicBool,
    pub deadline_micros: u64,
    pub wall_limit: Duration,
    pub clock: &'a (dyn Fn() -> u64 + Send + Sync),
    pub resources: Arc<dyn Send + Sync>,
}

fn bounded_read(
    mut input: impl Read,
    maximum: usize,
    overflow: &AtomicBool,
    transferred: &AtomicU64,
) -> std::io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    let mut buffer = [0; 8192];
    loop {
        let limit = buffer.len().min(maximum + 1 - bytes.len());
        let count = match input.read(&mut buffer[..limit]) {
            Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
            value => value?,
        };
        if count == 0 {
            return Ok(bytes);
        }
        transferred.fetch_add(count as u64, Ordering::Relaxed);
        bytes.extend_from_slice(&buffer[..count]);
        if bytes.len() > maximum {
            overflow.store(true, Ordering::Release);
            return Err(std::io::Error::other("bounded proposal pipe exceeded"));
        }
    }
}

#[cfg(target_os = "linux")]
pub(crate) fn run(
    request: ProcessRequest<'_>,
) -> Result<ProcessObservation, CellGenerationErrorV2> {
    use std::os::unix::process::CommandExt;

    let started = Instant::now();
    if executable_digest(request.executable)? != request.executable_digest {
        return Err(CellGenerationErrorV2::InvalidBinding);
    }
    let mut last_clock = (request.clock)();
    if last_clock == 0 {
        return Err(CellGenerationErrorV2::Unavailable);
    }
    if request.cancellation.load(Ordering::Acquire)
        || last_clock >= request.deadline_micros
        || started.elapsed() >= request.wall_limit
    {
        return Ok(ProcessObservation {
            status: if request.cancellation.load(Ordering::Acquire) {
                ProcessStatus::Cancelled
            } else {
                ProcessStatus::Deadline
            },
            stdout: Vec::new(),
            wall_micros: elapsed_micros(started)?,
            communication_bytes: 0,
        });
    }
    // Resolve the already opened inode in the parent's procfs. The File stays
    // alive through wait; pathname replacement cannot switch the executable.
    let path = crate::cell_joint_process::opened_file_proc_path(request.executable)?;
    let mut command = Command::new(path);
    command
        .arg0(request.interpreter_argv0)
        .args(["-I", "-B", "-c"])
        .arg(request.script)
        .env_clear()
        .env("LC_ALL", "C")
        .env("OPENBLAS_NUM_THREADS", "1")
        .env("OMP_NUM_THREADS", "1")
        .env("TOKENIZERS_PARALLELISM", "false")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    let mut owned_child = ChildCustody::reserve(&RETAINED_CHILDREN, Arc::clone(&request.resources))
        .map_err(|error| {
            if error.kind() == std::io::ErrorKind::WouldBlock {
                CellGenerationErrorV2::Capacity
            } else {
                CellGenerationErrorV2::Unavailable
            }
        })?;
    match owned_child.spawn(&mut command) {
        Ok(()) => {}
        Err(_) => {
            return Ok(ProcessObservation {
                status: ProcessStatus::Failed,
                stdout: Vec::new(),
                wall_micros: elapsed_micros(started)?,
                communication_bytes: 0,
            });
        }
    };
    let (mut stdin, stdout, stderr) = owned_child
        .take_pipes()
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    let overflow = Arc::new(AtomicBool::new(false));
    let transferred = Arc::new(AtomicU64::new(0));
    let (input_tx, input_rx) = mpsc::sync_channel(1);
    let input_count = Arc::clone(&transferred);
    let input_lifetime = Arc::clone(&request.resources);
    let input_thread = thread::Builder::new()
        .name("v13-proposal-input".into())
        .spawn(move || {
            let _lifetime = input_lifetime;
            let result = (|| {
                let mut left = request.payload.as_slice();
                while !left.is_empty() {
                    let count = match stdin.write(left) {
                        Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
                        value => value?,
                    };
                    if count == 0 {
                        return Err(std::io::Error::other("proposal stdin closed"));
                    }
                    input_count.fetch_add(count as u64, Ordering::Relaxed);
                    left = &left[count..];
                }
                stdin.flush()
            })();
            drop(stdin);
            let _ = input_tx.send(result);
        })
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    let (output_tx, output_rx) = mpsc::sync_channel(1);
    let output_overflow = Arc::clone(&overflow);
    let output_count = Arc::clone(&transferred);
    let output_lifetime = Arc::clone(&request.resources);
    let output_thread = thread::Builder::new()
        .name("v13-proposal-output".into())
        .spawn(move || {
            let _lifetime = output_lifetime;
            let _ = output_tx.send(bounded_read(
                stdout,
                MAX_PROCESS_RESULT_BYTES,
                &output_overflow,
                &output_count,
            ));
        })
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    let (error_tx, error_rx) = mpsc::sync_channel(1);
    let error_overflow = Arc::clone(&overflow);
    let error_count = Arc::clone(&transferred);
    let error_lifetime = Arc::clone(&request.resources);
    let error_thread = thread::Builder::new()
        .name("v13-proposal-errors".into())
        .spawn(move || {
            let _lifetime = error_lifetime;
            let _ = error_tx.send(bounded_read(
                stderr,
                MAX_STDERR_BYTES,
                &error_overflow,
                &error_count,
            ));
        })
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;

    let mut interruption = None;
    let mut termination_started = None;
    let status = loop {
        let now = (request.clock)();
        if interruption.is_none() {
            interruption = if request.cancellation.load(Ordering::Acquire) {
                Some(ProcessStatus::Cancelled)
            } else if now < last_clock {
                Some(ProcessStatus::Failed)
            } else if now >= request.deadline_micros || started.elapsed() >= request.wall_limit {
                Some(ProcessStatus::Deadline)
            } else if overflow.load(Ordering::Acquire) {
                Some(ProcessStatus::Failed)
            } else {
                None
            };
            if interruption.is_some() {
                termination_started = Some(Instant::now());
                owned_child
                    .request_stop()
                    .map_err(|_| CellGenerationErrorV2::Unavailable)?;
            }
        }
        last_clock = now;
        if let Some(exit) = owned_child
            .try_wait()
            .map_err(|_| CellGenerationErrorV2::Unavailable)?
        {
            break interruption.unwrap_or(if exit.success() {
                ProcessStatus::Succeeded
            } else {
                ProcessStatus::Failed
            });
        }
        if termination_started
            .is_some_and(|started: Instant| started.elapsed() >= Duration::from_secs(1))
        {
            // SIGKILL is intent, not a terminal observation. Drop transfers the
            // owned process to a reaper; the original durable slot stays unknown.
            return Err(CellGenerationErrorV2::Unavailable);
        }
        thread::park_timeout(Duration::from_millis(2));
    };
    // A qualified pure proposal binary cannot leave descendants holding pipes.
    // If that contract is broken, preserve an unknown result instead of waiting
    // indefinitely or treating the leader's exit as complete model evidence.
    let timeout = Duration::from_secs(1);
    let written = input_rx
        .recv_timeout(timeout)
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    let output = output_rx
        .recv_timeout(timeout)
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    let errors = error_rx
        .recv_timeout(timeout)
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    input_thread
        .join()
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    output_thread
        .join()
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    error_thread
        .join()
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    if executable_digest(request.executable).map_err(|_| CellGenerationErrorV2::Unavailable)?
        != request.executable_digest
    {
        return Err(CellGenerationErrorV2::Unavailable);
    }
    let status = if matches!(status, ProcessStatus::Succeeded)
        && (written.is_err() || output.is_err() || errors.is_err())
    {
        ProcessStatus::Failed
    } else {
        status
    };
    Ok(ProcessObservation {
        status,
        stdout: output.unwrap_or_default(),
        wall_micros: elapsed_micros(started)?,
        communication_bytes: transferred.load(Ordering::Relaxed),
    })
}

#[cfg(not(target_os = "linux"))]
pub(crate) fn run(
    _request: ProcessRequest<'_>,
) -> Result<ProcessObservation, CellGenerationErrorV2> {
    Err(CellGenerationErrorV2::Unavailable)
}

#[cfg(test)]
#[path = "cell_v13_process_tests.rs"]
mod tests;

#[cfg(all(test, target_os = "linux"))]
#[path = "cell_v13_process_custody_tests.rs"]
mod custody_tests;
