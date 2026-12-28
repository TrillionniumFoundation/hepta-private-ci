//! Existing DPAPI authentication and native local account provenance.
use super::SANDBOX_USERS_GROUP;
use super::native::check;
use super::native::copy_bounded_sid;
use super::native::copy_sid;
use super::native::fail;
use super::native::known_sid;
use super::native::named_sid;
use super::native::same_sid;
use super::native::sid_ptr;
use super::native::token_information;
use super::native::token_user;
use crate::dpapi;
use crate::setup::OFFLINE_USERNAME;
use crate::setup::ONLINE_USERNAME;
use crate::setup_error::SetupErrorCode;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use base64::Engine;
use base64::engine::general_purpose::STANDARD as BASE64;
use std::mem::size_of;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::ptr;
use windows_sys::Win32::Foundation as foundation;
use windows_sys::Win32::NetworkManagement::NetManagement as net;
use windows_sys::Win32::Security as security;
use windows_sys::Win32::System::SystemServices as system_services;

const NERR_USER_NOT_FOUND: u32 = 2221;

struct NetBuffer(*mut u8);
impl Drop for NetBuffer {
    fn drop(&mut self) {
        if !self.0.is_null() {
            unsafe { net::NetApiBufferFree(self.0.cast()) };
        }
    }
}

pub(super) fn local_user_sid(username: &str) -> Result<Option<Vec<u32>>> {
    ensure!(
        matches!(username, OFFLINE_USERNAME | ONLINE_USERNAME),
        "unexpected sandbox account name"
    );
    let mut raw = ptr::null_mut();
    let status = unsafe {
        net::NetUserGetInfo(
            ptr::null(),
            to_wide(username).as_ptr(),
            /*level*/ 23,
            &mut raw,
        )
    };
    let buffer = NetBuffer(raw);
    if status == NERR_USER_NOT_FOUND {
        return Ok(None);
    }
    ensure!(
        status == net::NERR_Success && !buffer.0.is_null(),
        "local account lookup failed for {username}: native status {status}"
    );
    let user = unsafe { &*buffer.0.cast::<net::USER_INFO_23>() };
    copy_sid(user.usri23_user_sid).map(Some)
}

fn sid_bytes(sid: &[u32]) -> Vec<u8> {
    unsafe {
        std::slice::from_raw_parts(
            sid_ptr(sid).cast::<u8>(),
            security::GetLengthSid(sid_ptr(sid)) as usize,
        )
        .to_vec()
    }
}

pub(super) fn local_private_group_sid() -> Result<Vec<u32>> {
    let mut computer = [0u16; 256];
    let mut length = computer.len() as u32;
    check(unsafe {
        windows_sys::Win32::System::WindowsProgramming::GetComputerNameW(
            computer.as_mut_ptr(),
            &mut length,
        )
    })?;
    ensure!(
        length > 0 && length < computer.len() as u32,
        "invalid native local computer name length"
    );
    let computer = String::from_utf16(&computer[..length as usize])?;
    ensure!(
        !computer.contains(['\\', '/', '\0']),
        "invalid native local computer name"
    );
    named_sid(
        &format!("{computer}\\{SANDBOX_USERS_GROUP}"),
        security::SidTypeAlias,
    )
}

pub fn local_private_sandbox_group_sid() -> Result<Vec<u8>> {
    local_private_group_sid().map(|sid| sid_bytes(&sid))
}

pub fn local_private_sandbox_account_sid(username: &str) -> Result<Vec<u8>> {
    local_user_sid(username)?
        .context("fixed local sandbox account is absent")
        .map(|sid| sid_bytes(&sid))
}

pub fn require_private_accounts_absent() -> Result<()> {
    let offline = local_user_sid(OFFLINE_USERNAME)?;
    let online = local_user_sid(ONLINE_USERNAME)?;
    if offline.is_some() || online.is_some() {
        return Err(fail(
            SetupErrorCode::HelperUserProvisionFailed,
            format!(
                "this home has no matching protected credentials; local account presence: offline={}, online={}; no account is adopted or reset",
                offline.is_some(),
                online.is_some()
            ),
        ));
    }
    Ok(())
}

pub(super) struct SecretText(pub(super) String);
impl Drop for SecretText {
    fn drop(&mut self) {
        for byte in unsafe { self.0.as_bytes_mut() } {
            unsafe {
                ptr::write_volatile(byte, /*src*/ 0)
            };
        }
    }
}

struct SecretWide(Vec<u16>);
impl Drop for SecretWide {
    fn drop(&mut self) {
        for value in &mut self.0 {
            unsafe {
                ptr::write_volatile(value, /*src*/ 0)
            };
        }
    }
}

