//! Native token/ACL characterization fixtures, never a sandbox admission path.
//!
//! These tests deliberately construct the original same-user tokens so their
//! existing access-check observations remain meaningful. Production callers and
//! admission regressions always use the public factories, which refuse even in
//! a test build.

use super::RestrictingIdentity;
use super::create_token_with_caps_from;
use anyhow::Result;
use std::ffi::c_void;
use windows_sys::Win32::Foundation::HANDLE;

/// # Safety
/// The base token and SID pointers must be valid; the caller owns the returned handle.
pub(crate) unsafe fn create_readonly_token_with_cap_from(
    base_token: HANDLE,
    psid_capability: *mut c_void,
) -> Result<(HANDLE, *mut c_void)> {
    let new_token = create_token_with_caps_from(
        base_token,
        &[psid_capability],
        &[],
        RestrictingIdentity::Exclude,
    )?;
    Ok((new_token, psid_capability))
}

/// # Safety
/// The base token and SID pointers must be valid; the caller owns the returned handle.
pub(crate) unsafe fn create_workspace_write_token_with_caps_from(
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

/// # Safety
/// The base token and SID pointers must be valid; the caller owns the returned handle.
pub(crate) unsafe fn create_readonly_token_with_caps_from(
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
