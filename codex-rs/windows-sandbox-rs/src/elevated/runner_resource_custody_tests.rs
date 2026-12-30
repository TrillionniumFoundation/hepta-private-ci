//! Resource lifetime tests use a real locked File as a keepalive only.
//! They do not construct managed identities or qualify filesystem execution.
use super::super::custody::RunnerCustodyRegistry;
use super::super::tests::OwnedFixtureChild;
use super::super::tests::blocked_fixture;
use super::RunnerProcessOwner;
use anyhow::Context;
use anyhow::Result;
use codex_utils_pty::ProcessCleanupCustody;
use codex_utils_pty::ProcessCleanupObservation;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsHandle;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::path::Path;
use std::sync::Arc;
use std::time::Instant;
use windows_sys::Win32::Foundation::DuplicateHandle;
use windows_sys::Win32::Foundation::ERROR_ACCESS_DENIED;
use windows_sys::Win32::Foundation::ERROR_SHARING_VIOLATION;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::PROCESS_QUERY_LIMITED_INFORMATION;
use windows_sys::Win32::System::Threading::PROCESS_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

fn duplicate_observer(child: &OwnedFixtureChild, access: u32) -> Result<OwnedHandle> {
    let mut handle: HANDLE = 0;
    if unsafe {
        DuplicateHandle(
            GetCurrentProcess(),
            child.0.as_raw_handle() as HANDLE,
            GetCurrentProcess(),
            &mut handle,
            access,
            /*binherithandle*/ 0,
            /*dwoptions*/ 0,
        )
    } == 0
    {
        return Err(std::io::Error::last_os_error().into());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(handle as _) })
}

fn retained_file(path: &Path) -> Result<Arc<File>> {
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .share_mode(FILE_SHARE_READ)
        .open(path)?;
    file.write_all(b"retained resource")?;
    file.sync_all()?;
    Ok(Arc::new(file))
}

fn assert_write_blocked(path: &Path) -> Result<()> {
    let error = OpenOptions::new()
        .write(true)
        .open(path)
        .err()
        .context("the original keepalive must still deny another writer")?;
    assert_eq!(error.raw_os_error(), Some(ERROR_SHARING_VIOLATION as i32));
    assert_eq!(
        std::fs::read(path).context("read sharing remains allowed")?,
        b"retained resource"
    );
    Ok(())
}

fn assert_write_available(path: &Path) -> Result<()> {
    drop(OpenOptions::new().write(true).open(path)?);
    assert_eq!(std::fs::read(path)?, b"retained resource");
    Ok(())
}

fn release_fixture(child: &mut OwnedFixtureChild) -> Result<()> {
    child
        .0
        .stdin
        .take()
        .context("fixture stdin")?
        .write_all(b"release\n")?;
    assert_eq!(
        unsafe {
            WaitForSingleObject(
                child.0.as_raw_handle() as HANDLE,
                /*dwmilliseconds*/ 5_000,
            )
        },
        WAIT_OBJECT_0,
    );
    assert_eq!(child.0.wait()?.code(), Some(23));
    Ok(())
}

#[test]
fn unknown_cleanup_keeps_resources_after_owner_drop_until_same_handle_exit() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("retained");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let mut owner = RunnerProcessOwner::from_admission(
        duplicate_observer(
            &child,
            PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SYNCHRONIZE,
        )?,
        registry.reserve()?,
    );
    owner.arm_timeout(Some(5_000))?;
    let deadline = Instant::now();
    owner.process.deadline = Some(deadline);
    let custody = Arc::clone(owner.custody.as_ref().context("native custody")?);
    let resource = retained_file(&path)?;
    let weak_resource = Arc::downgrade(&resource);
    custody.retain_managed_resource(resource)?;
    let original = owner.reconcile_failure(anyhow::anyhow!("original transport failure"));
    assert!(format!("{original:#}").contains("original transport failure"));
    assert!(format!("{original:#}").contains("terminal state unknown"));
    assert_eq!(owner.process.observation_deadline, Some(deadline));
    drop(owner);
    drop(original);
    assert!(weak_resource.upgrade().is_some());
    assert!(registry.reserve().is_err());
    assert_write_blocked(&path)?;
    let mut pending = registry.reconcile()?;
    assert_eq!(pending.len(), 1);
    let pending = pending.pop().context("pending cleanup")?;
    assert!(pending.original_failed);
    assert_eq!(
        pending.observation?,
        ProcessCleanupObservation::NoTerminalObservation
    );
    assert_write_blocked(&path)?;

    release_fixture(&mut child)?;
    let mut completed = registry.reconcile()?;
    assert_eq!(completed.len(), 1);
    let completed = completed.pop().context("completed cleanup")?;
    assert!(completed.original_failed);
    assert_eq!(completed.observed_after_deadline, Some(true));
    assert_eq!(
        completed.observation?,
        ProcessCleanupObservation::OwnerTerminated {
            owner_exit_code: Some(23)
        },
    );
    assert_eq!(registry.retained_count(), 0);
    assert!(
        weak_resource.upgrade().is_none(),
        "an external custody Arc must not keep terminal resources"
    );
    assert_write_available(&path)?;
    assert_eq!(
        custody.observe_cleanup()?,
        ProcessCleanupObservation::OwnerTerminated {
            owner_exit_code: Some(23)
        },
    );
    drop(registry.reserve()?);
    Ok(())
}

