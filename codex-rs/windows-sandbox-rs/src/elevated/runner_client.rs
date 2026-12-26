use crate::identity::ManagedAccountSource;
use crate::identity::SandboxCreds;
use crate::ipc_framed::ErrorPayload;
use crate::ipc_framed::ErrorStage;
use crate::ipc_framed::FramedMessage;
use crate::ipc_framed::IPC_PROTOCOL_VERSION;
use crate::ipc_framed::Message;
use crate::ipc_framed::SpawnRequest;
use crate::ipc_framed::read_frame;
use crate::ipc_framed::write_frame;
use crate::managed_token_policy::ManagedTokenSnapshot;
use crate::prepared_filesystem::PreparedFilesystemAclContext;
use crate::runner_pipe::PIPE_ACCESS_INBOUND;
use crate::runner_pipe::PIPE_ACCESS_OUTBOUND;
use crate::runner_pipe::connect_pipe;
use crate::runner_pipe::create_named_pipe;
use crate::runner_pipe::find_runner_exe;
use crate::runner_pipe::pipe_pair;
use crate::token::fresh_managed_base::FreshManagedRunnerBase;
use crate::token::fresh_managed_base::read_snapshot;
use crate::winutil::quote_windows_arg;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use std::ffi::c_void;
use std::fs::File;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::path::Path;
use std::ptr;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::DUPLICATE_SAME_ACCESS;
use windows_sys::Win32::Foundation::DuplicateHandle;
use windows_sys::Win32::Foundation::ERROR_LOGON_FAILURE;
use windows_sys::Win32::Foundation::ERROR_NO_SUCH_LOGON_SESSION;
use windows_sys::Win32::Foundation::ERROR_NOT_FOUND;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Security::TOKEN_DUPLICATE;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::System::Diagnostics::Debug::SetErrorMode;
use windows_sys::Win32::System::IO::CancelSynchronousIo;
use windows_sys::Win32::System::Pipes::PeekNamedPipe;
use windows_sys::Win32::System::Threading::CreateProcessWithLogonW;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::GetCurrentThread;
use windows_sys::Win32::System::Threading::OpenProcessToken;
use windows_sys::Win32::System::Threading::PROCESS_INFORMATION;
use windows_sys::Win32::System::Threading::PROCESS_QUERY_LIMITED_INFORMATION;
use windows_sys::Win32::System::Threading::PROCESS_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::STARTUPINFOW;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

const RUNNER_SPAWN_READY_TIMEOUT: Duration = Duration::from_secs(15);
const RUNNER_PIPE_CONNECT_TIMEOUT: Duration = Duration::from_secs(15);
const RUNNER_SPAWN_READY_POLL_INTERVAL: Duration = Duration::from_millis(5);
const RUNNER_ERROR_MODE_FLAGS: u32 = 0x0001 | 0x0002;
const WAIT_OBJECT_0: u32 = 0;

#[path = "runner_process.rs"]
mod process;
pub use process::RunnerCleanupReconciliation;
pub(crate) use process::RunnerProcessOwner;
pub use process::reconcile_runner_cleanup;

#[derive(Debug)]
struct RunnerLogonError {
    code: u32,
}

impl std::fmt::Display for RunnerLogonError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "CreateProcessWithLogonW failed: {}", self.code)
    }
}

impl std::error::Error for RunnerLogonError {}

#[derive(Debug)]
pub(crate) struct RunnerStartupError {
    payload: ErrorPayload,
}

impl RunnerStartupError {
    pub(crate) fn new(payload: ErrorPayload) -> Self {
        Self { payload }
    }
}

impl std::fmt::Display for RunnerStartupError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "runner failed during {:?}: {}",
            self.payload.stage, self.payload.message
        )?;
        if let Some(code) = self.payload.windows_error_code {
            write!(f, " (Windows error {code})")?;
        }
        Ok(())
    }
}

impl std::error::Error for RunnerStartupError {}

pub(crate) struct RunnerTransport {
    pipe_write: File,
    pipe_read: File,
    managed_base: FreshManagedRunnerBase,
    process: RunnerProcessOwner,
}

/// Born only in this original CreateProcessWithLogonW owner. No raw adoption,
/// Clone, serialization or handle export; readback confers no launch authority.
pub(crate) struct OriginalManagedRunnerProcess {
    process: OwnedHandle,
    token: OwnedHandle,
    filesystem: PreparedFilesystemAclContext,
}

