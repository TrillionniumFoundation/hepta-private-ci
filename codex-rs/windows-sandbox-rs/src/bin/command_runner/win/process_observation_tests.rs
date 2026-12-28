//! Actual owned-child observations only, not prepared-token or sandbox admission.
use super::ProcessObservation;
use super::observe_process;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use pretty_assertions::assert_eq;
use std::io;
use std::io::Read as _;
use std::io::Write as _;
use std::os::windows::ffi::OsStringExt;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::os::windows::process::CommandExt as _;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;
use windows_sys::Win32::Foundation::DuplicateHandle;
use windows_sys::Win32::Foundation::ERROR_ACCESS_DENIED;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::System::Pipes::PeekNamedPipe;
use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::PROCESS_NAME_WIN32;
use windows_sys::Win32::System::Threading::PROCESS_QUERY_LIMITED_INFORMATION;
use windows_sys::Win32::System::Threading::PROCESS_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::QueryFullProcessImageNameW;

const CHILD_ENTRY_ENV: &str = "CODEX_PROCESS_OBSERVATION_TEST_CHILD_ENTRY";
const CHILD_ENTRY_VALUE: &str = "command-runner-process-observation-v1";
const CHILD_MODE_ENV: &str = "CODEX_PROCESS_OBSERVATION_TEST_CHILD";
const CHILD_ARGUMENTS: [&str; 3] = [
    "--exact",
    "win::process_observation::tests::original_signalled_exit_zero_seven_and_259_require_successful_query",
    "--nocapture",
];

enum ChildFixture {
    Exit { code: u32 },
    StdinEof,
}

fn command(fixture: ChildFixture) -> Result<Command> {
    ensure!(
        std::env::var_os(CHILD_ENTRY_ENV).is_none() && std::env::var_os(CHILD_MODE_ENV).is_none(),
        "an observation fixture child cannot spawn another child"
    );
    // These tests observe the original process handle, not shell parsing. Launch
    // this real test executable with one exact child entry and a private mode.
    let executable = std::env::current_exe().context("observation test executable")?;
    let mode = match fixture {
        ChildFixture::Exit { code } => format!("exit-{code}"),
        ChildFixture::StdinEof => "stdin-eof".to_owned(),
    };
    let mut command = Command::new(executable);
    command
        .args(CHILD_ARGUMENTS)
        .env(CHILD_ENTRY_ENV, CHILD_ENTRY_VALUE)
        .env(CHILD_MODE_ENV, mode);
    command.creation_flags(CREATE_NO_WINDOW);
    command
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::piped());
    Ok(command)
}

fn remaining(deadline: Instant) -> Result<u32> {
    let duration = deadline
        .checked_duration_since(Instant::now())
        .context("original eight-second child deadline expired")?;
    Ok(u32::try_from(duration.as_millis())?)
}