pub(super) fn validate_record(
    record: &crate::setup::SandboxUserRecord,
    host_sid: &[u32],
) -> Result<SecretText> {
    let encrypted = BASE64
        .decode(record.password.as_bytes())
        .context("decode protected credential")?;
    let mut clear = dpapi::unprotect(&encrypted).context("unprotect retained credential")?;
    let decoded = std::str::from_utf8(&clear)
        .map(str::to_owned)
        .context("protected credential password is not UTF8");
    for byte in &mut clear {
        unsafe {
            ptr::write_volatile(byte, /*src*/ 0)
        };
    }
    let password = SecretText(decoded?);
    ensure!(
        !password.0.is_empty() && !password.0.contains('\0'),
        "invalid protected password encoding"
    );
    let expected =
        local_user_sid(&record.username)?.context("protected sandbox account is absent")?;
    ensure!(
        !same_sid(&expected, host_sid),
        "sandbox credential resolves to the real host user"
    );
    let wide_password = SecretWide(to_wide(&password.0));
    let mut token = 0;
    let ok = unsafe {
        security::LogonUserW(
            to_wide(&record.username).as_ptr(),
            to_wide(".").as_ptr(),
            wide_password.0.as_ptr(),
            security::LOGON32_LOGON_INTERACTIVE,
            security::LOGON32_PROVIDER_DEFAULT,
            &mut token,
        )
    };
    let logon_error = unsafe { foundation::GetLastError() };
    if ok == 0 {
        return Err(fail(
            SetupErrorCode::HelperUserProvisionFailed,
            format!(
                "local sandbox LogonUserW verification failed for {}: native status {logon_error}",
                record.username
            ),
        ));
    }
    let token = unsafe { OwnedHandle::from_raw_handle(token as _) };
    let user = token_user(token.as_raw_handle() as foundation::HANDLE)?;
    ensure!(
        same_sid(&user, &expected) && !same_sid(&user, host_sid),
        "authenticated sandbox token SID differs from the local account or equals the host"
    );
    let administrators = known_sid(security::WinBuiltinAdministratorsSid)?;
    let system = known_sid(security::WinLocalSystemSid)?;
    ensure!(
        !same_sid(&user, &administrators) && !same_sid(&user, &system),
        "sandbox user is a privileged principal"
    );
    let (words, length) = token_information(
        token.as_raw_handle() as foundation::HANDLE,
        security::TokenGroups,
    )?;
    ensure!(
        length >= size_of::<security::TOKEN_GROUPS>(),
        "short TokenGroups"
    );
    let groups = unsafe { &*words.as_ptr().cast::<security::TOKEN_GROUPS>() };
    let count = groups.GroupCount as usize;
    let offset = std::mem::offset_of!(security::TOKEN_GROUPS, Groups);
    ensure!(
        count <= 1024 && offset + count * size_of::<security::SID_AND_ATTRIBUTES>() <= length,
        "sandbox group list exceeds the native buffer"
    );
    let entries = unsafe { std::slice::from_raw_parts(groups.Groups.as_ptr(), count) };
    // The qualified local alias supplies the actual deny-group SID. An external
    // domain with the same display name must not satisfy the isolation boundary.
    let private_group = local_private_group_sid()?;
    let mut same_local_domain = 0;
    check(unsafe {
        security::EqualDomainSid(
            sid_ptr(&expected),
            sid_ptr(&private_group),
            &mut same_local_domain,
        )
    })?;
    ensure!(
        same_local_domain != 0,
        "sandbox user and isolation alias are not in the same native local account domain"
    );
    let mut private_group_enabled = false;
    for entry in entries {
        let sid = copy_bounded_sid(words.as_ptr().cast(), length, entry.Sid)?;
        ensure!(
            !same_sid(&sid, &administrators),
            "sandbox token contains Administrators, including a disabled or deny-only group"
        );
        if same_sid(&sid, &private_group) {
            ensure!(
                !private_group_enabled
                    && entry.Attributes & system_services::SE_GROUP_ENABLED as u32 != 0
                    && entry.Attributes & system_services::SE_GROUP_USE_FOR_DENY_ONLY as u32 == 0,
                "sandbox local deny-group is duplicated, disabled or deny-only"
            );
            private_group_enabled = true;
        }
    }
    ensure!(
        private_group_enabled,
        "authenticated sandbox token lacks its enabled local isolation group"
    );
    let after = local_user_sid(&record.username)?
        .context("sandbox account disappeared during verification")?;
    ensure!(
        same_sid(&after, &expected),
        "sandbox account SID changed during native authentication"
    );
    Ok(password)
}