impl OriginalManagedRunnerProcess {
    pub(crate) fn readback(&mut self) -> Result<[ManagedTokenSnapshot; 2]> {
        self.filesystem.validate_for_token(self.token.as_handle())?;
        anyhow::ensure!(
            unsafe {
                WaitForSingleObject(
                    self.process.as_raw_handle() as HANDLE,
                    /*dwmilliseconds*/ 0,
                )
            } == 258,
            "original managed process is not live"
        );
        let mut raw = 0;
        anyhow::ensure!(
            unsafe {
                OpenProcessToken(
                    self.process.as_raw_handle() as HANDLE,
                    TOKEN_QUERY,
                    &mut raw,
                )
            } != 0,
            "original managed process token is unqueryable"
        );
        let current = unsafe { OwnedHandle::from_raw_handle(raw as _) };
        let result = [
            read_snapshot(self.token.as_raw_handle() as HANDLE)?,
            read_snapshot(current.as_raw_handle() as HANDLE)?,
        ];
        anyhow::ensure!(
            unsafe {
                WaitForSingleObject(
                    self.process.as_raw_handle() as HANDLE,
                    /*dwmilliseconds*/ 0,
                )
            } == 258,
            "original managed process exited during readback"
        );
        self.filesystem.validate_for_token(self.token.as_handle())?;
        Ok(result)
    }
}

fn is_refreshable_windows_error(code: u32) -> bool {
    matches!(code, ERROR_LOGON_FAILURE | ERROR_NO_SUCH_LOGON_SESSION)
}

fn command_targets_windows_apps(command: &[String]) -> bool {
    command.first().is_some_and(|program| {
        Path::new(program).components().any(|component| {
            component
                .as_os_str()
                .to_string_lossy()
                .eq_ignore_ascii_case("WindowsApps")
        })
    })
}

pub(crate) fn is_refreshable_sandbox_creds_error(err: &anyhow::Error, command: &[String]) -> bool {
    if err
        .downcast_ref::<RunnerLogonError>()
        .is_some_and(|err| is_refreshable_windows_error(err.code))
    {
        return true;
    }

    err.downcast_ref::<RunnerStartupError>().is_some_and(|err| {
        err.payload.stage == ErrorStage::SpawnChild
            && err.payload.windows_error_code.is_some_and(|code| {
                // AppX activation can return 1312 for a healthy sandbox token. Rotating the
                // account password cannot make the same WindowsApps command launch.
                is_refreshable_windows_error(code)
                    && (code != ERROR_NO_SUCH_LOGON_SESSION
                        || !command_targets_windows_apps(command))
            })
    })
}

#[derive(Debug)]
struct RunnerCredentialRetryError {
    original: anyhow::Error,
    later: anyhow::Error,
    stage: &'static str,
}

impl std::fmt::Display for RunnerCredentialRetryError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "initial sandbox launch failed: {:#}; {} failed: {:#}",
            self.original, self.stage, self.later
        )
    }
}

impl std::error::Error for RunnerCredentialRetryError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(self.original.as_ref())
    }
}

pub(crate) fn retry_runner_spawn_once<T>(
    sandbox_creds: SandboxCreds,
    command: &[String],
    mut spawn: impl FnMut(SandboxCreds) -> Result<T>,
    refresh: impl FnOnce() -> Result<SandboxCreds>,
) -> Result<T> {
    match spawn(sandbox_creds) {
        Ok(result) => Ok(result),
        Err(original) if is_refreshable_sandbox_creds_error(&original, command) => {
            let retained = match refresh() {
                Ok(retained) => retained,
                Err(later) => {
                    return Err(RunnerCredentialRetryError {
                        original,
                        later,
                        stage: "read-only credential revalidation",
                    }
                    .into());
                }
            };
            // The existing single retry stays bounded. Both actual failures
            // remain available if that one retry also fails.
            spawn(retained).map_err(|later| {
                RunnerCredentialRetryError {
                    original,
                    later,
                    stage: "the single sandbox launch retry",
                }
                .into()
            })
        }
        Err(error) => Err(error),
    }
}

impl RunnerTransport {
    pub(crate) fn send_spawn_request(&mut self, request: SpawnRequest) -> Result<()> {
        self.managed_base.revalidate()?;
        self.process.arm_timeout(request.timeout_ms)?;
        let spawn_request = FramedMessage {
            version: IPC_PROTOCOL_VERSION,
            message: Message::SpawnRequest {
                payload: Box::new(request),
            },
        };
        write_frame(&mut self.pipe_write, &spawn_request)?;
        self.managed_base.revalidate()
    }

