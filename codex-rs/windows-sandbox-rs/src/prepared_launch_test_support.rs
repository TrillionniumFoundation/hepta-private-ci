//! Real, disposable owners for prelaunch checks. These fixtures admit no image.
use super::full_restriction::version;
use super::get_current_token_for_restriction;
use super::prepared_filesystem::create_full_filesystem_token_from;
use crate::desktop::DesktopCapability;
use crate::prepared_filesystem::PreparedFilesystemAclContext;
use crate::process::PreparedProcessContext;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_utils_pty::JobObject;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::path::PathBuf;
use windows_sys::Win32::Foundation::GetHandleInformation;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Security::AdjustTokenPrivileges;
use windows_sys::Win32::Security::DuplicateTokenEx;
use windows_sys::Win32::Security::SecurityImpersonation;
use windows_sys::Win32::Security::TOKEN_ADJUST_PRIVILEGES;
use windows_sys::Win32::Security::TOKEN_ASSIGN_PRIMARY;
use windows_sys::Win32::Security::TOKEN_DUPLICATE;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::Security::TokenPrimary;
use windows_sys::Win32::System::Threading::PROCESS_INFORMATION;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

pub(crate) struct PreparedLaunchFixture {
    pub(crate) context: PreparedProcessContext,
    pub(crate) source: OwnedHandle,
    pub(crate) root: PathBuf,
    pub(crate) token_handle: HANDLE,
    pub(crate) temporary: tempfile::TempDir,
}

pub(crate) fn prepare_fixture() -> Result<PreparedLaunchFixture> {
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
    // SAFETY: the existing function transfers an owned current primary handle.
    let current =
        unsafe { OwnedHandle::from_raw_handle(get_current_token_for_restriction()? as _) };
    let mut raw = 0;
    // SAFETY: duplicate a separate primary token object. This fixture never
    // changes, assigns, or impersonates the process's own primary token.
    ensure!(
        unsafe {
            DuplicateTokenEx(
                current.as_raw_handle() as _,
                TOKEN_QUERY | TOKEN_DUPLICATE | TOKEN_ASSIGN_PRIMARY | TOKEN_ADJUST_PRIVILEGES,
                std::ptr::null(),
                SecurityImpersonation,
                TokenPrimary,
                &mut raw,
            )
        } != 0,
        "duplicate fixture primary token: {}",
        std::io::Error::last_os_error()
    );
    // SAFETY: successful DuplicateTokenEx transferred this one handle.
    let source = unsafe { OwnedHandle::from_raw_handle(raw as _) };
    drop(current);
    let mut filesystem = PreparedFilesystemAclContext::prepare(&home, &plan, source.as_handle())?;
    let capability = DesktopCapability::create()?;
    let token =
        create_full_filesystem_token_from(source.as_handle(), &mut filesystem, &capability)?;
    let token_handle = token.as_handle().as_raw_handle() as HANDLE;
    let context = PreparedProcessContext::prepare(
        token, filesystem, capability, /*logs_base_dir*/ None,
    )?;
    Ok(PreparedLaunchFixture {
        context,
        source,
        root,
        token_handle,
        temporary,
    })
}

pub(crate) fn change_source_version(source: &OwnedHandle) -> Result<()> {
    let raw = source.as_raw_handle() as HANDLE;
    let before = version(raw)?;
    // SAFETY: only the independently duplicated fixture token is modified.
    // Disabling privileges cannot add authority; no token is assigned to a thread.
    ensure!(
        unsafe {
            AdjustTokenPrivileges(
                raw,
                /*disableallprivileges*/ 1,
                std::ptr::null(),
                /*bufferlength*/ 0,
                std::ptr::null_mut(),
                std::ptr::null_mut(),
            )
        } != 0,
        "disable fixture token privileges: {}",
        std::io::Error::last_os_error()
    );
    ensure!(
        version(raw)? != before,
        "fixture source token must actually change before testing refusal"
    );
    Ok(())
}

pub(crate) fn live_handle_flags(handle: HANDLE) -> Result<u32> {
    let mut flags = 0;
    // SAFETY: callers retain the actual fixture owner while querying its handle.
    ensure!(
        unsafe { GetHandleInformation(handle, &mut flags) } != 0,
        "fixture owner handle is no longer live: {}",
        std::io::Error::last_os_error()
    );
    Ok(flags)
}

/// Clean up an unexpected successful launch before reporting a failed oracle.
/// The missing-image refusal tests never require a process to be created.
pub(crate) fn finish_unexpected_process(
    information: PROCESS_INFORMATION,
    job: &JobObject,
) -> Result<()> {
    // SAFETY: a successful launch transfers these handles exactly once. The
    // transport stores raw values and does not close either process handle.
    let process = (information.hProcess != 0)
        .then(|| unsafe { OwnedHandle::from_raw_handle(information.hProcess as _) });
    let _thread = (information.hThread != 0)
        .then(|| unsafe { OwnedHandle::from_raw_handle(information.hThread as _) });
    job.terminate()?;
    let process = process.context("successful launch omitted its process owner")?;
    // SAFETY: the process owner remains live through this bounded wait.
    ensure!(
        unsafe {
            WaitForSingleObject(process.as_raw_handle() as _, /*dwmilliseconds*/ 5_000)
        } == WAIT_OBJECT_0,
        "unexpected process did not terminate within the fixture budget"
    );
    Ok(())
}
