use super::collect_stdout_and_exit;
use super::current_thread_runtime;
use super::legacy_process_test_guard;
use super::sandbox_cwd;
use super::spawn_windows_sandbox_session_legacy;
use super::workspace_roots_for;
use crate::run_windows_sandbox_capture_with_filesystem_overrides;
use crate::test_privilege::PrivilegeRestrictedCaller;
use crate::token::LocalSid;
use crate::winutil::to_wide;
use codex_protocol::models::PermissionProfile;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::collections::HashMap;
use std::ffi::c_void;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::path::PathBuf;
use std::ptr;
use std::time::Duration;
use tempfile::TempDir;
use windows_sys::Win32::Foundation::ERROR_ACCESS_DENIED;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HLOCAL;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::ACL;
use windows_sys::Win32::Security::Authorization::DENY_ACCESS;
use windows_sys::Win32::Security::Authorization::EXPLICIT_ACCESS_W;
use windows_sys::Win32::Security::Authorization::GetSecurityInfo;
use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;
use windows_sys::Win32::Security::Authorization::SetEntriesInAclW;
use windows_sys::Win32::Security::Authorization::SetNamedSecurityInfoW;
use windows_sys::Win32::Security::Authorization::SetSecurityInfo;
use windows_sys::Win32::Security::Authorization::TRUSTEE_IS_SID;
use windows_sys::Win32::Security::Authorization::TRUSTEE_IS_UNKNOWN;
use windows_sys::Win32::Security::Authorization::TRUSTEE_W;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::READ_CONTROL;
use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;

struct DaclRestore {
    file: File,
    dacl: *mut ACL,
    descriptor: *mut c_void,
}

impl Drop for DaclRestore {
    fn drop(&mut self) {
        // This handle acquired WRITE_DAC before the fixture denied it. Restoring
        // through a newly opened handle would fail for the same reason as setup.
        let result = unsafe {
            let result = SetSecurityInfo(
                self.file.as_raw_handle() as HANDLE,
                SE_FILE_OBJECT,
                DACL_SECURITY_INFORMATION,
                ptr::null_mut(),
                ptr::null_mut(),
                self.dacl,
                ptr::null_mut(),
            );
            LocalFree(self.descriptor as HLOCAL);
            result
        };
        if result != ERROR_SUCCESS {
            eprintln!("failed to restore ACL failure fixture: {result}");
            assert!(std::thread::panicking(), "fixture ACL restoration failed");
        }
    }
}

struct AclSetupFailureFixture {
    // Restore the ACL before TempDir tries to remove the fixture.
    _acl_restore: DaclRestore,
    _test_root: TempDir,
    workspace: PathBuf,
    codex_home: PathBuf,
    protected_file: AbsolutePathBuf,
    marker: PathBuf,
    before: Vec<EntrySnapshot>,
}

