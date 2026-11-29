//! Serialize credentials for the shared machine accounts across CODEX_HOMEs.

use anyhow::Context;
use anyhow::Result;
use std::cell::Cell;
use std::ffi::OsStr;
use std::marker::PhantomData;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::rc::Rc;
use windows_sys::Win32::Foundation::FALSE;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_ABANDONED;
use windows_sys::Win32::Foundation::WAIT_FAILED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::System::Threading::CreateMutexW;
use windows_sys::Win32::System::Threading::INFINITE;
use windows_sys::Win32::System::Threading::ReleaseMutex;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

const NAME: &str = "Global\\CodexSandboxAccountCredentials";
thread_local! {
    static DEPTH: Cell<usize> = const { Cell::new(/*value*/ 0) };
}

pub(crate) struct AccountLease {
    handle: OwnedHandle,
    // Windows mutex ownership is bound to the acquiring thread. In particular,
    // a lease cannot cross an async suspension onto another worker thread.
    _thread: PhantomData<Rc<()>>,
}

impl AccountLease {
    pub(crate) fn acquire() -> Result<Self> {
        Self::acquire_named(OsStr::new(NAME))
    }

    fn acquire_named(name: &OsStr) -> Result<Self> {
        let depth = DEPTH
            .with(Cell::get)
            .checked_add(/*rhs*/ 1)
            .context("account lease nesting overflow")?;
        let name = crate::winutil::to_wide(name);
        // Null attributes retain the caller's default security descriptor and
        // make this handle non-inheritable. No external ACL is changed.
        let raw = unsafe { CreateMutexW(std::ptr::null_mut(), FALSE, name.as_ptr()) };
        if raw == 0 {
            return Err(std::io::Error::last_os_error()).context("create sandbox account mutex");
        }
        // SAFETY: CreateMutexW returned a new owned, non-null kernel handle.
        let handle = unsafe { OwnedHandle::from_raw_handle(raw as _) };
        match unsafe { WaitForSingleObject(raw, INFINITE) } {
            WAIT_OBJECT_0 | WAIT_ABANDONED => {}
            WAIT_FAILED => {
                return Err(std::io::Error::last_os_error())
                    .context("wait for sandbox account mutex");
            }
            status => anyhow::bail!("unexpected sandbox account mutex wait: {status}"),
        }
        DEPTH.with(|value| value.set(depth));
        Ok(Self {
            handle,
            _thread: PhantomData,
        })
    }

    pub(crate) fn held_by_current_thread() -> bool {
        DEPTH.with(Cell::get) != 0
    }
}

impl Drop for AccountLease {
    fn drop(&mut self) {
        unsafe {
            ReleaseMutex(self.handle.as_raw_handle() as HANDLE);
        }
        DEPTH.with(|value| value.set(value.get() - 1));
    }
}

#[cfg(test)]
#[path = "account_lease_tests.rs"]
mod tests;
