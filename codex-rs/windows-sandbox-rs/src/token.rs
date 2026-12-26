use crate::elevated_admission::require_elevated_filesystem_isolation;
use crate::legacy_admission::require_legacy_filesystem_isolation;
use crate::winutil::to_wide;
#[path = "fresh_managed_base.rs"]
pub(crate) mod fresh_managed_base;
#[path = "token_full_restriction.rs"]
mod full_restriction;
#[path = "token_prepared_filesystem.rs"]
mod prepared_filesystem;
#[path = "token_query.rs"]
mod token_query;
use anyhow::Result;
use anyhow::anyhow;
pub use full_restriction::UnqualifiedFullRestrictionToken;
pub(crate) use prepared_filesystem::PreparedFilesystemToken;
use std::ffi::c_void;
pub(crate) use token_query::TokenBytes;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HLOCAL;
use windows_sys::Win32::Foundation::LUID;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::AdjustTokenPrivileges;
use windows_sys::Win32::Security::Authorization::EXPLICIT_ACCESS_W;
use windows_sys::Win32::Security::Authorization::GRANT_ACCESS;
use windows_sys::Win32::Security::Authorization::SetEntriesInAclW;
use windows_sys::Win32::Security::Authorization::TRUSTEE_IS_SID;
use windows_sys::Win32::Security::Authorization::TRUSTEE_IS_UNKNOWN;
use windows_sys::Win32::Security::Authorization::TRUSTEE_W;
use windows_sys::Win32::Security::CopySid;
use windows_sys::Win32::Security::CreateRestrictedToken;
use windows_sys::Win32::Security::CreateWellKnownSid;
use windows_sys::Win32::Security::GetLengthSid;
use windows_sys::Win32::Security::GetTokenInformation;
use windows_sys::Win32::Security::LookupPrivilegeValueW;
use windows_sys::Win32::Security::SetTokenInformation;

use windows_sys::Win32::Security::ACL;
use windows_sys::Win32::Security::SID_AND_ATTRIBUTES;
use windows_sys::Win32::Security::TOKEN_ADJUST_DEFAULT;
use windows_sys::Win32::Security::TOKEN_ADJUST_PRIVILEGES;
use windows_sys::Win32::Security::TOKEN_ADJUST_SESSIONID;
use windows_sys::Win32::Security::TOKEN_ASSIGN_PRIMARY;
use windows_sys::Win32::Security::TOKEN_DUPLICATE;
use windows_sys::Win32::Security::TOKEN_PRIVILEGES;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::Security::TOKEN_USER;
use windows_sys::Win32::Security::TokenDefaultDacl;
use windows_sys::Win32::Security::TokenGroups;
use windows_sys::Win32::Security::TokenUser;
use windows_sys::Win32::System::Threading::GetCurrentProcess;

const DISABLE_MAX_PRIVILEGE: u32 = 0x01;
const LUA_TOKEN: u32 = 0x04;
const WRITE_RESTRICTED: u32 = 0x08;
const GENERIC_ALL: u32 = 0x1000_0000;
const WIN_WORLD_SID: i32 = 1;
const SE_GROUP_LOGON_ID: u32 = 0xC0000000;

#[repr(C)]
struct TokenDefaultDaclInfo {
    default_dacl: *mut ACL,
}

/// Sets a permissive default DACL so sandboxed processes can create pipes/IPC objects
/// without hitting ACCESS_DENIED when PowerShell builds pipelines.
unsafe fn set_default_dacl(h_token: HANDLE, sids: &[*mut c_void]) -> Result<()> {
    if sids.is_empty() {
        return Ok(());
    }
    let entries: Vec<EXPLICIT_ACCESS_W> = sids
        .iter()
        .map(|sid| EXPLICIT_ACCESS_W {
            grfAccessPermissions: GENERIC_ALL,
            grfAccessMode: GRANT_ACCESS,
            grfInheritance: 0,
            Trustee: TRUSTEE_W {
                pMultipleTrustee: std::ptr::null_mut(),
                MultipleTrusteeOperation: 0,
                TrusteeForm: TRUSTEE_IS_SID,
                TrusteeType: TRUSTEE_IS_UNKNOWN,
                ptstrName: *sid as *mut u16,
            },
        })
        .collect();
    let mut p_new_dacl: *mut ACL = std::ptr::null_mut();
    let res = SetEntriesInAclW(
        entries.len() as u32,
        entries.as_ptr(),
        std::ptr::null_mut(),
        &mut p_new_dacl,
    );
    if res != ERROR_SUCCESS {
        return Err(anyhow!("SetEntriesInAclW failed: {res}"));
    }
    let mut info = TokenDefaultDaclInfo {
        default_dacl: p_new_dacl,
    };
    let ok = SetTokenInformation(
        h_token,
        TokenDefaultDacl,
        &mut info as *mut _ as *mut c_void,
        std::mem::size_of::<TokenDefaultDaclInfo>() as u32,
    );
    if ok == 0 {
        let err = GetLastError();
        if !p_new_dacl.is_null() {
            LocalFree(p_new_dacl as HLOCAL);
        }
        return Err(anyhow!(
            "SetTokenInformation(TokenDefaultDacl) failed: {err}",
        ));
    }
    if !p_new_dacl.is_null() {
        LocalFree(p_new_dacl as HLOCAL);
    }
    Ok(())
}

