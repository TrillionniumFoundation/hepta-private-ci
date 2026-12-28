//! Filesystem behavior of current token factories in test-owned fixtures.
//! Test-only characterization uses the existing private token mechanism; public
//! production factories still refuse unqualified filesystem admission.

use super::LocalSid;
use super::get_current_token_for_restriction;
use super::legacy_characterization::create_readonly_token_with_cap_from;
use super::legacy_characterization::create_workspace_write_token_with_caps_from;
use crate::acl::ensure_allow_mask_aces;
use crate::acl::ensure_allow_write_aces;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::ErrorKind;
use std::marker::PhantomData;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::ERROR_ACCESS_DENIED;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Security::ImpersonateLoggedOnUser;
use windows_sys::Win32::Security::RevertToSelf;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;

struct OwnedToken(HANDLE);

impl Drop for OwnedToken {
    fn drop(&mut self) {
        // SAFETY: each instance owns one successfully created token handle.
        unsafe {
            CloseHandle(self.0);
        }
    }
}

struct ThreadImpersonation<'a> {
    _token: &'a OwnedToken,
    _same_thread: PhantomData<*mut ()>,
}

impl<'a> ThreadImpersonation<'a> {
    fn enter(token: &'a OwnedToken) -> Result<Self> {
        // SAFETY: the owned primary token has query and duplicate access and
        // remains alive until this same-thread guard has reverted impersonation.
        if unsafe { ImpersonateLoggedOnUser(token.0) } == 0 {
            return Err(std::io::Error::last_os_error()).context("ImpersonateLoggedOnUser");
        }
        Ok(Self {
            _token: token,
            _same_thread: PhantomData,
        })
    }
}

impl Drop for ThreadImpersonation<'_> {
    fn drop(&mut self) {
        // SAFETY: this non-Send guard is dropped on the impersonating thread.
        // Continuing after a failed revert would contaminate subsequent tests.
        if unsafe { RevertToSelf() } == 0 {
            eprintln!("RevertToSelf failed: {}", std::io::Error::last_os_error());
            std::process::abort();
        }
    }
}

#[test]
fn workspace_capability_supports_owned_root_file_and_directory_lifecycles() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let capability = LocalSid::from_string("S-1-5-21-101-202-303-501")?;
    // SAFETY: handles and capability allocations outlive all native calls.
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    let token = OwnedToken(unsafe {
        create_workspace_write_token_with_caps_from(base.0, &[capability.as_ptr()])?
    });
    let roots = [
        fixture.path().join("workspace"),
        fixture.path().join("scratch"),
    ];
    for root in &roots {
        fs::create_dir(root)?;
        // SAFETY: the root is owned by this fixture and the capability SID is live.
        unsafe { ensure_allow_write_aces(root, &[capability.as_ptr()])? };
        fs::create_dir(root.join("nested"))?;
        fs::write(root.join("nested/existing.txt"), "existing")?;
        fs::create_dir(root.join("nested/empty"))?;
    }

    {
        let _impersonation = ThreadImpersonation::enter(&token)?;
        for root in &roots {
            assert_eq!(
                fs::read_to_string(root.join("nested/existing.txt"))?,
                "existing"
            );
            fs::write(root.join("created.txt"), "created")?;
            assert_eq!(fs::read_to_string(root.join("created.txt"))?, "created");
            fs::create_dir(root.join("created-directory"))?;
            fs::remove_file(root.join("nested/existing.txt"))?;
            fs::remove_dir(root.join("nested/empty"))?;
            fs::remove_dir(root.join("nested"))?;
            fs::remove_file(root.join("created.txt"))?;
            fs::remove_dir(root.join("created-directory"))?;
        }
    }

    for root in &roots {
        assert_eq!(fs::read_dir(root)?.count(), 0);
    }
    Ok(())
}

#[test]
fn readonly_capability_preserves_files_and_reports_denied_writes() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let existing = fixture.path().join("existing.txt");
    let new_file = fixture.path().join("new.txt");
    let new_directory = fixture.path().join("new-directory");
    fs::write(&existing, "unchanged")?;
    let capability = LocalSid::from_string("S-1-5-21-101-202-303-502")?;
    // The current private mechanism applies the restrictive cohort to reads as
    // well as writes. Grant only RX on these real fixture objects; no write or
    // delete right is added, and public sandbox admission remains unavailable.
    // SAFETY: the fixture objects and owned capability SID remain live.
    unsafe {
        ensure_allow_mask_aces(
            fixture.path(),
            &[capability.as_ptr()],
            FILE_GENERIC_READ | FILE_GENERIC_EXECUTE,
        )?;
        ensure_allow_mask_aces(
            &existing,
            &[capability.as_ptr()],
            FILE_GENERIC_READ | FILE_GENERIC_EXECUTE,
        )?;
    }
    // SAFETY: both tokens and the capability SID remain alive through the guard.
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    let (raw_token, _) =
        unsafe { create_readonly_token_with_cap_from(base.0, capability.as_ptr())? };
    let token = OwnedToken(raw_token);

    let failures = {
        let _impersonation = ThreadImpersonation::enter(&token)?;
        assert_eq!(fs::read_to_string(&existing)?, "unchanged");
        [
            fs::write(&existing, "replacement").expect_err("read-only token must not overwrite"),
            fs::write(&new_file, "new").expect_err("read-only token must not create a file"),
            fs::create_dir(&new_directory)
                .expect_err("read-only token must not create a directory"),
        ]
        .map(|error| (error.kind(), error.raw_os_error()))
    };

    let denied = (
        ErrorKind::PermissionDenied,
        Some(ERROR_ACCESS_DENIED as i32),
    );
    assert_eq!(failures, [denied; 3]);
    assert_eq!(fs::read_to_string(&existing)?, "unchanged");
    assert!(!new_file.try_exists()?);
    assert!(!new_directory.try_exists()?);
    Ok(())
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
        super::create_workspace_write_token_with_caps_from(base.0, &[capability.as_ptr()])
            .map(OwnedToken)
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
        super::create_readonly_token_with_cap_from(base.0, capability.as_ptr())
            .map(|(handle, _)| OwnedToken(handle))
    });
    assert_eq!(fs::read_to_string(&existing)?, "unchanged");
    assert!(!new_file.try_exists()?);
    assert!(!new_directory.try_exists()?);
    assert_eq!(fs::read_dir(fixture.path())?.count(), 1);
    Ok(())
}
