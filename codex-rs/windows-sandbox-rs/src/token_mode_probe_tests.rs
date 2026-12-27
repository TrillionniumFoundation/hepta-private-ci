//! Owned-fixture comparison of two explicitly constructed diagnostic tokens.
//! Both use the same original base, two capability SIDs, default DACL and
//! traversal privilege. Only WRITE_RESTRICTED differs. Neither control is the
//! current full-restriction/read-SID fixture or an admitted production token.
//! These observations do not replace the original assertions or sandbox policy.

use super::Impersonation;
use super::OwnedToken;
use super::token_has_restricting_sid;
use crate::acl::ensure_allow_mask_aces;
use crate::acl::ensure_allow_write_aces;
use crate::acl::fetch_dacl_handle;
use crate::token::DISABLE_MAX_PRIVILEGE;
use crate::token::LUA_TOKEN;
use crate::token::LocalSid;
use crate::token::RestrictingIdentity;
use crate::token::WRITE_RESTRICTED;
use crate::token::create_token_with_caps_and_explicit_flags_from;
use crate::token::get_logon_sid_bytes;
use crate::token::world_sid;
use crate::winutil::to_wide;
use anyhow::Result;
use anyhow::anyhow;
use serde::Serialize;
use std::path::Path;
use windows_sys::Win32::Foundation::ERROR_INSUFFICIENT_BUFFER;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::HLOCAL;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::AccessCheck;
use windows_sys::Win32::Security::Authorization::ConvertSecurityDescriptorToStringSecurityDescriptorW;
use windows_sys::Win32::Security::Authorization::GetNamedSecurityInfoW;
use windows_sys::Win32::Security::Authorization::SDDL_REVISION_1;
use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Security::DuplicateToken;
use windows_sys::Win32::Security::GENERIC_MAPPING;
use windows_sys::Win32::Security::GROUP_SECURITY_INFORMATION;
use windows_sys::Win32::Security::GetTokenInformation;
use windows_sys::Win32::Security::OWNER_SECURITY_INFORMATION;
use windows_sys::Win32::Security::PRIVILEGE_SET;
use windows_sys::Win32::Security::SecurityImpersonation;
use windows_sys::Win32::Security::TokenImpersonationLevel;
use windows_sys::Win32::Storage::FileSystem::DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;
use windows_sys::Win32::Storage::FileSystem::FILE_DELETE_CHILD;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;

fn operation<T: Serialize>(name: &str, result: std::io::Result<T>) -> serde_json::Value {
    match result {
        Ok(value) => serde_json::json!({
            "name": name,
            "success": true,
            "value": value,
            "error": null,
        }),
        Err(error) => serde_json::json!({
            "name": name,
            "success": false,
            "value": null,
            "error": {
                "kind": format!("{:?}", error.kind()),
                "raw_os_error": error.raw_os_error(),
                "message": error.to_string(),
            },
        }),
    }
}

fn observe_root(path: &Path) -> [serde_json::Value; 5] {
    [
        operation("read_existing", std::fs::read(path.join("existing.txt"))),
        operation(
            "write_existing",
            std::fs::write(path.join("existing.txt"), "overwritten"),
        ),
        operation(
            "create",
            std::fs::write(path.join("created.txt"), "created"),
        ),
        operation("remove_file", std::fs::remove_file(path.join("delete.txt"))),
        operation(
            "remove_directory",
            std::fs::remove_dir(path.join("delete-dir")),
        ),
    ]
}

