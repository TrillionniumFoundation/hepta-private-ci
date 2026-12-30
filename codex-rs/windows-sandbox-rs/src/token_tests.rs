use super::*;
use crate::token::legacy_characterization::create_readonly_token_with_cap_from;
use crate::token::legacy_characterization::create_workspace_write_token_with_caps_from;
use windows_sys::Win32::Security::EqualSid;
use windows_sys::Win32::Security::TokenRestrictedSids;
struct OwnedToken(HANDLE);

impl Drop for OwnedToken {
    fn drop(&mut self) {
        unsafe {
            CloseHandle(self.0);
        }
    }
}
unsafe fn token_has_restricting_sid(token: HANDLE, expected_sid: *mut c_void) -> Result<bool> {
    let mut needed = 0;
    GetTokenInformation(
        token,
        TokenRestrictedSids,
        std::ptr::null_mut(),
        0,
        &mut needed,
    );
    if needed == 0 {
        return Err(anyhow!(
            "GetTokenInformation(TokenRestrictedSids) size query failed: {}",
            GetLastError()
        ));
    }

    let mut buffer = vec![0_u8; needed as usize];
    if GetTokenInformation(
        token,
        TokenRestrictedSids,
        buffer.as_mut_ptr().cast(),
        needed,
        &mut needed,
    ) == 0
    {
        return Err(anyhow!(
            "GetTokenInformation(TokenRestrictedSids) failed: {}",
            GetLastError()
        ));
    }

    let group_count = std::ptr::read_unaligned(buffer.as_ptr().cast::<u32>()) as usize;
    let after_count = buffer.as_ptr().add(std::mem::size_of::<u32>()) as usize;
    let align = std::mem::align_of::<SID_AND_ATTRIBUTES>();
    let entries_addr = (after_count + (align - 1)) & !(align - 1);
    let restricting_sids =
        std::slice::from_raw_parts(entries_addr as *const SID_AND_ATTRIBUTES, group_count);
    Ok(restricting_sids
        .iter()
        .any(|entry| EqualSid(entry.Sid, expected_sid) != 0))
}
#[test]
fn legacy_readonly_restrictions_use_the_capability_not_broad_identity_sids() -> Result<()> {
    let capability = LocalSid::from_string("S-1-5-21-10-20-30-40")?;
    let everyone = LocalSid::from_string("S-1-1-0")?;
    // SAFETY: the primary and restricted token handles are owned until the
    // native queries complete; SID allocations outlive those calls.
    unsafe {
        let base = OwnedToken(get_current_token_for_restriction()?);
        let mut logon_sid = get_logon_sid_bytes(base.0)?;
        let (token, _) = create_readonly_token_with_cap_from(base.0, capability.as_ptr())?;
        let token = OwnedToken(token);
        assert!(token_has_restricting_sid(token.0, capability.as_ptr())?);
        assert!(!token_has_restricting_sid(token.0, everyone.as_ptr())?);
        assert!(!token_has_restricting_sid(
            token.0,
            logon_sid.as_mut_ptr().cast(),
        )?);
    }
    Ok(())
}

#[test]
fn elevated_token_includes_network_proxy_restricting_sid() -> Result<()> {
    let capability_sid = LocalSid::from_string("S-1-5-21-10-20-30-40")?;
    let network_proxy_sid = LocalSid::from_string("S-1-5-21-50-60-70-80")?;
    let base_token = unsafe { get_current_token_for_restriction()? };
    // Inspect the private token mechanism; public admission is checked by the
    // separate elevated_raw_token_factories_refuse_live_base_and_capabilities test.
    let restricted_token = unsafe {
        create_token_with_caps_user_and_additional_restrictions_from(
            base_token,
            &[capability_sid.as_ptr()],
            &[network_proxy_sid.as_ptr()],
        )?
    };

    let has_network_proxy_sid =
        unsafe { token_has_restricting_sid(restricted_token, network_proxy_sid.as_ptr()) };
    unsafe {
        CloseHandle(restricted_token);
        CloseHandle(base_token);
    }

    assert!(has_network_proxy_sid?);
    Ok(())
}

