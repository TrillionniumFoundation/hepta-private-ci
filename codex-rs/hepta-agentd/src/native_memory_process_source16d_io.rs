//! Explicit Source environment and private receipts with retained current Child custody.
//! Group cleanup is observed before reaping and shares the original absolute budget.

#[path = "native_memory_process_source16d_group.rs"]
mod group;

use std::process::ExitStatus;
use std::time::Duration;
use std::time::Instant;

use super::custody::write_private_receipt as write_receipt;
use group::GroupCustody;
use std::ffi::OsString;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::process::CommandExt;
use std::process::Command;
use std::thread;

use super::pipes::Pipes;

use codex_hepta_types::Digest32;

use crate::native_memory_types::NativeMemoryModelConfigV1;

use super::NativeMemoryProcessError;
use super::NativeMemoryProcessTerminal;

const OUTPUT_LIMIT: u64 = 65_536;
const RUNTIME_ENVIRONMENT: &[&str] = &[
    "PATH",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TMPDIR",
    "TMP",
    "TEMP",
    "SYSTEMROOT",
    "WINDIR",
    "LD_LIBRARY_PATH",
    "DYLD_LIBRARY_PATH",
];

pub(crate) fn execute_owned(
    config: &NativeMemoryModelConfigV1,
    input: Vec<u8>,
    cancellation: &tokio_util::sync::CancellationToken,
    environment: impl IntoIterator<Item = (OsString, OsString)>,
    before_spawn: impl FnOnce() -> Result<(), String>,
) -> Result<Vec<u8>, NativeMemoryProcessError> {
    let mut terminal = NativeMemoryProcessTerminal::NotStarted;
    match execute_tracked(
        config,
        input,
        cancellation,
        &mut terminal,
        environment,
        before_spawn,
    ) {
        Ok(output) if terminal == NativeMemoryProcessTerminal::Joined => Ok(output),
        Ok(_) => Err(NativeMemoryProcessError {
            message: "worker returned without a confirmed terminal state".to_string(),
            terminal: NativeMemoryProcessTerminal::Unconfirmed,
        }),
        Err(message) => Err(NativeMemoryProcessError { message, terminal }),
    }
}