pub unsafe fn world_sid() -> Result<Vec<u8>> {
    let mut size: u32 = 0;
    CreateWellKnownSid(
        WIN_WORLD_SID,
        std::ptr::null_mut(),
        std::ptr::null_mut(),
        &mut size,
    );
    let mut buf: Vec<u8> = vec![0u8; size as usize];
    let ok = CreateWellKnownSid(
        WIN_WORLD_SID,
        std::ptr::null_mut(),
        buf.as_mut_ptr() as *mut c_void,
        &mut size,
    );
    if ok == 0 {
        return Err(anyhow!("CreateWellKnownSid failed: {}", GetLastError()));
    }
    Ok(buf)
}

/// # Safety
/// Caller is responsible for freeing the returned SID with `LocalFree`.
pub unsafe fn convert_string_sid_to_sid(s: &str) -> Option<*mut c_void> {
    #[link(name = "advapi32")]
    unsafe extern "system" {
        fn ConvertStringSidToSidW(StringSid: *const u16, Sid: *mut *mut c_void) -> i32;
    }
    let mut psid: *mut c_void = std::ptr::null_mut();
    let ok = unsafe { ConvertStringSidToSidW(to_wide(s).as_ptr(), &mut psid) };
    if ok != 0 { Some(psid) } else { None }
}

/// Owns a SID allocated by `ConvertStringSidToSidW` and releases it with `LocalFree`.
pub struct LocalSid {
    psid: *mut c_void,
}

impl LocalSid {
    pub fn from_string(sid: &str) -> Result<Self> {
        let psid = unsafe { convert_string_sid_to_sid(sid) }
            .ok_or_else(|| anyhow!("invalid SID string: {sid}"))?;
        Ok(Self { psid })
    }

    pub fn as_ptr(&self) -> *mut c_void {
        self.psid
    }
}

impl Drop for LocalSid {
    fn drop(&mut self) {
        if !self.psid.is_null() {
            unsafe {
                LocalFree(self.psid as HLOCAL);
            }
        }
    }
}

/// # Safety
/// Caller must close the returned token handle.
pub unsafe fn get_current_token_for_restriction() -> Result<HANDLE> {
    let desired = TOKEN_DUPLICATE
        | TOKEN_QUERY
        | TOKEN_ASSIGN_PRIMARY
        | TOKEN_ADJUST_DEFAULT
        | TOKEN_ADJUST_SESSIONID
        | TOKEN_ADJUST_PRIVILEGES;
    let mut h: HANDLE = 0;
    #[link(name = "advapi32")]
    unsafe extern "system" {
        fn OpenProcessToken(
            ProcessHandle: HANDLE,
            DesiredAccess: u32,
            TokenHandle: *mut HANDLE,
        ) -> i32;
    }
    let ok = unsafe { OpenProcessToken(GetCurrentProcess(), desired, &mut h) };
    if ok == 0 {
        return Err(anyhow!("OpenProcessToken failed: {}", GetLastError()));
    }
    Ok(h)
}

