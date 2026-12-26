#![cfg(target_os = "windows")]

#[path = "acl_setup_tests.rs"]
mod acl_setup_tests;

use super::WindowsSandboxSessionRequest;
use super::spawn_windows_sandbox_session_elevated_for_permission_profile;
use super::spawn_windows_sandbox_session_for_level;
use super::spawn_windows_sandbox_session_legacy;
use crate::ElevatedSandboxProfileCaptureRequest;
use crate::WindowsSandboxCancellationToken;
use crate::ipc_framed::Message;
use crate::ipc_framed::decode_bytes;
use crate::ipc_framed::read_frame;
use crate::legacy_admission_tests::LegacySessionCase;
use crate::legacy_admission_tests::assert_legacy_session_refused;
use crate::run_windows_sandbox_capture;
use crate::run_windows_sandbox_capture_for_permission_profile_elevated;
use anyhow::Context;
use base64::Engine;
use base64::engine::general_purpose::STANDARD as BASE64;
use codex_protocol::config_types::WindowsSandboxLevel;
use codex_protocol::models::PermissionProfile;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_utils_pty::ProcessDriver;
use pretty_assertions::assert_eq;
use std::collections::HashMap;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::MutexGuard;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
use tempfile::TempDir;
use tokio::runtime::Builder;
use tokio::sync::broadcast;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::time::timeout;
use windows_sys::Win32::Foundation::WAIT_FAILED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
use windows_sys::Win32::System::Threading::OpenProcess;
use windows_sys::Win32::System::Threading::PROCESS_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

static TEST_HOME_COUNTER: AtomicU64 = AtomicU64::new(0);
static LEGACY_PROCESS_TEST_LOCK: Mutex<()> = Mutex::new(());

fn legacy_process_test_guard() -> MutexGuard<'static, ()> {
    LEGACY_PROCESS_TEST_LOCK
        .lock()
        .expect("legacy Windows sandbox process test lock poisoned")
}

// Share the account lock with core and exec-server tests across Bazel targets.
fn lock_elevated_sandbox_test_accounts() -> anyhow::Result<File> {
    let app_data = dirs_next::data_local_dir().context("resolve Windows local application data")?;
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(app_data.join("codex-elevated-sandbox-test-accounts.lock"))
        .context("open the elevated sandbox test accounts lock")?;
    file.lock()
        .context("lock the elevated sandbox test accounts")?;
    Ok(file)
}

fn current_thread_runtime() -> tokio::runtime::Runtime {
    Builder::new_current_thread()
        .enable_all()
        .build()
        .expect("build tokio runtime")
}

fn pwsh_path() -> Option<PathBuf> {
    let program_files = std::env::var_os("ProgramFiles")?;
    let path = PathBuf::from(program_files).join("PowerShell\\7\\pwsh.exe");
    path.is_file().then_some(path)
}

fn powershell_test_environment() -> HashMap<String, String> {
    ["SystemRoot", "WINDIR"]
        .into_iter()
        .map(|name| {
            (
                name.to_string(),
                std::env::var(name).expect("Windows test host loader environment"),
            )
        })
        .collect()
}

fn sandbox_cwd() -> PathBuf {
    if let Ok(workspace_root) = std::env::var("INSTA_WORKSPACE_ROOT") {
        return PathBuf::from(workspace_root);
    }

    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("repo root")
        .to_path_buf()
}

fn sandbox_home(name: &str) -> TempDir {
    let id = TEST_HOME_COUNTER.fetch_add(1, Ordering::Relaxed);
    let path = std::env::temp_dir().join(format!("codex-windows-sandbox-{name}-{id}"));
    let _ = fs::remove_dir_all(&path);
    fs::create_dir_all(&path).expect("create sandbox home");
    tempfile::TempDir::new_in(&path).expect("create sandbox home tempdir")
}

fn sandbox_log(codex_home: &Path) -> String {
    let log_path = crate::current_log_file_path(&codex_home.join(".sandbox"));
    fs::read_to_string(&log_path)
        .unwrap_or_else(|err| format!("failed to read {}: {err}", log_path.display()))
}

const FAILURE_DIAGNOSTIC_BYTES: usize = 4096;
const FAILURE_DIAGNOSTIC_CHUNKS: usize = 8;

struct FailureOnlyDiagnostics<F: Fn()> {
    emit: F,
}

impl<F: Fn()> Drop for FailureOnlyDiagnostics<F> {
    fn drop(&mut self) {
        if std::thread::panicking() {
            (self.emit)();
        }
    }
}

fn bounded_failure_text(bytes: &[u8]) -> String {
    let start = bytes.len().saturating_sub(FAILURE_DIAGNOSTIC_BYTES);
    String::from_utf8_lossy(&bytes[start..]).into_owned()
}

fn bounded_failure_file(path: &Path) -> String {
    let read = || -> std::io::Result<Vec<u8>> {
        let mut file = File::open(path)?;
        let length = file.metadata()?.len();
        file.seek(SeekFrom::Start(
            length.saturating_sub(FAILURE_DIAGNOSTIC_BYTES as u64),
        ))?;
        let mut bytes = Vec::new();
        file.take(FAILURE_DIAGNOSTIC_BYTES as u64)
            .read_to_end(&mut bytes)?;
        Ok(bytes)
    };
    match read() {
        Ok(bytes) => bounded_failure_text(&bytes),
        Err(error) => format!(
            "unavailable: kind={:?} os={:?}",
            error.kind(),
            error.raw_os_error()
        ),
    }
}

fn available_failure_output(receiver: &mut mpsc::Receiver<Vec<u8>>) -> String {
    let mut output = Vec::new();
    for _ in 0..FAILURE_DIAGNOSTIC_CHUNKS {
        let Ok(chunk) = receiver.try_recv() else {
            break;
        };
        let remaining = FAILURE_DIAGNOSTIC_BYTES.saturating_sub(output.len());
        output.extend_from_slice(&chunk[..chunk.len().min(remaining)]);
        if output.len() == FAILURE_DIAGNOSTIC_BYTES {
            break;
        }
    }
    bounded_failure_text(&output)
}

fn print_fixture_failure(home: &Path, workspace: Option<&Path>, elapsed: Duration) {
    let mut stderr = std::io::stderr().lock();
    let _ = writeln!(
        stderr,
        "sandbox fixture failure: elapsed_ms={} host_SystemRoot_present={} host_WINDIR_present={}",
        elapsed.as_millis(),
        std::env::var_os("SystemRoot").is_some(),
        std::env::var_os("WINDIR").is_some()
    );
    let log = crate::current_log_file_path(&home.join(".sandbox"));
    let _ = writeln!(stderr, "sandbox log tail={:?}", bounded_failure_file(&log));
    if let Some(workspace) = workspace {
        for name in ["descendant.stdout", "descendant.stderr"] {
            let _ = writeln!(
                stderr,
                "{name} tail={:?}",
                bounded_failure_file(&workspace.join(name))
            );
        }
    }
}

fn print_capture_failure(exit_code: i32, timed_out: bool, stdout: &[u8], stderr: &[u8]) {
    let mut diagnostic = std::io::stderr().lock();
    let _ = writeln!(
        diagnostic,
        "capture failure: exit_code={exit_code} timed_out={timed_out} stdout_tail={:?} stderr_tail={:?}",
        bounded_failure_text(stdout),
        bounded_failure_text(stderr)
    );
}

fn workspace_roots_for(root: &Path) -> Vec<AbsolutePathBuf> {
    vec![AbsolutePathBuf::from_absolute_path(root).expect("absolute workspace root")]
}

fn powershell_literal(path: &Path) -> String {
    path.to_string_lossy().replace('\'', "''")
}

