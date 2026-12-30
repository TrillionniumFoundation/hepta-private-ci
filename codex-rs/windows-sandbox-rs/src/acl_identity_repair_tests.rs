use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;

#[test]
fn deny_repair_rejects_a_replaced_path_before_mutating_either_object() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let sid = LocalSid::from_string("S-1-5-21-211-312-413-514")?;
    for directory in [false, true] {
        let row = tempfile::tempdir_in(fixture.path())?;
        let path = row.path().join("queried");
        let retained_path = row.path().join("retained");
        if directory {
            std::fs::create_dir(&path)?;
        } else {
            std::fs::write(&path, "original")?;
        }
        let query = OpenOptions::new()
            .access_mode(READ_CONTROL)
            .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
            .open(&path)?;
        let original_dacl = actual_dacl_bytes(&path)?;
        std::fs::rename(&path, &retained_path)?;
        if directory {
            std::fs::create_dir(&path)?;
        } else {
            std::fs::write(&path, "replacement")?;
        }
        let replacement_dacl = actual_dacl_bytes(&path)?;
        // SAFETY: the query handle still retains the renamed original object;
        // the valid SID and both owned filesystem objects outlive the call.
        let result = unsafe {
            super::super::deny::add_deny_ace_on_object(
                &path,
                &query,
                sid.as_ptr(),
                DenyAceKind::Write,
            )
        };
        let original_after = actual_dacl_bytes(&retained_path)?;
        let replacement_after = actual_dacl_bytes(&path)?;
        writeln!(
            std::io::stderr().lock(),
            "\ndeny_repair_identity: directory={directory} returned_ok={} replacement_changed={} original_changed={}",
            result.is_ok(),
            replacement_after != replacement_dacl,
            original_after != original_dacl
        )?;
        assert_eq!(
            replacement_after, replacement_dacl,
            "a replacement object must not receive the queried object's deny"
        );
        assert_eq!(original_after, original_dacl);
        let error = result.expect_err("replaced path must be rejected before ACL mutation");
        assert!(error.to_string().contains("ACL repair target changed"));
        // The same retained object remains repairable through its current name.
        // SAFETY: the retained handle and valid SID remain live as above.
        assert!(unsafe {
            super::super::deny::add_deny_ace_on_object(
                &retained_path,
                &query,
                sid.as_ptr(),
                DenyAceKind::Write,
            )?
        });
        if !directory {
            assert_eq!(std::fs::read_to_string(&retained_path)?, "original");
            assert_eq!(std::fs::read_to_string(&path)?, "replacement");
        }
    }
    Ok(())
}
