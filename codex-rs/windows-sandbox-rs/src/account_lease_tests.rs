use super::AccountLease;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::ffi::OsStr;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::process::Command;
use windows_sys::Win32::Foundation::FALSE;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::System::Threading::CreateMutexW;
use windows_sys::Win32::System::Threading::INFINITE;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

fn probe_from_another_process(name: &str) -> Result<Option<i32>> {
    let script = format!(
        "$m=[Threading.Mutex]::new($false,'{name}');try{{if($m.WaitOne(0)){{$m.ReleaseMutex();exit 17}}else{{exit 23}}}}finally{{$m.Dispose()}}"
    );
    Ok(Command::new("powershell.exe")
        .args(["-NoProfile", "-NonInteractive", "-Command", &script])
        .status()?
        .code())
}

#[test]
fn nested_account_lease_excludes_other_processes_until_the_last_drop() -> Result<()> {
    let unique = tempfile::TempDir::new()?;
    let name = format!(
        "Global\\CodexAccountLease-{}",
        unique
            .path()
            .file_name()
            .context("fixture name")?
            .to_string_lossy()
    );
    let outer = AccountLease::acquire_named(OsStr::new(&name))?;
    let inner = AccountLease::acquire_named(OsStr::new(&name))?;
    assert_eq!(probe_from_another_process(&name)?, Some(23));
    drop(outer);
    assert!(AccountLease::held_by_current_thread());
    assert_eq!(probe_from_another_process(&name)?, Some(23));
    drop(inner);
    assert!(!AccountLease::held_by_current_thread());
    assert_eq!(probe_from_another_process(&name)?, Some(17));
    Ok(())
}

#[test]
fn abandoned_kernel_mutex_is_owned_and_released_by_the_new_lease() -> Result<()> {
    let unique = tempfile::TempDir::new()?;
    let name = format!(
        "Global\\CodexAbandonedLease-{}",
        unique
            .path()
            .file_name()
            .context("fixture name")?
            .to_string_lossy()
    );
    let wide = crate::winutil::to_wide(&name);
    let raw = unsafe { CreateMutexW(std::ptr::null_mut(), FALSE, wide.as_ptr()) };
    anyhow::ensure!(raw != 0, "create fixture mutex");
    let _keeper = unsafe { OwnedHandle::from_raw_handle(raw as _) };
    std::thread::spawn(move || -> Result<()> {
        let raw = unsafe { CreateMutexW(std::ptr::null_mut(), FALSE, wide.as_ptr()) };
        anyhow::ensure!(raw != 0, "open fixture mutex");
        let _handle = unsafe { OwnedHandle::from_raw_handle(raw as _) };
        assert_eq!(unsafe { WaitForSingleObject(raw, INFINITE) }, WAIT_OBJECT_0);
        // Intentionally exit this fixture thread without ReleaseMutex. The
        // independent keeper retains the object for the real abandoned wait.
        Ok(())
    })
    .join()
    .map_err(|_| anyhow::anyhow!("fixture owner panicked"))??;
    let lease = AccountLease::acquire_named(OsStr::new(&name))?;
    assert_eq!(probe_from_another_process(&name)?, Some(23));
    drop(lease);
    assert!(!AccountLease::held_by_current_thread());
    assert_eq!(probe_from_another_process(&name)?, Some(17));
    Ok(())
}