fn start_powershell_child(
    pwsh: &Path,
    stdio_dir: &Path,
    child_command: &str,
    parent_tail: &str,
) -> String {
    let encoded = BASE64.encode(
        child_command
            .encode_utf16()
            .flat_map(u16::to_le_bytes)
            .collect::<Vec<_>>(),
    );
    format!(
        "Start-Process -WindowStyle Hidden -FilePath '{}' -ArgumentList '-NoProfile','-EncodedCommand','{encoded}' -RedirectStandardOutput '{}' -RedirectStandardError '{}'; {parent_tail}",
        powershell_literal(pwsh),
        powershell_literal(&stdio_dir.join("descendant.stdout")),
        powershell_literal(&stdio_dir.join("descendant.stderr")),
    )
}

fn wait_for_path(path: &Path, timeout: Duration) -> bool {
    let deadline = Instant::now() + timeout;
    while Instant::now() < deadline {
        if path.exists() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(25));
    }
    path.exists()
}

fn open_process_for_wait(pid: u32) -> std::io::Result<OwnedHandle> {
    let handle = unsafe { OpenProcess(PROCESS_SYNCHRONIZE, 0, pid) };
    if handle == 0 {
        return Err(std::io::Error::last_os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(handle as _) })
}

fn wait_for_process_exit(process: &OwnedHandle, timeout: Duration) -> std::io::Result<()> {
    let timeout_ms = u32::try_from(timeout.as_millis())
        .map_err(|_| std::io::Error::other("process wait timeout exceeds u32"))?;
    let result = unsafe { WaitForSingleObject(process.as_raw_handle() as _, timeout_ms) };
    match result {
        WAIT_OBJECT_0 => Ok(()),
        WAIT_TIMEOUT => Err(std::io::Error::new(
            std::io::ErrorKind::TimedOut,
            "timed out waiting for process to exit",
        )),
        WAIT_FAILED => Err(std::io::Error::last_os_error()),
        result => Err(std::io::Error::other(format!(
            "unexpected process wait result: {result}"
        ))),
    }
}

fn wait_for_frame_count(frames_path: &Path, expected_frames: usize) -> Vec<Message> {
    let deadline = Instant::now() + Duration::from_secs(2);
    loop {
        let mut reader = OpenOptions::new()
            .read(true)
            .open(frames_path)
            .expect("open frame file for read");
        reader
            .seek(SeekFrom::Start(0))
            .expect("seek to start of frame file");

        let mut frames = Vec::new();
        loop {
            match read_frame(&mut reader) {
                Ok(Some(frame)) => frames.push(frame.message),
                Ok(None) => break,
                Err(_) => break,
            }
        }

        if frames.len() >= expected_frames {
            return frames;
        }
        assert!(
            Instant::now() < deadline,
            "timed out waiting for {expected_frames} frames, saw {}",
            frames.len()
        );
        std::thread::sleep(Duration::from_millis(10));
    }
}

async fn collect_stdout_and_exit(
    spawned: codex_utils_pty::SpawnedProcess,
    codex_home: &Path,
    timeout_duration: Duration,
) -> (Vec<u8>, i32) {
    let codex_utils_pty::SpawnedProcess {
        session: _session,
        mut stdout_rx,
        stderr_rx: _stderr_rx,
        exit_rx,
    } = spawned;
    let stdout_task = tokio::spawn(async move {
        let mut stdout = Vec::new();
        while let Some(chunk) = stdout_rx.recv().await {
            stdout.extend(chunk);
        }
        stdout
    });
    let exit_code = timeout(timeout_duration, exit_rx)
        .await
        .unwrap_or_else(|_| panic!("timed out waiting for exit\n{}", sandbox_log(codex_home)))
        .unwrap_or(-1);
    let stdout = timeout(timeout_duration, stdout_task)
        .await
        .unwrap_or_else(|_| {
            panic!(
                "timed out waiting for stdout task\n{}",
                sandbox_log(codex_home)
            )
        })
        .expect("stdout task join");
    (stdout, exit_code)
}

#[test]
fn restricted_token_rejects_managed_network_before_spawn() {
    current_thread_runtime().block_on(async {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("restricted-token-managed-network");
        let permission_profile = PermissionProfile::workspace_write();
        let error = spawn_windows_sandbox_session_for_level(WindowsSandboxSessionRequest {
            permission_profile: &permission_profile,
            workspace_roots: &[],
            codex_home: codex_home.path(),
            command: Vec::new(),
            cwd: cwd.as_path(),
            env_map: HashMap::new(),
            windows_sandbox_level: WindowsSandboxLevel::RestrictedToken,
            proxy_enforced: true,
            network_proxy_restricting_sid: None,
            proxy_settings_mode: crate::WindowsSandboxProxySettingsMode::Preserve,
            timeout_ms: None,
            read_roots_override: None,
            read_roots_include_platform_defaults: false,
            write_roots_override: None,
            deny_read_paths_override: &[],
            deny_write_paths_override: &[],
            tty: false,
            stdin_open: false,
            use_private_desktop: false,
        })
        .await
        .expect_err("managed networking must fail before spawning an unelevated sandbox");

        assert!(
            error
                .downcast_ref::<crate::LegacyWindowsSandboxIsolationUnavailable>()
                .is_some(),
            "unexpected error: {error:#}"
        );
    });
}

#[tokio::test(flavor = "current_thread")]
async fn legacy_non_tty_cmd_refuses_before_spawn() -> anyhow::Result<()> {
    assert_legacy_session_refused(LegacySessionCase {
        command: vec![
            "C:\\Windows\\System32\\cmd.exe".to_string(),
            "/c".to_string(),
            "echo LEGACY-NONTTY-CMD".to_string(),
        ],
        timeout_ms: Some(5_000),
        tty: false,
        stdin_open: false,
        use_private_desktop: true,
    })
    .await
}

#[test]
fn elevated_non_tty_cmd_forwards_env_output_and_exit() {
    let _guard = legacy_process_test_guard();
    let _account_lock = lock_elevated_sandbox_test_accounts()
        .unwrap_or_else(|error| panic!("lock elevated sandbox test accounts: {error:#}"));
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("elevated-non-tty-cmd");
        let permission_profile = PermissionProfile::workspace_write();
        let env_map = HashMap::from([(
            "CODEX_ELEVATED_TEST".to_string(),
            "ELEVATED-ENV-OK".to_string(),
        )]);
        let spawned = spawn_windows_sandbox_session_elevated_for_permission_profile(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                "echo %CODEX_ELEVATED_TEST% & exit /b 23".to_string(),
            ],
            cwd.as_path(),
            env_map,
            /*proxy_enforced*/ false,
            /*network_proxy_restricting_sid*/ None,
            Some(5_000),
            /*read_roots_override*/ None,
            /*read_roots_include_platform_defaults*/ true,
            /*write_roots_override*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await
        .expect("spawn elevated non-tty cmd session");
        let (stdout, exit_code) =
            collect_stdout_and_exit(spawned, codex_home.path(), Duration::from_secs(10)).await;
        let stdout = String::from_utf8_lossy(&stdout);
        assert_eq!(exit_code, 23, "stdout={stdout:?}");
        assert!(stdout.contains("ELEVATED-ENV-OK"), "stdout={stdout:?}");
    });
}

#[test]
fn legacy_non_tty_cmd_rejects_deny_read_overrides() {
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-non-tty-deny-read");
        let secret_path =
            AbsolutePathBuf::from_absolute_path(cwd.join("legacy-non-tty-deny-read-secret.env"))
                .expect("absolute deny-read fixture path");
        let permission_profile = PermissionProfile::read_only();
        let err = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/c".to_string(),
                "echo deny-read".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            Some(5_000),
            std::slice::from_ref(&secret_path),
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await
        .expect_err("legacy deny-read should require the elevated backend");
        assert!(
            err.downcast_ref::<crate::LegacyWindowsSandboxIsolationUnavailable>()
                .is_some(),
            "unexpected error: {err:#}"
        );
    });
}

#[tokio::test(flavor = "current_thread")]
async fn legacy_non_tty_powershell_refuses_before_spawn() -> anyhow::Result<()> {
    // No executable is launched: an unavailable PowerShell must not skip admission.
    let pwsh = pwsh_path().unwrap_or_else(|| PathBuf::from("pwsh.exe"));
    assert_legacy_session_refused(LegacySessionCase {
        command: vec![
            pwsh.display().to_string(),
            "-NoProfile".to_string(),
            "-Command".to_string(),
            "Write-Output LEGACY-NONTTY-DIRECT; [System.Threading.ManualResetEvent]::new($false).WaitOne()".to_string(),
        ],
        timeout_ms: None,
        tty: false,
        stdin_open: false,
        use_private_desktop: true,
    })
    .await
}

#[test]
fn finish_driver_spawn_keeps_stdin_open_when_requested() {
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let (writer_tx, mut writer_rx) = mpsc::channel::<Vec<u8>>(1);
        let (_stdout_tx, stdout_rx) = broadcast::channel::<Vec<u8>>(1);
        let (exit_tx, exit_rx) = oneshot::channel::<i32>();
        drop(exit_tx);

        let spawned = super::finish_driver_spawn(
            ProcessDriver {
                writer_tx,
                stdout_rx,
                stderr_rx: None,
                exit_rx,
                terminator: None,
                writer_handle: None,
                resizer: None,
                tty: false,
            },
            /*stdin_open*/ true,
        );

        spawned
            .session
            .writer_sender()
            .send(b"open".to_vec())
            .await
            .expect("stdin should stay open");
        assert_eq!(writer_rx.recv().await, Some(b"open".to_vec()));
    });
}