#[test]
fn workspace_capability_token_has_no_broad_restricting_identity() -> Result<()> {
    let capability = LocalSid::from_string("S-1-5-21-51-61-71-81")?;
    let everyone = LocalSid::from_string("S-1-1-0")?;
    // SAFETY: token lifetime and SID allocations cover native metadata queries.
    unsafe {
        let base = OwnedToken(get_current_token_for_restriction()?);
        let mut logon_sid = get_logon_sid_bytes(base.0)?;
        let token = OwnedToken(create_workspace_write_token_with_caps_from(
            base.0,
            &[capability.as_ptr()],
        )?);
        assert!(token_has_restricting_sid(token.0, capability.as_ptr())?);
        assert!(!token_has_restricting_sid(token.0, everyone.as_ptr())?);
        assert!(!token_has_restricting_sid(
            token.0,
            logon_sid.as_mut_ptr().cast(),
        )?);
    }
    Ok(())
}

#[path = "token_acl_repair_tests.rs"]
mod token_acl_repair_tests;

#[path = "token_mode_probe_tests.rs"]
mod token_mode_probe;

use crate::acl::ensure_allow_mask_aces;
use crate::acl::ensure_allow_mask_aces_with_inheritance;
use crate::acl::ensure_allow_write_aces;
use crate::acl::ensure_filesystem_mutation_deny;
use crate::acl::fetch_dacl_handle;
use crate::legacy_admission_tests::assert_unavailable;
use crate::legacy_admission_tests::snapshot;
use pretty_assertions::assert_eq;
use windows_sys::Win32::Security::Authorization::DENY_ACCESS;
use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;
use windows_sys::Win32::Security::Authorization::SetNamedSecurityInfoW;
use windows_sys::Win32::Security::CONTAINER_INHERIT_ACE;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Security::ImpersonateLoggedOnUser;
use windows_sys::Win32::Security::OBJECT_INHERIT_ACE;
use windows_sys::Win32::Security::RevertToSelf;
use windows_sys::Win32::Storage::FileSystem::DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;

struct Impersonation;

impl Impersonation {
    unsafe fn enter(token: HANDLE) -> Result<Self> {
        if ImpersonateLoggedOnUser(token) == 0 {
            return Err(anyhow!(
                "ImpersonateLoggedOnUser failed: {}",
                GetLastError()
            ));
        }
        Ok(Self)
    }
}

impl Drop for Impersonation {
    fn drop(&mut self) {
        if unsafe { RevertToSelf() } == 0 {
            // Continuing on a reused test thread with the wrong token is unsafe.
            std::process::abort();
        }
    }
}