pub(super) fn trace_full_restriction_comparison(
    base: &OwnedToken,
    capabilities: [&LocalSid; 2],
    outside_capability: &LocalSid,
) {
    // Both controls are rebuilt from the same original base. Do not accept the
    // current parent fixture's token here: it has an additional read SID and no
    // WRITE_RESTRICTED flag, so labeling it as the historical mode is incorrect.
    // The existing private constructor copies the same default DACL and enables
    // the same traversal privilege for each explicit flags value. No public
    // admission guard or production token-construction path is changed.
    let capability_sids = capabilities.map(LocalSid::as_ptr);
    for (mode, flags) in [
        (
            "diagnostic_write_restricted_capabilities_only",
            DISABLE_MAX_PRIVILEGE | LUA_TOKEN | WRITE_RESTRICTED,
        ),
        (
            "diagnostic_full_restriction_capabilities_only",
            DISABLE_MAX_PRIVILEGE | LUA_TOKEN,
        ),
    ] {
        // SAFETY: the original base and both validated SID buffers remain owned
        // throughout construction; success is immediately RAII-owned. Failure
        // cleanup is performed by the existing private constructor.
        let token = match unsafe {
            create_token_with_caps_and_explicit_flags_from(
                base.0,
                &capability_sids,
                &[],
                RestrictingIdentity::Exclude,
                flags,
            )
        } {
            Ok(raw) => OwnedToken(raw),
            Err(error) => {
                eprintln!("TOKEN_MODE probe token unavailable {mode}: {error:#}");
                continue;
            }
        };
        let fixture = match tempfile::tempdir() {
            Ok(fixture) => fixture,
            Err(error) => {
                eprintln!("TOKEN_MODE probe fixture unavailable {mode}: {error}");
                continue;
            }
        };
        let observed = (|| -> Result<serde_json::Value> {
            let mut logon = unsafe { get_logon_sid_bytes(base.0)? };
            let mut everyone = unsafe { world_sid()? };
            // SAFETY: this is a newly owned tempdir. No outside/user directory
            // ACL is changed, and all SID allocations outlive each call.
            unsafe {
                ensure_allow_mask_aces(
                    fixture.path(),
                    &[logon.as_mut_ptr().cast(), everyone.as_mut_ptr().cast()],
                    FILE_ALL_ACCESS,
                )?;
            }
            let roots = [
                (
                    "allowed_a",
                    fixture.path().join("workspace"),
                    capabilities[0],
                ),
                ("allowed_b", fixture.path().join("temp"), capabilities[1]),
                (
                    "outside",
                    fixture.path().join("outside"),
                    outside_capability,
                ),
            ];
            for (_, path, capability) in &roots {
                std::fs::create_dir(path)?;
                // SAFETY: only owned fixture directories receive grants.
                unsafe { ensure_allow_write_aces(path, &[capability.as_ptr()])? };
                std::fs::write(path.join("existing.txt"), "original")?;
                std::fs::write(path.join("delete.txt"), "delete fixture")?;
                std::fs::create_dir(path.join("delete-dir"))?;
            }
            for (name, path, _) in &roots {
                trace_fixture_dacl(&format!("TOKEN_MODE probe {mode} {name}"), path);
                trace_fixture_dacl(
                    &format!("TOKEN_MODE probe {mode} {name} existing"),
                    &path.join("existing.txt"),
                );
            }
            let mut raw_duplicate = 0;
            // SAFETY: token remains owned for duplication and observation. The
            // duplicate is used only for AccessCheck, not for filesystem I/O.
            let duplicate =
                if unsafe { DuplicateToken(token.0, SecurityImpersonation, &mut raw_duplicate) }
                    == 0
                {
                    Err(anyhow!("diagnostic DuplicateToken failed: {}", unsafe {
                        GetLastError()
                    }))
                } else {
                    Ok(OwnedToken(raw_duplicate))
                };
            let duplicate_level =
                duplicate
                    .as_ref()
                    .map_err(|error| error.to_string())
                    .map(|duplicate| {
                        let mut level = 0;
                        let mut returned = 0;
                        // SAFETY: the owned duplicate and bounded output buffers
                        // remain live throughout this information query.
                        let ok = unsafe {
                            GetTokenInformation(
                                duplicate.0,
                                TokenImpersonationLevel,
                                (&mut level as *mut i32).cast(),
                                std::mem::size_of::<i32>() as u32,
                                &mut returned,
                            )
                        };
                        let error = if ok == 0 {
                            Some(unsafe { GetLastError() })
                        } else {
                            None
                        };
                        serde_json::json!({
                            "api_success": ok != 0,
                            "api_error": error,
                            "actual_level": (ok != 0).then_some(level),
                            "returned_bytes": returned,
                        })
                    });
            let identities = [
                ("capability_a", capabilities[0].as_ptr()),
                ("capability_b", capabilities[1].as_ptr()),
                ("outside_capability", outside_capability.as_ptr()),
                ("logon", logon.as_mut_ptr().cast()),
                ("everyone", everyone.as_mut_ptr().cast()),
            ]
            .map(|(name, sid)| {
                serde_json::json!({
                    "name": name,
                    // SAFETY: all handles and SID buffers remain live.
                    "token_restricting_sid": unsafe {
                        token_has_restricting_sid(token.0, sid)
                    }.map_err(|error| error.to_string()),
                    "duplicate_restricting_sid": duplicate.as_ref().map_err(|error| error.to_string())
                        .and_then(|duplicate| unsafe {
                            token_has_restricting_sid(duplicate.0, sid)
                        }.map_err(|error| error.to_string())),
                })
            });
            let outside = &roots[2].1;
            let access_checks = [
                (
                    "outside_parent_delete_child",
                    outside.clone(),
                    FILE_DELETE_CHILD,
                ),
                (
                    "outside_read",
                    outside.join("existing.txt"),
                    FILE_GENERIC_READ,
                ),
                ("outside_file_delete", outside.join("delete.txt"), DELETE),
                (
                    "outside_directory_delete",
                    outside.join("delete-dir"),
                    DELETE,
                ),
            ]
            .map(|(name, path, requested)| {
                serde_json::json!({
                    "name": name,
                    "result": duplicate.as_ref().map_err(|error| error.to_string())
                        .and_then(|duplicate| fixture_access_check(&path, duplicate, requested)
                            .map_err(|error| error.to_string())),
                })
            });
            let operations = {
                // SAFETY: each token stays live throughout its own observation.
                // This scope always reverts before owned-fixture cleanup.
                let _impersonation = unsafe { Impersonation::enter(token.0)? };
                roots.iter().map(|(name, path, _)| {
                    serde_json::json!({"root": name, "operations": observe_root(path)})
                }).collect::<Vec<_>>()
            };
            let after = roots
                .iter()
                .map(|(name, path, _)| {
                    serde_json::json!({
                        "root": name,
                        "observations": [
                            operation("existing_bytes", std::fs::read(path.join("existing.txt"))),
                            operation("created_exists", path.join("created.txt").try_exists()),
                            operation("delete_file_exists", path.join("delete.txt").try_exists()),
                            operation("delete_directory_exists", path.join("delete-dir").try_exists()),
                        ],
                    })
                })
                .collect::<Vec<_>>();
            Ok(serde_json::json!({
                "constructor_flags": flags,
                "constructor_flags_source": "explicit_private_constructor_argument",
                "read_authority_policy": "no_read_sid_for_either_control",
                "production_qualification": "not_claimed",
                "restricting_identity_policy": "capabilities_only",
                "requested_access_check_impersonation_level": SecurityImpersonation,
                "duplicate_level": duplicate_level,
                "identities": identities,
                "access_checks": access_checks,
                "operations": operations,
                "unrestricted_observations_after_revert": after,
            }))
        })();
        // Cleanup is attempted and recorded even when setup or observation fails.
        // Neither an observation error nor a counterexample changes test outcome.
        let cleanup = fixture.close().map_err(|error| error.to_string());
        eprintln!(
            "TOKEN_MODE probe result {}",
            serde_json::json!({
                "mode": mode,
                "observation": observed.map_err(|error| format!("{error:#}")),
                "cleanup": cleanup,
            })
        );
    }
}