pub unsafe fn get_logon_sid_bytes(h_token: HANDLE) -> Result<Vec<u8>> {
    unsafe fn scan_token_groups_for_logon(h: HANDLE) -> Option<Vec<u8>> {
        let mut needed: u32 = 0;
        GetTokenInformation(h, TokenGroups, std::ptr::null_mut(), 0, &mut needed);
        if needed == 0 {
            return None;
        }
        let mut buf: Vec<u8> = vec![0u8; needed as usize];
        let ok = GetTokenInformation(
            h,
            TokenGroups,
            buf.as_mut_ptr() as *mut c_void,
            needed,
            &mut needed,
        );
        if ok == 0 || (needed as usize) < std::mem::size_of::<u32>() {
            return None;
        }
        let group_count = std::ptr::read_unaligned(buf.as_ptr() as *const u32) as usize;
        // TOKEN_GROUPS layout is: DWORD GroupCount; SID_AND_ATTRIBUTES Groups[];
        // On 64-bit, Groups is aligned to pointer alignment after 4-byte GroupCount.
        let after_count = unsafe { buf.as_ptr().add(std::mem::size_of::<u32>()) } as usize;
        let align = std::mem::align_of::<SID_AND_ATTRIBUTES>();
        let aligned = (after_count + (align - 1)) & !(align - 1);
        let groups_ptr = aligned as *const SID_AND_ATTRIBUTES;
        for i in 0..group_count {
            let entry: SID_AND_ATTRIBUTES = std::ptr::read_unaligned(groups_ptr.add(i));
            if (entry.Attributes & SE_GROUP_LOGON_ID) == SE_GROUP_LOGON_ID {
                let sid = entry.Sid;
                let sid_len = GetLengthSid(sid);
                if sid_len == 0 {
                    return None;
                }
                let mut out = vec![0u8; sid_len as usize];
                if CopySid(sid_len, out.as_mut_ptr() as *mut c_void, sid) == 0 {
                    return None;
                }
                return Some(out);
            }
        }
        None
    }

    if let Some(v) = scan_token_groups_for_logon(h_token) {
        return Ok(v);
    }

    #[repr(C)]
    struct TOKEN_LINKED_TOKEN {
        linked_token: HANDLE,
    }
    const TOKEN_LINKED_TOKEN_CLASS: i32 = 19; // TokenLinkedToken
    let mut ln_needed: u32 = 0;
    GetTokenInformation(
        h_token,
        TOKEN_LINKED_TOKEN_CLASS,
        std::ptr::null_mut(),
        0,
        &mut ln_needed,
    );
    if ln_needed >= std::mem::size_of::<TOKEN_LINKED_TOKEN>() as u32 {
        let mut ln_buf: Vec<u8> = vec![0u8; ln_needed as usize];
        let ok = GetTokenInformation(
            h_token,
            TOKEN_LINKED_TOKEN_CLASS,
            ln_buf.as_mut_ptr() as *mut c_void,
            ln_needed,
            &mut ln_needed,
        );
        if ok != 0 {
            let lt: TOKEN_LINKED_TOKEN =
                std::ptr::read_unaligned(ln_buf.as_ptr() as *const TOKEN_LINKED_TOKEN);
            if lt.linked_token != 0 {
                let res = scan_token_groups_for_logon(lt.linked_token);
                CloseHandle(lt.linked_token);
                if let Some(v) = res {
                    return Ok(v);
                }
            }
        }
    }

    Err(anyhow!("Logon SID not present on token"))
}

unsafe fn get_user_sid_bytes(h_token: HANDLE) -> Result<Vec<u8>> {
    let mut needed: u32 = 0;
    GetTokenInformation(h_token, TokenUser, std::ptr::null_mut(), 0, &mut needed);
    if needed == 0 {
        return Err(anyhow!("TokenUser size query returned 0"));
    }
    let mut user_buf: Vec<u8> = vec![0u8; needed as usize];
    let ok = GetTokenInformation(
        h_token,
        TokenUser,
        user_buf.as_mut_ptr() as *mut c_void,
        needed,
        &mut needed,
    );
    if ok == 0 || (needed as usize) < std::mem::size_of::<TOKEN_USER>() {
        return Err(anyhow!(
            "GetTokenInformation(TokenUser) failed: {}",
            GetLastError()
        ));
    }
    let token_user: TOKEN_USER = std::ptr::read_unaligned(user_buf.as_ptr() as *const TOKEN_USER);
    let sid_len = GetLengthSid(token_user.User.Sid);
    if sid_len == 0 {
        return Err(anyhow!(
            "GetLengthSid(TokenUser) failed: {}",
            GetLastError()
        ));
    }
    let mut user_sid_bytes = vec![0u8; sid_len as usize];
    if CopySid(
        sid_len,
        user_sid_bytes.as_mut_ptr() as *mut c_void,
        token_user.User.Sid,
    ) == 0
    {
        return Err(anyhow!("CopySid(TokenUser) failed: {}", GetLastError()));
    }
    Ok(user_sid_bytes)
}