#[test]
fn legacy_workspace_capabilities_refuse_broad_identity_delete_routes() -> Result<()> {
    use crate::token::create_workspace_write_token_with_caps_from;
    let fixture = tempfile::tempdir()?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    let cap_a = LocalSid::from_string("S-1-5-21-101-202-303-404")?;
    let cap_b = LocalSid::from_string("S-1-5-21-111-222-333-444")?;
    let other_cap = LocalSid::from_string("S-1-5-21-121-232-343-454")?;
    let mut logon = unsafe { get_logon_sid_bytes(base.0)? };
    let mut everyone = unsafe { world_sid()? };
    // Deliberately grant broad inherited DELETE and parent DELETE_CHILD inside
    // this owned fixture. Neither identity may substitute for a workspace cap.
    unsafe {
        ensure_allow_mask_aces(
            fixture.path(),
            &[logon.as_mut_ptr().cast(), everyone.as_mut_ptr().cast()],
            FILE_ALL_ACCESS,
        )?;
    }
    let allowed = [
        fixture.path().join("workspace"),
        fixture.path().join("temp"),
    ];
    for (path, cap) in allowed.iter().zip([&cap_a, &cap_b]) {
        std::fs::create_dir(path)?;
        unsafe {
            ensure_allow_write_aces(path, &[cap.as_ptr()])?;
        }
        std::fs::write(path.join("delete.txt"), "inside")?;
        std::fs::create_dir(path.join("delete-dir"))?;
    }
    let outside = fixture.path().join("outside");
    std::fs::create_dir(&outside)?;
    // A stale capability for another root must not authorize this token either.
    unsafe {
        ensure_allow_write_aces(&outside, &[other_cap.as_ptr()])?;
    }
    std::fs::write(outside.join("keep.txt"), "outside")?;
    std::fs::create_dir(outside.join("keep-dir"))?;
    // The ordinary caller really has the dangerous ambient rights. Keep this
    // positive control separate from the subsequent unchanged-fixture check.
    std::fs::write(outside.join("keep.txt"), "host-overwrite")?;
    assert_eq!(
        std::fs::read_to_string(outside.join("keep.txt"))?,
        "host-overwrite"
    );
    std::fs::write(outside.join("keep.txt"), "outside")?;
    let host_file = outside.join("host-delete-control.txt");
    let host_directory = outside.join("host-delete-control");
    std::fs::write(&host_file, "host")?;
    std::fs::create_dir(&host_directory)?;
    std::fs::remove_file(&host_file)?;
    std::fs::remove_dir(&host_directory)?;
    let before = snapshot(fixture.path())?;
    // This remains the real same-user constructor. A dedicated-account test
    // must never be simulated by passing the current user's SID to its API.
    assert_unavailable(unsafe {
        create_workspace_write_token_with_caps_from(base.0, &[cap_a.as_ptr(), cap_b.as_ptr()])
            .map(OwnedToken)
    });
    assert_eq!(snapshot(fixture.path())?, before);
    assert_eq!(
        std::fs::read_to_string(outside.join("keep.txt"))?,
        "outside"
    );
    assert!(outside.join("keep-dir").is_dir());
    for path in &allowed {
        assert_eq!(std::fs::read_to_string(path.join("delete.txt"))?, "inside");
        assert!(path.join("delete-dir").is_dir());
    }
    Ok(())
}

#[test]
fn legacy_workspace_capability_refuses_all_four_native_delete_routes() -> Result<()> {
    use crate::delete_permission_matrix::DeleteMatrix;
    use crate::delete_permission_matrix::DeleteOutcome;
    use crate::delete_permission_matrix::DeleteRoute;
    use crate::token::create_workspace_write_token_with_caps_from;

    let fixture = tempfile::tempdir()?;
    let host = DeleteMatrix::new(&fixture.path().join("host"))?;
    let restricted = DeleteMatrix::new(&fixture.path().join("restricted"))?;
    host.assert_same_acls(&restricted);
    let host_access_context = host.access_diagnostics();
    let host_errors = crate::delete_permission_control::native(&host)?;
    let host_outcomes = host.finish("ordinary-host")?;
    eprintln!("delete_matrix host_native_errors={host_errors:?}");
    assert_eq!(
        host_errors,
        vec![
            [Some((std::io::ErrorKind::PermissionDenied, Some(5))); 2],
            [None; 2],
            [None; 2],
            [None; 2],
        ],
        "{host_access_context}"
    );
    assert_eq!(
        host_outcomes,
        [
            DeleteRoute::Neither,
            DeleteRoute::TargetOnly,
            DeleteRoute::ParentOnly,
            DeleteRoute::Both
        ]
        .map(|route| DeleteOutcome {
            route,
            file_deleted: route != DeleteRoute::Neither,
            directory_deleted: route != DeleteRoute::Neither
        }),
        "{host_access_context}"
    );

    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    let capability = LocalSid::from_string("S-1-5-21-101-202-303-404")?;
    let second_capability = LocalSid::from_string("S-1-5-21-111-222-333-444")?;
    let allowed = fixture.path().join("allowed");
    std::fs::create_dir(&allowed)?;
    unsafe { ensure_allow_write_aces(&allowed, &[capability.as_ptr()])? };
    std::fs::write(allowed.join("file"), "allowed")?;
    std::fs::create_dir(allowed.join("directory"))?;
    let before = snapshot(fixture.path())?;
    assert_unavailable(unsafe {
        create_workspace_write_token_with_caps_from(
            base.0,
            &[capability.as_ptr(), second_capability.as_ptr()],
        )
        .map(OwnedToken)
    });
    assert_eq!(snapshot(fixture.path())?, before);
    // finish checks original object identity and exact four-cell native DACLs.
    let outcomes = restricted.finish("legacy-refused-before-impersonation")?;
    assert_eq!(std::fs::read_to_string(allowed.join("file"))?, "allowed");
    assert!(allowed.join("directory").is_dir());
    assert_eq!(
        outcomes,
        [
            DeleteRoute::Neither,
            DeleteRoute::TargetOnly,
            DeleteRoute::ParentOnly,
            DeleteRoute::Both
        ]
        .map(|route| DeleteOutcome {
            route,
            file_deleted: false,
            directory_deleted: false
        })
    );
    Ok(())
}