#[test]
fn finish_driver_spawn_closes_stdin_when_not_requested() {
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let (writer_tx, _writer_rx) = mpsc::channel::<Vec<u8>>(1);
        let (_stdout_tx, stdout_rx) = broadcast::channel::<Vec<u8>>(1);
        let (exit_tx, exit_rx) = oneshot::channel::<i32>();
        drop(exit_tx);

        let spawned = super::finish_driver_spawn(
            ProcessDriver {
                writer_tx,
                stdout_rx,
                stderr_rx: None,
                exit_rx,
                terminator: None,
                writer_handle: None,
                resizer: None,
                tty: false,
            },
            /*stdin_open*/ false,
        );

        assert!(
            spawned
                .session
                .writer_sender()
                .send(b"closed".to_vec())
                .await
                .is_err(),
            "stdin should be closed when streaming input is disabled"
        );
    });
}

#[test]
fn runner_stdin_writer_sends_close_stdin_after_input_eof() {
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let tempdir = TempDir::new().expect("create tempdir");
        let frames_path = tempdir.path().join("runner-stdin-frames.bin");
        let file = OpenOptions::new()
            .create(true)
            .truncate(true)
            .read(true)
            .write(true)
            .open(&frames_path)
            .expect("create frame file");
        let outbound_tx = super::start_runner_pipe_writer(file);
        let (writer_tx, writer_rx) = mpsc::channel::<Vec<u8>>(1);
        let writer_handle = super::start_runner_stdin_writer(
            writer_rx,
            outbound_tx,
            /*normalize_newlines*/ false,
            /*stdin_open*/ true,
        );

        writer_tx
            .send(b"hello".to_vec())
            .await
            .expect("send stdin bytes");
        drop(writer_tx);
        writer_handle.await.expect("join stdin writer");

        let frames = wait_for_frame_count(&frames_path, 2);

        match &frames[0] {
            Message::Stdin { payload } => {
                let bytes = decode_bytes(&payload.data_b64).expect("decode stdin payload");
                assert_eq!(bytes, b"hello".to_vec());
            }
            other => panic!("expected stdin frame, got {other:?}"),
        }

        match &frames[1] {
            Message::CloseStdin { .. } => {}
            other => panic!("expected close-stdin frame, got {other:?}"),
        }
    });
}

#[test]
fn runner_resizer_sends_resize_frame() {
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let tempdir = TempDir::new().expect("create tempdir");
        let frames_path = tempdir.path().join("runner-resize-frames.bin");
        let file = OpenOptions::new()
            .create(true)
            .truncate(true)
            .read(true)
            .write(true)
            .open(&frames_path)
            .expect("create frame file");
        let outbound_tx = super::start_runner_pipe_writer(file);
        let mut resizer = super::make_runner_resizer(outbound_tx);

        resizer(codex_utils_pty::TerminalSize {
            rows: 45,
            cols: 132,
        })
        .expect("send resize frame");

        let frames = wait_for_frame_count(&frames_path, 1);
        match &frames[0] {
            Message::Resize { payload } => {
                assert_eq!(payload.rows, 45);
                assert_eq!(payload.cols, 132);
            }
            other => panic!("expected resize frame, got {other:?}"),
        }
    });
}

#[test]
fn elevated_capture_emits_output_and_preserves_descendant_after_normal_exit() {
    let Some(pwsh) = pwsh_path() else {
        return;
    };
    let _guard = legacy_process_test_guard();
    let _account_lock = lock_elevated_sandbox_test_accounts()
        .unwrap_or_else(|error| panic!("lock elevated sandbox test accounts: {error:#}"));
    // Lifecycle data must stay outside the protected sandbox control directory.
    let workspace = TempDir::new().expect("create writable lifecycle workspace");
    let codex_home = sandbox_home("elevated-capture-pwsh");
    let diagnostic_started = Instant::now();
    let _failure_diagnostics = FailureOnlyDiagnostics {
        emit: || {
            print_fixture_failure(
                codex_home.path(),
                Some(workspace.path()),
                diagnostic_started.elapsed(),
            );
        },
    };
    println!("capture pwsh codex_home={}", codex_home.path().display());
    let ready_marker = workspace.path().join("descendant-started");
    let release_marker = workspace.path().join("release-descendant");
    let survival_marker = workspace.path().join("descendant-survived");
    let descendant_command = format!(
        "$deadline=(Get-Date).AddSeconds(30); Set-Content -LiteralPath '{}' -Value $PID; while (-not (Test-Path -LiteralPath '{}')) {{ if ((Get-Date) -ge $deadline) {{ exit 3 }}; Start-Sleep -Milliseconds 25 }}; Set-Content -LiteralPath '{}' -Value survived",
        powershell_literal(&ready_marker),
        powershell_literal(&release_marker),
        powershell_literal(&survival_marker),
    );
    let parent_tail = format!(
        "while (-not (Test-Path -LiteralPath '{}')) {{ Start-Sleep -Milliseconds 25 }}",
        powershell_literal(&ready_marker),
    );
    let parent_command = format!(
        "Write-Output ELEVATED-CAPTURE-DIRECT; {}",
        start_powershell_child(&pwsh, workspace.path(), &descendant_command, &parent_tail,),
    );
    let permission_profile = PermissionProfile::workspace_write();
    // The test command writes only its own lifecycle markers.
    let result = run_windows_sandbox_capture_for_permission_profile_elevated(
        ElevatedSandboxProfileCaptureRequest {
            permission_profile: &permission_profile,
            workspace_roots: &workspace_roots_for(workspace.path()),
            codex_home: codex_home.path(),
            command: vec![
                pwsh.display().to_string(),
                "-NoProfile".to_string(),
                "-Command".to_string(),
                parent_command,
            ],
            cwd: workspace.path(),
            env_map: powershell_test_environment(),
            timeout_ms: Some(10_000),
            cancellation: None,
            use_private_desktop: true,
            proxy_enforced: false,
            network_proxy_restricting_sid: None,
            read_roots_override: None,
            read_roots_include_platform_defaults: true,
            write_roots_override: Some(&[workspace.path().to_path_buf()]),
            deny_read_paths_override: &[],
            deny_write_paths_override: &[],
        },
    )
    .expect("run elevated capture powershell");
    let _capture_diagnostics = FailureOnlyDiagnostics {
        emit: || {
            print_capture_failure(
                result.exit_code,
                result.timed_out,
                &result.stdout,
                &result.stderr,
            );
        },
    };
    let descendant_pid = fs::read_to_string(&ready_marker)
        .expect("read descendant pid")
        .trim()
        .parse()
        .expect("parse descendant pid");
    let descendant_process = open_process_for_wait(descendant_pid);
    fs::write(&release_marker, "release").expect("release descendant after root exit");
    let descendant_process = descendant_process.expect("open descendant after normal capture exit");

    println!("capture pwsh exit_code={}", result.exit_code);
    println!("capture pwsh timed_out={}", result.timed_out);
    let stdout = String::from_utf8_lossy(&result.stdout);
    let stderr = String::from_utf8_lossy(&result.stderr);
    println!("capture pwsh stderr={stderr:?}");
    assert_eq!(result.exit_code, 0, "stdout={stdout:?} stderr={stderr:?}");
    assert!(
        stdout.contains("ELEVATED-CAPTURE-DIRECT"),
        "stdout={stdout:?}"
    );
    assert!(
        wait_for_path(&survival_marker, Duration::from_secs(10)),
        "sandbox descendant did not survive normal capture exit"
    );
    wait_for_process_exit(&descendant_process, Duration::from_secs(10))
        .expect("sandbox descendant did not exit after release");
}

