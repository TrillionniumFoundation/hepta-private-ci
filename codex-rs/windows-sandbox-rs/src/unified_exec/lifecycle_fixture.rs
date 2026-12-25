//! Non-admitting lifecycle fixtures for retained Windows process tests.
//!
//! Every adapter first exercises the real elevated entry and requires its typed
//! refusal without changing the sandbox home. The second stage uses an ordinary
//! process owned by this test. It never calls a token factory, grants filesystem
//! roles, creates a desktop, or provides a replacement sandbox backend.

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_protocol::models::PermissionProfile;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_utils_pty::JobObject;
use codex_utils_pty::ProcessCleanupCustody;
use codex_utils_pty::ProcessCleanupObservation;
use codex_utils_pty::ProcessDriver;
use codex_utils_pty::SpawnedProcess;
use std::collections::HashMap;
use std::io;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use std::os::windows::io::OwnedHandle;
use std::path::Path;
use std::path::PathBuf;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;
use tokio::io::AsyncRead;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::sync::broadcast;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::sync::watch;
use windows_sys::Win32::Foundation::WAIT_FAILED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
use windows_sys::Win32::System::Threading::GetExitCodeProcess;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

struct OrdinaryOwnerObservation {
    handle: OwnedHandle,
}

impl ProcessCleanupCustody for OrdinaryOwnerObservation {
    fn observe_cleanup(&self) -> io::Result<ProcessCleanupObservation> {
        // The handle is duplicated from this exact child before the waiter can
        // release it. No PID lookup or inferred terminal status is involved.
        let handle = self.handle.as_raw_handle() as isize;
        match unsafe { WaitForSingleObject(handle, 0) } {
            WAIT_TIMEOUT => Ok(ProcessCleanupObservation::NoTerminalObservation),
            WAIT_OBJECT_0 => {
                let mut code = 0;
                if unsafe { GetExitCodeProcess(handle, &mut code) } == 0 {
                    return Err(io::Error::last_os_error());
                }
                Ok(ProcessCleanupObservation::OwnerTerminated {
                    owner_exit_code: Some(code as i32),
                })
            }
            WAIT_FAILED => Err(io::Error::last_os_error()),
            _ => Err(io::Error::other("unexpected ordinary owner wait result")),
        }
    }
}

async fn forward_output(
    mut reader: impl AsyncRead + Unpin,
    sender: broadcast::Sender<Vec<u8>>,
) -> io::Result<()> {
    let mut buffer = [0; 8192];
    loop {
        let count = reader.read(&mut buffer).await?;
        if count == 0 {
            return Ok(());
        }
        let _ = sender.send(buffer[..count].to_vec());
    }
}

