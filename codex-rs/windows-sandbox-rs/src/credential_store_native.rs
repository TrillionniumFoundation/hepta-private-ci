//! Bounded primary-token and SID observations for retained credentials.
use crate::setup_error::SetupErrorCode;
use crate::setup_error::SetupFailure;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use std::mem::size_of;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::ptr;
use windows_sys::Win32::Foundation as foundation;
use windows_sys::Win32::Security as security;
use windows_sys::Win32::System::Threading as threading;

const MAX_SECURITY_BYTES: u32 = 65_536;
const MAX_SID_BYTES: usize = 68;

pub(super) fn check(ok: foundation::BOOL) -> std::io::Result<()> {
    if ok == 0 {
        Err(std::io::Error::last_os_error())
    } else {
        Ok(())
    }
}

pub(super) fn fail(code: SetupErrorCode, message: impl Into<String>) -> anyhow::Error {
    anyhow::Error::new(SetupFailure::new(code, message))
}

pub(super) fn sid_ptr(sid: &[u32]) -> foundation::PSID {
    sid.as_ptr().cast_mut().cast()
}

pub(super) fn copy_sid(source: foundation::PSID) -> Result<Vec<u32>> {
    ensure!(
        !source.is_null() && unsafe { security::IsValidSid(source) } != 0,
        "invalid native SID"
    );
    let bytes = unsafe { security::GetLengthSid(source) };
    ensure!(
        (8..=MAX_SID_BYTES as u32).contains(&bytes),
        "native SID length exceeds its bound"
    );
    let mut sid = vec![0u32; (bytes as usize).div_ceil(size_of::<u32>())];
    check(unsafe { security::CopySid(bytes, sid.as_mut_ptr().cast(), source) })?;
    Ok(sid)
}

pub(super) fn same_sid(left: &[u32], right: &[u32]) -> bool {
    unsafe { security::EqualSid(sid_ptr(left), sid_ptr(right)) != 0 }
}

pub(super) fn known_sid(kind: security::WELL_KNOWN_SID_TYPE) -> Result<Vec<u32>> {
    let mut value = vec![0u32; MAX_SID_BYTES / size_of::<u32>()];
    let mut bytes = MAX_SID_BYTES as u32;
    check(unsafe {
        security::CreateWellKnownSid(kind, ptr::null_mut(), value.as_mut_ptr().cast(), &mut bytes)
    })?;
    ensure!(
        bytes as usize <= MAX_SID_BYTES,
        "well-known SID exceeds its buffer"
    );
    copy_bounded_sid(
        value.as_ptr().cast(),
        bytes as usize,
        value.as_ptr().cast_mut().cast(),
    )
}

pub(super) fn token_information(
    token: foundation::HANDLE,
    class: security::TOKEN_INFORMATION_CLASS,
) -> Result<(Vec<usize>, usize)> {
    let mut needed = 0;
    let probe = unsafe {
        security::GetTokenInformation(
            token,
            class,
            ptr::null_mut(),
            /*tokeninformationlength*/ 0,
            &mut needed,
        )
    };
    ensure!(
        probe == 0
            && unsafe { foundation::GetLastError() } == foundation::ERROR_INSUFFICIENT_BUFFER
            && needed > 0
            && needed <= MAX_SECURITY_BYTES,
        "token information size query failed"
    );
    let mut words = vec![0usize; (needed as usize).div_ceil(size_of::<usize>())];
    let mut returned = 0;
    check(unsafe {
        security::GetTokenInformation(
            token,
            class,
            words.as_mut_ptr().cast(),
            needed,
            &mut returned,
        )
    })?;
    ensure!(
        returned > 0 && returned <= needed,
        "token information buffer length changed"
    );
    Ok((words, returned as usize))
}

pub(super) fn token_user(token: foundation::HANDLE) -> Result<Vec<u32>> {
    let (words, length) = token_information(token, security::TokenUser)?;
    ensure!(
        length >= size_of::<security::TOKEN_USER>(),
        "short TokenUser"
    );
    let user = unsafe { &*words.as_ptr().cast::<security::TOKEN_USER>() };
    copy_bounded_sid(words.as_ptr().cast(), length, user.User.Sid)
}

pub(super) fn primary_user_sid() -> Result<Vec<u32>> {
    let mut token = 0;
    check(unsafe {
        threading::OpenProcessToken(
            threading::GetCurrentProcess(),
            security::TOKEN_QUERY,
            &mut token,
        )
    })?;
    let token = unsafe { OwnedHandle::from_raw_handle(token as _) };
    token_user(token.as_raw_handle() as foundation::HANDLE)
}