fn execute_tracked(
    config: &NativeMemoryModelConfigV1,
    input: Vec<u8>,
    cancellation: &tokio_util::sync::CancellationToken,
    terminal: &mut NativeMemoryProcessTerminal,
    environment: impl IntoIterator<Item = (OsString, OsString)>,
    before_spawn: impl FnOnce() -> Result<(), String>,
) -> Result<Vec<u8>, String> {
    let worker = config
        .repo
        .join("scripts/memory_cell_native/native_worker.py");
    let launcher = config
        .repo
        .join("scripts/memory_cell_network/model_child.py");
    let verify = || -> Result<(), String> {
        for (path, pin) in [
            (&worker, &config.pins.worker_sha256),
            (&launcher, &config.pins.launcher_sha256),
        ] {
            let file = std::fs::File::open(path).map_err(|e| e.to_string())?;
            if Digest32::of_reader(file, 256 * 1024)
                .map_err(|e| e.to_string())?
                .to_string()
                != *pin
            {
                return Err(
                    "worker or parent-death launcher differs from retained bytes".to_string(),
                );
            }
        }
        Ok(())
    };
    verify()?;
    if cancellation.is_cancelled() {
        return Err("native owner is closed before worker startup".to_string());
    }
    let directory = config
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    std::fs::DirBuilder::new()
        .mode(0o700)
        .create(&directory)
        .map_err(|e| e.to_string())?;
    write_receipt(&directory.join("request.json"), &input)?;
    let deadline = Instant::now() + Duration::from_millis(config.timeout_millis);
    let mut custody = GroupCustody::reserve(cancellation, &directory)?;
    let mut command = Command::new(&config.python);
    command
        .args(["-I", "-B"])
        .arg(&launcher)
        .arg("--parent-pid")
        .arg(std::process::id().to_string())
        .arg(&worker)
        .env_clear()
        .envs(environment.into_iter().filter(|(key, _)| {
            key.to_str().is_some_and(|key| {
                RUNTIME_ENVIRONMENT
                    .iter()
                    .any(|allowed| key.eq_ignore_ascii_case(allowed))
            })
        }))
        .env("HF_HUB_OFFLINE", "1")
        .env("TRANSFORMERS_OFFLINE", "1")
        .env("HF_HUB_DISABLE_TELEMETRY", "1")
        .env("TOKENIZERS_PARALLELISM", "false")
        .env("OMP_NUM_THREADS", "2");
    command.process_group(0);
    let pipes = Pipes::configure(&mut command);
    if cancellation.is_cancelled() {
        return Err("native owner is closed".to_string());
    }
    // All pinned-file hashing and request persistence above precede this last
    // current-owner check. It observes current authority; it is not an atomic
    // lease over future process execution or proof of loaded dependency bytes.
    before_spawn()?;
    // The owner callback itself may observe or trigger cancellation.
    if cancellation.is_cancelled() {
        return Err("native owner is closed".to_string());
    }
    if Instant::now() >= deadline {
        return Err("worker deadline expired before spawn".to_string());
    }
    *terminal = NativeMemoryProcessTerminal::Unconfirmed;
    let pid = custody.spawn(&mut command)?;
    // Command owns its original Stdio handles. Close those parent copies now;
    // only the real child and its descendants may retain the child endpoints.
    drop(command);
    let mut io = communicate(&mut custody, &input, cancellation, deadline, pipes);
    let cleanup = custody.finish();
    if cleanup.status.is_some() {
        io.status = cleanup.status;
    }
    if let Some(error) = cleanup.error {
        io.failure.get_or_insert(error);
    }
    // Preserve the original terminal distinction: a reaped direct child
    // alone does not prove EOF when descendants may retain inherited pipes.
    if !cleanup.pending
        && !custody.inner.wait_failed
        && custody.error.is_none()
        && io.status.is_some()
        && io.stdout_eof
        && io.stderr_eof
    {
        *terminal = NativeMemoryProcessTerminal::Joined;
    }
    let output = io.output;
    let errors = io.errors;
    write_receipt(&directory.join("stdout.json"), &output)?;
    write_receipt(&directory.join("stderr.log"), &errors)?;

    let verified = (|| {
        if cleanup.pending
            || io.failure.is_some()
            || custody.error.is_some()
            || !io.status.is_some_and(|status| status.success())
            || !io.stdin_completed
            || !io.stdout_eof
            || !io.stderr_eof
            || output.len() > 65_536
            || errors.len() > 65_536
        {
            return Err("worker process or bounded I/O did not complete".to_string());
        }
        let first_line = errors
            .split(|byte| *byte == b'\n')
            .next()
            .ok_or("parent-death receipt absent")?;
        let bootstrap: serde_json::Value =
            serde_json::from_slice(first_line).map_err(|e| e.to_string())?;
        if bootstrap["pid"] != pid
            || bootstrap["parent_pid"] != std::process::id()
            || bootstrap["expected_parent_pid"] != std::process::id()
            || (cfg!(target_os = "linux") && bootstrap["parent_death"]["status"] != "bound")
        {
            return Err("parent-death bootstrap differs from actual child".to_string());
        }
        verify()
    })();
    // Cancellation and the original deadline still classify failure after the
    // direct child has exited, while pipes drain and retained bytes are checked.
    let timed_out = io.timed_out || Instant::now() >= deadline;
    let owner_cancelled = cancellation.is_cancelled();
    let process = serde_json::json!({
        "pid": pid,
        "parent_pid": std::process::id(),
        "exit_code": io.status.and_then(|status| status.code()),
        "timed_out": timed_out,
        "owner_cancelled": owner_cancelled,
        "stdin_completed": io.stdin_completed,
        "stdout_bytes": output.len(),
        "stderr_bytes": errors.len(),
        "stdout_eof": io.stdout_eof,
        "stderr_eof": io.stderr_eof,
        "cleanup_pending": cleanup.pending,
        "wait_identity_uncertain": custody.inner.wait_failed,
        "process_reaped": io.status.is_some(),
        "unix_process_group_cleanup_attempted": custody.attempted,
        "process_group_error": custody.error,
        "io_error": io.failure,
        "verification_error": verified.as_ref().err(),
    });
    write_receipt(
        &directory.join("process.json"),
        &serde_json::to_vec(&process).map_err(|e| e.to_string())?,
    )?;
    if timed_out || owner_cancelled || cleanup.pending || verified.is_err() {
        return Err(format!(
            "worker failed: timeout={timed_out}, owner_cancelled={owner_cancelled}, cleanup_pending={}; bounded raw output retained in the host receipt directory",
            cleanup.pending,
        ));
    }
    // A cancellation concurrent with receipt persistence cannot publish output.
    if cancellation.is_cancelled() {
        return Err("native owner closed during process receipt persistence".to_string());
    }
    if Instant::now() >= deadline {
        return Err("worker deadline expired during process receipt persistence".to_string());
    }
    Ok(output)
}

#[derive(Default)]
struct ProcessIo {
    status: Option<ExitStatus>,
    output: Vec<u8>,
    errors: Vec<u8>,
    stdin_completed: bool,
    stdout_eof: bool,
    stderr_eof: bool,
    timed_out: bool,
    failure: Option<String>,
}