unsafe fn enable_single_privilege(h_token: HANDLE, name: &str) -> Result<()> {
    let mut luid = LUID {
        LowPart: 0,
        HighPart: 0,
    };
    let ok = LookupPrivilegeValueW(std::ptr::null(), to_wide(name).as_ptr(), &mut luid);
    if ok == 0 {
        return Err(anyhow!("LookupPrivilegeValueW failed: {}", GetLastError()));
    }
    let mut tp: TOKEN_PRIVILEGES = std::mem::zeroed();
    tp.PrivilegeCount = 1;
    tp.Privileges[0].Luid = luid;
    tp.Privileges[0].Attributes = 0x00000002; // SE_PRIVILEGE_ENABLED
    let ok2 = AdjustTokenPrivileges(
        h_token,
        0,
        &tp,
        0,
        std::ptr::null_mut(),
        std::ptr::null_mut(),
    );
    if ok2 == 0 {
        return Err(anyhow!("AdjustTokenPrivileges failed: {}", GetLastError()));
    }
    let err = GetLastError();
    if err != 0 {
        return Err(anyhow!("AdjustTokenPrivileges error {err}"));
    }
    Ok(())
}

/// # Safety
/// Caller must close the returned token handle.
pub unsafe fn create_readonly_token_with_cap(
    psid_capability: *mut c_void,
) -> Result<(HANDLE, *mut c_void)> {
    require_legacy_filesystem_isolation()?;
    let base = get_current_token_for_restriction()?;
    let res = create_readonly_token_with_cap_from(base, psid_capability);
    CloseHandle(base);
    res
}

/// Use only the read-only capability for the legacy restricted write check.
/// Broad identity SIDs belong to the default DACL for child-created IPC,
/// not to the set of capabilities authorizing access to existing files.
///
/// # Safety
/// Caller must close the returned token handle; base_token must be a valid primary token.
pub unsafe fn create_readonly_token_with_cap_from(
    base_token: HANDLE,
    psid_capability: *mut c_void,
) -> Result<(HANDLE, *mut c_void)> {
    crate::legacy_admission::require_legacy_filesystem_isolation()?;
    let new_token = create_token_with_caps_from(
        base_token,
        &[psid_capability],
        &[],
        RestrictingIdentity::Exclude,
    )?;
    Ok((new_token, psid_capability))
}

/// Construct an unqualified legacy token for internal diagnostics only.
///
/// This primitive does not constrain ambient parent `FILE_DELETE_CHILD` grants
/// and must not be exposed as a filesystem sandbox entrypoint.
///
/// # Safety
/// Caller must close the returned token handle; base_token must be a valid primary token.
pub unsafe fn create_workspace_write_token_with_caps_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
) -> Result<HANDLE> {
    require_legacy_filesystem_isolation()?;
    create_token_with_caps_from(
        base_token,
        psid_capabilities,
        &[],
        RestrictingIdentity::Exclude,
    )
}

/// Test-only diagnostic constructor with a separate read-only restricting cohort.
/// Read-only SIDs constrain read access but are not added to the child-object
/// default DACL, which grants only the write-capability SIDs.
#[cfg(test)]
pub(crate) unsafe fn create_workspace_write_token_with_caps_and_read_sids_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
    read_only_sids: &[*mut c_void],
) -> Result<HANDLE> {
    create_token_with_caps_from(
        base_token,
        psid_capabilities,
        read_only_sids,
        RestrictingIdentity::Exclude,
    )
}

/// Construct a raw `WRITE_RESTRICTED` token including capability, user and additional SIDs.
///
/// This FFI helper does not verify a dedicated sandbox identity and provides no
/// filesystem isolation guarantee. The input can be the current user's token.
/// Its restricting set also includes the logon SID and `Everyone`; outside ACL
/// grants, including parent `FILE_DELETE_CHILD`, remain possible. Using this
/// helper does not qualify or authorize a managed sandbox launch.
///
/// # Safety
/// `base_token` must be a valid primary token with `TOKEN_DUPLICATE` access.
/// All supplied SID pointers must remain valid during the call. The caller
/// must close the returned token handle. These are FFI validity requirements,
/// not a filesystem security contract.
pub unsafe fn create_workspace_write_token_with_caps_and_user_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
    additional_restricting_sids: &[*mut c_void],
) -> Result<HANDLE> {
    require_elevated_filesystem_isolation()?;
    create_token_with_caps_user_and_additional_restrictions_from(
        base_token,
        psid_capabilities,
        additional_restricting_sids,
    )
}

