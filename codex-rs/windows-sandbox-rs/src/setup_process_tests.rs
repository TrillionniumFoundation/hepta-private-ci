use super::SetupProcess;
use super::exit_code;
use super::wait_process;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::io;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::panic::AssertUnwindSafe;
use std::process::Command;
use windows_sys::Win32::Foundation::ERROR_ACCESS_DENIED;
use windows_sys::Win32::Foundation::ERROR_INVALID_HANDLE;
use windows_sys::Win32::Foundation::FALSE;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::STILL_ACTIVE;
use windows_sys::Win32::Foundation::TRUE;
use windows_sys::Win32::System::Threading::CreateEventW;
use windows_sys::Win32::System::Threading::SetEvent;

#[test]
fn owned_process_preserves_zero_nonzero_and_still_active_valued_exit_codes() -> Result<()> {
    let mut results = Vec::new();
    for expected in [0, 7, STILL_ACTIVE as u32] {
        let child = Command::new("cmd.exe")
            .args(["/d", "/c", &format!("exit {expected}")])
            .spawn()?;
        let mut process = SetupProcess::new(child.into());
        results.push(process.wait()?);
        assert!(process.terminal);
    }
    assert_eq!(results, vec![0, 7, STILL_ACTIVE as u32]);
    Ok(())
}

#[test]
fn transient_wait_and_query_faults_keep_the_live_owner_until_actual_exit() -> Result<()> {
    let unique = tempfile::TempDir::new()?;
    let name = format!(
        "Global\\CodexSetupExit-{}",
        unique
            .path()
            .file_name()
            .context("fixture name")?
            .to_string_lossy()
    );
    let wide = crate::winutil::to_wide(&name);
    let raw = unsafe { CreateEventW(std::ptr::null_mut(), TRUE, FALSE, wide.as_ptr()) };
    anyhow::ensure!(raw != 0, "create owned fixture event");
    let event = unsafe { OwnedHandle::from_raw_handle(raw as _) };
    let script = format!(
        "$e=[Threading.EventWaitHandle]::OpenExisting('{name}');if(-not $e.WaitOne(5000)){{exit 31}};exit 7"
    );
    let lease = crate::account_lease::AccountLease::acquire()?;
    let child = Command::new("powershell.exe")
        .args(["-NoProfile", "-NonInteractive", "-Command", &script])
        .spawn()?;
    let mut process = SetupProcess::new(child.into());
    let mut waits = 0;
    let mut queries = 0;
    let mut pauses = 0;
    let result = process.wait_with(
        |handle| {
            waits += 1;
            if waits == 1 {
                Err(io::Error::from_raw_os_error(ERROR_INVALID_HANDLE as i32))
            } else {
                wait_process(handle)
            }
        },
        |handle| {
            queries += 1;
            if queries == 1 {
                assert_eq!(exit_code(handle)?, STILL_ACTIVE as u32);
                Err(io::Error::from_raw_os_error(ERROR_ACCESS_DENIED as i32))
            } else {
                exit_code(handle)
            }
        },
        || {
            pauses += 1;
            assert!(crate::account_lease::AccountLease::held_by_current_thread());
            std::thread::sleep(std::time::Duration::from_millis(/*millis*/ 100));
            assert_ne!(unsafe { SetEvent(event.as_raw_handle() as HANDLE) }, 0);
        },
    );
    assert_eq!(
        (
            waits,
            queries,
            pauses,
            result.err().and_then(|e| e.raw_os_error())
        ),
        (2, 2, 1, Some(6))
    );
    assert!(process.terminal && crate::account_lease::AccountLease::held_by_current_thread());
    assert_eq!(exit_code(process.handle.as_raw_handle() as HANDLE)?, 7);
    drop(process);
    drop(lease);
    assert!(!crate::account_lease::AccountLease::held_by_current_thread());
    Ok(())
}

#[test]
fn unwind_reaps_the_owned_helper_before_releasing_the_account_lease() -> Result<()> {
    let mut observer = None;
    let result = std::panic::catch_unwind(AssertUnwindSafe(|| -> Result<()> {
        let _lease = crate::account_lease::AccountLease::acquire()?;
        let child = Command::new("powershell.exe")
            .args([
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Start-Sleep -Milliseconds 500;exit 9",
            ])
            .spawn()?;
        let handle: OwnedHandle = child.into();
        observer = Some(handle.try_clone()?);
        let process = SetupProcess::new(handle);
        assert_eq!(
            exit_code(process.handle.as_raw_handle() as HANDLE)?,
            STILL_ACTIVE as u32
        );
        panic!("controlled owner unwind");
    }));
    assert!(result.is_err());
    let observer = observer.context("actual owned process handle")?;
    assert_eq!(exit_code(observer.as_raw_handle() as HANDLE)?, 9);
    assert!(!crate::account_lease::AccountLease::held_by_current_thread());
    Ok(())
}