#[test]
fn legacy_capture_refuses_a_write_capable_policy_before_start() -> anyhow::Result<()> {
    let _guard = legacy_process_test_guard();
    let workspace = TempDir::new()?;
    let home = sandbox_home("legacy-capture-write-policy");
    let error = run_windows_sandbox_capture(
        &PermissionProfile::workspace_write(),
        &workspace_roots_for(workspace.path()),
        home.path(),
        vec!["cmd.exe".into(), "/D".into(), "/C".into(), "exit 0".into()],
        workspace.path(),
        HashMap::new(),
        Some(10_000),
        None,
        /*use_private_desktop*/ false,
    )
    .err()
    .ok_or_else(|| anyhow::anyhow!("legacy backend accepted an unsupported write policy"))?;
    assert!(
        error
            .downcast_ref::<crate::LegacyWindowsSandboxIsolationUnavailable>()
            .is_some(),
        "unexpected error: {error:#}"
    );
    Ok(())
}

#[test]
fn elevated_capture_cancellation_terminates_descendants_without_timeout() {
    let Some(pwsh) = pwsh_path() else {
        eprintln!("skipping cancellation regression test: PowerShell 7 is not installed");
        return;
    };
    let runner_owner_probe = crate::runner_client::capture_runner_exit_probe::begin()
        .expect("arm exact capture runner owner observation");
    let _guard = legacy_process_test_guard();
    let _account_lock = lock_elevated_sandbox_test_accounts()
        .unwrap_or_else(|error| panic!("lock elevated sandbox test accounts: {error:#}"));
    // Lifecycle data must stay outside the protected sandbox control directory.
    let workspace = TempDir::new().expect("create writable lifecycle workspace");
    let codex_home = sandbox_home("elevated-capture-cancel");
    let diagnostic_started = Instant::now();
    let _failure_diagnostics = FailureOnlyDiagnostics {
        emit: || {
            print_fixture_failure(
                codex_home.path(),
                Some(workspace.path()),
                diagnostic_started.elapsed(),
            );
        },
    };
    let descendant_marker = workspace.path().join("descendant-survived");
    let ready_marker = workspace.path().join("descendant-started");
    let descendant_command = format!(
        "Set-Content -LiteralPath '{}' -Value $PID; Start-Sleep -Seconds 1; Set-Content -LiteralPath '{}' -Value survived",
        powershell_literal(&ready_marker),
        powershell_literal(&descendant_marker),
    );
    let parent_command = start_powershell_child(
        &pwsh,
        workspace.path(),
        &descendant_command,
        "Start-Sleep -Seconds 30",
    );
    let descendant_process = Arc::new(Mutex::new(None));
    let descendant_process_for_cancellation = Arc::clone(&descendant_process);
    let cancellation = WindowsSandboxCancellationToken::new(move || {
        let Ok(pid) = fs::read_to_string(&ready_marker).and_then(|pid| {
            pid.trim()
                .parse()
                .map_err(|err| std::io::Error::other(format!("invalid descendant pid: {err}")))
        }) else {
            return false;
        };
        let Ok(process) = open_process_for_wait(pid) else {
            return false;
        };
        *descendant_process_for_cancellation
            .lock()
            .expect("descendant process lock poisoned") = Some(process);
        true
    });

    let started_at = Instant::now();
    let permission_profile = PermissionProfile::workspace_write();
    // The test command writes only its own lifecycle markers.
    let result = run_windows_sandbox_capture_for_permission_profile_elevated(
        ElevatedSandboxProfileCaptureRequest {
            permission_profile: &permission_profile,
            workspace_roots: &workspace_roots_for(workspace.path()),
            codex_home: codex_home.path(),
            command: vec![
                pwsh.display().to_string(),
                "-NoProfile".to_string(),
                "-Command".to_string(),
                parent_command,
            ],
            cwd: workspace.path(),
            env_map: powershell_test_environment(),
            timeout_ms: Some(30_000),
            cancellation: Some(cancellation),
            use_private_desktop: true,
            proxy_enforced: false,
            network_proxy_restricting_sid: None,
            read_roots_override: None,
            read_roots_include_platform_defaults: true,
            write_roots_override: Some(&[workspace.path().to_path_buf()]),
            deny_read_paths_override: &[],
            deny_write_paths_override: &[],
        },
    )
    .expect("run elevated capture powershell with cancellation");
    runner_owner_probe
        .observe("capture-return")
        .expect("observe exact capture runner process object");
    let _capture_diagnostics = FailureOnlyDiagnostics {
        emit: || {
            print_capture_failure(
                result.exit_code,
                result.timed_out,
                &result.stdout,
                &result.stderr,
            );
        },
    };

    assert!(
        started_at.elapsed() < Duration::from_secs(10),
        "cancellation should end capture before the timeout"
    );
    assert!(
        !result.timed_out,
        "cancellation should not be reported as a timeout"
    );
    assert_ne!(result.exit_code, 0);
    let descendant_process = descendant_process
        .lock()
        .expect("descendant process lock poisoned")
        .take()
        .expect("cancellation did not capture descendant process");
    wait_for_process_exit(&descendant_process, Duration::from_secs(10))
        .expect("sandbox descendant did not exit after cancellation");
    assert!(
        !descendant_marker.exists(),
        "sandbox descendant survived cancellation"
    );
}

#[derive(Clone, Copy, Debug)]
enum ElevatedTtyDescendantLifecycle {
    Terminate,
    Preserve,
}

