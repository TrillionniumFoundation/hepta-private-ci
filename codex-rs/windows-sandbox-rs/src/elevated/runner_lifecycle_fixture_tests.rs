//! Windows-only native lifecycle fixture. This child is the current test
//! executable, not an admitted managed runner. It uses the same post-spawn
//! broker loop and exact HANDLE custody without creating a filesystem witness.

use super::RunnerProcessOwner;
use super::capture::capture_parts;
use super::connect_pipe_with_timeout;
use super::create_runner_pipes;
use super::process;
use crate as sandbox;
use crate::ConsoleMode;
use crate::ElevatedSandboxProfileCaptureRequest;
use crate::PipeSpawnHandles;
use crate::StderrMode;
use crate::StdinMode;
use crate::ipc_framed::ErrorStage;
use crate::ipc_framed::Message;
use crate::runner_pipe::pipe_pair;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde::Serialize;
use std::collections::HashMap;
use std::fs;
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::os::windows::process::CommandExt;
use std::path::PathBuf;
use std::process::Command as ChildCommand;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::Mutex as StdMutex;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;
use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;

#[path = "../runner_lifecycle.rs"]
mod lifecycle;
#[path = "../bin/command_runner/win/output.rs"]
mod output;
#[path = "../bin/command_runner/win/process_observation.rs"]
mod process_observation;

const TERMINATION_WAIT_MS: u32 = crate::RUNNER_TERMINATION_WAIT_MS;
const CHILD_TEST: &str = "elevated::runner_client::lifecycle_fixture::broker_process";
const REQUEST_ENV: &str = "CODEX_NATIVE_LIFECYCLE_FIXTURE_REQUEST";
const PIPE_IN_ENV: &str = "CODEX_NATIVE_LIFECYCLE_FIXTURE_PIPE_IN";
const PIPE_OUT_ENV: &str = "CODEX_NATIVE_LIFECYCLE_FIXTURE_PIPE_OUT";

/// Data for an explicitly ordinary test process. No policy, account, filesystem
/// plan or authorization witness can be supplied to this test-only constructor.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Command {
    pub(crate) command: Vec<String>,
    pub(crate) cwd: PathBuf,
    pub(crate) env: HashMap<String, String>,
    pub(crate) log_dir: PathBuf,
    pub(crate) timeout_ms: Option<u64>,
    pub(crate) tty: bool,
    pub(crate) stdin_open: bool,
    pub(crate) use_private_desktop: bool,
}

/// Distinct from RunnerTransport: there is no conversion to a managed witness.
pub(crate) struct FixtureTransport {
    pipe_write: File,
    pipe_read: File,
    process: RunnerProcessOwner,
}

impl FixtureTransport {
    pub(crate) fn into_parts(self) -> (File, File, RunnerProcessOwner) {
        (self.pipe_write, self.pipe_read, self.process)
    }
}

