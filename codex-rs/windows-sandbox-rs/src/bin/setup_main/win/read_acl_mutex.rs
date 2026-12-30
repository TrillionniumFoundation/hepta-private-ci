use anyhow::Context;
use anyhow::Result;
use codex_windows_sandbox::to_wide;
use std::ffi::OsStr;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::ERROR_ALREADY_EXISTS;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::System::Threading::CreateMutexW;
use windows_sys::Win32::System::Threading::ReleaseMutex;

const READ_ACL_MUTEX_NAME: &str = "Local\\CodexSandboxReadAcl";

pub(super) struct ReadAclMutexGuard {
    handle: HANDLE,
    // Win32 mutex ownership belongs to the acquiring thread.
    _thread: std::marker::PhantomData<std::rc::Rc<()>>,
}

impl Drop for ReadAclMutexGuard {
    fn drop(&mut self) {
        unsafe {
            let _ = ReleaseMutex(self.handle);
            CloseHandle(self.handle);
        }
    }
}

pub(super) fn acquire_read_acl_mutex() -> Result<Option<ReadAclMutexGuard>> {
    match acquire_named_read_acl_mutex(OsStr::new(READ_ACL_MUTEX_NAME)) {
        Ok(guard) => Ok(Some(guard)),
        Err(error)
            if error
                .downcast_ref::<std::io::Error>()
                .and_then(std::io::Error::raw_os_error)
                == Some(ERROR_ALREADY_EXISTS as i32) =>
        {
            // Preserve the current prepare caller's explicit busy/not-ready path.
            Ok(None)
        }
        Err(error) => Err(error),
    }
}

fn acquire_named_read_acl_mutex(name: &OsStr) -> Result<ReadAclMutexGuard> {
    let name = to_wide(name);
    // SAFETY: name is NUL-terminated and valid for this call. The new handle
    // cannot be inherited, and only a newly created mutex is initially owned.
    let handle = unsafe {
        CreateMutexW(std::ptr::null(), /*binitialowner*/ 1, name.as_ptr())
    };
    let error = unsafe { GetLastError() };
    if handle == 0 {
        return Err(std::io::Error::from_raw_os_error(error as i32))
            .context("CreateMutexW failed for read ACL preparation");
    }
    if error == ERROR_ALREADY_EXISTS {
        // Opening an existing object does not acquire it or prove that any
        // earlier request completed. Close this non-owning handle and fail.
        unsafe {
            CloseHandle(handle);
        }
        return Err(std::io::Error::from_raw_os_error(error as i32))
            .context("read ACL preparation mutex already exists; current request is not ready");
    }
    Ok(ReadAclMutexGuard {
        handle,
        _thread: std::marker::PhantomData,
    })
}

#[cfg(test)]
#[path = "read_acl_mutex_tests.rs"]
mod tests;