async fn ordinary_pipe_session(
    command: &[String],
    cwd: &Path,
    env_map: &HashMap<String, String>,
    stdin_open: bool,
    timeout_ms: Option<u64>,
) -> Result<SpawnedProcess> {
    let (program, args) = command.split_first().context("ordinary fixture command")?;
    let deadline = timeout_ms.map(|ms| tokio::time::Instant::now() + Duration::from_millis(ms));
    let job = Arc::new(JobObject::create_without_breakaway()?);
    let mut builder = tokio::process::Command::new(program);
    builder
        .args(args)
        .current_dir(cwd)
        .env_clear()
        .envs(env_map)
        .stdin(if stdin_open {
            Stdio::piped()
        } else {
            Stdio::null()
        })
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    // Ordinary current-user launch, atomically assigned before resume. Failure
    // drops the suspended child; no best-effort uncontained fallback is used.
    let mut child = job.spawn_contained(&mut builder)?;
    let raw = child.raw_handle().context("ordinary child native handle")?;
    let retained = unsafe { BorrowedHandle::borrow_raw(raw) }.try_clone_to_owned()?;
    let custody = Arc::new(OrdinaryOwnerObservation { handle: retained });
    let stdout = child.stdout.take().context("ordinary child stdout")?;
    let stderr = child.stderr.take().context("ordinary child stderr")?;
    let stdin = child.stdin.take();

    let (stdout_tx, stdout_rx) = broadcast::channel(256);
    let (stderr_tx, stderr_rx) = broadcast::channel(256);
    let stdout_task = tokio::spawn(forward_output(stdout, stdout_tx));
    let stderr_task = tokio::spawn(forward_output(stderr, stderr_tx));
    let (writer_tx, mut writer_rx) = mpsc::channel::<Vec<u8>>(128);
    let writer_handle = stdin.map(|mut stdin| {
        tokio::spawn(async move {
            while let Some(bytes) = writer_rx.recv().await {
                if stdin.write_all(&bytes).await.is_err() {
                    return;
                }
                if stdin.flush().await.is_err() {
                    return;
                }
            }
        })
    });
    let (exit_tx, exit_rx) = oneshot::channel();
    let (done_tx, mut done_rx) = watch::channel(false);
    let wait_job = Arc::clone(&job);
    tokio::spawn(async move {
        let observed = child.wait().await;
        let _ = done_tx.send(true);
        let Ok(status) = observed else {
            return;
        };
        // Preserve descendants only after a real normal root observation.
        if wait_job.preserve_descendants().is_err() {
            return;
        }
        let (out, err) = tokio::join!(stdout_task, stderr_task);
        if !matches!(out, Ok(Ok(()))) || !matches!(err, Ok(Ok(()))) {
            return;
        }
        if let Some(code) = status.code() {
            let _ = exit_tx.send(code);
        }
    });
    if let Some(deadline) = deadline {
        let deadline_job = Arc::clone(&job);
        tokio::spawn(async move {
            tokio::select! {
                _ = tokio::time::sleep_until(deadline) => {
                    if !*done_rx.borrow() {
                        let _ = deadline_job.terminate();
                    }
                }
                _ = done_rx.changed() => {}
            }
        });
    }
    let terminator_job = Arc::clone(&job);
    let spawned = super::finish_driver_spawn(
        ProcessDriver {
            writer_tx,
            stdout_rx,
            stderr_rx: Some(stderr_rx),
            exit_rx,
            terminator: Some(Box::new(move || {
                let _ = terminator_job.terminate();
            })),
            writer_handle,
            resizer: None,
            tty: false,
        },
        stdin_open,
    );
    spawned.session.retain_cleanup_custody(custody)?;
    Ok(spawned)
}

async fn forward_channel(
    mut receiver: mpsc::Receiver<Vec<u8>>,
    sender: broadcast::Sender<Vec<u8>>,
) {
    while let Some(bytes) = receiver.recv().await {
        let _ = sender.send(bytes);
    }
}

