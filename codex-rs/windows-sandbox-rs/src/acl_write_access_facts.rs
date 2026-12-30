//! Read-only facts for the owned ACL fixture's failed WRITE_DAC precondition.

use crate::acl::DenyAceScope;
use crate::acl::dacl_has_complete_deny_for_sid;
use crate::token::LocalSid;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use std::ffi::c_void;
use std::fs::File;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use windows_sys::Win32::Foundation::ERROR_NO_TOKEN;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HLOCAL;
use windows_sys::Win32::Foundation::LUID;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::Authorization::GetSecurityInfo;
use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;
use windows_sys::Win32::Security::CheckTokenMembership;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Security::GetTokenInformation;
use windows_sys::Win32::Security::LUID_AND_ATTRIBUTES;
use windows_sys::Win32::Security::LookupPrivilegeValueW;
use windows_sys::Win32::Security::OWNER_SECURITY_INFORMATION;
use windows_sys::Win32::Security::SE_PRIVILEGE_ENABLED;
use windows_sys::Win32::Security::TOKEN_PRIVILEGES;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::Security::TokenPrivileges;
use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::GetCurrentThread;
use windows_sys::Win32::System::Threading::OpenProcessToken;
use windows_sys::Win32::System::Threading::OpenThreadToken;

struct Allocation(*mut c_void);

impl Drop for Allocation {
    fn drop(&mut self) {
        if !self.0.is_null() {
            // SAFETY: this guard owns the descriptor returned by GetSecurityInfo.
            unsafe { LocalFree(self.0 as HLOCAL) };
        }
    }
}

pub(super) fn owner_dacl(file: &File, owner_rights: &LocalSid) -> Result<String> {
    let mut owner = std::ptr::null_mut();
    let mut dacl = std::ptr::null_mut();
    let mut descriptor = std::ptr::null_mut();
    // SAFETY: the live query handle and output pointers remain valid for the call.
    let code = unsafe {
        GetSecurityInfo(
            file.as_raw_handle() as HANDLE,
            SE_FILE_OBJECT,
            OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
            &mut owner,
            std::ptr::null_mut(),
            &mut dacl,
            std::ptr::null_mut(),
            &mut descriptor,
        )
    };
    let _descriptor = Allocation(descriptor);
    ensure!(code == ERROR_SUCCESS, "query fixture owner/DACL: {code}");
    ensure!(!owner.is_null(), "fixture has no owner SID");
    // SAFETY: the descriptor retains the ACL and the caller retains the valid SID.
    let deny_present = unsafe {
        dacl_has_complete_deny_for_sid(dacl, owner_rights.as_ptr(), WRITE_DAC, DenyAceScope::Object)
    };
    let mut member = 0;
    // A null token selects the current effective token. Membership does not
    // establish which file-access rights the operating system will grant.
    // SAFETY: the descriptor retains the valid owner SID through this query.
    if unsafe {
        CheckTokenMembership(/*tokenhandle*/ 0, owner, &mut member)
    } == 0
    {
        return Err(std::io::Error::last_os_error()).context("query owner SID membership");
    }
    Ok(format!(
        "owner_rights_write_dac_deny={deny_present} owner_sid_enabled_in_effective_token={}",
        member != 0
    ))
}

fn effective_token() -> Result<(&'static str, OwnedHandle)> {
    let mut raw: HANDLE = 0;
    // SAFETY: this opens a query-only handle without changing impersonation.
    if unsafe {
        OpenThreadToken(
            GetCurrentThread(),
            TOKEN_QUERY,
            /*openasself*/ 1,
            &mut raw,
        )
    } != 0
    {
        // SAFETY: the successful call returned a new owned handle.
        return Ok(("thread", unsafe { OwnedHandle::from_raw_handle(raw as _) }));
    }
    let thread_error = std::io::Error::last_os_error();
    if thread_error.raw_os_error() != Some(ERROR_NO_TOKEN as i32) {
        return Err(thread_error).context("query effective thread token");
    }
    // SAFETY: no thread token exists; only TOKEN_QUERY is requested.
    if unsafe { OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut raw) } == 0 {
        return Err(std::io::Error::last_os_error()).context("query process token");
    }
    // SAFETY: the successful call returned a new owned handle.
    Ok(("process", unsafe { OwnedHandle::from_raw_handle(raw as _) }))
}

pub(super) fn privileges() -> Result<String> {
    let (source, token) = effective_token()?;
    // usize storage meets TOKEN_PRIVILEGES alignment.
    let mut buffer = [0usize; 1024];
    let mut length = 0;
    // SAFETY: the owned token and bounded aligned buffer remain live for the query.
    if unsafe {
        GetTokenInformation(
            token.as_raw_handle() as HANDLE,
            TokenPrivileges,
            buffer.as_mut_ptr().cast(),
            std::mem::size_of_val(&buffer) as u32,
            &mut length,
        )
    } == 0
    {
        return Err(std::io::Error::last_os_error()).context("query effective token privileges");
    }
    let offset = std::mem::offset_of!(TOKEN_PRIVILEGES, Privileges);
    ensure!(
        length as usize >= offset && length as usize <= std::mem::size_of_val(&buffer),
        "invalid privilege buffer extent"
    );
    // SAFETY: the successful bounded query returned the fixed count field.
    let count = unsafe { (*buffer.as_ptr().cast::<TOKEN_PRIVILEGES>()).PrivilegeCount } as usize;
    ensure!(count <= 256, "privilege count out of bounds");
    let end = offset
        .checked_add(
            count
                .checked_mul(std::mem::size_of::<LUID_AND_ATTRIBUTES>())
                .context("privilege count overflow")?,
        )
        .context("privilege extent overflow")?;
    ensure!(
        end <= length as usize,
        "privilege entries exceed returned buffer"
    );
    // SAFETY: count, extent and alignment have been checked above.
    let entries = unsafe {
        std::slice::from_raw_parts(
            buffer
                .as_ptr()
                .cast::<u8>()
                .add(offset)
                .cast::<LUID_AND_ATTRIBUTES>(),
            count,
        )
    };
    let mut facts = Vec::new();
    for name in ["SeBackupPrivilege", "SeRestorePrivilege"] {
        let mut luid = LUID {
            LowPart: 0,
            HighPart: 0,
        };
        // SAFETY: the name is NUL-terminated; lookup does not change any token.
        if unsafe { LookupPrivilegeValueW(std::ptr::null(), to_wide(name).as_ptr(), &mut luid) }
            == 0
        {
            return Err(std::io::Error::last_os_error()).context("resolve diagnostic privilege");
        }
        let attributes = entries
            .iter()
            .find(|entry| {
                entry.Luid.LowPart == luid.LowPart && entry.Luid.HighPart == luid.HighPart
            })
            .map(|entry| entry.Attributes);
        let enabled = attributes.map(|value| value & SE_PRIVILEGE_ENABLED != 0);
        facts.push(format!(
            "{name}: attributes={attributes:?}, enabled={enabled:?}"
        ));
    }
    Ok(format!("effective_token={source}; {}", facts.join("; ")))
}
