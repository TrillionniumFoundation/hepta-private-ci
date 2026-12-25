//! Public legacy factory refusal leaves test-owned filesystem fixtures untouched.

use super::LocalSid;
use super::create_readonly_token_with_cap_from;
use super::create_workspace_write_token_with_caps_from;
use super::get_current_token_for_restriction;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::fs;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::HANDLE;

struct OwnedToken(HANDLE);

impl Drop for OwnedToken {
    fn drop(&mut self) {
        // SAFETY: each instance owns one successfully opened token handle.
        unsafe { CloseHandle(self.0) };
    }
}

#[test]
fn legacy_workspace_factory_refusal_preserves_owned_root_fixtures() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let roots = [
        fixture.path().join("workspace"),
        fixture.path().join("scratch"),
    ];
    for root in &roots {
        fs::create_dir(root)?;
        fs::create_dir(root.join("nested"))?;
        fs::write(root.join("nested/existing.txt"), "existing")?;
        fs::create_dir(root.join("nested/empty"))?;
    }
    let capability = LocalSid::from_string("S-1-5-21-101-202-303-501")?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    // SAFETY: handles and capability allocations outlive this public factory call.
    crate::legacy_admission_tests::assert_unavailable(unsafe {
        create_workspace_write_token_with_caps_from(base.0, &[capability.as_ptr()]).map(OwnedToken)
    });
    for root in &roots {
        assert_eq!(
            fs::read_to_string(root.join("nested/existing.txt"))?,
            "existing"
        );
        assert!(root.join("nested/empty").is_dir());
        assert_eq!(fs::read_dir(root)?.count(), 1);
        assert_eq!(fs::read_dir(root.join("nested"))?.count(), 2);
        assert!(!root.join("created.txt").try_exists()?);
        assert!(!root.join("created-directory").try_exists()?);
    }
    Ok(())
}

#[test]
fn legacy_readonly_factory_refusal_preserves_files_and_absent_paths() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let existing = fixture.path().join("existing.txt");
    let new_file = fixture.path().join("new.txt");
    let new_directory = fixture.path().join("new-directory");
    fs::write(&existing, "unchanged")?;
    let capability = LocalSid::from_string("S-1-5-21-101-202-303-502")?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    // SAFETY: the base token and initialized SID remain live during admission.
    crate::legacy_admission_tests::assert_unavailable(unsafe {
        create_readonly_token_with_cap_from(base.0, capability.as_ptr())
            .map(|(handle, _)| OwnedToken(handle))
    });
    assert_eq!(fs::read_to_string(&existing)?, "unchanged");
    assert!(!new_file.try_exists()?);
    assert!(!new_directory.try_exists()?);
    assert_eq!(fs::read_dir(fixture.path())?.count(), 1);
    Ok(())
}