async fn ordinary_conpty_session(
    command: &[String],
    cwd: &Path,
    env_map: &HashMap<String, String>,
    stdin_open: bool,
    timeout_ms: Option<u64>,
) -> Result<SpawnedProcess> {
    let deadline = timeout_ms.map(|ms| tokio::time::Instant::now() + Duration::from_millis(ms));
    let (program, args) = command.split_first().context("ordinary ConPTY command")?;
    let SpawnedProcess {
        session,
        stdout_rx,
        stderr_rx,
        exit_rx,
    } = codex_utils_pty::spawn_pty_process(
        program,
        args,
        cwd,
        env_map,
        &None,
        codex_utils_pty::TerminalSize::default(),
        &[],
    )
    .await?;
    let owner = Arc::new(session);
    let (stdout_tx, output_rx) = broadcast::channel(256);
    let (stderr_tx, error_rx) = broadcast::channel(256);
    let stdout_task = tokio::spawn(forward_channel(stdout_rx, stdout_tx));
    let stderr_task = tokio::spawn(forward_channel(stderr_rx, stderr_tx));
    let (writer_tx, mut writer_rx) = mpsc::channel::<Vec<u8>>(128);
    let writer_owner = Arc::clone(&owner);
    let writer_handle = tokio::spawn(async move {
        let writer = writer_owner.writer_sender();
        while let Some(bytes) = writer_rx.recv().await {
            if writer.send(bytes).await.is_err() {
                break;
            }
        }
        drop(writer);
        writer_owner.close_stdin();
    });
    let (observed_tx, observed_rx) = oneshot::channel();
    let (done_tx, mut done_rx) = watch::channel(false);
    tokio::spawn(async move {
        let observed = exit_rx.await;
        let _ = done_tx.send(true);
        let (out, err) = tokio::join!(stdout_task, stderr_task);
        if out.is_ok()
            && err.is_ok()
            && let Ok(code) = observed
        {
            let _ = observed_tx.send(code);
        }
    });
    if let Some(deadline) = deadline {
        let deadline_owner = Arc::clone(&owner);
        tokio::spawn(async move {
            tokio::select! {
                _ = tokio::time::sleep_until(deadline) => {
                    if !*done_rx.borrow() {
                        deadline_owner.request_terminate();
                    }
                }
                _ = done_rx.changed() => {}
            }
        });
    }
    let terminate_owner = Arc::clone(&owner);
    let resize_owner = Arc::clone(&owner);
    Ok(super::finish_driver_spawn(
        ProcessDriver {
            writer_tx,
            stdout_rx: output_rx,
            stderr_rx: Some(error_rx),
            exit_rx: observed_rx,
            terminator: Some(Box::new(move || terminate_owner.request_terminate())),
            writer_handle: Some(writer_handle),
            resizer: Some(Box::new(move |size| resize_owner.resize(size))),
            tty: true,
        },
        stdin_open,
    ))
}

#[allow(clippy::too_many_arguments)]
pub(super) async fn assert_elevated_refused_then_spawn_lifecycle(
    permission_profile: &PermissionProfile,
    workspace_roots: &[AbsolutePathBuf],
    codex_home: &Path,
    command: Vec<String>,
    cwd: &Path,
    env_map: HashMap<String, String>,
    proxy_enforced: bool,
    network_proxy_restricting_sid: Option<String>,
    timeout_ms: Option<u64>,
    read_roots_override: Option<&[PathBuf]>,
    read_roots_include_platform_defaults: bool,
    write_roots_override: Option<&[PathBuf]>,
    deny_read_paths_override: &[AbsolutePathBuf],
    deny_write_paths_override: &[AbsolutePathBuf],
    tty: bool,
    stdin_open: bool,
    use_private_desktop: bool,
) -> Result<SpawnedProcess> {
    let before = crate::legacy_admission_tests::snapshot(codex_home)?;
    let refused = super::spawn_windows_sandbox_session_elevated_for_permission_profile(
        permission_profile,
        workspace_roots,
        codex_home,
        command.clone(),
        cwd,
        env_map.clone(),
        proxy_enforced,
        network_proxy_restricting_sid.clone(),
        timeout_ms,
        read_roots_override,
        read_roots_include_platform_defaults,
        write_roots_override,
        deny_read_paths_override,
        deny_write_paths_override,
        tty,
        stdin_open,
        use_private_desktop,
    )
    .await;
    let error = refused
        .err()
        .context("production elevated entry admitted a lifecycle fixture")?;
    ensure!(
        error
            .downcast_ref::<crate::elevated_admission::ElevatedWindowsSandboxIsolationUnavailable>()
            .is_some(),
        "unexpected elevated refusal: {error:#}"
    );
    ensure!(
        crate::legacy_admission_tests::snapshot(codex_home)? == before,
        "elevated refusal changed the sandbox home"
    );
    ensure!(
        !proxy_enforced
            && network_proxy_restricting_sid.is_none()
            && read_roots_override.is_none()
            && deny_read_paths_override.is_empty()
            && deny_write_paths_override.is_empty(),
        "ordinary lifecycle fixture cannot exercise networking or access-denial policy"
    );
    if tty {
        ordinary_conpty_session(&command, cwd, &env_map, stdin_open, timeout_ms).await
    } else {
        ordinary_pipe_session(&command, cwd, &env_map, stdin_open, timeout_ms).await
    }
}

