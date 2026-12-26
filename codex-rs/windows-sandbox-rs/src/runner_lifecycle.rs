//! Post-spawn broker lifecycle, shared with the Windows-only native fixture.
//! The production caller retains its original filesystem preparation. This
//! internal module has no admission, credential or sandbox-selection operation.

use super::output;
use super::process_observation::ProcessObservation;
use super::process_observation::observe_process;
use super::sandbox;
use super::TERMINATION_WAIT_MS;
use anyhow::Context;
use anyhow::Result;
use codex_utils_pty::JobObject;
use sandbox::ErrorPayload;
use sandbox::ErrorStage;
use sandbox::ExitPayload;
use sandbox::FramedMessage;
use sandbox::IPC_PROTOCOL_VERSION;
use sandbox::Message;
use sandbox::OutputPayload;
use sandbox::OutputStream;
use sandbox::PipeSpawnHandles;
use sandbox::ResizePayload;
use sandbox::SpawnReady;
use sandbox::decode_bytes;
use sandbox::encode_bytes;
use sandbox::log_note;
use sandbox::read_frame;
use sandbox::to_wide;
use sandbox::write_frame;
use std::fs::File;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use std::os::windows::io::OwnedHandle;
use std::path::Path;
use std::path::PathBuf;
use std::ptr;
use std::sync::Arc;
use std::sync::Mutex as StdMutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::STATUS_DLL_INIT_FAILED;
use windows_sys::Win32::Storage::FileSystem::CreateFileW;
use windows_sys::Win32::Storage::FileSystem::OPEN_EXISTING;
use windows_sys::Win32::System::Console::COORD;
use windows_sys::Win32::System::Console::ResizePseudoConsole;
use windows_sys::Win32::System::Threading::GetProcessId;
use windows_sys::Win32::System::Threading::INFINITE;
use windows_sys::Win32::System::Threading::PROCESS_INFORMATION;
use windows_sys::Win32::System::Threading::TerminateProcess;

pub(super) struct IpcSpawnedProcess<Resources> {
    pub(super) log_dir: PathBuf,
    pub(super) pi: PROCESS_INFORMATION,
    pub(super) job: Arc<JobObject>,
    pub(super) stdout_handle: HANDLE,
    pub(super) stderr_handle: HANDLE,
    pub(super) stdin_handle: Option<HANDLE>,
    pub(super) _inactive_tty_input: Option<OwnedHandle>,
    pub(super) conpty_owner: Option<sandbox::ConptyInstance>,
    pub(super) hpc_handle: Option<HANDLE>,
    pub(super) pipe_handles: Option<PipeSpawnHandles>,
    pub(super) loader_diagnostic_token: Option<OwnedHandle>,
    pub(super) _retained_resources: Resources,
}

/// Open a named pipe created by the parent process.
pub(super) fn open_pipe(name: &str, access: u32) -> Result<HANDLE> {
    let path = to_wide(name);
    let handle = unsafe {
        CreateFileW(
            path.as_ptr(),
            access,
            0,
            std::ptr::null_mut(),
            OPEN_EXISTING,
            0,
            0,
        )
    };
    if handle == windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE {
        let err = unsafe { GetLastError() };
        return Err(anyhow::anyhow!("CreateFileW failed for pipe {name}: {err}"));
    }
    Ok(handle)
}

/// Send an error frame back to the parent process.
pub(super) fn send_error(
    writer: &Arc<StdMutex<File>>,
    stage: ErrorStage,
    windows_error_code: Option<u32>,
    message: String,
) -> Result<()> {
    let msg = FramedMessage {
        version: IPC_PROTOCOL_VERSION,
        message: Message::Error {
            payload: ErrorPayload {
                message,
                stage,
                windows_error_code,
            },
        },
    };
    if let Ok(mut guard) = writer.lock() {
        write_frame(&mut *guard, &msg)?;
    }
    Ok(())
}

/// Stream stdout/stderr from the child into Output frames.
fn spawn_output_reader(
    writer: Arc<StdMutex<File>>,
    handle: HANDLE,
    stream: OutputStream,
    root_exited: Option<Arc<AtomicBool>>,
) -> std::thread::JoinHandle<std::io::Result<()>> {
    output::read_output(handle, root_exited, move |chunk| {
        let msg = FramedMessage {
            version: IPC_PROTOCOL_VERSION,
            message: Message::Output {
                payload: OutputPayload {
                    data_b64: encode_bytes(chunk),
                    stream,
                },
            },
        };
        let mut guard = writer
            .lock()
            .map_err(|_| std::io::Error::other("runner output pipe lock poisoned"))?;
        write_frame(&mut *guard, &msg).map_err(|error| std::io::Error::other(error.to_string()))
    })
}

fn terminate_job_or_process(job: &JobObject, process: HANDLE, log_dir: Option<&Path>) {
    if let Err(job_err) = job.terminate() {
        log_note(
            &format!("runner failed to terminate process tree: {job_err}"),
            log_dir,
        );
        if unsafe { TerminateProcess(process, 1) } == 0 {
            log_note(
                &format!("runner failed to terminate root process: {}", unsafe {
                    GetLastError()
                }),
                log_dir,
            );
        }
    }
}