fn communicate(
    custody: &mut GroupCustody,
    input: &[u8],
    cancellation: &tokio_util::sync::CancellationToken,
    deadline: Instant,
    pipes: Pipes,
) -> ProcessIo {
    let mut result = ProcessIo::default();
    let Some(child) = custody.inner.child.as_mut() else {
        result.failure = Some("worker handle absent".to_string());
        return result;
    };
    let (stdin, mut stdout, mut stderr) = match pipes.into_io(child) {
        Ok(handles) => handles,
        Err(error) => {
            result.failure = Some(error);
            return result;
        }
    };
    let mut stdin = Some(stdin);
    let mut written = 0;
    loop {
        if cancellation.is_cancelled() {
            result.failure = Some("native owner is closed".to_string());
            break;
        }
        if Instant::now() >= deadline {
            result.timed_out = true;
            break;
        }
        let mut progressed = false;
        if written == input.len() {
            result.stdin_completed = true;
            drop(stdin.take());
        }
        if let Some(stdin) = stdin.as_mut() {
            let end = (written + 8192).min(input.len());
            match stdin.write(&input[written..end]) {
                Ok(0) => {
                    result.failure = Some("worker stdin write made no progress".to_string());
                    break;
                }
                Ok(count) => {
                    written += count;
                    progressed = true;
                }
                Err(error)
                    if matches!(
                        error.kind(),
                        std::io::ErrorKind::WouldBlock | std::io::ErrorKind::Interrupted
                    ) => {}
                Err(error) => {
                    result.failure = Some(error.to_string());
                    break;
                }
            }
        }
        if written == input.len() {
            result.stdin_completed = true;
            drop(stdin.take());
        }
        if !result.stdout_eof {
            match read_pipe(&mut stdout, &mut result.output) {
                Ok(ReadProgress::Bytes) => progressed = true,
                Ok(ReadProgress::End) => result.stdout_eof = true,
                Ok(ReadProgress::Pending) => {}
                Err(error) => {
                    result.failure = Some(format!("worker stdout: {error}"));
                    break;
                }
            }
        }
        if !result.stderr_eof {
            match read_pipe(&mut stderr, &mut result.errors) {
                Ok(ReadProgress::Bytes) => progressed = true,
                Ok(ReadProgress::End) => result.stderr_eof = true,
                Ok(ReadProgress::Pending) => {}
                Err(error) => {
                    result.failure = Some(format!("worker stderr: {error}"));
                    break;
                }
            }
        }
        if result.status.is_none() {
            match custody.poll_exit() {
                Ok(Some(status)) => {
                    result.status = Some(status);
                    progressed = true;
                }
                Ok(None) => {}
                Err(error) => {
                    result.failure = Some(error);
                    break;
                }
            }
        }
        if result.status.is_some()
            && result.stdin_completed
            && result.stdout_eof
            && result.stderr_eof
        {
            break;
        }
        if !progressed {
            thread::sleep(
                Duration::from_millis(/*millis*/ 10)
                    .min(deadline.saturating_duration_since(Instant::now())),
            );
        }
    }
    // These three parent handles are owned only by this invocation. Closing
    // them never waits for a descendant to close an inherited pipe end.
    drop(stdin);
    drop(stdout);
    drop(stderr);
    if result.status.is_none() && !custody.inner.wait_failed {
        if let Err(error) = custody.stop_group() {
            result.failure.get_or_insert(error);
        }
        while !custody.inner.wait_failed {
            match custody.poll_exit() {
                Ok(Some(status)) => {
                    result.status = Some(status);
                    break;
                }
                Ok(None) if Instant::now() < deadline && !cancellation.is_cancelled() => {
                    thread::sleep(
                        Duration::from_millis(10)
                            .min(deadline.saturating_duration_since(Instant::now())),
                    );
                }
                Ok(None) => break,
                Err(error) => {
                    result.failure.get_or_insert(error);
                    break;
                }
            }
        }
    }
    result
}

enum ReadProgress {
    Bytes,
    End,
    Pending,
}

fn read_pipe(reader: &mut impl Read, output: &mut Vec<u8>) -> std::io::Result<ReadProgress> {
    let mut bytes = [0_u8; 8192];
    let capacity = (65_537 - output.len()).min(bytes.len());
    match reader.read(&mut bytes[..capacity]) {
        Ok(0) => Ok(ReadProgress::End),
        Ok(count) => {
            output.extend_from_slice(&bytes[..count]);
            check_output_bound(output.len())?;
            Ok(ReadProgress::Bytes)
        }
        Err(error)
            if matches!(
                error.kind(),
                std::io::ErrorKind::WouldBlock | std::io::ErrorKind::Interrupted
            ) =>
        {
            Ok(ReadProgress::Pending)
        }
        Err(error) => Err(error),
    }
}

fn check_output_bound(length: usize) -> std::io::Result<()> {
    if length as u64 > OUTPUT_LIMIT {
        Err(std::io::Error::other("worker output exceeds bound"))
    } else {
        Ok(())
    }
}