pub(super) struct LifecycleCapture {
    pub exit_code: i32,
    pub stdout: Vec<u8>,
    pub stderr: Vec<u8>,
    pub timed_out: bool,
}

pub(super) fn assert_elevated_refused_then_capture_lifecycle(
    request: crate::ElevatedSandboxProfileCaptureRequest<'_>,
) -> Result<LifecycleCapture> {
    let command = request.command.clone();
    let cwd = request.cwd;
    let env_map = request.env_map.clone();
    let timeout_ms = request.timeout_ms;
    let cancellation = request.cancellation.clone();
    let codex_home = request.codex_home;
    let before = crate::legacy_admission_tests::snapshot(codex_home)?;
    let lifecycle_only = !request.proxy_enforced
        && request.network_proxy_restricting_sid.is_none()
        && request.read_roots_override.is_none()
        && request.deny_read_paths_override.is_empty()
        && request.deny_write_paths_override.is_empty();
    let error = crate::run_windows_sandbox_capture_for_permission_profile_elevated(request)
        .err()
        .context("production elevated capture admitted a lifecycle fixture")?;
    ensure!(
        error
            .downcast_ref::<crate::elevated_admission::ElevatedWindowsSandboxIsolationUnavailable>()
            .is_some(),
        "unexpected elevated capture refusal: {error:#}"
    );
    ensure!(
        crate::legacy_admission_tests::snapshot(codex_home)? == before,
        "elevated capture refusal changed the sandbox home"
    );
    ensure!(
        lifecycle_only,
        "ordinary capture fixture cannot exercise networking or access-denial policy"
    );
    tokio::runtime::Builder::new_current_thread().enable_all().build()?.block_on(async {
        let deadline = timeout_ms.map(|ms| tokio::time::Instant::now() + Duration::from_millis(ms));
        let SpawnedProcess { session, mut stdout_rx, mut stderr_rx, mut exit_rx } =
            ordinary_pipe_session(&command, cwd, &env_map, false, None).await?;
        let mut stdout = Vec::new();
        let mut stderr = Vec::new();
        let mut stdout_open = true;
        let mut stderr_open = true;
        let mut exit_code = None;
        let mut terminated = false;
        let mut timed_out = false;
        let mut cancellation_poll = tokio::time::interval(Duration::from_millis(10));
        while stdout_open || stderr_open || exit_code.is_none() {
            tokio::select! {
                value = stdout_rx.recv(), if stdout_open => match value {
                    Some(bytes) => stdout.extend(bytes),
                    None => stdout_open = false,
                },
                value = stderr_rx.recv(), if stderr_open => match value {
                    Some(bytes) => stderr.extend(bytes),
                    None => stderr_open = false,
                },
                value = &mut exit_rx, if exit_code.is_none() => {
                    exit_code = Some(value.context("ordinary capture lost native exit observation")?);
                }
                _ = cancellation_poll.tick(), if !terminated && exit_code.is_none() => {
                    let canceled = cancellation.as_ref().is_some_and(crate::WindowsSandboxCancellationToken::is_cancelled);
                    let expired = deadline.is_some_and(|limit| tokio::time::Instant::now() >= limit);
                    if canceled || expired {
                        timed_out = !canceled && expired;
                        terminated = true;
                        session.request_terminate();
                    }
                }
            }
        }
        Ok(LifecycleCapture {
            exit_code: exit_code.context("ordinary capture missing native exit")?,
            stdout,
            stderr,
            timed_out,
        })
    })
}