fn with_child(
    mut command: Command,
    check: impl FnOnce(&mut Child, Instant) -> Result<()>,
) -> Result<()> {
    // Capture the original deadline before birth and retain the actual Child during checks.
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 8);
    let mut child = command.spawn()?;
    // Read only this original owned handle before the check can reap the child.
    // A short-lived child can already be gone; a query failure remains UNKNOWN.
    let mut image = [0u16; 32768];
    let mut image_length = image.len() as u32;
    let queried = unsafe {
        QueryFullProcessImageNameW(
            child.as_handle().as_raw_handle() as HANDLE,
            PROCESS_NAME_WIN32,
            image.as_mut_ptr(),
            &mut image_length,
        )
    };
    let (image_state, actual_image, image_error) = if queried == 0 {
        (
            "UNKNOWN_QUERY_FAILED",
            None,
            io::Error::last_os_error().raw_os_error(),
        )
    } else if let Some(image) = image.get(..image_length as usize)
        && !image.is_empty()
    {
        ("OBSERVED", Some(std::ffi::OsString::from_wide(image)), None)
    } else {
        ("UNKNOWN_INVALID_LENGTH", None, None)
    };

    let checked =
        std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| check(&mut child, deadline)));
    drop(child.stdin.take());
    let pre_cleanup = child.try_wait();
    let mut cleanup_kill = None;
    if !matches!(&pre_cleanup, Ok(Some(_))) {
        // Cleanup targets this exact owned Child only, never a PID lookup.
        let stopped = child.kill();
        if let Err(error) = &stopped {
            eprintln!("owned observation test child stop failed: {error}");
        }
        cleanup_kill = Some(stopped);
    }
    // Always attempt the original Child wait before propagating error or panic.
    let reaped = child.wait();
    if let Err(error) = &reaped {
        eprintln!("owned observation test child wait failed: {error}");
    }
    if !matches!(&checked, Ok(Ok(()))) || reaped.is_err() {
        // Inspect only already available bytes after the original owned-child wait.
        // The pinned Rust std creates the parent Stdio::piped handle for overlapped
        // access. One PeekNamedPipe copies a bounded snapshot; do not drain or wait.
        let mut stderr_bytes = [0u8; 1536];
        let mut stderr_read = 0u32;
        let mut stderr_available = 0u32;
        let (stderr_state, captured_stderr, stderr_error): (&str, &[u8], Option<i32>) =
            if reaped.is_err() {
                ("UNKNOWN_UNREAPED", &[], None)
            } else if let Some(stderr) = child.stderr.as_ref() {
                let peeked = unsafe {
                    PeekNamedPipe(
                        stderr.as_raw_handle() as HANDLE,
                        stderr_bytes.as_mut_ptr().cast(),
                        stderr_bytes.len() as u32,
                        &mut stderr_read,
                        &mut stderr_available,
                        std::ptr::null_mut(),
                    )
                };
                if peeked == 0 {
                    (
                        "UNKNOWN_PEEK_FAILED",
                        &[],
                        io::Error::last_os_error().raw_os_error(),
                    )
                } else if let Some(bytes) = stderr_bytes.get(..stderr_read as usize)
                    && stderr_available >= stderr_read
                {
                    ("OBSERVED", bytes, None)
                } else {
                    ("UNKNOWN_INVALID_LENGTH", &[], None)
                }
            } else {
                ("UNKNOWN_NOT_PIPED", &[], None)
            };
        // The encoding is unknown; label this bounded display as lossy UTF-8.
        let stderr_lossy_utf8 = String::from_utf8_lossy(captured_stderr);
        let stderr_truncated = stderr_state == "OBSERVED" && stderr_available > stderr_read;

        // Bound new diagnostic output, including escaped paths, to 4096 bytes.
        // The arguments below are the parent builder's view, not child wire proof.
        let mut diagnostic = io::Cursor::new([0u8; 4096]);
        let formatted = write!(
            diagnostic,
            "owned observation failure truncated=0: pre_cleanup={pre_cleanup:?} cleanup_kill={cleanup_kill:?} wait={reaped:?} stderr_state={stderr_state} stderr_read={stderr_read} stderr_available={stderr_available} stderr_error={stderr_error:?} stderr_truncated={stderr_truncated} stderr_lossy_utf8={stderr_lossy_utf8:?} image_state={image_state} actual_image={actual_image:?} image_error={image_error:?} parent_program={:?} parent_args_not_wire={:?}\n",
            command.get_program(),
            command.get_args().collect::<Vec<_>>(),
        );
        let length = diagnostic.position() as usize;
        let output = diagnostic.get_mut();
        let valid_length = std::str::from_utf8(&output[..length])
            .map_or_else(|error| error.valid_up_to(), str::len);
        if formatted.is_err() || valid_length != length {
            output[b"owned observation failure truncated=".len()] = b'1';
        }
        // One best-effort write only: errors or short writes do not replace the
        // original Result, panic, or wait result, and are never retried here.
        let _ = io::stderr().lock().write(&output[..valid_length]);
    }
    match checked {
        Ok(result) => {
            result?;
            reaped?;
            ensure!(
                Instant::now() < deadline,
                "original eight-second child deadline expired"
            );
            Ok(())
        }
        Err(panic) => std::panic::resume_unwind(panic),
    }
}