    pub(crate) fn read_spawn_ready(&mut self) -> Result<()> {
        self.read_spawn_ready_before(Instant::now() + RUNNER_SPAWN_READY_TIMEOUT)
    }

    fn read_spawn_ready_before(&mut self, deadline: Instant) -> Result<()> {
        self.managed_base.revalidate()?;
        wait_for_complete_frame(&self.pipe_read, deadline)?;
        let msg = read_frame(&mut self.pipe_read)?
            .ok_or_else(|| anyhow::anyhow!("runner pipe closed before spawn_ready"))?;
        match msg.message {
            Message::SpawnReady { .. } => self.managed_base.revalidate(),
            Message::Error { payload } => Err(RunnerStartupError::new(payload).into()),
            other => Err(anyhow::anyhow!(
                "expected spawn_ready from runner, got {other:?}"
            )),
        }
    }

    pub(crate) fn into_parts(mut self) -> Result<(File, File, RunnerProcessOwner)> {
        self.process.retain_managed_base(self.managed_base)?;
        Ok((self.pipe_write, self.pipe_read, self.process))
    }
}

fn try_take_completed_connect_result(
    connect_thread: &mut Option<thread::JoinHandle<()>>,
    connect_result_rx: &mpsc::Receiver<Result<()>>,
    thread_handle: BorrowedHandle<'_>,
    pipe_label: &str,
) -> Result<Option<Result<()>>> {
    let thread_wait = unsafe {
        WaitForSingleObject(
            thread_handle.as_raw_handle() as HANDLE,
            /*dwmilliseconds*/ 0,
        )
    };
    if thread_wait != WAIT_OBJECT_0 {
        return Ok(None);
    }

    if let Some(connect_thread) = connect_thread.take() {
        let _ = connect_thread.join();
    }

    let result = connect_result_rx.recv().map_err(|_| {
        anyhow::anyhow!("runner {pipe_label} connect thread exited before reporting its result")
    })?;
    Ok(Some(result))
}

fn connect_pipe_with_timeout(
    h_pipe: HANDLE,
    expected_runner_pid: u32,
    pipe_label: &str,
) -> Result<()> {
    let pipe_label = pipe_label.to_string();
    let pipe_label_for_thread = pipe_label.clone();
    let (thread_handle_tx, thread_handle_rx) = mpsc::sync_channel(1);
    let (connect_result_tx, connect_result_rx) = mpsc::sync_channel(1);
    let mut connect_thread = Some(
        thread::Builder::new()
            .name(format!("codex-runner-connect-{pipe_label}"))
            .spawn(move || {
                let current_process = unsafe { GetCurrentProcess() };
                let mut thread_handle = 0;
                let duplicate_ok = unsafe {
                    DuplicateHandle(
                        current_process,
                        GetCurrentThread(),
                        current_process,
                        &mut thread_handle,
                        0,
                        0,
                        DUPLICATE_SAME_ACCESS,
                    )
                };
                if duplicate_ok == 0 {
                    let _ = thread_handle_tx.send(Err(anyhow::anyhow!(
                        "DuplicateHandle failed for runner {pipe_label_for_thread} connect thread: {}",
                        unsafe { GetLastError() }
                    )));
                    return;
                }

                let thread_handle = unsafe { OwnedHandle::from_raw_handle(thread_handle as _) };
                // Transfer the helper thread owner before the blocking pipe connect so the
                // parent can cancel this specific operation if it times out. A failed send
                // drops the same owner instead of leaking the duplicated HANDLE.
                let _ = thread_handle_tx.send(Ok(thread_handle));

                let result = connect_pipe(h_pipe, expected_runner_pid)
                    .map_err(anyhow::Error::from)
                    .context(format!("connect {pipe_label_for_thread}"));
                let _ = connect_result_tx.send(result);
            })?,
    );
    let thread_handle = thread_handle_rx.recv().map_err(|_| {
        anyhow::anyhow!("runner {pipe_label} connect thread exited before publishing its handle")
    })??;

    match connect_result_rx.recv_timeout(RUNNER_PIPE_CONNECT_TIMEOUT) {
        Ok(result) => {
            if let Some(connect_thread) = connect_thread.take() {
                let _ = connect_thread.join();
            }
            result
        }
        Err(mpsc::RecvTimeoutError::Timeout) => {
            if let Some(result) = try_take_completed_connect_result(
                &mut connect_thread,
                &connect_result_rx,
                thread_handle.as_handle(),
                &pipe_label,
            )? {
                result
            } else {
                let cancel_ok =
                    unsafe { CancelSynchronousIo(thread_handle.as_raw_handle() as HANDLE) };
                if cancel_ok == 0 {
                    let err = unsafe { GetLastError() };
                    if err != ERROR_NOT_FOUND {
                        Err(anyhow::anyhow!(
                            "CancelSynchronousIo failed for runner {pipe_label} connect thread: {err}"
                        ))
                    } else if let Some(result) = try_take_completed_connect_result(
                        &mut connect_thread,
                        &connect_result_rx,
                        thread_handle.as_handle(),
                        &pipe_label,
                    )? {
                        result
                    } else {
                        Err(anyhow::anyhow!(
                            "timed out after {}ms connecting runner {pipe_label}",
                            RUNNER_PIPE_CONNECT_TIMEOUT.as_millis()
                        ))
                    }
                } else {
                    // Do not join the helper thread on the timeout path. Parent-side cleanup will
                    // close the pipe handles, which lets the blocked connect unwind without
                    // risking another indefinite wait here.
                    Err(anyhow::anyhow!(
                        "timed out after {}ms connecting runner {pipe_label}",
                        RUNNER_PIPE_CONNECT_TIMEOUT.as_millis()
                    ))
                }
            }
        }
        Err(mpsc::RecvTimeoutError::Disconnected) => {
            if let Some(connect_thread) = connect_thread.take() {
                let _ = connect_thread.join();
            }
            Err(anyhow::anyhow!(
                "runner {pipe_label} connect thread exited before reporting its result"
            ))
        }
    }
}