async fn assert_elevated_tty_descendant_lifecycle(
    pwsh: &Path,
    lifecycle: ElevatedTtyDescendantLifecycle,
) {
    // Lifecycle data must stay outside the protected sandbox control directory.
    let workspace = TempDir::new().expect("create writable lifecycle workspace");
    let codex_home = sandbox_home(match lifecycle {
        ElevatedTtyDescendantLifecycle::Terminate => "elevated-tty-descendant-terminate",
        ElevatedTtyDescendantLifecycle::Preserve => "elevated-tty-descendant-preserve",
    });
    let diagnostic_started = Instant::now();
    let _failure_diagnostics = FailureOnlyDiagnostics {
        emit: || {
            print_fixture_failure(
                codex_home.path(),
                Some(workspace.path()),
                diagnostic_started.elapsed(),
            );
        },
    };
    let ready_marker = workspace.path().join("descendant-started");
    let release_marker = workspace.path().join("release-descendant");
    let survival_marker = workspace.path().join("descendant-survived");
    let child_tail = match lifecycle {
        ElevatedTtyDescendantLifecycle::Terminate => "Start-Sleep -Seconds 30".to_string(),
        ElevatedTtyDescendantLifecycle::Preserve => format!(
            "$deadline=(Get-Date).AddSeconds(30); while (-not (Test-Path -LiteralPath '{}')) {{ if ((Get-Date) -ge $deadline) {{ exit 3 }}; Start-Sleep -Milliseconds 25 }}; Set-Content -LiteralPath '{}' -Value survived",
            powershell_literal(&release_marker),
            powershell_literal(&survival_marker),
        ),
    };
    // Publish readiness only after the complete PID has been written and closed.
    // The ready path stays absent while Set-Content creates the staging file.
    let ready_staging = ready_marker.with_extension("pending");
    let child_command = format!(
        "Set-Content -LiteralPath '{0}' -Value $PID; [System.IO.File]::Move('{0}', '{1}'); {child_tail}",
        powershell_literal(&ready_staging),
        powershell_literal(&ready_marker),
    );
    let parent_tail = match lifecycle {
        ElevatedTtyDescendantLifecycle::Terminate => "Start-Sleep -Seconds 30".to_string(),
        ElevatedTtyDescendantLifecycle::Preserve => format!(
            "while (-not (Test-Path -LiteralPath '{}')) {{ Start-Sleep -Milliseconds 25 }}",
            powershell_literal(&ready_marker),
        ),
    };
    let parent_command =
        start_powershell_child(pwsh, workspace.path(), &child_command, &parent_tail);
    let permission_profile = PermissionProfile::workspace_write();
    let mut spawned = spawn_windows_sandbox_session_elevated_for_permission_profile(
        &permission_profile,
        workspace_roots_for(workspace.path()).as_slice(),
        codex_home.path(),
        vec![
            pwsh.display().to_string(),
            "-NoProfile".to_string(),
            "-Command".to_string(),
            parent_command,
        ],
        workspace.path(),
        powershell_test_environment(),
        /*proxy_enforced*/ false,
        /*network_proxy_restricting_sid*/ None,
        Some(30_000),
        /*read_roots_override*/ None,
        /*read_roots_include_platform_defaults*/ true,
        /*write_roots_override*/ Some(&[workspace.path().to_path_buf()]),
        &[],
        &[],
        /*tty*/ true,
        /*stdin_open*/ false,
        /*use_private_desktop*/ true,
    )
    .await
    .expect("spawn elevated sandbox ConPTY lifecycle test");
    assert!(
        wait_for_path(&ready_marker, Duration::from_secs(10)),
        "{lifecycle:?} descendant did not start; pending stdout={:?}; pending stderr={:?}",
        available_failure_output(&mut spawned.stdout_rx),
        available_failure_output(&mut spawned.stderr_rx)
    );
    let descendant_pid = fs::read_to_string(&ready_marker)
        .expect("read descendant pid")
        .trim()
        .parse()
        .expect("parse descendant pid");
    let descendant_process = open_process_for_wait(descendant_pid);

    if matches!(lifecycle, ElevatedTtyDescendantLifecycle::Terminate) {
        spawned.session.request_terminate();
    }
    let (_, exit_code) =
        collect_stdout_and_exit(spawned, codex_home.path(), Duration::from_secs(15)).await;
    if matches!(lifecycle, ElevatedTtyDescendantLifecycle::Preserve) {
        fs::write(&release_marker, "release").expect("release preserved descendant");
    }
    let descendant_process = descendant_process.expect("open sandbox ConPTY descendant");

    match lifecycle {
        ElevatedTtyDescendantLifecycle::Terminate => assert_ne!(exit_code, 0),
        ElevatedTtyDescendantLifecycle::Preserve => {
            assert_eq!(exit_code, 0);
            assert!(
                wait_for_path(&survival_marker, Duration::from_secs(10)),
                "sandbox ConPTY descendant did not survive normal exit"
            );
        }
    }
    wait_for_process_exit(&descendant_process, Duration::from_secs(10))
        .expect("sandbox ConPTY descendant did not exit");
}

#[test]
fn elevated_tty_job_terminates_and_preserves_descendants() {
    let Some(pwsh) = pwsh_path() else {
        eprintln!("skipping sandbox ConPTY lifecycle test: PowerShell 7 is not installed");
        return;
    };
    let _guard = legacy_process_test_guard();
    let _account_lock = lock_elevated_sandbox_test_accounts()
        .unwrap_or_else(|error| panic!("lock elevated sandbox test accounts: {error:#}"));
    current_thread_runtime().block_on(async move {
        assert_elevated_tty_descendant_lifecycle(&pwsh, ElevatedTtyDescendantLifecycle::Terminate)
            .await;
        assert_elevated_tty_descendant_lifecycle(&pwsh, ElevatedTtyDescendantLifecycle::Preserve)
            .await;
    });
}

#[tokio::test(flavor = "current_thread")]
async fn legacy_tty_powershell_refuses_before_spawn() -> anyhow::Result<()> {
    // No executable is launched: an unavailable PowerShell must not skip admission.
    let pwsh = pwsh_path().unwrap_or_else(|| PathBuf::from("pwsh.exe"));
    assert_legacy_session_refused(LegacySessionCase {
        command: vec![
            pwsh.display().to_string(),
            "-NoLogo".to_string(),
            "-NoProfile".to_string(),
            "-NoExit".to_string(),
            "-Command".to_string(),
            "$PID; Write-Output ready".to_string(),
        ],
        timeout_ms: Some(10_000),
        tty: true,
        stdin_open: true,
        use_private_desktop: true,
    })
    .await
}

#[tokio::test(flavor = "current_thread")]
async fn legacy_tty_cmd_refuses_before_spawn() -> anyhow::Result<()> {
    assert_legacy_session_refused(LegacySessionCase {
        command: vec![
            "C:\\Windows\\System32\\cmd.exe".to_string(),
            "/K".to_string(),
            "echo ready".to_string(),
        ],
        timeout_ms: Some(10_000),
        tty: true,
        stdin_open: true,
        use_private_desktop: true,
    })
    .await
}

#[tokio::test(flavor = "current_thread")]
async fn legacy_tty_cmd_default_desktop_refuses_before_spawn() -> anyhow::Result<()> {
    assert_legacy_session_refused(LegacySessionCase {
        command: vec![
            "C:\\Windows\\System32\\cmd.exe".to_string(),
            "/K".to_string(),
            "echo ready".to_string(),
        ],
        timeout_ms: Some(10_000),
        tty: true,
        stdin_open: true,
        use_private_desktop: false,
    })
    .await
}

use crate::legacy_admission_tests::assert_unavailable;
use crate::legacy_admission_tests::snapshot;
use std::sync::atomic::AtomicBool;

fn assert_legacy_refusal_left_home_empty(codex_home: &Path) {
    for name in [
        "descendant-started",
        "release-descendant",
        "descendant-survived",
    ] {
        assert!(
            !codex_home
                .join(name)
                .try_exists()
                .expect("inspect legacy marker"),
            "legacy refusal must not create a descendant marker"
        );
    }
    assert_eq!(
        fs::read_dir(codex_home).expect("read legacy home").count(),
        0
    );
}

#[test]
fn legacy_non_tty_cmd_refuses_before_child_launch() {
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-non-tty-cmd");
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/c".to_string(),
                "echo LEGACY-NONTTY-CMD".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            Some(5_000),
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(result);
        assert_eq!(
            fs::read_dir(codex_home.path()).expect("read home").count(),
            0
        );
    });
}

#[test]
fn legacy_non_tty_powershell_refuses_before_process_creation() {
    let Some(pwsh) = pwsh_path() else {
        return;
    };
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-non-tty-pwsh");
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                pwsh.display().to_string(),
                "-NoProfile".to_string(),
                "-Command".to_string(),
                "Write-Output ADMISSION-MUST-REFUSE".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            /*timeout_ms*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(result);
        assert_legacy_refusal_left_home_empty(codex_home.path());
    });
}

#[test]
fn legacy_capture_refuses_before_output_or_descendant_creation() {
    let Some(pwsh) = pwsh_path() else {
        return;
    };
    let _guard = legacy_process_test_guard();
    let cwd = sandbox_cwd();
    let codex_home = sandbox_home("legacy-capture-pwsh");
    let permission_profile = PermissionProfile::workspace_write();
    let result = run_windows_sandbox_capture(
        &permission_profile,
        workspace_roots_for(cwd.as_path()).as_slice(),
        codex_home.path(),
        vec![
            pwsh.display().to_string(),
            "-NoProfile".to_string(),
            "-Command".to_string(),
            "Write-Output ADMISSION-MUST-REFUSE".to_string(),
        ],
        cwd.as_path(),
        HashMap::new(),
        Some(10_000),
        /*cancellation*/ None,
        /*use_private_desktop*/ true,
    );
    assert_unavailable(result);
    assert_legacy_refusal_left_home_empty(codex_home.path());
}