fn reduced(process: BorrowedHandle<'_>, rights: u32) -> io::Result<OwnedHandle> {
    let mut raw = 0;
    if unsafe {
        DuplicateHandle(
            GetCurrentProcess(),
            process.as_raw_handle() as HANDLE,
            GetCurrentProcess(),
            &mut raw,
            rights,
            /*binherithandle*/ 0,
            /*dwoptions*/ 0,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(raw as _) })
}

#[test]
fn original_signalled_exit_zero_seven_and_259_require_successful_query() -> Result<()> {
    let exact_child_arguments = std::env::args_os()
        .skip(/*n*/ 1)
        .eq(CHILD_ARGUMENTS.map(std::ffi::OsString::from));
    match (
        std::env::var_os(CHILD_ENTRY_ENV),
        std::env::var_os(CHILD_MODE_ENV),
    ) {
        (None, None) => {}
        (Some(entry), Some(mode)) => {
            ensure!(
                entry == CHILD_ENTRY_VALUE,
                "invalid observation child entry marker"
            );
            ensure!(
                exact_child_arguments,
                "observation child requires its complete exact argument list"
            );
            let code = match mode.to_str() {
                Some("exit-0") => 0,
                Some("exit-7") => 7,
                Some("exit-259") => 259,
                Some("stdin-eof") => {
                    let mut byte = [0u8; 1];
                    ensure!(
                        io::stdin().read(&mut byte)? == 0,
                        "observation child requires stdin EOF without input bytes"
                    );
                    0
                }
                _ => anyhow::bail!("invalid observation child mode"),
            };
            // A real process exit is observed through the original owned handle.
            std::process::exit(code);
        }
        _ => anyhow::bail!("observation child requires both its entry marker and mode"),
    }
    for code in [0, 7, 259] {
        with_child(command(ChildFixture::Exit { code })?, |child, deadline| {
            assert_eq!(
                observe_process(child.as_handle(), remaining(deadline)?)?,
                ProcessObservation::Exited(code)
            );
            Ok(())
        })?;
    }
    Ok(())
}

#[test]
fn actual_wait_and_query_rights_failures_do_not_publish_exit() -> Result<()> {
    with_child(
        command(ChildFixture::Exit { code: 7 })?,
        |child, deadline| {
            assert_eq!(
                observe_process(child.as_handle(), remaining(deadline)?)?,
                ProcessObservation::Exited(7)
            );
            for rights in [PROCESS_QUERY_LIMITED_INFORMATION, PROCESS_SYNCHRONIZE] {
                let handle = reduced(child.as_handle(), rights)?;
                let error = observe_process(handle.as_handle(), /*timeout_ms*/ 0).unwrap_err();
                assert_eq!(error.raw_os_error(), Some(ERROR_ACCESS_DENIED as i32));
            }
            // Failed reduced views cannot change the original process's real exit.
            assert_eq!(
                observe_process(child.as_handle(), remaining(deadline)?)?,
                ProcessObservation::Exited(7)
            );
            Ok(())
        },
    )
}

#[test]
fn actual_live_child_is_pending_until_original_stdin_closes() -> Result<()> {
    with_child(command(ChildFixture::StdinEof)?, |child, deadline| {
        assert_eq!(
            observe_process(child.as_handle(), /*timeout_ms*/ 0)?,
            ProcessObservation::Pending
        );
        drop(child.stdin.take());
        assert_eq!(
            observe_process(child.as_handle(), remaining(deadline)?)?,
            ProcessObservation::Exited(0)
        );
        Ok(())
    })
}