/// Retain the actual child returned by Command::spawn and use the existing
/// native cleanup registry. A frame never substitutes for this process object.
pub(crate) fn spawn(mut request: Command) -> Result<FixtureTransport> {
    crate::env::normalize_null_device_env(&mut request.env);
    crate::env::ensure_non_interactive_pager(&mut request.env);
    crate::env::inherit_path_env(&mut request.env);
    crate::sandbox_utils::inject_git_safe_directory(&mut request.env, &request.cwd);
    fs::create_dir_all(&request.log_dir)?;
    let input = tempfile::TempDir::new()?;
    let request_path = input.path().join("request.json");
    fs::write(&request_path, serde_json::to_vec(&request)?)?;

    let admission = process::admit_runner()?;
    let username = std::env::var("USERNAME").context("current Windows fixture username")?;
    let (pipe_in_name, pipe_out_name) = pipe_pair();
    let (pipe_in, pipe_out) = create_runner_pipes(&pipe_in_name, &pipe_out_name, &username)?;
    let stderr = File::create(request.log_dir.join("lifecycle-broker.stderr.log"))?;
    let mut child = ChildCommand::new(std::env::current_exe()?)
        .args(["--exact", CHILD_TEST, "--nocapture", "--test-threads=1"])
        .env(REQUEST_ENV, &request_path)
        .env(PIPE_IN_ENV, &pipe_in_name)
        .env(PIPE_OUT_ENV, &pipe_out_name)
        .current_dir(&request.cwd)
        .creation_flags(CREATE_NO_WINDOW)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::from(stderr))
        .spawn()?;
    let handle = match child.as_handle().try_clone_to_owned() {
        Ok(handle) => handle,
        Err(error) => {
            let _ = child.kill();
            let _ = child.wait();
            return Err(error.into());
        }
    };
    let expected_runner_pid = child.id();
    let mut owner = RunnerProcessOwner::from_admission(handle, admission);
    let startup = (|| -> Result<(File, File)> {
        connect_pipe_with_timeout(
            pipe_in.as_raw_handle() as HANDLE,
            expected_runner_pid,
            "fixture-pipe-in",
        )?;
        connect_pipe_with_timeout(
            pipe_out.as_raw_handle() as HANDLE,
            expected_runner_pid,
            "fixture-pipe-out",
        )?;
        let mut pipe_write = File::from(pipe_in);
        let mut pipe_read = File::from(pipe_out);
        // Match send_spawn_request: bind the original budget after pipe setup,
        // immediately before the command may start. Connection alone is not start.
        owner.arm_timeout(request.timeout_ms)?;
        pipe_write.write_all(&[1])?;
        let frame = owner
            .read_frame(&mut pipe_read, || false)?
            .context("fixture broker pipe closed before spawn_ready")?;
        match frame.message {
            Message::SpawnReady { .. } => {}
            Message::Error { payload } => anyhow::bail!(
                "fixture broker failed during {:?}: {}",
                payload.stage,
                payload.message
            ),
            other => anyhow::bail!("expected fixture spawn_ready, got {other:?}"),
        }
        Ok((pipe_write, pipe_read))
    })();
    let (pipe_write, pipe_read) = match startup {
        Ok(parts) => parts,
        Err(error) => return Err(owner.reconcile_failure(error)),
    };
    super::capture_runner_exit_probe::retain_spawned_handle(child.as_raw_handle() as HANDLE);
    // The same process object remains owned by RunnerProcessOwner and custody.
    drop(child);
    Ok(FixtureTransport {
        pipe_write,
        pipe_read,
        process: owner,
    })
}

/// Retain the original capture command/limits/cancellation inputs while moving
/// only its lifecycle observation to this explicit test process. Permission
/// fields in the historical request do not grant a managed launch here.
pub(crate) fn capture(
    request: ElevatedSandboxProfileCaptureRequest<'_>,
) -> Result<crate::windows_impl::CaptureResult> {
    let transport = spawn(Command {
        command: request.command,
        cwd: request.cwd.to_path_buf(),
        env: request.env_map,
        log_dir: request.codex_home.to_path_buf(),
        timeout_ms: request.timeout_ms,
        tty: false,
        stdin_open: false,
        use_private_desktop: request.use_private_desktop,
    })?;
    capture_parts(transport.into_parts(), request.cancellation)
}

fn spawn_command(request: &Command) -> Result<lifecycle::IpcSpawnedProcess<OwnedHandle>> {
    // This is the actual test process's primary token. The low-level helpers
    // document that they do not provide permission-profile admission.
    let token = unsafe {
        OwnedHandle::from_raw_handle(crate::token::get_current_token_for_restriction()? as _)
    };
    let mut conpty_owner = None;
    let mut inactive_tty_input = None;
    let mut hpc_handle = None;
    let mut pipe_handles = None;
    let (pi, job, stdout_handle, stderr_handle, stdin_handle) = if request.tty {
        let (pi, mut conpty) = crate::conpty::spawn_conpty_process_as_user(
            token.as_raw_handle() as HANDLE,
            &request.command,
            &request.cwd,
            &request.env,
            request.use_private_desktop,
            Some(request.log_dir.as_path()),
        )?;
        let job = conpty.job().context("fixture ConPTY has no process job")?;
        hpc_handle = conpty.raw_handle();
        let input_write = conpty.take_input_write();
        let output_read = conpty.take_output_read();
        conpty_owner = Some(conpty);
        let stdin_handle = if request.stdin_open {
            Some(input_write)
        } else {
            inactive_tty_input = Some(unsafe { OwnedHandle::from_raw_handle(input_write as _) });
            None
        };
        (pi, job, output_read, INVALID_HANDLE_VALUE, stdin_handle)
    } else {
        let pipes: PipeSpawnHandles = crate::process::spawn_process_with_pipes(
            token.as_raw_handle() as HANDLE,
            &request.command,
            &request.cwd,
            &request.env,
            if request.stdin_open {
                StdinMode::Open
            } else {
                StdinMode::Closed
            },
            StderrMode::Separate,
            ConsoleMode::for_piped_command(&request.command),
            request.use_private_desktop,
            Some(request.log_dir.as_path()),
        )?;
        let values = (
            pipes.process,
            pipes.job(),
            pipes.stdout_read,
            pipes.stderr_read.unwrap_or(INVALID_HANDLE_VALUE),
            pipes.stdin_write,
        );
        pipe_handles = Some(pipes);
        values
    };
    Ok(lifecycle::IpcSpawnedProcess {
        log_dir: request.log_dir.clone(),
        pi,
        job,
        stdout_handle,
        stderr_handle,
        stdin_handle,
        _inactive_tty_input: inactive_tty_input,
        conpty_owner,
        hpc_handle,
        pipe_handles,
        loader_diagnostic_token: None,
        _retained_resources: token,
    })
}