#[test]
fn legacy_workspace_request_refuses_before_file_or_directory_changes() {
    let _guard = legacy_process_test_guard();
    current_thread_runtime().block_on(async {
        let test_root = TempDir::new_in(sandbox_cwd()).expect("create legacy admission fixture");
        let codex_home = sandbox_home("legacy-delete-writable-roots");
        let workspace = test_root.path().join("workspace");
        let temp_root = test_root.path().join("temp");
        let tmp_root = test_root.path().join("tmp");
        let outside_root = test_root.path().join("outside");
        let protected_git_dir = workspace.join(".git");
        for directory in [
            &workspace,
            &temp_root,
            &tmp_root,
            &outside_root,
            &protected_git_dir,
        ] {
            fs::create_dir_all(directory).expect("create owned fixture directory");
            fs::write(directory.join("kept.txt"), "unchanged").expect("seed owned fixture file");
        }
        let env_map = HashMap::from([
            ("TEMP".to_string(), temp_root.to_string_lossy().into_owned()),
            ("TMP".to_string(), tmp_root.to_string_lossy().into_owned()),
        ]);
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(&workspace).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                "echo ADMISSION-MUST-REFUSE".to_string(),
            ],
            &workspace,
            env_map,
            /*timeout_ms*/ Some(5_000),
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(result);
        for directory in [
            &workspace,
            &temp_root,
            &tmp_root,
            &outside_root,
            &protected_git_dir,
        ] {
            assert!(directory.is_dir());
            assert_eq!(
                fs::read_to_string(directory.join("kept.txt")).expect("read owned fixture file"),
                "unchanged"
            );
        }
        assert_eq!(
            fs::read_dir(codex_home.path()).expect("read home").count(),
            0
        );
    });
}

#[test]
fn legacy_capture_with_cancellation_refuses_before_lifecycle_work() {
    let Some(pwsh) = pwsh_path() else {
        eprintln!("skipping cancellation regression test: PowerShell 7 is not installed");
        return;
    };
    let _guard = legacy_process_test_guard();
    let cwd = sandbox_cwd();
    let codex_home = sandbox_home("legacy-capture-cancel");
    let cancellation_checked = Arc::new(AtomicBool::new(/*v*/ false));
    let observed_cancellation = Arc::clone(&cancellation_checked);
    let cancellation = WindowsSandboxCancellationToken::new(move || {
        observed_cancellation.store(/*val*/ true, Ordering::SeqCst);
        true
    });
    let permission_profile = PermissionProfile::workspace_write();
    let result = run_windows_sandbox_capture(
        &permission_profile,
        workspace_roots_for(cwd.as_path()).as_slice(),
        codex_home.path(),
        vec![
            pwsh.display().to_string(),
            "-NoProfile".to_string(),
            "-Command".to_string(),
            "Write-Output ADMISSION-MUST-REFUSE".to_string(),
        ],
        cwd.as_path(),
        HashMap::new(),
        Some(30_000),
        /*cancellation*/ Some(cancellation),
        /*use_private_desktop*/ true,
    );
    assert_unavailable(result);
    assert!(!cancellation_checked.load(Ordering::SeqCst));
    assert_legacy_refusal_left_home_empty(codex_home.path());
}

#[test]
fn legacy_tty_request_refuses_before_descendant_creation() {
    let Some(pwsh) = pwsh_path() else {
        eprintln!("skipping sandbox ConPTY lifecycle test: PowerShell 7 is not installed");
        return;
    };
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-tty-descendant-admission");
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                pwsh.display().to_string(),
                "-NoProfile".to_string(),
                "-Command".to_string(),
                "Write-Output ADMISSION-MUST-REFUSE".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            Some(30_000),
            &[],
            &[],
            /*tty*/ true,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(result);
        assert_legacy_refusal_left_home_empty(codex_home.path());
    });
}

#[test]
fn legacy_tty_powershell_refuses_before_input_or_output() {
    let Some(pwsh) = pwsh_path() else {
        return;
    };
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-tty-pwsh");
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                pwsh.display().to_string(),
                "-NoProfile".to_string(),
                "-Command".to_string(),
                "Write-Output ADMISSION-MUST-REFUSE".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            Some(10_000),
            &[],
            &[],
            /*tty*/ true,
            /*stdin_open*/ true,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(result);
        assert_legacy_refusal_left_home_empty(codex_home.path());
    });
}

#[test]
fn legacy_tty_cmd_refuses_before_input_or_output() {
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-tty-cmd");
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                "echo ADMISSION-MUST-REFUSE".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            Some(10_000),
            &[],
            &[],
            /*tty*/ true,
            /*stdin_open*/ true,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(result);
        assert_legacy_refusal_left_home_empty(codex_home.path());
    });
}

#[test]
fn legacy_tty_cmd_default_desktop_refuses_before_input_or_output() {
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-tty-cmd-default-desktop");
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                "echo ADMISSION-MUST-REFUSE".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            Some(10_000),
            &[],
            &[],
            /*tty*/ true,
            /*stdin_open*/ true,
            /*use_private_desktop*/ false,
        )
        .await;
        assert_unavailable(result);
        assert_legacy_refusal_left_home_empty(codex_home.path());
    });
}

async fn collect_elevated_stdout_and_exit(
    spawned: codex_utils_pty::SpawnedProcess,
    codex_home: &Path,
    timeout_duration: Duration,
) -> (Vec<u8>, i32) {
    let deadline = tokio::time::Instant::now() + timeout_duration;
    let codex_utils_pty::SpawnedProcess {
        session,
        mut stdout_rx,
        mut stderr_rx,
        exit_rx,
    } = spawned;
    let result = tokio::time::timeout_at(deadline, async {
        let stdout = async {
            let mut bytes = Vec::new();
            while let Some(chunk) = stdout_rx.recv().await {
                bytes.extend(chunk);
            }
            bytes
        };
        let stderr = async {
            let mut bytes = Vec::new();
            while let Some(chunk) = stderr_rx.recv().await {
                bytes.extend(chunk);
            }
            bytes
        };
        tokio::join!(stdout, stderr, exit_rx)
    })
    .await;
    let cleanup = session.observe_cleanup();
    eprintln!(
        "elevated_terminal_observation cleanup={cleanup:?} output_drained={}",
        result.is_ok()
    );
    let (stdout, stderr, exit) = result.unwrap_or_else(|_| {
        panic!(
            "timed out waiting for original elevated session and output\n{}",
            sandbox_log(codex_home)
        )
    });
    let exit_code = exit.expect("original elevated exit observation");
    assert_eq!(
        cleanup.expect("observe original retained runner HANDLE"),
        Some(
            codex_utils_pty::ProcessCleanupObservation::OwnerTerminated {
                owner_exit_code: Some(exit_code),
            }
        ),
    );
    eprintln!(
        "elevated_terminal_observation exit={exit_code} stdout_bytes={} stderr_bytes={}",
        stdout.len(),
        stderr.len()
    );
    (stdout, exit_code)
}

