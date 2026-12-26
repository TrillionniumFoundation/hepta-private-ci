//! Actual ConPTY resource ownership without claiming image-load qualification.
use super::PreparedConptyInstance;
use super::create_conpty;
use super::spawn_conpty_process_prepared;
use crate::token::prepared_launch_test_support::PreparedLaunchFixture;
use crate::token::prepared_launch_test_support::change_source_version;
use crate::token::prepared_launch_test_support::finish_unexpected_process;
use crate::token::prepared_launch_test_support::live_handle_flags;
use crate::token::prepared_launch_test_support::prepare_fixture;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use pretty_assertions::assert_eq;
use std::collections::HashMap;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::sync::Arc;
use windows_sys::Win32::Foundation::HANDLE_FLAG_INHERIT;
use windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE;
use windows_sys::Win32::Storage::FileSystem::FILE_TYPE_PIPE;
use windows_sys::Win32::Storage::FileSystem::GetFileType;

#[test]
fn prepared_conpty_launch_refuses_changed_source_before_process_creation() -> Result<()> {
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
    let result = spawn_conpty_process_prepared(context, &command, &root, &HashMap::new());
    let error = match result {
        Err(error) => error,
        Ok((information, prepared)) => {
            let job = prepared
                .job()
                .context("prepared launch omitted its job owner")?;
            finish_unexpected_process(information, &job)?;
            drop(prepared);
            anyhow::bail!("changed source unexpectedly launched a ConPTY process");
        }
    };
    assert_eq!(
        error.to_string(),
        "filesystem source or admitted token changed"
    );
    drop(source);
    temporary.close()?;
    Ok(())
}

#[test]
fn prepared_conpty_pipe_extraction_keeps_original_owners() -> Result<()> {
    let PreparedLaunchFixture {
        context,
        source,
        token_handle,
        temporary,
        ..
    } = prepare_fixture()?;
    drop(source);
    let (owners, desktop, job) = context.into_parts()?;
    let job_lifetime = Arc::downgrade(&job);
    // Create real terminal resources without creating or admitting any image.
    let mut transport = create_conpty(/*cols*/ 80, /*rows*/ 24)?;
    let original_terminal = transport.raw_handle();
    transport.job = Some(Arc::clone(&job));
    transport._desktop = Some(desktop);
    let mut prepared = PreparedConptyInstance {
        transport,
        _owners: owners,
    };
    let retained_job = prepared.job().context("prepared transport lost its job")?;
    assert!(Arc::ptr_eq(&retained_job, &job));
    assert_eq!(prepared.raw_handle(), original_terminal);
    assert!(original_terminal.is_some_and(|handle| handle != 0 && handle != INVALID_HANDLE_VALUE));
    drop(retained_job);
    drop(job);

    let input = prepared.take_input_write();
    ensure!(
        input != 0 && input != INVALID_HANDLE_VALUE,
        "missing terminal input"
    );
    // SAFETY: take_input_write transfers the actual owned endpoint once.
    let input = unsafe { OwnedHandle::from_raw_handle(input as _) };
    let output = prepared.take_output_read();
    ensure!(
        output != 0 && output != INVALID_HANDLE_VALUE,
        "missing terminal output"
    );
    // SAFETY: take_output_read transfers the actual owned endpoint once.
    let output = unsafe { OwnedHandle::from_raw_handle(output as _) };
    assert_eq!(
        (unsafe { GetFileType(input.as_raw_handle() as _) }, unsafe {
            GetFileType(output.as_raw_handle() as _)
        },),
        (FILE_TYPE_PIPE, FILE_TYPE_PIPE)
    );
    assert_eq!(
        (prepared.take_input_write(), prepared.take_output_read()),
        (0, 0)
    );
    assert_eq!(live_handle_flags(token_handle)? & HANDLE_FLAG_INHERIT, 0);
    assert!(job_lifetime.upgrade().is_some());

    // Close extracted endpoints before ClosePseudoConsole; no reader is left
    // waiting on terminal output while the console is being destroyed.
    drop(input);
    drop(output);
    assert_eq!(live_handle_flags(token_handle)? & HANDLE_FLAG_INHERIT, 0);
    drop(prepared);
    assert!(job_lifetime.upgrade().is_none());
    temporary.close()?;
    Ok(())
}
