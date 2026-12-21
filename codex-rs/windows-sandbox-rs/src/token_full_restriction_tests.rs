//! Owned token-shape and input-refusal checks; no filesystem or launch admission.
#![deny(clippy::all)]

use super::DISABLE_MAX_PRIVILEGE;
use super::LocalSid;
use super::UnqualifiedFullRestrictionToken;
use super::get_current_token_for_restriction;
use super::token_query::TokenBytes;
use crate::winutil::to_wide;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::mem::offset_of;
use std::mem::size_of;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use windows_sys::Win32::Foundation::LUID;
use windows_sys::Win32::Security::CreateRestrictedToken;
use windows_sys::Win32::Security::GetLengthSid;
use windows_sys::Win32::Security::LUID_AND_ATTRIBUTES;
use windows_sys::Win32::Security::LookupPrivilegeValueW;
use windows_sys::Win32::Security::SE_PRIVILEGE_ENABLED;
use windows_sys::Win32::Security::SID_AND_ATTRIBUTES;
use windows_sys::Win32::Security::TOKEN_PRIVILEGES;
use windows_sys::Win32::Security::TokenDefaultDacl;
use windows_sys::Win32::Security::TokenGroups;
use windows_sys::Win32::Security::TokenPrivileges;
use windows_sys::Win32::Security::TokenRestrictedSids;
use windows_sys::Win32::Security::TokenUser;

fn candidate(base: &OwnedHandle, subjects: &[&LocalSid]) -> Result<OwnedHandle> {
    let token = UnqualifiedFullRestrictionToken::from_primary(base.as_handle(), subjects)?
        .into_owned_handle();
    let actual = TokenBytes::query(token.as_raw_handle() as _, TokenRestrictedSids)?.groups()?;
    let mut expected = subjects
        .iter()
        .map(|sid| {
            // SAFETY: LocalSid owns a validated converted SID throughout this copy.
            unsafe {
                std::slice::from_raw_parts(
                    sid.as_ptr().cast::<u8>(),
                    GetLengthSid(sid.as_ptr()) as usize,
                )
            }
            .to_vec()
        })
        .collect::<Vec<_>>();
    expected.sort();
    assert!(actual == expected, "unexpected actual restricting SID set");
    let normal = TokenBytes::query(token.as_raw_handle() as _, TokenGroups)?.groups()?;
    let base_groups = TokenBytes::query(base.as_raw_handle() as _, TokenGroups)?.groups()?;
    assert!(!normal.is_empty() && normal.iter().all(|sid| base_groups.contains(sid)));
    assert!(
        expected.iter().all(|sid| !normal.contains(sid)),
        "capabilities became ambient groups"
    );
    let original = TokenBytes::query(base.as_raw_handle() as _, TokenUser)?;
    let restricted = TokenBytes::query(token.as_raw_handle() as _, TokenUser)?;
    assert!(
        original.sid(original.value::<SID_AND_ATTRIBUTES>(/*offset*/ 0)?.Sid)?
            == restricted.sid(restricted.value::<SID_AND_ATTRIBUTES>(/*offset*/ 0)?.Sid)?
    );
    assert!(
        TokenBytes::query(base.as_raw_handle() as _, TokenDefaultDacl)?.default_dacl()?
            == TokenBytes::query(token.as_raw_handle() as _, TokenDefaultDacl)?.default_dacl()?
    );
    let privileges = TokenBytes::query(token.as_raw_handle() as _, TokenPrivileges)?;
    let count = privileges.value::<u32>(/*offset*/ 0)? as usize;
    let offset = offset_of!(TOKEN_PRIVILEGES, Privileges);
    anyhow::ensure!(
        count <= privileges.length.saturating_sub(offset) / size_of::<LUID_AND_ATTRIBUTES>()
    );
    let mut traverse = LUID {
        LowPart: 0,
        HighPart: 0,
    };
    // SAFETY: valid NUL-terminated privilege name and live output.
    anyhow::ensure!(
        unsafe {
            LookupPrivilegeValueW(
                std::ptr::null(),
                to_wide("SeChangeNotifyPrivilege").as_ptr(),
                &mut traverse,
            )
        } != 0
    );
    for index in 0..count {
        let entry = privileges
            .value::<LUID_AND_ATTRIBUTES>(offset + index * size_of::<LUID_AND_ATTRIBUTES>())?;
        assert!(
            entry.Attributes & SE_PRIVILEGE_ENABLED == 0
                || (entry.Luid.LowPart, entry.Luid.HighPart)
                    == (traverse.LowPart, traverse.HighPart)
        );
    }
    Ok(token)
}