pub(super) fn named_sid(name: &str, expected_kind: security::SID_NAME_USE) -> Result<Vec<u32>> {
    ensure!(
        !name.is_empty() && !name.contains('\0'),
        "invalid requested real user"
    );
    let wide = to_wide(name);
    let mut sid_bytes = 0;
    let mut domain_chars = 0;
    let mut kind = 0;
    let probe = unsafe {
        security::LookupAccountNameW(
            ptr::null(),
            wide.as_ptr(),
            ptr::null_mut(),
            &mut sid_bytes,
            ptr::null_mut(),
            &mut domain_chars,
            &mut kind,
        )
    };
    ensure!(
        probe == 0
            && unsafe { foundation::GetLastError() } == foundation::ERROR_INSUFFICIENT_BUFFER
            && (8..=MAX_SID_BYTES as u32).contains(&sid_bytes)
            && domain_chars <= 32768,
        "real user SID lookup failed or exceeded its bound"
    );
    let mut sid = vec![0u32; (sid_bytes as usize).div_ceil(size_of::<u32>())];
    let mut domain = vec![0u16; domain_chars as usize];
    check(unsafe {
        security::LookupAccountNameW(
            ptr::null(),
            wide.as_ptr(),
            sid.as_mut_ptr().cast(),
            &mut sid_bytes,
            domain.as_mut_ptr(),
            &mut domain_chars,
            &mut kind,
        )
    })?;
    ensure!(
        kind == expected_kind && sid_bytes as usize <= sid.len() * size_of::<u32>(),
        "requested account does not have the required native SID type"
    );
    copy_bounded_sid(
        sid.as_ptr().cast(),
        sid_bytes as usize,
        sid.as_ptr().cast_mut().cast(),
    )
}

pub(crate) fn native_primary_user_name() -> Result<String> {
    let sid = primary_user_sid()?;
    let mut name_chars = 0u32;
    let mut domain_chars = 0u32;
    let mut kind = 0;
    let probe = unsafe {
        security::LookupAccountSidW(
            ptr::null(),
            sid_ptr(&sid),
            ptr::null_mut(),
            &mut name_chars,
            ptr::null_mut(),
            &mut domain_chars,
            &mut kind,
        )
    };
    ensure!(
        probe == 0
            && unsafe { foundation::GetLastError() } == foundation::ERROR_INSUFFICIENT_BUFFER
            && (1..=32768).contains(&name_chars)
            && (1..=32768).contains(&domain_chars),
        "primary TokenUser account name sizing failed"
    );
    let mut name = vec![0u16; name_chars as usize];
    let mut domain = vec![0u16; domain_chars as usize];
    check(unsafe {
        security::LookupAccountSidW(
            ptr::null(),
            sid_ptr(&sid),
            name.as_mut_ptr(),
            &mut name_chars,
            domain.as_mut_ptr(),
            &mut domain_chars,
            &mut kind,
        )
    })?;
    ensure!(
        kind == security::SidTypeUser
            && name_chars > 0
            && domain_chars > 0
            && (name_chars as usize) < name.len()
            && (domain_chars as usize) < domain.len(),
        "primary token is not a bounded named native user"
    );
    let name = String::from_utf16(&name[..name_chars as usize])?;
    let domain = String::from_utf16(&domain[..domain_chars as usize])?;
    ensure!(
        !name.contains(['\\', '/', '\0']) && !domain.contains(['\\', '/', '\0']),
        "native primary user name has an unexpected separator"
    );
    let qualified = format!("{domain}\\{name}");
    ensure!(
        same_sid(&named_sid(&qualified, security::SidTypeUser)?, &sid),
        "native fully qualified caller name does not resolve back to its primary TokenUser"
    );
    Ok(qualified)
}

pub(crate) fn require_primary_user_name(name: &str) -> Result<()> {
    ensure!(
        same_sid(
            &named_sid(name, security::SidTypeUser)?,
            &primary_user_sid()?
        ),
        "explicit credential owner differs from the original caller primary TokenUser"
    );
    Ok(())
}

pub(super) fn trusted_sids(real_user: Option<&str>) -> Result<[Vec<u32>; 3]> {
    let user = match real_user {
        Some(name) => {
            let supplied = named_sid(name, security::SidTypeUser)?;
            ensure!(
                same_sid(&supplied, &primary_user_sid()?),
                "requested credential owner does not match this process primary TokenUser; alternate-user elevation requires a separate authenticated caller binding"
            );
            supplied
        }
        None => primary_user_sid()?,
    };
    let system = known_sid(security::WinLocalSystemSid)?;
    let administrators = known_sid(security::WinBuiltinAdministratorsSid)?;
    ensure!(
        !same_sid(&user, &system) && !same_sid(&user, &administrators),
        "credential owner must be a distinct actual user"
    );
    Ok([user, system, administrators])
}

pub(super) fn copy_bounded_sid(
    start: *const u8,
    length: usize,
    source: foundation::PSID,
) -> Result<Vec<u32>> {
    let offset = (source as usize)
        .checked_sub(start as usize)
        .filter(|offset| *offset <= length.saturating_sub(8))
        .context("native SID is outside its retained buffer")?;
    ensure!(length >= 8, "native SID buffer is shorter than its header");
    let subauthorities = unsafe {
        *source.cast::<u8>().add(/*count*/ 1)
    } as usize;
    let sid_length = 8 + subauthorities * size_of::<u32>();
    ensure!(
        sid_length <= MAX_SID_BYTES && sid_length <= length - offset,
        "native SID exceeds its retained buffer"
    );
    copy_sid(source)
}
