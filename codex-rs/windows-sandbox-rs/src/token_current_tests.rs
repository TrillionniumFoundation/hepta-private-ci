use super::*;
use windows_sys::Win32::Security::EqualSid;
use windows_sys::Win32::Security::TokenRestrictedSids;
struct OwnedToken(HANDLE);

impl Drop for OwnedToken {
    fn drop(&mut self) {
        unsafe {
            CloseHandle(self.0);
        }
    }
}
unsafe fn token_has_restricting_sid(token: HANDLE, expected_sid: *mut c_void) -> Result<bool> {
    let mut needed = 0;
    GetTokenInformation(
        token,
        TokenRestrictedSids,
        std::ptr::null_mut(),
        0,
        &mut needed,
    );
    if needed == 0 {
        return Err(anyhow!(
            "GetTokenInformation(TokenRestrictedSids) size query failed: {}",
            GetLastError()
        ));
    }

    let mut buffer = vec![0_u8; needed as usize];
    if GetTokenInformation(
        token,
        TokenRestrictedSids,
        buffer.as_mut_ptr().cast(),
        needed,
        &mut needed,
    ) == 0
    {
        return Err(anyhow!(
            "GetTokenInformation(TokenRestrictedSids) failed: {}",
            GetLastError()
        ));
    }

    let group_count = std::ptr::read_unaligned(buffer.as_ptr().cast::<u32>()) as usize;
    let after_count = buffer.as_ptr().add(std::mem::size_of::<u32>()) as usize;
    let align = std::mem::align_of::<SID_AND_ATTRIBUTES>();
    let entries_addr = (after_count + (align - 1)) & !(align - 1);
    let restricting_sids =
        std::slice::from_raw_parts(entries_addr as *const SID_AND_ATTRIBUTES, group_count);
    Ok(restricting_sids
        .iter()
        .any(|entry| EqualSid(entry.Sid, expected_sid) != 0))
}
#[test]
fn legacy_readonly_factory_refuses_before_token_creation() -> Result<()> {
    let capability = LocalSid::from_string("S-1-5-21-10-20-30-40")?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    // SAFETY: the live base token and capability allocation cover the public call.
    crate::legacy_admission_tests::assert_unavailable(unsafe {
        create_readonly_token_with_cap_from(base.0, capability.as_ptr())
            .map(|(handle, _)| OwnedToken(handle))
    });
    Ok(())
}

#[test]
fn elevated_token_includes_network_proxy_restricting_sid() -> Result<()> {
    let capability_sid = LocalSid::from_string("S-1-5-21-10-20-30-40")?;
    let network_proxy_sid = LocalSid::from_string("S-1-5-21-50-60-70-80")?;
    let base_token = unsafe { get_current_token_for_restriction()? };
    let restricted_token = unsafe {
        // The public elevated entry remains unavailable. This original SID assertion
        // exercises only the private token mechanism and grants no process admission.
        create_token_with_caps_user_and_additional_restrictions_from(
            base_token,
            &[capability_sid.as_ptr()],
            &[network_proxy_sid.as_ptr()],
        )?
    };

    let has_network_proxy_sid =
        unsafe { token_has_restricting_sid(restricted_token, network_proxy_sid.as_ptr()) };
    unsafe {
        CloseHandle(restricted_token);
        CloseHandle(base_token);
    }

    assert!(has_network_proxy_sid?);
    Ok(())
}

#[test]
fn legacy_workspace_factory_refuses_before_token_creation() -> Result<()> {
    let capability = LocalSid::from_string("S-1-5-21-51-61-71-81")?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    // SAFETY: the live base token and capability allocation cover the public call.
    crate::legacy_admission_tests::assert_unavailable(unsafe {
        create_workspace_write_token_with_caps_from(base.0, &[capability.as_ptr()]).map(OwnedToken)
    });
    Ok(())
}

#[path = "token_acl_repair_tests.rs"]
mod token_acl_repair_tests;