#[test]
fn workspace_token_refusal_leaves_existing_files_unchanged() -> Result<()> {
    use crate::token::create_workspace_write_token_with_caps_from;
    let fixture = tempfile::tempdir()?;
    let existing = fixture.path().join("existing.txt");
    std::fs::write(&existing, "original")?;
    let capability = LocalSid::from_string("S-1-5-21-171-272-373-474")?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    assert_unavailable(unsafe {
        create_workspace_write_token_with_caps_from(base.0, &[capability.as_ptr()]).map(OwnedToken)
    });
    assert_eq!(std::fs::read_to_string(&existing)?, "original");
    assert_eq!(std::fs::read_dir(fixture.path())?.count(), 1);
    Ok(())
}

#[test]
fn workspace_token_refuses_multiple_capabilities_before_native_access() -> Result<()> {
    use crate::token::create_workspace_write_token_with_caps_from;
    let first = LocalSid::from_string("S-1-5-21-101-202-303-404")?;
    let second = LocalSid::from_string("S-1-5-21-101-202-303-405")?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    assert_unavailable(unsafe {
        create_workspace_write_token_with_caps_from(base.0, &[first.as_ptr(), second.as_ptr()])
            .map(OwnedToken)
    });
    Ok(())
}

#[test]
fn workspace_token_refuses_empty_and_unrelated_capability_sets() -> Result<()> {
    use crate::token::create_workspace_write_token_with_caps_from;
    let other = LocalSid::from_string("S-1-5-21-111-222-333-444")?;
    let unrelated = [other.as_ptr()];
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    for capabilities in [&[][..], unrelated.as_slice()] {
        assert_unavailable(unsafe {
            create_workspace_write_token_with_caps_from(base.0, capabilities).map(OwnedToken)
        });
    }
    Ok(())
}

fn fixture_acl_snapshot(
    path: &std::path::Path,
    capability: &LocalSid,
) -> Result<Vec<(u8, u8, Option<u32>, bool)>> {
    use windows_sys::Win32::Security::ACCESS_ALLOWED_ACE;
    use windows_sys::Win32::Security::ACE_HEADER;
    use windows_sys::Win32::Security::ACL_SIZE_INFORMATION;
    use windows_sys::Win32::Security::AclSizeInformation;
    use windows_sys::Win32::Security::GetAce;
    use windows_sys::Win32::Security::GetAclInformation;

    // SAFETY: the fixture exists; the descriptor owns its ACL until it is freed
    // after the closure, including every early error path.
    unsafe {
        let (acl, descriptor) = fetch_dacl_handle(path)?;
        let result = (|| {
            anyhow::ensure!(!acl.is_null(), "fixture has a null DACL");
            let mut information: ACL_SIZE_INFORMATION = std::mem::zeroed();
            anyhow::ensure!(
                GetAclInformation(
                    acl,
                    (&raw mut information).cast(),
                    std::mem::size_of::<ACL_SIZE_INFORMATION>() as u32,
                    AclSizeInformation,
                ) != 0,
                "GetAclInformation failed: {}",
                GetLastError(),
            );
            let mut entries = Vec::new();
            for index in 0..information.AceCount {
                let mut ace = std::ptr::null_mut();
                anyhow::ensure!(
                    GetAce(acl, index, &mut ace) != 0,
                    "GetAce failed: {}",
                    GetLastError(),
                );
                let header = &*ace.cast::<ACE_HEADER>();
                let (mask, matching) = if matches!(header.AceType, 0 | 1) {
                    let ordinary = &*ace.cast::<ACCESS_ALLOWED_ACE>();
                    (
                        Some(ordinary.Mask),
                        EqualSid(
                            (&raw const ordinary.SidStart).cast_mut().cast(),
                            capability.as_ptr(),
                        ) != 0,
                    )
                } else {
                    (None, false)
                };
                entries.push((header.AceType, header.AceFlags, mask, matching));
            }
            Ok(entries)
        })();
        if !descriptor.is_null() {
            LocalFree(descriptor as HLOCAL);
        }
        result
    }
}

