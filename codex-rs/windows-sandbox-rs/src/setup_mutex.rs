use anyhow::Context;
use anyhow::Result;
use std::marker::PhantomData;
use std::rc::Rc;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_ABANDONED;
use windows_sys::Win32::Foundation::WAIT_FAILED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::System::Threading::CreateMutexExW;
use windows_sys::Win32::System::Threading::INFINITE;
use windows_sys::Win32::System::Threading::MUTEX_MODIFY_STATE;
use windows_sys::Win32::System::Threading::ReleaseMutex;
use windows_sys::Win32::System::Threading::SYNCHRONIZATION_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

/// Owns one synchronous phase of Windows sandbox setup.
///
/// Windows mutex ownership belongs to a thread. Identity recovery calls the setup
/// orchestrator synchronously, so nested acquisitions on that thread are valid.
/// Keeping the guard on its acquiring thread also makes each drop release exactly
/// one acquisition. The orchestrator and helper use separate mutex names so the
/// helper can retain its writer lock even if the waiting orchestrator exits.
pub(crate) struct SetupMutexGuard {
    handle: HANDLE,
    _same_thread: PhantomData<Rc<()>>,
}

pub(crate) fn acquire_named_mutex(name: &str) -> Result<SetupMutexGuard> {
    let name: Vec<u16> = name
        .encode_utf16()
        .chain(std::iter::once(/*value*/ 0))
        .collect();
    let handle = unsafe {
        CreateMutexExW(
            std::ptr::null(),
            name.as_ptr(),
            /*dwflags*/ 0,
            MUTEX_MODIFY_STATE | SYNCHRONIZATION_SYNCHRONIZE,
        )
    };
    if handle == 0 {
        return Err(std::io::Error::last_os_error())
            .context("create or open Windows sandbox setup mutex");
    }
    let wait = unsafe { WaitForSingleObject(handle, INFINITE) };
    match wait {
        WAIT_OBJECT_0 | WAIT_ABANDONED => {
            // Abandonment gives ownership but proves nothing about readiness.
            // The caller still executes its original validation/setup/error path.
            Ok(SetupMutexGuard {
                handle,
                _same_thread: PhantomData,
            })
        }
        wait => {
            let error = if wait == WAIT_FAILED {
                std::io::Error::last_os_error()
            } else {
                std::io::Error::other(format!("unexpected setup mutex wait result {wait}"))
            };
            unsafe {
                CloseHandle(handle);
            }
            Err(error).context("wait for Windows sandbox setup mutex")
        }
    }
}

impl Drop for SetupMutexGuard {
    fn drop(&mut self) {
        unsafe {
            ReleaseMutex(self.handle);
            CloseHandle(self.handle);
        }
    }
}