/// Self-spawned test executable entry. The production runner has no such entry
/// or environment switch. All command frames below come from a real subprocess.
#[test]
fn broker_process() -> Result<()> {
    let Some(request_path) = std::env::var_os(REQUEST_ENV) else {
        return Ok(());
    };
    let request: Command = serde_json::from_slice(&fs::read(request_path)?)?;
    let pipe_in = std::env::var(PIPE_IN_ENV)?;
    let pipe_out = std::env::var(PIPE_OUT_ENV)?;
    let input = unsafe {
        OwnedHandle::from_raw_handle(lifecycle::open_pipe(&pipe_in, FILE_GENERIC_READ)? as _)
    };
    let output = unsafe {
        OwnedHandle::from_raw_handle(lifecycle::open_pipe(&pipe_out, FILE_GENERIC_WRITE)? as _)
    };
    let mut pipe_read = File::from(input);
    let pipe_write = Arc::new(StdMutex::new(File::from(output)));
    let mut start = [0];
    pipe_read.read_exact(&mut start)?;
    anyhow::ensure!(start == [1], "invalid lifecycle fixture start barrier");
    let mut child = match spawn_command(&request) {
        Ok(child) => child,
        Err(error) => {
            let _ = lifecycle::send_error(
                &pipe_write,
                ErrorStage::SpawnChild,
                /*windows_error_code*/ None,
                format!("{error:#}"),
            );
            return Err(error);
        }
    };
    let exit_code = lifecycle::run_spawned(
        request.tty,
        request.timeout_ms,
        pipe_read,
        pipe_write,
        &mut child,
    )?;
    std::process::exit(exit_code);
}

#[test]
fn fixture_cannot_enter_managed_capture_and_retains_real_cleanup() -> Result<()> {
    let directory = tempfile::TempDir::new()?;
    let transport = spawn(Command {
        command: vec![
            r"C:\Windows\System32\cmd.exe".to_owned(),
            "/d".to_owned(),
            "/c".to_owned(),
            "ping.exe -n 31 127.0.0.1 >nul".to_owned(),
        ],
        cwd: directory.path().to_path_buf(),
        env: HashMap::new(),
        log_dir: directory.path().to_path_buf(),
        timeout_ms: Some(5_000),
        tty: false,
        stdin_open: false,
        use_private_desktop: true,
    })?;
    let (pipe_write, pipe_read, process) = transport.into_parts();
    let custody = process.cleanup_custody()?;
    let unqualified = super::RunnerTransport {
        pipe_write,
        pipe_read,
        process,
    };
    let error = match unqualified.capture(/*cancellation*/ None) {
        Ok(_) => anyhow::bail!("lifecycle fixture was incorrectly admitted as managed capture"),
        Err(error) => error,
    };
    assert!(
        error
            .to_string()
            .contains("runner managed resource was not retained")
    );
    assert!(matches!(
        custody.observe_cleanup()?,
        codex_utils_pty::ProcessCleanupObservation::OwnerTerminated { .. }
    ));
    Ok(())
}

#[test]
fn capture_timeout_uses_original_budget_and_real_broker_exit() -> Result<()> {
    let directory = tempfile::TempDir::new()?;
    let probe = super::capture_runner_exit_probe::begin()?;
    let transport = spawn(Command {
        command: vec![
            r"C:\Windows\System32\cmd.exe".to_owned(),
            "/d".to_owned(),
            "/c".to_owned(),
            "echo LIFECYCLE-TIMEOUT-READY & ping.exe -n 31 127.0.0.1 >nul".to_owned(),
        ],
        cwd: directory.path().to_path_buf(),
        env: HashMap::new(),
        log_dir: directory.path().to_path_buf(),
        timeout_ms: Some(5_000),
        tty: false,
        stdin_open: false,
        use_private_desktop: true,
    })?;
    let result = capture_parts(transport.into_parts(), /*cancellation*/ None)?;
    assert_eq!((result.exit_code, result.timed_out), (128 + 64, true));
    assert!(String::from_utf8_lossy(&result.stdout).contains("LIFECYCLE-TIMEOUT-READY"));
    probe.observe("real-timeout-return")?;
    Ok(())
}