// Retain the historical SDDL and exact-duplicate AccessCheck observation schema.
// These helpers are private to the diagnostic module; the current parent helper
// keeps its HANDLE API and all existing assertion semantics.
fn trace_fixture_dacl(label: &str, path: &std::path::Path) {
    let snapshot = (|| -> Result<String> {
        // Query only the owned fixture. Keep the native DACL's order, masks and
        // inheritance flags so failures distinguish storage normalization from an
        // ineffective deny. This helper never changes an ACL or impersonates.
        // SAFETY: the descriptor owns its DACL until the conversion has copied it.
        let (_, descriptor) = unsafe { fetch_dacl_handle(path)? };
        let mut encoded = std::ptr::null_mut();
        let mut encoded_len = 0;
        // SAFETY: the descriptor and output pointers stay live for conversion. Each
        // returned allocation is freed exactly once, including the failure path.
        let (ok, error) = unsafe {
            let ok = ConvertSecurityDescriptorToStringSecurityDescriptorW(
                descriptor,
                SDDL_REVISION_1,
                DACL_SECURITY_INFORMATION,
                &mut encoded,
                &mut encoded_len,
            );
            let error = if ok == 0 { GetLastError() } else { 0 };
            LocalFree(descriptor as HLOCAL);
            (ok, error)
        };
        if ok == 0 || encoded.is_null() || encoded_len == 0 {
            if !encoded.is_null() {
                // SAFETY: encoded is the conversion's still-owned allocation.
                unsafe { LocalFree(encoded as HLOCAL) };
            }
            return Err(anyhow!("fixture DACL conversion failed ({label}): {error}"));
        }
        // SAFETY: Windows returned the allocation's UTF-16 capacity. Read only
        // through the first NUL, within that bound, and copy before freeing it.
        let sddl = unsafe {
            let mut len = 0;
            while len < encoded_len as usize && *encoded.add(len) != 0 {
                len += 1;
            }
            if len == encoded_len as usize {
                LocalFree(encoded as HLOCAL);
                return Err(anyhow!("fixture DACL string has no terminator ({label})"));
            }
            let units = std::slice::from_raw_parts(encoded, len);
            let value = String::from_utf16_lossy(units);
            LocalFree(encoded as HLOCAL);
            value
        };
        Ok(sddl)
    })();
    match snapshot {
        Ok(sddl) => eprintln!(
            "fixture DACL {label}: path={} directory={} sddl={sddl}",
            path.display(),
            path.is_dir()
        ),
        Err(error) => eprintln!("fixture DACL {label}: unavailable: {error:#}"),
    }
}