/// Create a restricted token that includes all provided capability SIDs.
///
/// # Safety
/// Caller must close the returned token handle; base_token must be a valid primary token.
pub unsafe fn create_readonly_token_with_caps_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
) -> Result<HANDLE> {
    require_legacy_filesystem_isolation()?;
    create_token_with_caps_from(
        base_token,
        psid_capabilities,
        &[],
        RestrictingIdentity::Include,
    )
}

/// Construct a raw `WRITE_RESTRICTED` token including capability, user and additional SIDs.
///
/// This FFI helper does not verify a dedicated sandbox identity and provides no
/// read-only filesystem guarantee. The input can be the current user's token.
/// Its restricting set also includes the logon SID and `Everyone`; outside ACL
/// grants, including parent `FILE_DELETE_CHILD`, remain possible. Using this
/// helper does not qualify or authorize a managed sandbox launch.
///
/// # Safety
/// `base_token` must be a valid primary token with `TOKEN_DUPLICATE` access.
/// All supplied SID pointers must remain valid during the call. The caller
/// must close the returned token handle. These are FFI validity requirements,
/// not a filesystem security contract.
pub unsafe fn create_readonly_token_with_caps_and_user_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
    additional_restricting_sids: &[*mut c_void],
) -> Result<HANDLE> {
    require_elevated_filesystem_isolation()?;
    create_token_with_caps_user_and_additional_restrictions_from(
        base_token,
        psid_capabilities,
        additional_restricting_sids,
    )
}

/// Construct a diagnostic token solely for the owned-child stdio probe.
/// This test-only value does not qualify a filesystem sandbox or production launch.
///
/// # Safety
/// The base token and capability SIDs must be valid during the call. The caller
/// must close the returned token handle.
#[cfg(test)]
pub(crate) unsafe fn create_readonly_token_for_stdio_probe(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
) -> Result<HANDLE> {
    create_token_with_caps_from(
        base_token,
        psid_capabilities,
        &[],
        RestrictingIdentity::Include,
    )
}

/// Preserve the original WRITE_RESTRICTED mechanism for the owned MIC fixture.
/// This test-only token does not qualify a filesystem sandbox or production launch.
///
/// # Safety
/// The base token and capability SIDs must be valid during the call. The caller
/// must close the returned token handle.
#[cfg(test)]
pub(crate) unsafe fn create_write_restricted_token_for_mic_probe(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
) -> Result<HANDLE> {
    create_token_with_caps_and_explicit_flags_from(
        base_token,
        psid_capabilities,
        &[],
        RestrictingIdentity::Exclude,
        DISABLE_MAX_PRIVILEGE | LUA_TOKEN | WRITE_RESTRICTED,
    )
}

/// Construct a diagnostic token solely for the separate-desktop-role fixture.
/// It uses the final private workspace mechanism and grants no launch qualification.
///
/// # Safety
/// The base token and capability SIDs must be valid during the call. The caller
/// must close the returned token handle.
#[cfg(test)]
pub(crate) unsafe fn create_workspace_token_for_desktop_probe(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
) -> Result<HANDLE> {
    create_token_with_caps_from(
        base_token,
        psid_capabilities,
        &[],
        RestrictingIdentity::Exclude,
    )
}

unsafe fn create_token_with_caps_user_and_additional_restrictions_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
    additional_restricting_sids: &[*mut c_void],
) -> Result<HANDLE> {
    let mut user_sid_bytes = get_user_sid_bytes(base_token)?;
    let psid_user = user_sid_bytes.as_mut_ptr() as *mut c_void;
    let mut extra_restricting_sids = Vec::with_capacity(additional_restricting_sids.len() + 1);
    extra_restricting_sids.push(psid_user);
    extra_restricting_sids.extend_from_slice(additional_restricting_sids);
    // Keep the dedicated account for owner-scoped named pipes, but do not let
    // ambient Everyone or logon grants substitute for the selected capabilities.
    create_token_with_caps_from(
        base_token,
        psid_capabilities,
        &extra_restricting_sids,
        RestrictingIdentity::Exclude,
    )
}