/// Read stdin/terminate frames and forward to the child process.
fn spawn_input_loop(
    mut reader: File,
    stdin_handle: Option<HANDLE>,
    hpc_handle: Arc<StdMutex<Option<HANDLE>>>,
    job: Arc<JobObject>,
    process: HANDLE,
    log_dir: Option<PathBuf>,
) -> std::thread::JoinHandle<()> {
    std::thread::spawn(move || {
        let mut stdin_handle = stdin_handle;
        loop {
            let msg = match read_frame(&mut reader) {
                Ok(Some(v)) => v,
                Ok(None) => break,
                Err(_) => break,
            };
            match msg.message {
                Message::Stdin { payload } => {
                    let Ok(bytes) = decode_bytes(&payload.data_b64) else {
                        continue;
                    };
                    if let Some(handle) = stdin_handle {
                        let mut offset = 0usize;
                        // `WriteFile` can report success after consuming only part of the buffer
                        // when the target is a pipe. Treat this like a normal partial write and
                        // keep advancing until every decoded stdin byte has been forwarded.
                        //
                        // If the child closes stdin or the pipe enters an error state, we log
                        // that fact, close our local HANDLE, and stop trying to forward later
                        // `Stdin` frames. That prevents silent truncation while also avoiding an
                        // endless stream of failing writes after the child is already gone.
                        while offset < bytes.len() {
                            let chunk = &bytes[offset..];
                            let chunk_len = chunk.len().min(u32::MAX as usize);
                            let mut written = 0u32;
                            let ok = unsafe {
                                windows_sys::Win32::Storage::FileSystem::WriteFile(
                                    handle,
                                    chunk.as_ptr(),
                                    chunk_len as u32,
                                    &mut written,
                                    ptr::null_mut(),
                                )
                            };
                            if ok == 0 {
                                log_note(
                                    &format!(
                                        "runner stdin write failed after {offset} bytes: {}",
                                        unsafe { GetLastError() }
                                    ),
                                    log_dir.as_deref(),
                                );
                                unsafe {
                                    CloseHandle(handle);
                                }
                                stdin_handle = None;
                                break;
                            }
                            if written == 0 {
                                log_note(
                                    "runner stdin write made no progress; closing child stdin",
                                    log_dir.as_deref(),
                                );
                                unsafe {
                                    CloseHandle(handle);
                                }
                                stdin_handle = None;
                                break;
                            }
                            offset += written as usize;
                        }
                    }
                }
                Message::CloseStdin { .. } => {
                    if let Some(handle) = stdin_handle.take() {
                        unsafe {
                            CloseHandle(handle);
                        }
                    }
                }
                Message::Resize {
                    payload: ResizePayload { rows, cols },
                } => {
                    if let Ok(guard) = hpc_handle.lock()
                        && let Some(hpc) = guard.as_ref()
                    {
                        unsafe {
                            let _ = ResizePseudoConsole(
                                *hpc,
                                COORD {
                                    X: cols as i16,
                                    Y: rows as i16,
                                },
                            );
                        }
                    }
                }
                Message::Terminate { .. } => {
                    terminate_job_or_process(&job, process, log_dir.as_deref());
                }
                Message::SpawnRequest { .. } => {}
                Message::SpawnReady { .. } => {}
                Message::Output { .. } => {}
                Message::Exit { .. } => {}
                Message::Error { .. } => {}
            }
        }
        // Losing the owner's control transport is not CloseStdin. End only
        // this runner's job; the existing normal-exit descendant policy still
        // makes this a no-op after preserve_descendants has committed.
        if let Err(error) = job.terminate() {
            log_note(
                &format!("runner control transport closed; owned job termination failed: {error}"),
                log_dir.as_deref(),
            );
        }
        if let Some(handle) = stdin_handle {
            unsafe {
                CloseHandle(handle);
            }
        }
    })
}