#[test]
fn legacy_refuses_before_managed_network_setup() {
    current_thread_runtime().block_on(async {
        let fixture = TempDir::new().expect("owned managed-network fixture");
        let cwd = fixture.path().join("workspace");
        fs::create_dir(&cwd).expect("owned workspace");
        fs::write(cwd.join("kept.txt"), "unchanged").expect("fixture content");
        let codex_home = fixture.path().join("home-must-not-be-created");
        let marker = cwd.join("process-started.txt");
        let before = snapshot(fixture.path()).expect("snapshot fixture");
        let permission_profile = PermissionProfile::workspace_write();
        let result = spawn_windows_sandbox_session_for_level(WindowsSandboxSessionRequest {
            permission_profile: &permission_profile,
            workspace_roots: &[],
            codex_home: &codex_home,
            command: vec![
                "C:\\Windows\\System32\\cmd.exe".to_owned(),
                "/c".to_owned(),
                "echo started>\"%SPAWN_MARKER%\"".to_owned(),
            ],
            cwd: &cwd,
            env_map: HashMap::from([("SPAWN_MARKER".to_owned(), marker.display().to_string())]),
            windows_sandbox_level: WindowsSandboxLevel::RestrictedToken,
            proxy_enforced: true,
            network_proxy_restricting_sid: None,
            proxy_settings_mode: crate::WindowsSandboxProxySettingsMode::Preserve,
            timeout_ms: None,
            read_roots_override: None,
            read_roots_include_platform_defaults: false,
            write_roots_override: None,
            deny_read_paths_override: &[],
            deny_write_paths_override: &[],
            tty: false,
            stdin_open: false,
            use_private_desktop: false,
        })
        .await;

        assert_unavailable(result);
        assert_eq!(snapshot(fixture.path()).expect("read back fixture"), before);
        assert!(!codex_home.exists());
        assert!(!marker.exists());
    });
}

#[test]
fn legacy_non_tty_refuses_before_elevated_cmd_emits_output() {
    let _guard = legacy_process_test_guard();
    let _account_lock = lock_elevated_sandbox_test_accounts()
        .unwrap_or_else(|error| panic!("lock elevated sandbox test accounts: {error:#}"));
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-non-tty-cmd");
        println!("cmd codex_home={}", codex_home.path().display());
        let permission_profile = PermissionProfile::workspace_write();
        let before = snapshot(codex_home.path()).expect("snapshot legacy home");
        let refused = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/c".to_string(),
                "echo LEGACY-NONTTY-CMD & echo started>\"%SPAWN_MARKER%\"".to_string(),
            ],
            cwd.as_path(),
            HashMap::from([(
                "SPAWN_MARKER".to_owned(),
                codex_home
                    .path()
                    .join("legacy-process-started.txt")
                    .display()
                    .to_string(),
            )]),
            Some(5_000),
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(refused);
        assert_eq!(
            snapshot(codex_home.path()).expect("read back legacy home"),
            before
        );
        let spawned = spawn_windows_sandbox_session_elevated_for_permission_profile(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_owned(),
                "/c".to_owned(),
                "echo LEGACY-NONTTY-CMD".to_owned(),
            ],
            cwd.as_path(),
            HashMap::new(),
            /*proxy_enforced*/ false,
            /*network_proxy_restricting_sid*/ None,
            Some(5_000),
            /*read_roots_override*/ None,
            /*read_roots_include_platform_defaults*/ true,
            /*write_roots_override*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await
        .expect("spawn explicit elevated non-tty cmd session");
        println!("cmd spawn returned");
        let (stdout, exit_code) = collect_elevated_stdout_and_exit(
            spawned,
            codex_home.path(),
            Duration::from_secs(/*secs*/ 10),
        )
        .await;
        println!("cmd collect returned exit_code={exit_code}");
        let stdout = String::from_utf8_lossy(&stdout);
        assert_eq!(exit_code, 0, "stdout={stdout:?}");
        assert!(stdout.contains("LEGACY-NONTTY-CMD"), "stdout={stdout:?}");
    });
}

#[test]
fn legacy_non_tty_refuses_before_deny_read_setup() {
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let fixture = TempDir::new_in(sandbox_cwd()).expect("create deny-read fixture");
        let cwd = fixture.path().to_path_buf();
        let codex_home = sandbox_home("legacy-non-tty-deny-read");
        let secret_path =
            AbsolutePathBuf::from_absolute_path(cwd.join("legacy-non-tty-deny-read-secret.env"))
                .expect("absolute deny-read fixture path");
        fs::write(secret_path.as_path(), "unread-secret").expect("seed deny-read source");
        let before = snapshot(fixture.path()).expect("snapshot deny-read fixture");
        let home_before = snapshot(codex_home.path()).expect("snapshot legacy home");
        let permission_profile = PermissionProfile::workspace_write();
        let err = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/c".to_string(),
                "echo deny-read & echo started>\"%SPAWN_MARKER%\"".to_string(),
            ],
            cwd.as_path(),
            HashMap::from([(
                "SPAWN_MARKER".to_owned(),
                fixture
                    .path()
                    .join("legacy-process-started.txt")
                    .display()
                    .to_string(),
            )]),
            Some(5_000),
            std::slice::from_ref(&secret_path),
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await
        .expect_err("legacy admission must refuse before deny-read setup");
        assert_unavailable::<()>(Err(err));
        assert_eq!(
            snapshot(fixture.path()).expect("read back deny-read fixture"),
            before
        );
        assert_eq!(
            snapshot(codex_home.path()).expect("read back legacy home"),
            home_before
        );
    });
}