fn fixture_access_check(
    path: &std::path::Path,
    token: HANDLE,
    mut desired: u32,
) -> Result<(bool, u32, u32)> {
    use windows_sys::Win32::Security::AccessCheck;
    use windows_sys::Win32::Security::Authorization::GetNamedSecurityInfoW;
    use windows_sys::Win32::Security::DuplicateToken;
    use windows_sys::Win32::Security::GENERIC_MAPPING;
    use windows_sys::Win32::Security::GROUP_SECURITY_INFORMATION;
    use windows_sys::Win32::Security::MapGenericMask;
    use windows_sys::Win32::Security::OWNER_SECURITY_INFORMATION;
    use windows_sys::Win32::Security::PRIVILEGE_SET;
    use windows_sys::Win32::Security::SecurityImpersonation;
    use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;
    use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
    use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;

    // SAFETY: the fixture and input token remain live. The returned descriptor
    // owns its embedded owner/group/DACL until LocalFree after every result;
    // the duplicated impersonation token is independently closed by OwnedToken.
    unsafe {
        let mut descriptor = std::ptr::null_mut();
        let code = GetNamedSecurityInfoW(
            to_wide(path).as_ptr(),
            SE_FILE_OBJECT,
            OWNER_SECURITY_INFORMATION | GROUP_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            &mut descriptor,
        );
        let result = (|| {
            anyhow::ensure!(
                code == ERROR_SUCCESS,
                "GetNamedSecurityInfoW failed: {code}"
            );
            anyhow::ensure!(!descriptor.is_null(), "fixture has no security descriptor");
            let mut impersonation = 0;
            anyhow::ensure!(
                DuplicateToken(token, SecurityImpersonation, &mut impersonation) != 0,
                "DuplicateToken failed: {}",
                GetLastError(),
            );
            let impersonation = OwnedToken(impersonation);
            let mapping = GENERIC_MAPPING {
                GenericRead: FILE_GENERIC_READ,
                GenericWrite: FILE_GENERIC_WRITE,
                GenericExecute: FILE_GENERIC_EXECUTE,
                GenericAll: FILE_ALL_ACCESS,
            };
            MapGenericMask(&mut desired, &mapping);
            let mut privileges: PRIVILEGE_SET = std::mem::zeroed();
            let mut privilege_bytes = std::mem::size_of::<PRIVILEGE_SET>() as u32;
            let mut granted = 0;
            let mut allowed = 0;
            anyhow::ensure!(
                AccessCheck(
                    descriptor,
                    impersonation.0,
                    desired,
                    &mapping,
                    &mut privileges,
                    &mut privilege_bytes,
                    &mut granted,
                    &mut allowed,
                ) != 0,
                "AccessCheck failed: {} (privilege bytes {privilege_bytes})",
                GetLastError(),
            );
            Ok((allowed != 0, granted, privileges.PrivilegeCount))
        })();
        if !descriptor.is_null() {
            LocalFree(descriptor as HLOCAL);
        }
        result
    }
}