impl AclSetupFailureFixture {
    fn new() -> Self {
        let test_root = TempDir::new_in(sandbox_cwd()).expect("create ACL failure test root");
        let workspace = test_root.path().join("workspace");
        fs::create_dir(&workspace).expect("create workspace");
        let codex_home = test_root.path().join("codex-home");
        let protected_path = test_root.path().join("protected.txt");
        fs::write(&protected_path, "protected").expect("seed protected file");
        let file = OpenOptions::new()
            .access_mode(READ_CONTROL | WRITE_DAC)
            .open(&protected_path)
            .expect("retain handle for restoring fixture ACL");
        let mut dacl = ptr::null_mut();
        let mut descriptor = ptr::null_mut();
        assert_eq!(
            unsafe {
                GetSecurityInfo(
                    file.as_raw_handle() as HANDLE,
                    SE_FILE_OBJECT,
                    DACL_SECURITY_INFORMATION,
                    ptr::null_mut(),
                    ptr::null_mut(),
                    &mut dacl,
                    ptr::null_mut(),
                    &mut descriptor,
                )
            },
            ERROR_SUCCESS,
            "read original fixture ACL",
        );
        let acl_restore = DaclRestore {
            file,
            dacl,
            descriptor,
        };

        // OWNER RIGHTS removes the owner's implicit WRITE_DAC; Everyone also
        // blocks grants inherited through the runner's user or group SIDs.
        // No data access or delete rights are denied, and no parent ACL changes.
        let everyone = LocalSid::from_string("S-1-1-0").expect("Everyone SID");
        let owner_rights = LocalSid::from_string("S-1-3-4").expect("Owner Rights SID");
        let entries = [everyone.as_ptr(), owner_rights.as_ptr()].map(|sid| EXPLICIT_ACCESS_W {
            grfAccessPermissions: WRITE_DAC,
            grfAccessMode: DENY_ACCESS,
            grfInheritance: 0,
            Trustee: TRUSTEE_W {
                pMultipleTrustee: ptr::null_mut(),
                MultipleTrusteeOperation: 0,
                TrusteeForm: TRUSTEE_IS_SID,
                TrusteeType: TRUSTEE_IS_UNKNOWN,
                ptstrName: sid as *mut u16,
            },
        });
        let mut updated_dacl = ptr::null_mut();
        assert_eq!(
            unsafe {
                SetEntriesInAclW(
                    entries.len() as u32,
                    entries.as_ptr(),
                    acl_restore.dacl,
                    &mut updated_dacl,
                )
            },
            ERROR_SUCCESS,
            "build fixture ACL that rejects setup",
        );
        // SAFETY: the restoration handle and allocated DACL remain live through
        // both calls; the pathname buffer lives for its complete API call.
        let (result, named_result) = unsafe {
            let result = SetSecurityInfo(
                acl_restore.file.as_raw_handle() as HANDLE,
                SE_FILE_OBJECT,
                DACL_SECURITY_INFORMATION,
                ptr::null_mut(),
                ptr::null_mut(),
                updated_dacl,
                ptr::null_mut(),
            );
            // Independently verify that the native named ACL setter is denied.
            // Reapplying this DACL cannot expand access on unexpected success.
            let named_result = (result == ERROR_SUCCESS).then(|| {
                SetNamedSecurityInfoW(
                    to_wide(&protected_path).as_ptr() as *mut u16,
                    SE_FILE_OBJECT,
                    DACL_SECURITY_INFORMATION,
                    ptr::null_mut(),
                    ptr::null_mut(),
                    updated_dacl,
                    ptr::null_mut(),
                )
            });
            LocalFree(updated_dacl as HLOCAL);
            (result, named_result)
        };
        assert_eq!(result, ERROR_SUCCESS, "install fixture ACL");
        assert_eq!(
            named_result,
            Some(ERROR_ACCESS_DENIED),
            "fixture must reject the named ACL setter before testing spawn",
        );
        let open_error = OpenOptions::new()
            .access_mode(READ_CONTROL | WRITE_DAC)
            .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
            .open(&protected_path)
            .expect_err("fixture must reject a fresh ACL repair handle");
        assert_eq!(
            (open_error.kind(), open_error.raw_os_error()),
            (
                std::io::ErrorKind::PermissionDenied,
                Some(ERROR_ACCESS_DENIED as i32),
            ),
        );
        let write_dac_error = match OpenOptions::new()
            .access_mode(WRITE_DAC)
            .open(&protected_path)
        {
            Ok(_) => None,
            Err(error) => error.raw_os_error(),
        };
        assert_eq!(
            write_dac_error,
            Some(ERROR_ACCESS_DENIED as i32),
            "fixture must deny a fresh WRITE_DAC handle",
        );

        let before = snapshot(test_root.path()).expect("snapshot unwritable DACL fixture");
        Self {
            before,
            _acl_restore: acl_restore,
            marker: workspace.join("process-started.txt"),
            _test_root: test_root,
            workspace,
            codex_home,
            protected_file: AbsolutePathBuf::from_absolute_path(protected_path)
                .expect("absolute protected file"),
        }
    }

    fn command() -> Vec<String> {
        vec![
            "C:\\Windows\\System32\\cmd.exe".to_string(),
            "/d".to_string(),
            "/c".to_string(),
            "echo started>\"%SPAWN_MARKER%\"".to_string(),
        ]
    }

    fn env(&self) -> HashMap<String, String> {
        HashMap::from([
            ("TEMP".to_string(), self.workspace.display().to_string()),
            ("TMP".to_string(), self.workspace.display().to_string()),
            (
                "SPAWN_MARKER".to_string(),
                self.marker.display().to_string(),
            ),
        ])
    }