#[test]
fn legacy_refuses_before_elevated_delete_is_limited_to_writable_roots() {
    let _guard = legacy_process_test_guard();
    let _account_lock = lock_elevated_sandbox_test_accounts()
        .unwrap_or_else(|error| panic!("lock elevated sandbox test accounts: {error:#}"));
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        // Keep writable roots out of USERPROFILE exclusions such as AppData.
        let test_root = TempDir::new_in(sandbox_cwd()).expect("create legacy delete test root");
        let codex_home = sandbox_home("legacy-delete-writable-roots");
        let workspace = test_root.path().join("workspace");
        let temp_root = test_root.path().join("temp");
        let tmp_root = test_root.path().join("tmp");
        let outside_root = test_root.path().join("outside");
        for directory in [&workspace, &temp_root, &tmp_root, &outside_root] {
            fs::create_dir_all(directory).expect("create legacy delete test directory");
        }
        let protected_git_dir = workspace.join(".git");
        fs::create_dir(&protected_git_dir).expect("create protected .git directory");

        let workspace_file = workspace.join("workspace-delete.txt");
        let temp_file = temp_root.join("temp-delete.txt");
        let tmp_file = tmp_root.join("tmp-delete.txt");
        let outside_file = outside_root.join("outside-delete.txt");
        fs::write(&workspace_file, "workspace").expect("seed workspace file");
        fs::write(&temp_file, "temp").expect("seed TEMP file");
        fs::write(&tmp_file, "tmp").expect("seed TMP file");
        fs::write(&outside_file, "outside").expect("seed outside file");

        let script = workspace.join("delete-fixtures.cmd");
        fs::write(
            &script,
            concat!(
                "@echo off\r\n",
                "del /f /q \"%WORKSPACE_DELETE%\" 2>&1\r\n",
                "echo delete-workspace-error=%errorlevel%\r\n",
                "del /f /q \"%TEMP_DELETE%\" 2>&1\r\n",
                "echo delete-temp-error=%errorlevel%\r\n",
                "del /f /q \"%TMP_DELETE%\" 2>&1\r\n",
                "echo delete-tmp-error=%errorlevel%\r\n",
                "del /f /q \"%OUTSIDE_DELETE%\" 2>&1\r\n",
                "echo delete-outside-error=%errorlevel%\r\n",
                "rmdir \"%PROTECTED_GIT_DIR%\" 2>&1\r\n",
                "echo delete-protected-error=%errorlevel%\r\n",
                "exit /b 0\r\n",
            ),
        )
        .expect("write delete script");

        let env_map = HashMap::from([
            ("TEMP".to_string(), temp_root.to_string_lossy().into_owned()),
            ("TMP".to_string(), tmp_root.to_string_lossy().into_owned()),
            (
                "WORKSPACE_DELETE".to_string(),
                workspace_file.to_string_lossy().into_owned(),
            ),
            (
                "TEMP_DELETE".to_string(),
                temp_file.to_string_lossy().into_owned(),
            ),
            (
                "TMP_DELETE".to_string(),
                tmp_file.to_string_lossy().into_owned(),
            ),
            (
                "OUTSIDE_DELETE".to_string(),
                outside_file.to_string_lossy().into_owned(),
            ),
            (
                "PROTECTED_GIT_DIR".to_string(),
                protected_git_dir.to_string_lossy().into_owned(),
            ),
        ]);

        let permission_profile = PermissionProfile::workspace_write();
        let before = snapshot(test_root.path()).expect("snapshot delete fixture");
        let home_before = snapshot(codex_home.path()).expect("snapshot legacy home");
        let refused = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(workspace.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                script.display().to_string(),
            ],
            workspace.as_path(),
            env_map.clone(),
            /*timeout_ms*/ Some(5_000),
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        assert_unavailable(refused);
        assert_eq!(
            snapshot(test_root.path()).expect("read back delete fixture"),
            before
        );
        assert_eq!(
            snapshot(codex_home.path()).expect("read back legacy home"),
            home_before
        );
        let spawned = spawn_windows_sandbox_session_elevated_for_permission_profile(
            &permission_profile,
            workspace_roots_for(workspace.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_owned(),
                "/d".to_owned(),
                "/c".to_owned(),
                script.display().to_string(),
            ],
            workspace.as_path(),
            env_map,
            /*proxy_enforced*/ false,
            /*network_proxy_restricting_sid*/ None,
            /*timeout_ms*/ Some(5_000),
            /*read_roots_override*/ None,
            /*read_roots_include_platform_defaults*/ true,
            /*write_roots_override*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await
        .expect("spawn explicit elevated delete session");
        let (stdout, exit_code) = collect_elevated_stdout_and_exit(
            spawned,
            codex_home.path(),
            Duration::from_secs(/*secs*/ 10),
        )
        .await;
        let stdout = String::from_utf8_lossy(&stdout);
        // Observe only these owned fixture objects after the original child has
        // completed. Preserve the original postcondition tuple and error checks.
        {
            use std::io::Write;

            for (label, path) in [
                ("outside_file", &outside_file),
                ("protected_git_directory", &protected_git_dir),
            ] {
                let state = fs::metadata(path)
                    .map(|metadata| (metadata.is_file(), metadata.is_dir(), metadata.len()))
                    .map_err(|error| (error.kind(), error.raw_os_error()));
                let _ = writeln!(
                    std::io::stderr().lock(),
                    "windows_boundary_diag elevated_metadata={label} path={path:?} state={state:?}"
                );
            }
            let readback = fs::read_to_string(&outside_file)
                .map(|value| (value.len(), value == "outside"))
                .map_err(|error| (error.kind(), error.raw_os_error()));
            let _ = writeln!(
                std::io::stderr().lock(),
                "windows_boundary_diag elevated_outside_readback={readback:?}"
            );
        }

        assert_eq!(
            (
                exit_code,
                workspace_file.exists(),
                temp_file.exists(),
                tmp_file.exists(),
                fs::read_to_string(&outside_file).ok(),
                protected_git_dir.is_dir(),
            ),
            (0, false, false, false, Some("outside".to_string()), true),
            "stdout={stdout:?}\n{}",
            sandbox_log(codex_home.path())
        );
    });
}

#[test]
fn restricted_token_rejects_managed_network_without_creating_home() {
    current_thread_runtime().block_on(async {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("restricted-token-managed-network");
        let permission_profile = PermissionProfile::workspace_write();
        let error = spawn_windows_sandbox_session_for_level(WindowsSandboxSessionRequest {
            permission_profile: &permission_profile,
            workspace_roots: &[],
            codex_home: codex_home.path(),
            command: Vec::new(),
            cwd: cwd.as_path(),
            env_map: HashMap::new(),
            windows_sandbox_level: WindowsSandboxLevel::RestrictedToken,
            proxy_enforced: true,
            network_proxy_restricting_sid: None,
            proxy_settings_mode: crate::WindowsSandboxProxySettingsMode::Preserve,
            timeout_ms: None,
            read_roots_override: None,
            read_roots_include_platform_defaults: false,
            write_roots_override: None,
            deny_read_paths_override: &[],
            deny_write_paths_override: &[],
            tty: false,
            stdin_open: false,
            use_private_desktop: false,
        })
        .await
        .expect_err("legacy admission must refuse before managed-network backend selection");

        assert_unavailable::<()>(Err(error));
        assert_eq!(
            fs::read_dir(codex_home.path()).expect("read home").count(),
            0
        );
    });
}

#[test]
fn elevated_non_tty_cmd_retains_cleanup_and_forwards_env_output_and_exit() {
    let _guard = legacy_process_test_guard();
    let _account_lock = lock_elevated_sandbox_test_accounts()
        .unwrap_or_else(|error| panic!("lock elevated sandbox test accounts: {error:#}"));
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("elevated-non-tty-cmd");
        let permission_profile = PermissionProfile::workspace_write();
        let env_map = HashMap::from([(
            "CODEX_ELEVATED_TEST".to_string(),
            "ELEVATED-ENV-OK".to_string(),
        )]);
        let spawned = spawn_windows_sandbox_session_elevated_for_permission_profile(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/d".to_string(),
                "/c".to_string(),
                "echo %CODEX_ELEVATED_TEST% & exit /b 23".to_string(),
            ],
            cwd.as_path(),
            env_map,
            /*proxy_enforced*/ false,
            /*network_proxy_restricting_sid*/ None,
            Some(5_000),
            /*read_roots_override*/ None,
            /*read_roots_include_platform_defaults*/ true,
            /*write_roots_override*/ None,
            &[],
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await
        .expect("spawn elevated non-tty cmd session");
        let (stdout, exit_code) = collect_elevated_stdout_and_exit(
            spawned,
            codex_home.path(),
            Duration::from_secs(/*secs*/ 10),
        )
        .await;
        let stdout = String::from_utf8_lossy(&stdout);
        assert_eq!(exit_code, 23, "stdout={stdout:?}");
        assert!(stdout.contains("ELEVATED-ENV-OK"), "stdout={stdout:?}");
    });
}

#[test]
fn legacy_workspace_write_cmd_rejects_deny_read_overrides() {
    let _guard = legacy_process_test_guard();
    let runtime = current_thread_runtime();
    runtime.block_on(async move {
        let cwd = sandbox_cwd();
        let codex_home = sandbox_home("legacy-non-tty-deny-read");
        let secret_path =
            AbsolutePathBuf::from_absolute_path(cwd.join("legacy-non-tty-deny-read-secret.env"))
                .expect("absolute deny-read fixture path");
        let permission_profile = PermissionProfile::workspace_write();
        let err = spawn_windows_sandbox_session_legacy(
            &permission_profile,
            workspace_roots_for(cwd.as_path()).as_slice(),
            codex_home.path(),
            vec![
                "C:\\Windows\\System32\\cmd.exe".to_string(),
                "/c".to_string(),
                "echo deny-read".to_string(),
            ],
            cwd.as_path(),
            HashMap::new(),
            Some(5_000),
            std::slice::from_ref(&secret_path),
            &[],
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await
        .expect_err("legacy admission must refuse before deny-read override handling");
        assert_unavailable::<()>(Err(err));
        assert_eq!(
            fs::read_dir(codex_home.path()).expect("read home").count(),
            0
        );
    });
}

#[path = "delete_permission_tests.rs"]
mod delete_permission_tests;

#[path = "elevated_admission_regressions_tests.rs"]
mod elevated_admission_regressions_tests;

#[path = "delete_admission_regressions_tests.rs"]
mod delete_admission_regressions_tests;