#[test]
fn partial_delete_deny_is_repaired_before_native_workspace_writes() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let capability = LocalSid::from_string("S-1-5-21-171-272-373-474")?;
    let everyone = LocalSid::from_string("S-1-1-0")?;
    // SAFETY: the existing fixture and validated SIDs remain live for both grants.
    unsafe {
        ensure_allow_mask_aces(fixture.path(), &[everyone.as_ptr()], FILE_ALL_ACCESS)?;
        ensure_allow_write_aces(fixture.path(), &[capability.as_ptr()])?;
    }
    let existing = fixture.path().join("existing.txt");
    let created = fixture.path().join("created.txt");
    std::fs::write(&existing, "original")?;
    let entry = EXPLICIT_ACCESS_W {
        grfAccessPermissions: DELETE,
        grfAccessMode: DENY_ACCESS,
        grfInheritance: OBJECT_INHERIT_ACE | CONTAINER_INHERIT_ACE,
        Trustee: TRUSTEE_W {
            pMultipleTrustee: std::ptr::null_mut(),
            MultipleTrusteeOperation: 0,
            TrusteeForm: TRUSTEE_IS_SID,
            TrusteeType: TRUSTEE_IS_UNKNOWN,
            ptstrName: capability.as_ptr().cast(),
        },
    };
    // SAFETY: the fixture exists and all SID/ACL allocations live through their
    // calls. Both returned allocations are freed after the named setter copies.
    let code = unsafe {
        let (dacl, descriptor) = fetch_dacl_handle(fixture.path())?;
        let mut partial_dacl = std::ptr::null_mut();
        let code = SetEntriesInAclW(
            /*ccountofexplicitentries*/ 1,
            &entry,
            dacl,
            &mut partial_dacl,
        );
        let code = if code == ERROR_SUCCESS {
            SetNamedSecurityInfoW(
                to_wide(fixture.path()).as_ptr() as *mut u16,
                SE_FILE_OBJECT,
                DACL_SECURITY_INFORMATION,
                std::ptr::null_mut(),
                std::ptr::null_mut(),
                partial_dacl,
                std::ptr::null_mut(),
            )
        } else {
            code
        };
        if !partial_dacl.is_null() {
            LocalFree(partial_dacl as HLOCAL);
        }
        LocalFree(descriptor as HLOCAL);
        code
    };
    anyhow::ensure!(code == ERROR_SUCCESS, "seed partial delete deny: {code}");
    // SAFETY: the base token stays owned until restricted-token creation completes.
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    // SAFETY: the owned base token and validated capability SID are live; the
    // resulting token is immediately owned and closed after both impersonations.
    let token = OwnedToken(unsafe {
        create_workspace_write_token_with_caps_and_read_sids_from(
            base.0,
            &[capability.as_ptr()],
            &[],
        )?
    });
    {
        // SAFETY: token remains owned throughout this impersonation scope.
        let _impersonation = unsafe { Impersonation::enter(token.0)? };
        std::fs::write(&existing, "before repair")
            .map_err(|error| anyhow!("pre-repair capability write failed: {error}"))?;
    }
    // The strict restricting-SID token checks reads as well as writes. Use the
    // mutation-only deny so DELETE/FILE_DELETE_CHILD and data writes are denied
    // without also denying READ_CONTROL/SYNCHRONIZE needed by the read control.
    let repaired = unsafe { ensure_filesystem_mutation_deny(fixture.path(), capability.as_ptr())? };
    // SAFETY: the same objects remain live. Check native directory and file
    // storage retains the constructor's complete mask and inheritance scope.
    let repeated_repairs = unsafe {
        (
            ensure_filesystem_mutation_deny(fixture.path(), capability.as_ptr())?,
            ensure_filesystem_mutation_deny(&existing, capability.as_ptr())?,
            ensure_filesystem_mutation_deny(&existing, capability.as_ptr())?,
        )
    };
    let (read, denied) = {
        // SAFETY: token remains owned throughout this impersonation scope.
        let _impersonation = unsafe { Impersonation::enter(token.0)? };
        let read = std::fs::read_to_string(&existing)
            .map_err(|error| anyhow!("post-repair capability read failed: {error}"))?;
        let denied = [
            std::fs::write(&existing, "after repair"),
            std::fs::write(&created, "created"),
        ]
        .map(|result| result.err().map(|error| error.kind()));
        (read, denied)
    };
    assert_eq!(
        (repaired, denied),
        (true, [Some(std::io::ErrorKind::PermissionDenied); 2]),
    );
    assert_eq!(
        repeated_repairs,
        (false, true, false),
        "actual directory ACL={:?}; actual file ACL={:?}",
        fixture_acl_snapshot(fixture.path(), &capability)?,
        fixture_acl_snapshot(&existing, &capability)?,
    );
    assert_eq!(read, "before repair");
    assert_eq!(
        (std::fs::read_to_string(&existing)?, created.exists()),
        ("before repair".to_owned(), false),
    );
    Ok(())
}