enum RestrictingIdentity {
    Include,
    Exclude,
}

unsafe fn create_token_with_caps_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
    extra_restricting_sids: &[*mut c_void],
    restricting_identity: RestrictingIdentity,
) -> Result<HANDLE> {
    // Capability-only workspace tokens must require BOTH the ordinary token
    // identity and a capability SID for every access. WRITE_RESTRICTED checks
    // only the restricting SID set for writes; FILE_DELETE_CHILD is not a
    // sufficient boundary under inherited broad-identity directory ACEs.
    let flags = DISABLE_MAX_PRIVILEGE
        | LUA_TOKEN
        | if matches!(restricting_identity, RestrictingIdentity::Include) {
            WRITE_RESTRICTED
        } else {
            0
        };

    create_token_with_caps_and_explicit_flags_from(
        base_token,
        psid_capabilities,
        extra_restricting_sids,
        restricting_identity,
        flags,
    )
}

unsafe fn create_token_with_caps_and_explicit_flags_from(
    base_token: HANDLE,
    psid_capabilities: &[*mut c_void],
    extra_restricting_sids: &[*mut c_void],
    restricting_identity: RestrictingIdentity,
    flags: u32,
) -> Result<HANDLE> {
    if psid_capabilities.is_empty() {
        return Err(anyhow!("no capability SIDs provided"));
    }
    let mut logon_sid_bytes = get_logon_sid_bytes(base_token)?;
    let psid_logon = logon_sid_bytes.as_mut_ptr() as *mut c_void;
    let mut everyone = world_sid()?;
    let psid_everyone = everyone.as_mut_ptr() as *mut c_void;

    let mut entries: Vec<SID_AND_ATTRIBUTES> = psid_capabilities
        .iter()
        .chain(extra_restricting_sids)
        .map(|sid| SID_AND_ATTRIBUTES {
            Sid: *sid,
            Attributes: 0,
        })
        .collect();
    // A restricting SID is an alternative ACE match, not an additional requirement.
    // Legacy workspace writes must not pass via a broad parent Logon/Everyone ACE.
    // The readonly legacy mechanism retains its existing identity policy.
    if matches!(restricting_identity, RestrictingIdentity::Include) {
        entries.push(SID_AND_ATTRIBUTES {
            Sid: psid_logon,
            Attributes: 0,
        });
        entries.push(SID_AND_ATTRIBUTES {
            Sid: psid_everyone,
            Attributes: 0,
        });
    }

    let mut new_token: HANDLE = 0;
    let ok = CreateRestrictedToken(
        base_token,
        flags,
        0,
        std::ptr::null(),
        0,
        std::ptr::null(),
        entries.len() as u32,
        entries.as_mut_ptr(),
        &mut new_token,
    );
    if ok == 0 {
        return Err(anyhow!("CreateRestrictedToken failed: {}", GetLastError()));
    }

    // Additional restricting SIDs are identity markers, not capabilities. Deliberately exclude
    // them from the default DACL so possessing a route identity cannot grant object access.
    let mut dacl_sids: Vec<*mut c_void> = Vec::with_capacity(psid_capabilities.len() + 2);
    dacl_sids.push(psid_logon);
    dacl_sids.push(psid_everyone);
    dacl_sids.extend_from_slice(psid_capabilities);
    // Keep normal identity AND capability grants for child-created IPC objects.
    if let Err(err) = set_default_dacl(new_token, &dacl_sids)
        .and_then(|()| enable_single_privilege(new_token, "SeChangeNotifyPrivilege"))
    {
        CloseHandle(new_token);
        return Err(err);
    }
    Ok(new_token)
}

#[cfg(test)]
#[path = "token_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "token_delete_diagnostics_tests.rs"]
pub(crate) mod delete_diagnostics;

// Raw restricted tokens below are available only to owned-object mechanism tests.
#[cfg(test)]
#[path = "token_mechanism_fixture.rs"]
pub(crate) mod mechanism_fixture;

#[cfg(test)]
#[path = "token_filesystem_tests.rs"]
mod filesystem_tests;

#[cfg(test)]
#[path = "token_delete_authorization_tests.rs"]
mod delete_authorization_tests;

#[cfg(test)]
#[path = "token_current_tests.rs"]
mod current_tests;

#[cfg(test)]
#[path = "token_integrity_probe_tests.rs"]
mod integrity_probe;