fn create_runner_pipes(
    pipe_in_name: &str,
    pipe_out_name: &str,
    sandbox_username: &str,
) -> std::io::Result<(OwnedHandle, OwnedHandle)> {
    let pipe_in = create_named_pipe(pipe_in_name, PIPE_ACCESS_OUTBOUND, sandbox_username)?;
    // create_named_pipe returns a new, valid server HANDLE owned by this call.
    let pipe_in = unsafe { OwnedHandle::from_raw_handle(pipe_in as _) };
    let pipe_out = create_named_pipe(pipe_out_name, PIPE_ACCESS_INBOUND, sandbox_username)?;
    // The first owner is already live if this second creation fails.
    let pipe_out = unsafe { OwnedHandle::from_raw_handle(pipe_out as _) };
    Ok((pipe_in, pipe_out))
}

pub(crate) fn spawn_runner_transport(
    codex_home: &Path,
    cwd: &Path,
    sandbox_creds: &SandboxCreds,
    log_dir: Option<&Path>,
    spawn_request: SpawnRequest,
) -> Result<RunnerTransport> {
    let admission = process::admit_runner()?;
    anyhow::ensure!(
        dunce::canonicalize(codex_home)? == dunce::canonicalize(&spawn_request.real_codex_home)?,
        "managed source and spawn request scopes differ"
    );
    let filesystem_roles = spawn_request
        .filesystem_roles
        .as_ref()
        .context("runner: missing versioned filesystem role plan")?;
    let root_resolution = spawn_request
        .root_resolution
        .as_ref()
        .context("runner: missing original root-resolution context")?;
    let permissions =
        crate::ResolvedWindowsSandboxPermissions::try_from_permission_profile_for_workspace_roots(
            &spawn_request.permission_profile,
            &spawn_request.workspace_roots,
        )?;
    crate::validate_filesystem_plan_for_request(
        crate::SandboxSetupRequest {
            permissions: &permissions,
            command_cwd: &spawn_request.cwd,
            env_map: &spawn_request.env,
            codex_home: &spawn_request.real_codex_home,
            proxy_enforced: spawn_request.network_proxy_restricting_sid.is_some(),
        },
        root_resolution,
        filesystem_roles,
    )?;
    let managed_source = ManagedAccountSource::select(codex_home, sandbox_creds)?;
    let (pipe_in_name, pipe_out_name) = pipe_pair();
    let (h_pipe_in, h_pipe_out) =
        create_runner_pipes(&pipe_in_name, &pipe_out_name, &sandbox_creds.username)?;

    let runner_exe = find_runner_exe(codex_home, log_dir);
    let runner_cmdline = runner_exe
        .to_str()
        .map(str::to_owned)
        .unwrap_or_else(|| "codex-command-runner.exe".to_string());
    let runner_full_cmd = format!(
        "{} {} {}",
        quote_windows_arg(&runner_cmdline),
        quote_windows_arg(&format!("--pipe-in={pipe_in_name}")),
        quote_windows_arg(&format!("--pipe-out={pipe_out_name}"))
    );
    let mut cmdline_vec = to_wide(&runner_full_cmd);
    let exe_w = to_wide(&runner_cmdline);
    let cwd_w = to_wide(cwd);
    let user_w = to_wide(&sandbox_creds.username);
    let domain_w = to_wide(".");
    let password_w = to_wide(&sandbox_creds.password);
    let mut si: STARTUPINFOW = unsafe { std::mem::zeroed() };
    si.cb = std::mem::size_of::<STARTUPINFOW>() as u32;
    let mut pi: PROCESS_INFORMATION = unsafe { std::mem::zeroed() };
    let env_block: Option<Vec<u16>> = None;

    let previous_error_mode = unsafe { SetErrorMode(RUNNER_ERROR_MODE_FLAGS) };
    // Sandbox users have no profile state that commands should inherit.
    let spawn_res = unsafe {
        CreateProcessWithLogonW(
            user_w.as_ptr(),
            domain_w.as_ptr(),
            password_w.as_ptr(),
            /*dwlogonflags*/ 0,
            exe_w.as_ptr(),
            cmdline_vec.as_mut_ptr(),
            windows_sys::Win32::System::Threading::CREATE_NO_WINDOW
                | windows_sys::Win32::System::Threading::CREATE_UNICODE_ENVIRONMENT,
            env_block
                .as_ref()
                .map(|block| block.as_ptr() as *const c_void)
                .unwrap_or(ptr::null()),
            cwd_w.as_ptr(),
            &si,
            &mut pi,
        )
    };
    unsafe {
        SetErrorMode(previous_error_mode);
    }
    if spawn_res == 0 {
        let err = unsafe { GetLastError() };
        drop(h_pipe_in);
        drop(h_pipe_out);
        return Err(RunnerLogonError { code: err }.into());
    }
    let expected_runner_pid = pi.dwProcessId;
    let mut runner_process = RunnerProcessOwner::from_admission(
        unsafe { OwnedHandle::from_raw_handle(pi.hProcess as _) },
        admission,
    );

    let connect_result = (|| -> Result<FreshManagedRunnerBase> {
        // This is the sole constructor: actual returned PI, never caller PID/token/handle.
        let mut process = 0;
        anyhow::ensure!(
            unsafe {
                DuplicateHandle(
                    GetCurrentProcess(),
                    pi.hProcess,
                    GetCurrentProcess(),
                    &mut process,
                    PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SYNCHRONIZE,
                    /*binherithandle*/ 0,
                    /*dwoptions*/ 0,
                )
            } != 0
        );
        let process = unsafe { OwnedHandle::from_raw_handle(process as _) };
        let mut token = 0;
        anyhow::ensure!(
            unsafe {
                OpenProcessToken(
                    process.as_raw_handle() as HANDLE,
                    TOKEN_QUERY | TOKEN_DUPLICATE,
                    &mut token,
                )
            } != 0,
            "original managed token is unqueryable"
        );
        let token = unsafe { OwnedHandle::from_raw_handle(token as _) };
        // Observe setup's actual grants with this original PI's held token.
        // These parent-local query owners never cross the runner IPC boundary.
        let filesystem = PreparedFilesystemAclContext::observe_existing(
            &spawn_request.real_codex_home,
            filesystem_roles,
            token.as_handle(),
        )?;
        let birth = OriginalManagedRunnerProcess {
            process,
            token,
            filesystem,
        };
        let managed_base = FreshManagedRunnerBase::capture(managed_source, birth)?;
        connect_pipe_with_timeout(
            h_pipe_in.as_raw_handle() as HANDLE,
            expected_runner_pid,
            "pipe-in",
        )?;
        connect_pipe_with_timeout(
            h_pipe_out.as_raw_handle() as HANDLE,
            expected_runner_pid,
            "pipe-out",
        )?;
        Ok(managed_base)
    })();

    unsafe {
        if pi.hThread != 0 {
            CloseHandle(pi.hThread);
        }
    }

    let managed_base = match connect_result {
        Ok(managed_base) => managed_base,
        Err(error) => {
            drop(h_pipe_in);
            drop(h_pipe_out);
            return Err(runner_process.reconcile_failure(error));
        }
    };

    let mut transport = RunnerTransport {
        // Transfer the same pipe owners into `File`s without adopting either HANDLE again.
        // From here on, the `RunnerTransport` owns closing the pipes on every success/error path.
        pipe_write: File::from(h_pipe_in),
        pipe_read: File::from(h_pipe_out),
        managed_base,
        process: runner_process,
    };
    let startup_result = (|| -> Result<()> {
        // Keep the runner process HANDLE alive until the *entire* startup handshake finishes.
        // That way, a later `send_spawn_request` or `spawn_ready` failure can still terminate the
        // runner instead of leaving a stray `codex-command-runner.exe` behind.
        transport.send_spawn_request(spawn_request)?;
        transport.read_spawn_ready()?;
        Ok(())
    })();
    if let Err(error) = startup_result {
        let error = transport.process.reconcile_failure(error);
        drop(transport);
        return Err(error);
    }

    Ok(transport)
}