#[test]
fn workspace_capabilities_deny_writes_and_deletes_under_broad_identity_aces() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let base = OwnedToken(unsafe { get_current_token_for_restriction()? });
    let cap_a = LocalSid::from_string("S-1-5-21-101-202-303-404")?;
    let cap_b = LocalSid::from_string("S-1-5-21-111-222-333-444")?;
    let other_cap = LocalSid::from_string("S-1-5-21-121-232-343-454")?;
    let read_only = LocalSid::from_string("S-1-5-21-131-242-353-464")?;
    let mut logon = unsafe { get_logon_sid_bytes(base.0)? };
    let mut everyone = unsafe { world_sid()? };
    // Deliberately grant broad inherited DELETE and parent DELETE_CHILD inside
    // this owned fixture. Neither identity may substitute for a workspace cap.
    unsafe {
        ensure_allow_mask_aces(
            fixture.path(),
            &[logon.as_mut_ptr().cast(), everyone.as_mut_ptr().cast()],
            FILE_ALL_ACCESS,
        )?;
    }
    let allowed = [
        fixture.path().join("workspace"),
        fixture.path().join("temp"),
    ];
    for (path, cap) in allowed.iter().zip([&cap_a, &cap_b]) {
        std::fs::create_dir(path)?;
        unsafe {
            ensure_allow_write_aces(path, &[cap.as_ptr()])?;
        }
        std::fs::write(path.join("delete.txt"), "inside")?;
        std::fs::create_dir(path.join("delete-dir"))?;
    }
    let outside = fixture.path().join("outside");
    std::fs::create_dir(&outside)?;
    // A stale capability for another root must not authorize this token either.
    unsafe {
        ensure_allow_write_aces(&outside, &[other_cap.as_ptr()])?;
        ensure_allow_mask_aces_with_inheritance(
            &outside,
            &[read_only.as_ptr()],
            FILE_GENERIC_READ | FILE_GENERIC_EXECUTE,
            CONTAINER_INHERIT_ACE | OBJECT_INHERIT_ACE,
        )?;
    }
    std::fs::write(outside.join("keep.txt"), "outside")?;
    std::fs::create_dir(outside.join("keep-dir"))?;
    let token = OwnedToken(unsafe {
        create_workspace_write_token_with_caps_and_read_sids_from(
            base.0,
            &[cap_a.as_ptr(), cap_b.as_ptr()],
            &[read_only.as_ptr()],
        )?
    });
    let outside_acl = (
        fixture_acl_snapshot(&outside, &cap_a)?,
        fixture_acl_snapshot(&outside.join("keep.txt"), &cap_a)?,
        fixture_acl_snapshot(&outside.join("keep-dir"), &cap_a)?,
    );
    // SAFETY: token and every SID buffer remain owned throughout these native
    // observations, before any impersonation or deletion can alter the fixture.
    let restricting_sids = unsafe {
        (
            token_has_restricting_sid(token.0, cap_a.as_ptr())?,
            token_has_restricting_sid(token.0, cap_b.as_ptr())?,
            token_has_restricting_sid(token.0, read_only.as_ptr())?,
            token_has_restricting_sid(token.0, logon.as_mut_ptr().cast())?,
            token_has_restricting_sid(token.0, everyone.as_mut_ptr().cast())?,
        )
    };
    // Read each descriptor before the original destructive attempts. Include
    // known read/write and authorized-root controls; do not turn an API error
    // into an apparent denial or short-circuit the real deletion assertions.
    let access_checks = [
        ("outside file DELETE", outside.join("keep.txt"), DELETE),
        ("outside directory DELETE", outside.join("keep-dir"), DELETE),
        (
            "outside parent FILE_DELETE_CHILD",
            outside.clone(),
            windows_sys::Win32::Storage::FileSystem::FILE_DELETE_CHILD,
        ),
        (
            "outside file FILE_WRITE_DATA",
            outside.join("keep.txt"),
            windows_sys::Win32::Storage::FileSystem::FILE_WRITE_DATA,
        ),
        (
            "outside file FILE_READ_DATA",
            outside.join("keep.txt"),
            windows_sys::Win32::Storage::FileSystem::FILE_READ_DATA,
        ),
        (
            "authorized file DELETE",
            allowed[0].join("delete.txt"),
            DELETE,
        ),
    ]
    .map(|(label, path, desired)| {
        (
            label,
            desired,
            fixture_access_check(&path, token.0, desired).map_err(|error| error.to_string()),
        )
    });
    let (outside_read, refused) = {
        let _impersonation = unsafe { Impersonation::enter(token.0)? };
        for path in &allowed {
            std::fs::write(path.join("created.txt"), "allowed")?;
            std::fs::remove_file(path.join("delete.txt"))?;
            std::fs::remove_dir(path.join("delete-dir"))?;
        }
        let outside_read = std::fs::read_to_string(outside.join("keep.txt"))?;
        let refused = [
            std::fs::write(outside.join("keep.txt"), "overwritten"),
            std::fs::write(outside.join("created.txt"), "outside"),
            std::fs::remove_file(outside.join("keep.txt")),
            std::fs::remove_dir(outside.join("keep-dir")),
        ]
        .map(|result| result.err().map(|error| error.kind()));
        (outside_read, refused)
    };
    // Compare two private, explicitly constructed controls on their own
    // fixtures after the original operations have reverted impersonation.
    // Keep the current full-restriction/read-SID token and all assertions intact.
    token_mode_probe::trace_full_restriction_comparison(&base, [&cap_a, &cap_b], &other_cap);
    assert_eq!(
        refused,
        [Some(std::io::ErrorKind::PermissionDenied); 4],
        "restricting (cap_a, cap_b, logon, everyone)={restricting_sids:?}; \
         actual outside (parent, file, directory) ACL={outside_acl:?}; \
         per-descriptor AccessCheck (label, desired, result(allowed, granted, privileges))={access_checks:?}",
    );
    assert_eq!(outside_read, "outside");
    assert_eq!(
        (
            std::fs::read_to_string(outside.join("keep.txt"))?,
            outside.join("created.txt").exists(),
            outside.join("keep-dir").is_dir()
        ),
        ("outside".to_owned(), false, true)
    );
    for path in &allowed {
        assert_eq!(
            (
                std::fs::read_to_string(path.join("created.txt"))?,
                path.join("delete.txt").exists(),
                path.join("delete-dir").exists()
            ),
            ("allowed".to_owned(), false, false)
        );
    }
    Ok(())
}

