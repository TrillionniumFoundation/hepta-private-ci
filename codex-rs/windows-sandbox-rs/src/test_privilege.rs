//! Thread-local privilege isolation for owned Windows test fixtures.
//! The process token and all production access checks remain unchanged.

use pretty_assertions::assert_eq;
use std::ffi::c_void;
use std::marker::PhantomData;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::ptr;
use std::rc::Rc;
use windows_sys::Win32::Foundation::ERROR_NO_TOKEN;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Security::CreateRestrictedToken;
use windows_sys::Win32::Security::DISABLE_MAX_PRIVILEGE;
use windows_sys::Win32::Security::ImpersonateLoggedOnUser;
use windows_sys::Win32::Security::RevertToSelf;
use windows_sys::Win32::Security::TOKEN_DUPLICATE;
use windows_sys::Win32::Security::TOKEN_IMPERSONATE;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::GetCurrentThread;
use windows_sys::Win32::System::Threading::OpenProcessToken;
use windows_sys::Win32::System::Threading::OpenThreadToken;
use windows_sys::Win32::System::Threading::SetThreadToken;

pub(crate) struct PrivilegeRestrictedCaller {
    previous_token: Option<OwnedHandle>,
    // The guard must restore the same thread on which it entered impersonation.
    _same_thread: PhantomData<Rc<()>>,
}

impl PrivilegeRestrictedCaller {
    pub(crate) fn enter() -> Self {
        let token_access = TOKEN_QUERY | TOKEN_DUPLICATE | TOKEN_IMPERSONATE;
        let mut token = 0;
        // SAFETY: the current-thread pseudo-handle is valid and token is writable.
        let previous_token = if unsafe {
            OpenThreadToken(
                GetCurrentThread(),
                token_access,
                /*openasself*/ 1,
                &mut token,
            )
        } != 0
        {
            // SAFETY: successful OpenThreadToken returns an owned, valid handle.
            Some(unsafe { OwnedHandle::from_raw_handle(token as *mut c_void) })
        } else {
            assert_eq!(
                std::io::Error::last_os_error().raw_os_error(),
                Some(ERROR_NO_TOKEN as i32),
                "inspect caller thread token",
            );
            None
        };
        let process_token = if previous_token.is_none() {
            assert_ne!(
                // SAFETY: the process pseudo-handle is valid and token is writable.
                unsafe { OpenProcessToken(GetCurrentProcess(), token_access, &mut token) },
                0,
                "open caller process token: {}",
                std::io::Error::last_os_error(),
            );
            // SAFETY: successful OpenProcessToken returns an owned, valid handle.
            Some(unsafe { OwnedHandle::from_raw_handle(token as *mut c_void) })
        } else {
            None
        };
        let mut restricted_token = 0;
        assert_ne!(
            // SAFETY: a retained OwnedHandle keeps token valid with TOKEN_DUPLICATE;
            // all null arrays have zero counts and the output pointer is writable.
            unsafe {
                CreateRestrictedToken(
                    token,
                    DISABLE_MAX_PRIVILEGE,
                    /*disablesidcount*/ 0,
                    ptr::null(),
                    /*deleteprivilegecount*/ 0,
                    ptr::null(),
                    /*restrictedsidcount*/ 0,
                    ptr::null(),
                    &mut restricted_token,
                )
            },
            0,
            "remove caller privileges: {}",
            std::io::Error::last_os_error(),
        );
        // SAFETY: successful CreateRestrictedToken transfers this new handle to us.
        let restricted_token =
            unsafe { OwnedHandle::from_raw_handle(restricted_token as *mut c_void) };
        assert_ne!(
            // SAFETY: the live token has QUERY/DUPLICATE/IMPERSONATE access;
            // Windows retains its own reference after successful impersonation.
            unsafe { ImpersonateLoggedOnUser(restricted_token.as_raw_handle() as HANDLE) },
            0,
            "impersonate caller without privileges: {}",
            std::io::Error::last_os_error(),
        );
        drop(process_token);
        Self {
            previous_token,
            _same_thread: PhantomData,
        }
    }
}

impl Drop for PrivilegeRestrictedCaller {
    fn drop(&mut self) {
        // SAFETY: this non-Send guard runs on the entering thread, and any previous
        // impersonation token remains owned here with TOKEN_IMPERSONATE access.
        let restored = unsafe {
            match &self.previous_token {
                Some(token) => SetThreadToken(ptr::null(), token.as_raw_handle() as HANDLE),
                None => RevertToSelf(),
            }
        };
        if restored == 0 {
            // A reused test thread must never continue under the fixture token.
            std::process::abort();
        }
    }
}
