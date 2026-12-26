//! Staged source/birth Files exercise real custody without forging a managed
//! identity, token observation, or filesystem qualification.
use super::super::custody::RunnerCustodyRegistry;
use super::super::custody::RunnerResourceKeepalive;
use super::super::tests::OwnedFixtureChild;
use super::super::tests::blocked_fixture;
use super::RunnerProcessOwner;
use crate::token::fresh_managed_base::RetainedRunnerCapture;
use anyhow::Context;
use anyhow::Result;
use codex_utils_pty::ProcessCleanupObservation;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::panic::AssertUnwindSafe;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
use windows_sys::Win32::Foundation::DuplicateHandle;
use windows_sys::Win32::Foundation::ERROR_SHARING_VIOLATION;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::PROCESS_QUERY_LIMITED_INFORMATION;
use windows_sys::Win32::System::Threading::PROCESS_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

type FileCapture = RetainedRunnerCapture<File, File>;

impl RunnerResourceKeepalive for Mutex<FileCapture> {}

fn staged_file(path: &Path) -> Result<File> {
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .share_mode(FILE_SHARE_READ)
        .open(path)?;
    file.write_all(b"staged resource")?;
    file.sync_all()?;
    Ok(file)
}

fn retain_stage(
    child: &OwnedFixtureChild,
    registry: &Arc<RunnerCustodyRegistry>,
    source: File,
) -> Result<(RunnerProcessOwner, Arc<Mutex<FileCapture>>)> {
    let mut handle: HANDLE = 0;
    anyhow::ensure!(
        unsafe {
            DuplicateHandle(
                GetCurrentProcess(),
                child.0.as_raw_handle() as HANDLE,
                GetCurrentProcess(),
                &mut handle,
                PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SYNCHRONIZE,
                /*binherithandle*/ 0,
                /*dwoptions*/ 0,
            )
        } != 0
    );
    // The fixture cannot terminate its child through this observation-only handle.
    let owner = RunnerProcessOwner::from_admission(
        unsafe { OwnedHandle::from_raw_handle(handle as _) },
        registry.reserve()?,
    );
    let staged = Arc::new(Mutex::new(FileCapture::new(source)));
    owner
        .custody
        .as_ref()
        .context("staging cleanup custody")?
        .retain_managed_resource(Arc::clone(&staged) as Arc<dyn RunnerResourceKeepalive>)?;
    assert!(owner.require_managed_base_retained().is_err());
    Ok((owner, staged))
}

fn assert_write_blocked(path: &Path) -> Result<()> {
    let error = OpenOptions::new()
        .write(true)
        .open(path)
        .err()
        .context("staged original owner must still deny another writer")?;
    assert_eq!(error.raw_os_error(), Some(ERROR_SHARING_VIOLATION as i32));
    assert_eq!(
        std::fs::read(path).context("read sharing is preserved")?,
        b"staged resource"
    );
    Ok(())
}

fn assert_write_available(path: &Path) -> Result<()> {
    drop(OpenOptions::new().write(true).open(path)?);
    assert_eq!(std::fs::read(path)?, b"staged resource");
    Ok(())
}

fn release_and_reconcile(
    child: &mut OwnedFixtureChild,
    registry: &Arc<RunnerCustodyRegistry>,
) -> Result<()> {
    assert_eq!(registry.retained_count(), 1);
    assert!(registry.reserve().is_err());
    let pending = registry.reconcile()?;
    assert_eq!(pending.len(), 1);
    assert_eq!(
        pending
            .into_iter()
            .next()
            .context("pending staged owner")?
            .observation?,
        ProcessCleanupObservation::NoTerminalObservation,
    );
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
    let mut completed = registry.reconcile()?;
    assert_eq!(completed.len(), 1);
    let completed = completed.pop().context("staged cleanup reconciliation")?;
    assert!(completed.original_failed);
    assert_eq!(completed.observed_after_deadline, None);
    assert_eq!(
        completed.observation?,
        ProcessCleanupObservation::OwnerTerminated {
            owner_exit_code: Some(23)
        },
    );
    assert_eq!(registry.retained_count(), 0);
    Ok(())
}

#[test]
fn missing_birth_refuses_retry_but_retains_source_through_startup_abort() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let source = directory.path().join("source");
    let late_birth = directory.path().join("late-birth");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let (mut owner, staged) = retain_stage(&child, &registry, staged_file(&source)?)?;
    let error = {
        let mut capture = staged.lock().expect("initial stage");
        let error = capture
            .claim()
            .expect_err("missing birth must refuse capture");
        assert!(capture.claim().is_err());
        assert!(capture.retain_birth(staged_file(&late_birth)?).is_err());
        error
    };
    let error = owner.reconcile_failure(error);
    assert!(format!("{error:#}").contains("original managed birth was not retained"));
    assert!(owner.require_managed_base_retained().is_err());
    drop(staged);
    drop(owner);
    assert_write_blocked(&source)?;
    assert_write_available(&late_birth)?;
    release_and_reconcile(&mut child, &registry)?;
    assert_write_available(&source)?;
    Ok(())
}

#[test]
fn refused_capture_cannot_replace_birth_or_release_borrowed_resources() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let source = directory.path().join("source");
    let birth = directory.path().join("birth");
    let replacement = directory.path().join("replacement");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let (mut owner, staged) = retain_stage(&child, &registry, staged_file(&source)?)?;
    let error = {
        let mut capture = staged.lock().expect("initial stage");
        capture.retain_birth(staged_file(&birth)?)?;
        assert!(capture.retain_birth(staged_file(&replacement)?).is_err());
        let result: Result<()> = (|| {
            let (source, birth) = capture.claim()?;
            assert_eq!(
                (source.metadata()?.len(), birth.metadata()?.len()),
                (15, 15)
            );
            anyhow::bail!("fixture readback refused after borrowing both owners")
        })();
        assert!(capture.claim().is_err());
        assert!(capture.birth_mut().is_err());
        result.expect_err("readback failure is not a witness")
    };
    let error = owner.reconcile_failure(error);
    assert!(format!("{error:#}").contains("fixture readback refused"));
    assert!(owner.require_managed_base_retained().is_err());
    drop(staged);
    drop(owner);
    assert_write_blocked(&source)?;
    assert_write_blocked(&birth)?;
    assert_write_available(&replacement)?;
    release_and_reconcile(&mut child, &registry)?;
    assert_write_available(&source)?;
    assert_write_available(&birth)?;
    Ok(())
}

#[test]
fn poisoned_capture_keeps_source_and_birth_until_same_handle_cleanup() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let source = directory.path().join("source");
    let birth = directory.path().join("birth");
    let registry = Arc::new(RunnerCustodyRegistry::default());
    let mut child = blocked_fixture()?;
    let (owner, staged) = retain_stage(&child, &registry, staged_file(&source)?)?;
    staged
        .lock()
        .expect("initial stage")
        .retain_birth(staged_file(&birth)?)?;
    let unwind = std::panic::catch_unwind(AssertUnwindSafe(|| {
        let mut capture = staged.lock().expect("capture stage");
        let _ = capture.claim().expect("both original owners are staged");
        panic!("fixture capture panicked");
    }));
    assert!(unwind.is_err());
    assert!(staged.lock().is_err());
    assert!(owner.require_managed_base_retained().is_err());
    drop(staged);
    drop(owner);
    assert_write_blocked(&source)?;
    assert_write_blocked(&birth)?;
    release_and_reconcile(&mut child, &registry)?;
    assert_write_available(&source)?;
    assert_write_available(&birth)?;
    Ok(())
}