fn wait_for_complete_frame(pipe_read: &File, deadline: Instant) -> Result<()> {
    let handle = pipe_read.as_raw_handle() as HANDLE;
    let mut len_buf = [0u8; 4];

    loop {
        anyhow::ensure!(
            Instant::now() < deadline,
            "original runner spawn_ready deadline exhausted"
        );
        let mut bytes_read = 0u32;
        let mut total_available = 0u32;
        let ok = unsafe {
            PeekNamedPipe(
                handle,
                len_buf.as_mut_ptr() as *mut c_void,
                len_buf.len() as u32,
                &mut bytes_read,
                &mut total_available,
                ptr::null_mut(),
            )
        };
        if ok == 0 {
            let err = unsafe { GetLastError() } as i32;
            return Err(anyhow::anyhow!(
                "PeekNamedPipe failed while waiting for spawn_ready: {err}"
            ));
        }

        if bytes_read == len_buf.len() as u32 {
            let frame_len = u32::from_le_bytes(len_buf) as usize;
            let total_len = frame_len
                .checked_add(len_buf.len())
                .ok_or_else(|| anyhow::anyhow!("runner frame length overflow"))?;
            if total_available as usize >= total_len {
                return Ok(());
            }
        }

        if Instant::now() >= deadline {
            return Err(anyhow::anyhow!(
                "original runner spawn_ready deadline exhausted"
            ));
        }

        std::thread::sleep(std::cmp::min(
            RUNNER_SPAWN_READY_POLL_INTERVAL,
            deadline.saturating_duration_since(Instant::now()),
        ));
    }
}

