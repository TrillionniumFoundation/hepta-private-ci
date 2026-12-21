//! Ordinary access and owner-lifetime checks on disposable, owned fixtures.
//! These checks do not admit an executable or a production sandbox.
use super::LocalSid;
use super::full_restriction::create_checked_full_restriction;
use super::get_current_token_for_restriction;
use super::prepared_filesystem::create_full_filesystem_token_from;
use crate::acl::ensure_allow_mask_aces;
use crate::acl::ensure_allow_write_aces;
use crate::desktop::DesktopCapability;
use crate::prepared_filesystem::PreparedFilesystemAclContext;
use anyhow::Result;
use pretty_assertions::assert_eq;
use std::io::ErrorKind;
use std::marker::PhantomData;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::rc::Rc;
use windows_sys::Win32::Foundation::ERROR_NO_TOKEN;
use windows_sys::Win32::Foundation::GetHandleInformation;
use windows_sys::Win32::Foundation::HANDLE_FLAG_INHERIT;
use windows_sys::Win32::Security::ImpersonateLoggedOnUser;
use windows_sys::Win32::Security::RevertToSelf;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
use windows_sys::Win32::System::Threading::GetCurrentThread;
use windows_sys::Win32::System::Threading::OpenThreadToken;

// Keep the owner alive and prevent moving the guard to another thread.
// An existing thread identity is never replaced by this fixture.
struct Impersonation<'token> {
    _token: BorrowedHandle<'token>,
    _thread_bound: PhantomData<Rc<()>>,
}

impl<'token> Impersonation<'token> {
    fn enter(token: BorrowedHandle<'token>) -> Result<Self> {
        let mut previous = 0;
        // SAFETY: the current-thread pseudo-handle and output are live.
        let opened = unsafe {
            OpenThreadToken(
                GetCurrentThread(),
                TOKEN_QUERY,
                /*openasself*/ 1,
                &mut previous,
            )
        };
        if opened != 0 {
            // SAFETY: successful OpenThreadToken transferred this handle.
            let _previous = unsafe { OwnedHandle::from_raw_handle(previous as _) };
            anyhow::bail!("owned permission fixture requires an unimpersonated thread");
        }
        let error = std::io::Error::last_os_error();
        anyhow::ensure!(
            error.raw_os_error() == Some(ERROR_NO_TOKEN as i32),
            "query fixture thread token: {error}"
        );
        // SAFETY: token is borrowed from its live owner until this guard drops.
        anyhow::ensure!(
            unsafe { ImpersonateLoggedOnUser(token.as_raw_handle() as _) } != 0,
            "enter fixture token: {}",
            std::io::Error::last_os_error()
        );
        Ok(Self {
            _token: token,
            _thread_bound: PhantomData,
        })
    }
}

impl Drop for Impersonation<'_> {
    fn drop(&mut self) {
        // SAFETY: this non-Send guard runs on the thread it impersonated.
        // Do not continue or unwind under an identity that failed to revert.
        if unsafe { RevertToSelf() } == 0 {
            std::process::abort();
        }
    }
}

#[test]
fn full_token_mutation_deny_keeps_native_reads_and_idempotence() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let read = LocalSid::from_string("S-1-5-21-971-972-973-974")?;
    let write = LocalSid::from_string("S-1-5-21-981-982-983-984")?;
    // SAFETY: successful capture transfers one actual current primary handle.
    let base = unsafe { OwnedHandle::from_raw_handle(get_current_token_for_restriction()? as _) };
    unsafe {
        ensure_allow_mask_aces(
            fixture.path(),
            &[read.as_ptr()],
            FILE_GENERIC_READ | FILE_GENERIC_EXECUTE,
        )?;
        ensure_allow_write_aces(fixture.path(), &[write.as_ptr()])?;
    }
    let existing = fixture.path().join("existing.txt");
    let created = fixture.path().join("created.txt");
    std::fs::write(&existing, "original")?;
    let token = create_checked_full_restriction(
        base.as_handle(),
        &[&read, &write],
        /*capacity*/ 128,
    )?;
    {
        let _impersonation = Impersonation::enter(token.as_handle())?;
        std::fs::write(&existing, "before repair")?;
    }
    let repaired =
        unsafe { crate::acl::ensure_filesystem_mutation_deny(fixture.path(), write.as_ptr())? };
    let repeated = unsafe {
        (
            crate::acl::ensure_filesystem_mutation_deny(fixture.path(), write.as_ptr())?,
            crate::acl::ensure_filesystem_mutation_deny(&existing, write.as_ptr())?,
            crate::acl::ensure_filesystem_mutation_deny(&existing, write.as_ptr())?,
        )
    };
    let (read, denied) = {
        let _impersonation = Impersonation::enter(token.as_handle())?;
        let read = std::fs::read_to_string(&existing)?;
        let denied = [
            std::fs::write(&existing, "after repair"),
            std::fs::write(&created, "created"),
        ]
        .map(|result| result.err().map(|error| error.kind()));
        (read, denied)
    };
    assert_eq!(
        (repaired, denied),
        (true, [Some(ErrorKind::PermissionDenied); 2])
    );
    assert_eq!(repeated, (false, true, false));
    assert_eq!(read, "before repair");
    assert_eq!(
        (std::fs::read_to_string(&existing)?, created.exists()),
        ("before repair".to_owned(), false)
    );
    Ok(())
}

#[test]
fn prepared_token_keeps_source_owner_after_original_handle_closes() -> Result<()> {
    let temporary = tempfile::tempdir()?;
    let home = temporary.path().join("home");
    let root = temporary.path().join("root");
    std::fs::create_dir(&root)?;
    let root = dunce::canonicalize(root)?;
    let plan = crate::filesystem_capability_plan(
        &home,
        &root,
        std::slice::from_ref(&root),
        std::slice::from_ref(&root),
    )?;
    // SAFETY: successful capture transfers one actual current primary handle.
    let base = unsafe { OwnedHandle::from_raw_handle(get_current_token_for_restriction()? as _) };
    let mut prepared = PreparedFilesystemAclContext::prepare(&home, &plan, base.as_handle())?;
    let desktop = DesktopCapability::create()?;
    let mut token =
        create_full_filesystem_token_from(base.as_handle(), &mut prepared, &desktop)?;
    let mut flags = 0;
    assert_ne!(
        unsafe { GetHandleInformation(token.as_handle().as_raw_handle() as _, &mut flags) },
        0
    );
    assert_eq!(flags & HANDLE_FLAG_INHERIT, 0);
    let registry = home.join("cap_sid.v3.json");
    let before = std::fs::read(&registry)?;
    drop(base);
    token.revalidate(&mut prepared)?;
    assert_eq!(std::fs::read(&registry)?, before);
    Ok(())
}