#[test]
fn elevated_token_preserves_original_restricting_sid_cohort() -> Result<()> {
    let capability_sid = LocalSid::from_string("S-1-5-21-10-20-30-40")?;
    let network_proxy_sid = LocalSid::from_string("S-1-5-21-50-60-70-80")?;
    let everyone = LocalSid::from_string("S-1-1-0")?;
    let base_token = OwnedToken(unsafe { get_current_token_for_restriction()? });
    let mut user = unsafe { get_user_sid_bytes(base_token.0)? };
    let mut logon = unsafe { get_logon_sid_bytes(base_token.0)? };
    let restricted_token = OwnedToken(unsafe {
        create_token_with_caps_user_and_additional_restrictions_from(
            base_token.0,
            &[capability_sid.as_ptr()],
            &[network_proxy_sid.as_ptr()],
        )?
    });

    let has_network_proxy_sid =
        unsafe { token_has_restricting_sid(restricted_token.0, network_proxy_sid.as_ptr()) };

    assert!(has_network_proxy_sid?);
    assert!(unsafe { token_has_restricting_sid(restricted_token.0, capability_sid.as_ptr())? });
    assert!(unsafe { token_has_restricting_sid(restricted_token.0, user.as_mut_ptr().cast())? });
    assert!(!unsafe { token_has_restricting_sid(restricted_token.0, logon.as_mut_ptr().cast())? });
    assert!(!unsafe { token_has_restricting_sid(restricted_token.0, everyone.as_ptr())? });
    Ok(())
}

#[path = "token_full_restriction_mechanism_tests.rs"]
mod full_restriction;

#[path = "token_full_restriction_candidate_tests.rs"]
mod full_restriction_candidate;

#[path = "token_prepared_filesystem_mechanism_tests.rs"]
mod prepared_filesystem_tests;

#[path = "token_read_authority_tests.rs"]
mod read_authority_probe;
