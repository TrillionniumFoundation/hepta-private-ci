use super::*;
use crate::test_privilege::PrivilegeRestrictedCaller;
use pretty_assertions::assert_eq;
use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;

#[path = "acl_write_access_facts.rs"]
mod facts;

#[test]
fn existing_native_deny_does_not_require_write_dac() -> Result<()> {
    // The fixture tests ACL rights without ambient backup/restore privileges.
    // Keep the guard alive through ACL restoration and temporary-file cleanup.
    let _caller = PrivilegeRestrictedCaller::enter();
    let fixture = tempfile::tempdir()?;
    let path = fixture.path().join("read-control-only.txt");
    std::fs::write(&path, "retained")?;
    let file = OpenOptions::new()
        .access_mode(READ_CONTROL | WRITE_DAC)
        .open(&path)?;
    let (dacl, descriptor) = unsafe { fetch_dacl_handle(&path)? };
    let restore = RestoreDacl {
        file,
        dacl,
        descriptor,
    };
    let sid = LocalSid::from_string("S-1-5-21-201-302-403-504")?;
    let owner_rights = LocalSid::from_string("S-1-3-4")?;
    unsafe {
        assert!(add_deny_write_ace(&path, sid.as_ptr())?);
        assert!(add_deny_read_ace(&path, sid.as_ptr())?);
        let (current, current_descriptor) = fetch_dacl_handle(&path)?;
        let entry = EXPLICIT_ACCESS_W {
            grfAccessPermissions: WRITE_DAC,
            grfAccessMode: DENY_ACCESS,
            grfInheritance: 0,
            Trustee: TRUSTEE_W {
                pMultipleTrustee: std::ptr::null_mut(),
                MultipleTrusteeOperation: 0,
                TrusteeForm: TRUSTEE_IS_SID,
                TrusteeType: TRUSTEE_IS_UNKNOWN,
                ptstrName: owner_rights.as_ptr().cast(),
            },
        };
        let mut protected = std::ptr::null_mut();
        let code = SetEntriesInAclW(
            /*ccountofexplicitentries*/ 1,
            &entry,
            current,
            &mut protected,
        );
        let code = if code == ERROR_SUCCESS {
            SetSecurityInfo(
                restore.file.as_raw_handle() as HANDLE,
                SE_FILE_OBJECT,
                DACL_SECURITY_INFORMATION,
                std::ptr::null_mut(),
                std::ptr::null_mut(),
                protected,
                std::ptr::null_mut(),
            )
        } else {
            code
        };
        if !protected.is_null() {
            LocalFree(protected as HLOCAL);
        }
        LocalFree(current_descriptor as HLOCAL);
        acl_api_result(&path, "seed owner WRITE_DAC denial", code)?;
    }
    let query = OpenOptions::new().access_mode(READ_CONTROL).open(&path)?;
    // Prove the current repair opener cannot acquire WRITE_DAC. The existing
    // deny inspection must still succeed through its read-only no-op path.
    let (write_denied, repair) = match super::super::deny::open_acl_repair_handle(&query, &path) {
        Ok(file) => {
            drop(file);
            (None, "granted (handle closed without mutation)".to_string())
        }
        Err(error) => {
            let code = error
                .chain()
                .find_map(|cause| cause.downcast_ref::<std::io::Error>())
                .and_then(std::io::Error::raw_os_error);
            (code, format!("{error:#}"))
        }
    };
    if write_denied != Some(ERROR_ACCESS_DENIED as i32) {
        let owner_dacl = facts::owner_dacl(&query, &owner_rights);
        let privileges = facts::privileges();
        eprintln!(
            "ACL_WRITE_DAC_PRECONDITION actual_repair={repair} owner_dacl={owner_dacl:?} privileges={privileges:?}"
        );
    }
    assert_eq!(
        write_denied,
        Some(ERROR_ACCESS_DENIED as i32),
        "host control must really lack WRITE_DAC"
    );
    assert!(
        repair.starts_with("open ACL repair handle for "),
        "host control must fail when opening the repair handle: {repair}"
    );
    let before = actual_dacl_bytes(&path)?;
    let noops = unsafe {
        (
            add_deny_write_ace(&path, sid.as_ptr())?,
            add_deny_read_ace(&path, sid.as_ptr())?,
        )
    };
    assert_eq!(noops, (false, false));
    assert_eq!(actual_dacl_bytes(&path)?, before);
    drop(restore);
    assert_eq!(std::fs::read_to_string(&path)?, "retained");
    Ok(())
}