    fn assert_rejected_before_spawn(&self, error: anyhow::Error) {
        assert!(
            error
                .downcast_ref::<crate::LegacyWindowsSandboxIsolationUnavailable>()
                .is_some(),
            "unexpected error: {error:#}"
        );
        assert!(!self.marker.try_exists().expect("inspect process marker"));
    }
}

#[test]
fn legacy_session_requires_broker_before_spawn() {
    let _guard = legacy_process_test_guard();
    // Keep privilege removal local to this thread, including the native setup
    // calls in the current-thread runtime. The process token remains unchanged.
    let _caller = PrivilegeRestrictedCaller::enter();
    current_thread_runtime().block_on(async {
        let fixture = AclSetupFailureFixture::new();
        let result = spawn_windows_sandbox_session_legacy(
            &PermissionProfile::workspace_write(),
            &workspace_roots_for(&fixture.workspace),
            &fixture.codex_home,
            AclSetupFailureFixture::command(),
            &fixture.workspace,
            fixture.env(),
            Some(5_000),
            &[],
            std::slice::from_ref(&fixture.protected_file),
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        let result = match result {
            Ok(spawned) => {
                collect_stdout_and_exit(spawned, &fixture.codex_home, Duration::from_secs(10))
                    .await;
                Ok(())
            }
            Err(error) => Err(error),
        };
        fixture.assert_rejected_before_spawn(
            result.expect_err("unsupported policy must prevent session spawn"),
        );
    });
}

#[test]
fn legacy_capture_requires_broker_before_spawn() {
    let _guard = legacy_process_test_guard();
    let _caller = PrivilegeRestrictedCaller::enter();
    let fixture = AclSetupFailureFixture::new();
    let result = run_windows_sandbox_capture_with_filesystem_overrides(
        &PermissionProfile::workspace_write(),
        &workspace_roots_for(&fixture.workspace),
        &fixture.codex_home,
        AclSetupFailureFixture::command(),
        &fixture.workspace,
        fixture.env(),
        Some(5_000),
        /*cancellation*/ None,
        &[],
        std::slice::from_ref(&fixture.protected_file),
        /*use_private_desktop*/ true,
    );
    fixture.assert_rejected_before_spawn(
        result
            .map(|_| ())
            .expect_err("unsupported policy must prevent capture spawn"),
    );
}

#[test]
fn protected_fixture_reports_acl_setup_failure_without_launching_a_process() -> anyhow::Result<()> {
    let _guard = legacy_process_test_guard();
    let _caller = PrivilegeRestrictedCaller::enter();
    let fixture = AclSetupFailureFixture::new();
    let capability = LocalSid::from_string("S-1-5-21-51-61-71-81")?;
    // SAFETY: the test owns the fixture and the validated SID remains live.
    let error =
        unsafe { crate::add_deny_write_ace(fixture.protected_file.as_path(), capability.as_ptr()) }
            .expect_err("the protected test file must reject deny ACL changes");
    assert_eq!(
        error.to_string(),
        format!(
            "open ACL repair handle for {}",
            fixture.protected_file.as_path().display()
        ),
    );
    assert_eq!(
        error
            .downcast_ref::<std::io::Error>()
            .map(|error| (error.kind(), error.raw_os_error())),
        Some((
            std::io::ErrorKind::PermissionDenied,
            Some(ERROR_ACCESS_DENIED as i32)
        )),
    );
    assert!(error.chain().any(|cause| {
        cause
            .downcast_ref::<std::io::Error>()
            .is_some_and(|error| error.raw_os_error() == Some(ERROR_ACCESS_DENIED as i32))
    }));
    assert!(!fixture.marker.try_exists()?);
    Ok(())
}

use crate::legacy_admission_tests::EntrySnapshot;
use crate::legacy_admission_tests::assert_unavailable;
use crate::legacy_admission_tests::snapshot;

impl AclSetupFailureFixture {
    fn assert_rejected(&self, error: anyhow::Error) {
        assert_unavailable::<()>(Err(error));
        assert!(
            !self.marker.try_exists().expect("inspect process marker"),
            "legacy admission must refuse before ACL setup or child launch"
        );
        // The real WRITE_DAC denial was checked while preparing this fixture.
        // Admission must now reject before reaching that setter or spawning.
        assert_eq!(
            (
                self.marker.try_exists().expect("inspect process marker"),
                self.codex_home
                    .try_exists()
                    .expect("inspect uncreated sandbox home"),
            ),
            (false, false),
        );
        assert_eq!(
            snapshot(self._test_root.path()).expect("read back unwritable DACL fixture"),
            self.before,
        );
    }
}

#[test]
fn legacy_session_refuses_before_unwritable_dacl_setup() {
    let _guard = legacy_process_test_guard();
    // Keep privilege removal local to this thread, including the native setup
    // calls in the current-thread runtime. The process token remains unchanged.
    let _caller = PrivilegeRestrictedCaller::enter();
    current_thread_runtime().block_on(async {
        let fixture = AclSetupFailureFixture::new();
        let result = spawn_windows_sandbox_session_legacy(
            &PermissionProfile::workspace_write(),
            &workspace_roots_for(&fixture.workspace),
            &fixture.codex_home,
            AclSetupFailureFixture::command(),
            &fixture.workspace,
            fixture.env(),
            Some(5_000),
            &[],
            std::slice::from_ref(&fixture.protected_file),
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        let result = match result {
            Ok(spawned) => {
                collect_stdout_and_exit(
                    spawned,
                    &fixture.codex_home,
                    Duration::from_secs(/*secs*/ 10),
                )
                .await;
                Ok(())
            }
            Err(error) => Err(error),
        };
        fixture.assert_rejected(result.expect_err("ACL setup failure must prevent session spawn"));
    });
}

#[test]
fn legacy_capture_refuses_before_unwritable_dacl_setup() {
    let _guard = legacy_process_test_guard();
    let _caller = PrivilegeRestrictedCaller::enter();
    let fixture = AclSetupFailureFixture::new();
    let result = run_windows_sandbox_capture_with_filesystem_overrides(
        &PermissionProfile::workspace_write(),
        &workspace_roots_for(&fixture.workspace),
        &fixture.codex_home,
        AclSetupFailureFixture::command(),
        &fixture.workspace,
        fixture.env(),
        Some(5_000),
        /*cancellation*/ None,
        &[],
        std::slice::from_ref(&fixture.protected_file),
        /*use_private_desktop*/ true,
    );
    fixture.assert_rejected(
        result
            .map(|_| ())
            .expect_err("ACL setup failure must prevent capture spawn"),
    );
}

#[test]
fn legacy_session_rejects_deny_acl_setup_failure_before_spawn() {
    let _guard = legacy_process_test_guard();
    // Keep privilege removal local to this thread, including the native setup
    // calls in the current-thread runtime. The process token remains unchanged.
    let _caller = PrivilegeRestrictedCaller::enter();
    current_thread_runtime().block_on(async {
        let fixture = AclSetupFailureFixture::new();
        let result = spawn_windows_sandbox_session_legacy(
            &PermissionProfile::workspace_write(),
            &workspace_roots_for(&fixture.workspace),
            &fixture.codex_home,
            AclSetupFailureFixture::command(),
            &fixture.workspace,
            fixture.env(),
            Some(5_000),
            &[],
            std::slice::from_ref(&fixture.protected_file),
            /*tty*/ false,
            /*stdin_open*/ false,
            /*use_private_desktop*/ true,
        )
        .await;
        let result = match result {
            Ok(spawned) => {
                collect_stdout_and_exit(
                    spawned,
                    &fixture.codex_home,
                    Duration::from_secs(/*secs*/ 10),
                )
                .await;
                Ok(())
            }
            Err(error) => Err(error),
        };
        fixture.assert_rejected(
            result.expect_err("legacy admission must refuse before ACL setup or session spawn"),
        );
    });
}

#[test]
fn legacy_capture_rejects_deny_acl_setup_failure_before_spawn() {
    let _guard = legacy_process_test_guard();
    let _caller = PrivilegeRestrictedCaller::enter();
    let fixture = AclSetupFailureFixture::new();
    let result = run_windows_sandbox_capture_with_filesystem_overrides(
        &PermissionProfile::workspace_write(),
        &workspace_roots_for(&fixture.workspace),
        &fixture.codex_home,
        AclSetupFailureFixture::command(),
        &fixture.workspace,
        fixture.env(),
        Some(5_000),
        /*cancellation*/ None,
        &[],
        std::slice::from_ref(&fixture.protected_file),
        /*use_private_desktop*/ true,
    );
    fixture.assert_rejected(
        result
            .map(|_| ())
            .expect_err("legacy admission must refuse before ACL setup or capture spawn"),
    );
}