#[test]
fn raw_full_restriction_refuses_filtered_impersonation_and_ambient_inputs() -> Result<()> {
    use std::os::windows::io::AsHandle;
    use windows_sys::Win32::Security::DuplicateTokenEx;
    use windows_sys::Win32::Security::IsTokenRestricted;
    use windows_sys::Win32::Security::SecurityImpersonation;
    use windows_sys::Win32::Security::TOKEN_DUPLICATE;
    use windows_sys::Win32::Security::TOKEN_QUERY;
    use windows_sys::Win32::Security::TokenImpersonation;

    // SAFETY: successful capture transfers one actual current primary handle.
    let base = unsafe { OwnedHandle::from_raw_handle(get_current_token_for_restriction()? as _) };
    let borrowed = base.as_handle();
    let subject = LocalSid::from_string("S-1-5-21-161-262-363-464")?;
    let everyone = LocalSid::from_string("S-1-1-0")?;
    assert!(UnqualifiedFullRestrictionToken::from_primary(borrowed, &[]).is_err());
    assert!(
        UnqualifiedFullRestrictionToken::from_primary(
            borrowed,
            &[&subject, &subject]
        )
        .is_err()
    );
    assert!(
        UnqualifiedFullRestrictionToken::from_primary(borrowed, &[&everyone])
            .is_err()
    );
    let maximum = (0..128)
        .map(|index| LocalSid::from_string(&format!("S-1-5-21-171-272-373-{}", 1_000 + index)))
        .collect::<Result<Vec<_>>>()?;
    let mut maximum_refs = maximum.iter().collect::<Vec<_>>();
    drop(candidate(&base, &maximum_refs)?);
    maximum_refs.push(&subject);
    assert!(
        UnqualifiedFullRestrictionToken::from_primary(borrowed, &maximum_refs)
            .is_err()
    );
    let raw = candidate(&base, &[&subject])?;
    assert!(
        UnqualifiedFullRestrictionToken::from_primary(
            raw.as_handle(),
            &[&subject]
        )
        .is_err()
    );

    let mut filtered = 0;
    // Filtering privileges without any restricting SID must not pass the new
    // fresh-input check merely because IsTokenRestricted reports zero.
    anyhow::ensure!(
        unsafe {
            CreateRestrictedToken(
                base.as_raw_handle() as _,
                DISABLE_MAX_PRIVILEGE,
                /*disablesidcount*/ 0,
                std::ptr::null(),
                /*deleteprivilegecount*/ 0,
                std::ptr::null(),
                /*restrictedsidcount*/ 0,
                std::ptr::null(),
                &mut filtered,
            )
        } != 0
    );
    let filtered = unsafe { OwnedHandle::from_raw_handle(filtered as _) };
    assert_eq!(
        unsafe { IsTokenRestricted(filtered.as_raw_handle() as _) },
        0
    );
    assert!(
        UnqualifiedFullRestrictionToken::from_primary(
            filtered.as_handle(),
            &[&subject]
        )
        .is_err()
    );
    let mut impersonation = 0;
    anyhow::ensure!(
        unsafe {
            DuplicateTokenEx(
                base.as_raw_handle() as _,
                TOKEN_QUERY | TOKEN_DUPLICATE,
                std::ptr::null(),
                SecurityImpersonation,
                TokenImpersonation,
                &mut impersonation,
            )
        } != 0
    );
    let impersonation = unsafe { OwnedHandle::from_raw_handle(impersonation as _) };
    assert!(
        UnqualifiedFullRestrictionToken::from_primary(
            impersonation.as_handle(),
            &[&subject]
        )
        .is_err()
    );
    Ok(())
}