pub(super) fn run_spawned<Resources>(
    tty: bool,
    timeout_ms: Option<u64>,
    pipe_read: File,
    pipe_write: Arc<StdMutex<File>>,
    ipc_spawn: &mut IpcSpawnedProcess<Resources>,
) -> Result<i32> {
    let log_dir = Some(ipc_spawn.log_dir.as_path());
    let pi = ipc_spawn.pi;
    let stdout_handle = ipc_spawn.stdout_handle;
    let stderr_handle = ipc_spawn.stderr_handle;
    let job = Arc::clone(&ipc_spawn.job);
    let mut conpty_owner = ipc_spawn.conpty_owner.take();
    let stdin_handle = ipc_spawn.stdin_handle;
    let hpc_handle = Arc::new(StdMutex::new(ipc_spawn.hpc_handle));

    let msg = FramedMessage {
        version: IPC_PROTOCOL_VERSION,
        message: Message::SpawnReady {
            payload: SpawnReady {
                process_id: unsafe { GetProcessId(pi.hProcess) },
            },
        },
    };
    if let Err(err) = if let Ok(mut guard) = pipe_write.lock() {
        write_frame(&mut *guard, &msg)
    } else {
        anyhow::bail!("runner spawn_ready write failed: pipe_write lock poisoned");
    } {
        let _ = send_error(
            &pipe_write,
            ErrorStage::WriteSpawnReady,
            /*windows_error_code*/ None,
            err.to_string(),
        );
        return Err(err);
    }
    let log_dir_owned = log_dir.map(Path::to_path_buf);
    let root_exited = Arc::new(AtomicBool::new(false));
    // A pipe descendant may retain inherited writers after the root exits.
    // ConPTY keeps its existing close-console and read-to-EOF sequence.
    let pipe_exit_signal = (!tty).then(|| Arc::clone(&root_exited));
    let out_thread = spawn_output_reader(
        Arc::clone(&pipe_write),
        stdout_handle,
        OutputStream::Stdout,
        pipe_exit_signal.clone(),
    );
    let err_thread = if stderr_handle != windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE {
        Some(spawn_output_reader(
            Arc::clone(&pipe_write),
            stderr_handle,
            OutputStream::Stderr,
            pipe_exit_signal,
        ))
    } else {
        None
    };

    let _input_thread = spawn_input_loop(
        pipe_read,
        stdin_handle,
        Arc::clone(&hpc_handle),
        Arc::clone(&job),
        pi.hProcess,
        log_dir_owned,
    );

    let timeout = timeout_ms.map(|ms| ms as u32).unwrap_or(INFINITE);
    let (timed_out, raw_exit) = {
        // Borrow only this original PI while its owner still holds the handle.
        let process = unsafe { BorrowedHandle::borrow_raw(pi.hProcess as _) };
        match observe_process(process, timeout)? {
            ProcessObservation::Exited(code) => {
                if let Err(err) = job.preserve_descendants() {
                    log_note(
                        &format!("runner failed to preserve descendants after root exit: {err}"),
                        log_dir,
                    );
                }
                (false, code)
            }
            ProcessObservation::Pending => {
                terminate_job_or_process(&job, pi.hProcess, log_dir);
                match observe_process(process, TERMINATION_WAIT_MS)? {
                    ProcessObservation::Exited(code) => (true, code),
                    ProcessObservation::Pending => {
                        log_note(
                            "runner root process did not exit after termination",
                            log_dir,
                        );
                        anyhow::bail!("runner root process did not exit after termination");
                    }
                }
            }
        }
    };

    root_exited.store(/*val*/ true, Ordering::Release);

    // Keep the timeout UI code distinct from the actual observed root exit.
    let exit_code = if timed_out { 128 + 64 } else { raw_exit as i32 };
    unsafe {
        if pi.hThread != 0 {
            CloseHandle(pi.hThread);
        }
        if pi.hProcess != 0 {
            CloseHandle(pi.hProcess);
        }
    }

    if let Ok(mut guard) = hpc_handle.lock() {
        let _ = guard.take();
    }
    drop(conpty_owner.take());

    let stdout_result = out_thread
        .join()
        .map_err(|_| anyhow::anyhow!("runner stdout reader thread panicked"))
        .and_then(|result| result.context("runner stdout reader failed"));
    let stderr_result = err_thread.map_or(Ok(()), |thread| {
        thread
            .join()
            .map_err(|_| anyhow::anyhow!("runner stderr reader thread panicked"))
            .and_then(|result| result.context("runner stderr reader failed"))
    });
    // Join both readers before reporting any failure; never acknowledge a
    // successful capture after a read or output-frame write failed.
    stdout_result?;
    stderr_result?;

    if exit_code == STATUS_DLL_INIT_FAILED
        && let Some(pipes) = ipc_spawn.pipe_handles.as_ref()
        && let Some(launch_token) = ipc_spawn.loader_diagnostic_token.as_ref()
    {
        let summary = pipes.loader_access_summary(launch_token.as_raw_handle() as HANDLE);
        let diagnostic = FramedMessage {
            version: IPC_PROTOCOL_VERSION,
            message: Message::Output {
                payload: OutputPayload {
                    data_b64: encode_bytes(format!("{summary}\n").as_bytes()),
                    stream: OutputStream::Stderr,
                },
            },
        };
        if let Ok(mut guard) = pipe_write.lock()
            && let Err(err) = write_frame(&mut *guard, &diagnostic)
        {
            log_note(
                &format!("runner loader diagnostic write failed: {err}"),
                log_dir,
            );
        }
    }

    let exit_msg = FramedMessage {
        version: IPC_PROTOCOL_VERSION,
        message: Message::Exit {
            payload: ExitPayload {
                exit_code,
                timed_out,
            },
        },
    };
    if let Ok(mut guard) = pipe_write.lock()
        && let Err(err) = write_frame(&mut *guard, &exit_msg)
    {
        log_note(&format!("runner exit write failed: {err}"), log_dir);
    }

    Ok(exit_code)
}