#[test]
fn unarmed_startup_failure_keeps_resources_until_native_reconciliation() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("startup");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let owner = RunnerProcessOwner::from_admission(
        duplicate_observer(
            &child,
            PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SYNCHRONIZE,
        )?,
        registry.reserve()?,
    );
    owner
        .custody
        .as_ref()
        .context("startup custody")?
        .retain_managed_resource(retained_file(&path)?)?;
    drop(owner);
    assert_eq!(registry.retained_count(), 1);
    assert!(registry.reserve().is_err());
    assert_write_blocked(&path)?;
    release_fixture(&mut child)?;
    let mut completed = registry.reconcile()?;
    assert_eq!(completed.len(), 1);
    let completed = completed.pop().context("startup reconciliation")?;
    assert!(completed.original_failed);
    assert_eq!(completed.observed_after_deadline, None);
    assert_eq!(
        completed.observation?,
        ProcessCleanupObservation::OwnerTerminated {
            owner_exit_code: Some(23)
        },
    );
    assert_eq!(registry.retained_count(), 0);
    assert_write_available(&path)?;
    Ok(())
}

#[test]
fn owner_confirmed_exit_releases_custody_resources_without_session_teardown() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("confirmed");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let mut owner = RunnerProcessOwner::from_admission(
        child.0.as_handle().try_clone_to_owned()?,
        registry.reserve()?,
    );
    owner.arm_timeout(Some(5_000))?;
    let custody = Arc::clone(owner.custody.as_ref().context("native custody")?);
    custody.retain_managed_resource(retained_file(&path)?)?;
    assert_write_blocked(&path)?;
    release_fixture(&mut child)?;
    owner.wait_for_exit(/*expected_exit_code*/ 23, || false)?;
    assert!(!owner.failed);
    assert_eq!(owner.process.native_exit_code, Some(23));
    assert_eq!(registry.retained_count(), 0);
    assert_write_available(&path)?;
    assert_eq!(
        custody.observe_cleanup()?,
        ProcessCleanupObservation::OwnerTerminated {
            owner_exit_code: Some(23)
        },
    );
    Ok(())
}

#[test]
fn failed_native_observation_keeps_resources_and_refuses_admission() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("unqueryable");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let owner = RunnerProcessOwner::from_admission(
        duplicate_observer(&child, PROCESS_SYNCHRONIZE)?,
        registry.reserve()?,
    );
    let custody = Arc::clone(owner.custody.as_ref().context("native custody")?);
    custody.retain_managed_resource(retained_file(&path)?)?;
    release_fixture(&mut child)?;
    let error = custody
        .observe_cleanup()
        .expect_err("exit-code query permission is absent");
    assert_eq!(error.raw_os_error(), Some(ERROR_ACCESS_DENIED as i32));
    drop(owner);
    assert!(registry.reserve().is_err());
    let mut pending = registry.reconcile()?;
    assert_eq!(pending.len(), 1);
    let pending = pending.pop().context("unqueryable custody")?;
    assert!(pending.cleanup_observation_lost);
    assert!(pending.observation.is_err());
    assert_eq!(registry.retained_count(), 1);
    assert_write_blocked(&path)?;
    // Fixture teardown owns the real child separately and has already waited
    // for it. Production still has no terminal proof and does not clear custody.
    drop(custody);
    drop(registry);
    assert_write_available(&path)?;
    Ok(())
}

#[test]
fn replacement_resource_cannot_discard_the_original_retained_file() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let first_path = directory.path().join("first");
    let replacement_path = directory.path().join("replacement");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let mut owner = RunnerProcessOwner::from_admission(
        child.0.as_handle().try_clone_to_owned()?,
        registry.reserve()?,
    );
    owner.arm_timeout(Some(5_000))?;
    let custody = Arc::clone(owner.custody.as_ref().context("native custody")?);
    custody.retain_managed_resource(retained_file(&first_path)?)?;
    let error = custody
        .retain_managed_resource(retained_file(&replacement_path)?)
        .expect_err("a second keepalive cannot replace the original");
    assert_eq!(error.kind(), std::io::ErrorKind::AlreadyExists);
    assert_write_blocked(&first_path)?;
    assert_write_available(&replacement_path)?;
    release_fixture(&mut child)?;
    owner.wait_for_exit(/*expected_exit_code*/ 23, || false)?;
    assert_write_available(&first_path)?;
    Ok(())
}

#[test]
fn terminal_custody_refuses_a_new_resource_without_retaining_it() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("late");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let mut owner = RunnerProcessOwner::from_admission(
        child.0.as_handle().try_clone_to_owned()?,
        registry.reserve()?,
    );
    owner.arm_timeout(Some(5_000))?;
    let custody = Arc::clone(owner.custody.as_ref().context("native custody")?);
    release_fixture(&mut child)?;
    owner.wait_for_exit(/*expected_exit_code*/ 23, || false)?;
    let error = custody
        .retain_managed_resource(retained_file(&path)?)
        .expect_err("the exact native process is already terminal");
    assert!(error.to_string().contains("already observed terminal"));
    assert_eq!(registry.retained_count(), 0);
    assert_write_available(&path)?;
    Ok(())
}