#[cfg(test)]
mod tests {
    use super::RunnerCredentialRetryError;
    use super::RunnerLogonError;
    use super::RunnerStartupError;
    use super::is_refreshable_sandbox_creds_error;
    use super::retry_runner_spawn_once;
    use crate::identity::SandboxCreds;
    use crate::ipc_framed::ErrorPayload;
    use crate::ipc_framed::ErrorStage;
    use pretty_assertions::assert_eq;
    use std::cell::Cell;
    use windows_sys::Win32::Foundation::ERROR_LOGON_FAILURE;
    use windows_sys::Win32::Foundation::ERROR_NO_SUCH_LOGON_SESSION;
    use windows_sys::Win32::Foundation::ERROR_NOT_FOUND;

    #[test]
    fn refreshable_sandbox_creds_error_recognizes_credential_and_child_start_failures() {
        assert_eq!(
            [
                ERROR_LOGON_FAILURE,
                ERROR_NO_SUCH_LOGON_SESSION,
                ERROR_NOT_FOUND,
            ]
            .map(|code| {
                let err =
                    anyhow::Error::new(RunnerLogonError { code }).context("runner launch failed");
                is_refreshable_sandbox_creds_error(&err, &[])
            }),
            [true, true, false]
        );

        assert_eq!(
            [
                (ErrorStage::SpawnChild, ERROR_NO_SUCH_LOGON_SESSION),
                (ErrorStage::SpawnChild, ERROR_NOT_FOUND),
                (ErrorStage::ReadSpawnRequest, ERROR_NO_SUCH_LOGON_SESSION),
            ]
            .map(|(stage, windows_error_code)| {
                let err = anyhow::Error::new(RunnerStartupError::new(ErrorPayload {
                    message: "runner startup failed".to_string(),
                    stage,
                    windows_error_code: Some(windows_error_code),
                }));
                is_refreshable_sandbox_creds_error(&err, &["cmd.exe".to_string()])
            }),
            [true, false, false]
        );

        let windows_apps_commands = [
            vec![
                r"C:\Users\user\AppData\Local\Microsoft\WindowsApps\pwsh.exe".to_string(),
            ],
            vec![
                r"C:\Program Files\WindowsApps\Microsoft.PowerShell_7.6.3.0_x64__8wekyb3d8bbwe\pwsh.exe"
                    .to_string(),
            ],
        ];
        assert_eq!(
            windows_apps_commands.map(|command| {
                let err = anyhow::Error::new(RunnerStartupError::new(ErrorPayload {
                    message: "runner startup failed".to_string(),
                    stage: ErrorStage::SpawnChild,
                    windows_error_code: Some(ERROR_NO_SUCH_LOGON_SESSION),
                }));
                is_refreshable_sandbox_creds_error(&err, &command)
            }),
            [false, false]
        );
    }

