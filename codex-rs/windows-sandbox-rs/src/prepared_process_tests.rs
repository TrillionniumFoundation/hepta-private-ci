//! Prepared mechanisms remain unqualified for production image launch.
use super::ConsoleMode;
use super::StderrMode;
use super::StdinMode;
use super::spawn_process_with_pipes_prepared;
use crate::token::prepared_launch_test_support::PreparedLaunchFixture;
use crate::token::prepared_launch_test_support::change_source_version;
use crate::token::prepared_launch_test_support::finish_unexpected_process;
use crate::token::prepared_launch_test_support::live_handle_flags;
use crate::token::prepared_launch_test_support::prepare_fixture;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::collections::HashMap;
use std::io::ErrorKind;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HANDLE_FLAG_INHERIT;

#[test]
fn prepared_context_keeps_original_token_after_source_handle_closes() -> Result<()> {
    let PreparedLaunchFixture {
        context,
        source,
        token_handle,
        temporary,
        ..
    } = prepare_fixture()?;
    drop(source);
    let (owners, desktop, job) = context.into_parts()?;
    assert_eq!(
        (
            owners.as_handle().as_raw_handle() as HANDLE,
            live_handle_flags(token_handle)? & HANDLE_FLAG_INHERIT,
        ),
        (token_handle, 0)
    );
    assert_eq!(
        job.preserve_descendants().err().map(|error| error.kind()),
        Some(ErrorKind::PermissionDenied)
    );
    drop(owners);
    drop(desktop);
    drop(job);
    temporary.close()?;
    Ok(())
}

#[test]
fn prepared_pipe_launch_refuses_changed_source_before_process_creation() -> Result<()> {
    let PreparedLaunchFixture {
        context,
        source,
        root,
        temporary,
        ..
    } = prepare_fixture()?;
    change_source_version(&source)?;
    let image = root.join("not-created.exe");
    let command = [image
        .to_str()
        .context("fixture image path is not Unicode")?
        .to_owned()];
    let result = spawn_process_with_pipes_prepared(
        context,
        &command,
        &root,
        &HashMap::new(),
        StdinMode::Open,
        StderrMode::Separate,
        ConsoleMode::NoWindow,
        /*logs_base_dir*/ None,
    );
    let error = match result {
        Err(error) => error,
        Ok(prepared) => {
            // The accessor borrows the transport; cleanup must keep the
            // original prepared owners alive until this child has terminated.
            let handles = prepared.handles();
            // SAFETY: successful pipe launch transfers these raw endpoints.
            // PipeSpawnHandles does not close them when its wrapper is dropped.
            let _input = handles
                .stdin_write
                .map(|raw| unsafe { OwnedHandle::from_raw_handle(raw as _) });
            let _output = unsafe { OwnedHandle::from_raw_handle(handles.stdout_read as _) };
            let _error = handles
                .stderr_read
                .map(|raw| unsafe { OwnedHandle::from_raw_handle(raw as _) });
            finish_unexpected_process(handles.process, &handles.job())?;
            drop(prepared);
            anyhow::bail!("changed source unexpectedly launched a pipe process");
        }
    };
    assert_eq!(
        error.to_string(),
        "filesystem source or admitted token changed"
    );
    drop(source);
    // Actual deletion succeeds only after the refused context released its
    // retained no-delete-sharing root handles.
    temporary.close()?;
    Ok(())
}
