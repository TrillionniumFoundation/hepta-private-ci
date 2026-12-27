//! Real named-pipe ownership regressions; no process launch or elevated account setup.
use super::create_runner_pipes;
use crate::runner_pipe::PIPE_ACCESS_INBOUND;
use crate::runner_pipe::PIPE_ACCESS_OUTBOUND;
use crate::runner_pipe::create_named_pipe;
use crate::runner_pipe::pipe_pair;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use anyhow::ensure;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use windows_sys::Win32::Foundation::ERROR_FILE_NOT_FOUND;
use windows_sys::Win32::Foundation::GetHandleInformation;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::System::Pipes::NMPWAIT_NOWAIT;
use windows_sys::Win32::System::Pipes::WaitNamedPipeW;

const INVALID_PIPE_NAME: &str = "codex-invalid-named-pipe-path";

fn current_username() -> Result<String> {
    let username = crate::credential_store::native_primary_user_name()
        .context("query native primary user for Windows pipe fixture")?;
    ensure!(
        !username.is_empty(),
        "Windows current-user fixture is empty"
    );
    Ok(username)
}

fn assert_live(handle: &impl AsRawHandle) {
    let mut flags = 0;
    let result = unsafe { GetHandleInformation(handle.as_raw_handle() as HANDLE, &mut flags) };
    let error = std::io::Error::last_os_error();
    assert_ne!(result, 0, "retained named-pipe owner is invalid: {error}");
}

fn assert_absent(name: &str) {
    let name = to_wide(name);
    let result = unsafe { WaitNamedPipeW(name.as_ptr(), NMPWAIT_NOWAIT) };
    let error = std::io::Error::last_os_error();
    assert_eq!(result, 0, "closed named pipe remains available");
    assert_eq!(
        error.raw_os_error(),
        Some(ERROR_FILE_NOT_FOUND as i32),
        "closed named-pipe server remains registered: {error}",
    );
}

fn original_invalid_name_error(access: u32, username: &str) -> Result<std::io::Error> {
    match create_named_pipe(INVALID_PIPE_NAME, access, username) {
        Ok(handle) => {
            // Keep even an unexpected successful fixture creation under RAII.
            let _owner = unsafe { OwnedHandle::from_raw_handle(handle as _) };
            bail!("invalid named-pipe fixture unexpectedly succeeded")
        }
        Err(error) => {
            ensure!(
                error.raw_os_error().is_some(),
                "fixture did not reach a native pipe error"
            );
            Ok(error)
        }
    }
}

fn require_valid_fixture_pair(first: &str, second: &str, username: &str) -> Result<()> {
    let (first_owner, second_owner) = create_runner_pipes(first, second, username)?;
    assert_live(&first_owner);
    assert_live(&second_owner);
    drop(first_owner);
    drop(second_owner);
    assert_absent(first);
    assert_absent(second);
    Ok(())
}

#[test]
fn second_pipe_creation_failure_closes_the_first_server_handle() -> Result<()> {
    let username = current_username()?;
    let (first, second) = pipe_pair();
    // Prove the unchanged helper, current account and both actual names work.
    require_valid_fixture_pair(&first, &second, &username)?;
    let expected = original_invalid_name_error(PIPE_ACCESS_INBOUND, &username)?;
    let actual = match create_runner_pipes(&first, INVALID_PIPE_NAME, &username) {
        Ok(_owners) => bail!("second invalid pipe unexpectedly succeeded"),
        Err(error) => error,
    };
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_absent(&first);
    assert_absent(&second);
    Ok(())
}

#[test]
fn first_pipe_creation_failure_does_not_create_the_second_server() -> Result<()> {
    let username = current_username()?;
    let (first, second) = pipe_pair();
    require_valid_fixture_pair(&first, &second, &username)?;
    let expected = original_invalid_name_error(PIPE_ACCESS_OUTBOUND, &username)?;
    let actual = match create_runner_pipes(INVALID_PIPE_NAME, &second, &username) {
        Ok(_owners) => bail!("first invalid pipe unexpectedly succeeded"),
        Err(error) => error,
    };
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_absent(&first);
    assert_absent(&second);
    Ok(())
}

#[test]
fn successful_pipe_pair_transfers_each_owner_to_file_until_drop() -> Result<()> {
    let username = current_username()?;
    let (first, second) = pipe_pair();
    let (first_owner, second_owner) = create_runner_pipes(&first, &second, &username)?;
    assert_live(&first_owner);
    assert_live(&second_owner);
    let first_file = File::from(first_owner);
    let second_file = File::from(second_owner);
    assert_live(&first_file);
    assert_live(&second_file);
    drop(first_file);
    assert_absent(&first);
    assert_live(&second_file);
    drop(second_file);
    assert_absent(&second);
    Ok(())
}