    #[test]
    fn rejected_revalidation_keeps_initial_native_failure_and_never_spawns_again() {
        let spawn_count = Cell::new(0);
        let refresh_count = Cell::new(0);
        let error = retry_runner_spawn_once::<()>(
            SandboxCreds {
                username: "test-private-user".into(),
                password: "test-only".into(),
            },
            &["cmd.exe".into()],
            |_| {
                spawn_count.set(spawn_count.get() + 1);
                Err(RunnerLogonError {
                    code: ERROR_LOGON_FAILURE,
                }
                .into())
            },
            || {
                refresh_count.set(refresh_count.get() + 1);
                Err(crate::setup_error::SetupFailure::new(
                    crate::setup_error::SetupErrorCode::HelperCredentialStoreUnsafe,
                    "native object validation refused; retained file unchanged",
                )
                .into())
            },
        )
        .expect_err("rejected validation must fail");
        let retained = error
            .downcast_ref::<RunnerCredentialRetryError>()
            .expect("both failures retained");
        assert_eq!(spawn_count.get(), 1);
        assert_eq!(refresh_count.get(), 1);
        assert_eq!(
            retained
                .original
                .downcast_ref::<RunnerLogonError>()
                .expect("native cause")
                .code,
            ERROR_LOGON_FAILURE
        );
        assert_eq!(
            retained
                .later
                .downcast_ref::<crate::setup_error::SetupFailure>()
                .expect("validation cause")
                .code,
            crate::setup_error::SetupErrorCode::HelperCredentialStoreUnsafe
        );
    }

    #[test]
    fn failed_single_retry_keeps_both_native_failures_without_third_attempt() {
        let spawn_count = Cell::new(0);
        let refresh_count = Cell::new(0);
        let error = retry_runner_spawn_once::<()>(
            SandboxCreds {
                username: "test-private-user".into(),
                password: "test-only".into(),
            },
            &["cmd.exe".into()],
            |_| {
                let attempt = spawn_count.get() + 1;
                spawn_count.set(attempt);
                Err(RunnerLogonError {
                    code: if attempt == 1 {
                        ERROR_LOGON_FAILURE
                    } else {
                        ERROR_NOT_FOUND
                    },
                }
                .into())
            },
            || {
                refresh_count.set(refresh_count.get() + 1);
                Ok(SandboxCreds {
                    username: "test-private-user".into(),
                    password: "test-only".into(),
                })
            },
        )
        .expect_err("both actual attempts failed");
        let retained = error
            .downcast_ref::<RunnerCredentialRetryError>()
            .expect("both attempts retained");
        assert_eq!(spawn_count.get(), 2);
        assert_eq!(refresh_count.get(), 1);
        assert_eq!(
            retained
                .original
                .downcast_ref::<RunnerLogonError>()
                .expect("first cause")
                .code,
            ERROR_LOGON_FAILURE
        );
        assert_eq!(
            retained
                .later
                .downcast_ref::<RunnerLogonError>()
                .expect("second cause")
                .code,
            ERROR_NOT_FOUND
        );
    }

}

#[cfg(test)]
#[path = "runner_client_pipe_ownership_tests.rs"]
mod pipe_ownership_tests;