fn fixture_access_check(
    path: &std::path::Path,
    token: &OwnedToken,
    requested_access: u32,
) -> Result<serde_json::Value> {
    let mut descriptor = std::ptr::null_mut();
    // SAFETY: the fixture path exists. AccessCheck requires owner and group in
    // addition to the DACL; the descriptor is freed after the final native call.
    let code = unsafe {
        GetNamedSecurityInfoW(
            to_wide(path).as_ptr(),
            SE_FILE_OBJECT,
            OWNER_SECURITY_INFORMATION | GROUP_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            &mut descriptor,
        )
    };
    if code != ERROR_SUCCESS {
        if !descriptor.is_null() {
            unsafe { LocalFree(descriptor as HLOCAL) };
        }
        return Err(anyhow!("diagnostic GetNamedSecurityInfoW: {code}"));
    }
    let mapping = GENERIC_MAPPING {
        GenericRead: FILE_GENERIC_READ,
        GenericWrite: FILE_GENERIC_WRITE,
        GenericExecute: FILE_GENERIC_EXECUTE,
        GenericAll: FILE_ALL_ACCESS,
    };
    let mut privileges =
        vec![0_u64; std::mem::size_of::<PRIVILEGE_SET>().div_ceil(std::mem::size_of::<u64>())];
    let mut granted_access = 0;
    let mut access_status = 0;
    let mut api_success = 0;
    let mut error = 0;
    let mut privilege_bytes = (privileges.len() * std::mem::size_of::<u64>()) as u32;
    let mut attempts = Vec::new();
    for attempt in 0..2 {
        let provided_bytes = privilege_bytes;
        // SAFETY: descriptor and impersonation token are live, requested rights
        // are already specific, and the u64 buffer is suitably aligned and sized.
        api_success = unsafe {
            AccessCheck(
                descriptor,
                token.0,
                requested_access,
                &mapping,
                privileges.as_mut_ptr().cast(),
                &mut privilege_bytes,
                &mut granted_access,
                &mut access_status,
            )
        };
        error = if api_success == 0 || access_status == 0 {
            unsafe { GetLastError() }
        } else {
            0
        };
        attempts.push(serde_json::json!({
            "api_success": api_success != 0,
            "error": error,
            "provided_privilege_bytes": provided_bytes,
            "returned_privilege_bytes": privilege_bytes,
            "access_status": (api_success != 0).then_some(access_status != 0),
            "granted_access": (api_success != 0).then_some(granted_access),
        }));
        if api_success == 0 && error == ERROR_INSUFFICIENT_BUFFER && attempt == 0 {
            privileges.resize(
                (privilege_bytes as usize).div_ceil(std::mem::size_of::<u64>()),
                /*value*/ 0,
            );
        } else {
            break;
        }
    }
    // SAFETY: no remaining reference uses the allocated descriptor.
    unsafe { LocalFree(descriptor as HLOCAL) };
    Ok(serde_json::json!({
        "requested_access": requested_access,
        "generic_mapping": {
            "read": mapping.GenericRead,
            "write": mapping.GenericWrite,
            "execute": mapping.GenericExecute,
            "all": mapping.GenericAll,
        },
        "api_success": api_success != 0,
        "api_error": (api_success == 0).then_some(error),
        "access_status": (api_success != 0).then_some(access_status != 0),
        "granted_access": (api_success != 0).then_some(granted_access),
        "access_denial_error": (api_success != 0 && access_status == 0).then_some(error),
        "privilege_set_bytes": privilege_bytes,
        "attempts": attempts,
    }))
}
