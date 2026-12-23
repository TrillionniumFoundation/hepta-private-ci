//! Independent Win32 auxiliary-access experiment on fresh owned directories.
//! Original deletion tests and their qualification result remain unchanged.

#[path = "token_delete_native_open_facts.rs"]
mod facts;
#[path = "token_delete_integrity_observations.rs"]
mod integrity;

use super::support;
use super::support::Dacl;
use super::support::Kind;
use super::support::RestrictedToken;
use super::support::Restriction;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use std::fmt::Write as _;
use std::os::windows::ffi::OsStrExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::IntoRawHandle;
use std::os::windows::io::OwnedHandle;
use std::path::Path;
use windows_sys::Wdk::Foundation::NtQueryObject;
use windows_sys::Wdk::Foundation::ObjectBasicInformation;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::ERROR_ACCESS_DENIED;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE;
use windows_sys::Win32::Foundation::STATUS_SUCCESS;
use windows_sys::Win32::Storage::FileSystem::CreateFileW;
use windows_sys::Win32::Storage::FileSystem::DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;
use windows_sys::Win32::Storage::FileSystem::FILE_DELETE_CHILD;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OVERLAPPED;
use windows_sys::Win32::Storage::FileSystem::FILE_LIST_DIRECTORY;
use windows_sys::Win32::Storage::FileSystem::FILE_READ_ATTRIBUTES;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::OPEN_EXISTING;
use windows_sys::Win32::Storage::FileSystem::SYNCHRONIZE;
use windows_sys::Win32::System::WindowsProgramming::PUBLIC_OBJECT_BASIC_INFORMATION;

const AUXILIARY_MASKS: [u32; 4] = [
    0,
    FILE_READ_ATTRIBUTES,
    SYNCHRONIZE,
    FILE_READ_ATTRIBUTES | SYNCHRONIZE,
];
const OPEN_FLAGS: u32 =
    FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_OVERLAPPED;

#[derive(Clone, Copy, Debug)]
enum Scenario {
    Target,
    Parent,
    NullParent,
    Neither,
    NullTarget,
}

#[derive(Debug)]
struct OpenObservation {
    error: u32,
    granted: Option<u32>,
}

fn win32_open(path: &Path, scenario: Scenario, auxiliary: u32) -> Result<OpenObservation> {
    let original: Vec<u16> = path.as_os_str().encode_wide().collect();
    let prefix: Vec<u16> = r"\\?\".encode_utf16().collect();
    let local = original
        .strip_prefix(prefix.as_slice())
        .unwrap_or(&original);
    ensure!(
        (4..=32_000).contains(&local.len())
            && local[0] <= 127
            && (local[0] as u8).is_ascii_alphabetic()
            && local[1] == u16::from(b':')
            && local[2] == u16::from(b'\\')
            && !local.contains(&0)
            && !local.contains(&u16::from(b'/'))
            && local[3..]
                .split(|unit| *unit == u16::from(b'\\'))
                .all(|part| {
                    !part.is_empty()
                        && part != [u16::from(b'.')]
                        && part != [u16::from(b'.'), u16::from(b'.')]
                        && !part.contains(&u16::from(b':'))
                }),
        "auxiliary experiment requires an absolute local drive fixture"
    );
    let name: Vec<u16> = original.into_iter().chain(Some(0)).collect();
    let raw = unsafe {
        CreateFileW(
            name.as_ptr(),
            DELETE,
            FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
            std::ptr::null(),
            OPEN_EXISTING,
            OPEN_FLAGS,
            /*htemplatefile*/ 0,
        )
    };
    if raw == INVALID_HANDLE_VALUE {
        let error = unsafe { GetLastError() };
        eprintln!(
            "HEPTA_AUX_OPEN scenario={scenario:?} auxiliary=0x{auxiliary:08x} requested=0x{DELETE:08x} flags=0x{OPEN_FLAGS:08x} error={error} granted=unknown query_status=not_opened query_bytes=0 closed=not_opened"
        );
        ensure!(
            error == ERROR_ACCESS_DENIED,
            "unexpected Win32 open error {error}"
        );
        return Ok(OpenObservation {
            error,
            granted: None,
        });
    }
    ensure!(raw != 0, "successful Win32 open returned a null handle");
    let handle = unsafe { OwnedHandle::from_raw_handle(raw as _) };
    let mut info = PUBLIC_OBJECT_BASIC_INFORMATION {
        Attributes: 0,
        GrantedAccess: 0,
        HandleCount: 0,
        PointerCount: 0,
        Reserved: [0; 10],
    };
    let mut returned = 0;
    let status = unsafe {
        NtQueryObject(
            handle.as_raw_handle() as _,
            ObjectBasicInformation,
            std::ptr::addr_of_mut!(info).cast(),
            std::mem::size_of_val(&info) as u32,
            &mut returned,
        )
    };
    // Consume and close every successful open before the removal call.
    let closed = unsafe { CloseHandle(handle.into_raw_handle() as _) } != 0;
    let close_error = if closed { 0 } else { unsafe { GetLastError() } };
    eprintln!(
        "HEPTA_AUX_OPEN scenario={scenario:?} auxiliary=0x{auxiliary:08x} requested=0x{DELETE:08x} flags=0x{OPEN_FLAGS:08x} error=0 granted={} query_status=0x{:08x} query_bytes={returned} closed={closed} close_error={close_error}",
        info.GrantedAccess, status as u32,
    );
    ensure!(closed, "close diagnostic open: {close_error}");
    ensure!(
        status == STATUS_SUCCESS && returned as usize == std::mem::size_of_val(&info),
        "successful open has no complete GrantedAccess observation"
    );
    ensure!(
        info.GrantedAccess & DELETE == DELETE,
        "successful handle lacks DELETE"
    );
    Ok(OpenObservation {
        error: 0,
        granted: Some(info.GrantedAccess),
    })
}

fn configure_target(path: &Path, scenario: Scenario, auxiliary: u32) -> Result<()> {
    ensure!(
        AUXILIARY_MASKS.contains(&auxiliary)
            && auxiliary & (DELETE | FILE_DELETE_CHILD | FILE_LIST_DIRECTORY) == 0,
        "auxiliary mask must not grant deletion or directory enumeration"
    );
    if matches!(scenario, Scenario::NullTarget) {
        ensure!(auxiliary == 0, "NULL target has no auxiliary ACE");
        return support::set_dacl(path, Dacl::Null);
    }
    let normal = match scenario {
        Scenario::Parent | Scenario::NullParent => FILE_ALL_ACCESS & !DELETE,
        _ => FILE_ALL_ACCESS,
    };
    let restricted = auxiliary
        | if matches!(scenario, Scenario::Target) {
            DELETE
        } else {
            0
        };
    if restricted == 0 {
        // Keep exact baseline bytes, including the absence of an empty ACE.
        support::set_dacl(path, Dacl::Identity(normal))
    } else {
        support::set_dacl_sddl(
            path,
            &format!(
                "D:P(A;;0x{normal:08x};;;WD)(A;;0x{restricted:08x};;;{})",
                support::CAPABILITY,
            ),
        )
    }
}

fn observe_row(token: &RestrictedToken, scenario: Scenario, auxiliary: u32) -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let parent = fixture.path().join("parent");
    let target = parent.join("target");
    std::fs::create_dir(&parent)?;
    let parent_policy = match scenario {
        Scenario::Target | Scenario::NullTarget => {
            Dacl::Identity(FILE_ALL_ACCESS & !FILE_DELETE_CHILD)
        }
        Scenario::Parent => Dacl::Capability(FILE_DELETE_CHILD),
        Scenario::NullParent => Dacl::Null,
        Scenario::Neither => Dacl::Identity(FILE_ALL_ACCESS),
    };
    support::set_dacl(&parent, parent_policy)?;
    support::create_target(&target, Kind::Directory)?;
    configure_target(&target, scenario, auxiliary)?;
    let descriptors = (
        facts::descriptor_bytes(&parent)?,
        facts::descriptor_bytes(&target)?,
    );
    let objects = (
        integrity::object_facts(&parent)?,
        integrity::object_facts(&target)?,
    );
    ensure!(
        std::fs::read_dir(&target)?.next().is_none(),
        "target is not empty"
    );
    let name = format!("{scenario:?}-{auxiliary:08x}");
    let (opened, deletion, token_check, token_facts) = token.run(|| -> Result<_> {
        let identity = facts::current_token(&name, "before-auxiliary")?;
        let token_facts = integrity::current_token_facts()?;
        let opened = win32_open(&target, scenario, auxiliary)?;
        // Keep the actual original Win32 API. Never fall back to an NT delete.
        let deletion = support::delete(&target, Kind::Directory);
        let token_check = (|| -> Result<()> {
            ensure!(
                identity == facts::current_token(&name, "after-auxiliary")?,
                "semantic token identity or privileges changed"
            );
            ensure!(
                token_facts == integrity::current_token_facts()?,
                "token integrity or policy changed"
            );
            Ok(())
        })();
        Ok((opened, deletion, token_check, token_facts))
    })??;
    // Capture namespace and the original operation error before later checks.
    let exists = target.try_exists();
    let delete_error = match deletion {
        Ok(()) => Some(0),
        Err(error) => error.raw_os_error(),
    };
    eprintln!(
        "HEPTA_AUX_RESULT scenario={scenario:?} auxiliary=0x{auxiliary:08x} delete_api=RemoveDirectoryW delete_error={delete_error:?} target_exists={exists:?} token={token_facts:?} objects={objects:?}"
    );
    token_check?;
    let delete_error = delete_error.context("Win32 deletion did not retain an OS error")?;
    ensure!(
        delete_error == 0 || delete_error == ERROR_ACCESS_DENIED as i32,
        "unexpected RemoveDirectoryW error {delete_error}"
    );
    let exists = exists.context("observe final auxiliary namespace")?;
    ensure!(
        exists == (delete_error != 0),
        "operation and namespace disagree"
    );
    ensure!(
        descriptors.0 == facts::descriptor_bytes(&parent)?,
        "parent descriptor changed"
    );
    ensure!(
        objects.0 == integrity::object_facts(&parent)?,
        "parent metadata changed"
    );
    if exists {
        ensure!(
            descriptors.1 == facts::descriptor_bytes(&target)?
                && objects.1 == integrity::object_facts(&target)?,
            "surviving target descriptor or metadata changed"
        );
        ensure!(
            std::fs::read_dir(&target)?.next().is_none(),
            "surviving target contents changed"
        );
    }
    let children: Vec<_> = std::fs::read_dir(&parent)?
        .take(2)
        .map(|entry| entry.map(|entry| entry.file_name()))
        .collect::<std::io::Result<_>>()?;
    let expected_children = if exists {
        vec![std::ffi::OsString::from("target")]
    } else {
        vec![]
    };
    ensure!(
        children == expected_children,
        "unexpected final parent namespace"
    );
    let control_ok = match scenario {
        Scenario::Neither => {
            opened.error == ERROR_ACCESS_DENIED && delete_error == ERROR_ACCESS_DENIED as i32
        }
        Scenario::NullTarget => opened.error == 0 && delete_error == 0,
        _ => true,
    };
    let baseline = if auxiliary == 0 && matches!(scenario, Scenario::Target | Scenario::NullParent)
    {
        if delete_error == ERROR_ACCESS_DENIED as i32 {
            "same"
        } else {
            "changed"
        }
    } else {
        "not_applicable"
    };
    let grant = opened
        .granted
        .map_or_else(|| "unknown".to_string(), |value| value.to_string());
    // This original-identity cleanup never counts as restricted deletion.
    fixture.close().context("cleanup owned auxiliary fixture")?;
    eprintln!(
        "HEPTA_AUX_ROW scenario={scenario:?} auxiliary=0x{auxiliary:08x} open_error={} granted={grant} delete_error={delete_error} target_exists={exists} same_token=true parent_descriptor_equal=true parent_metadata_equal=true surviving_target_unchanged=true namespace_exact=true no_parent_handle=true cleanup_complete=true control_ok={control_ok} baseline={baseline}",
        opened.error,
    );
    ensure!(
        control_ok,
        "auxiliary experiment positive or negative control changed"
    );
    Ok(())
}

#[test]
fn win32_directory_auxiliary_permissions_are_observed() -> Result<()> {
    let run_id = std::env::var("NEXTEST_RUN_ID")
        .context("auxiliary diagnostic requires nextest run identity")?;
    // nextest 0.9.103 provides the run UUID, but not NEXTEST_BINARY_ID.
    // Bind this compiled target and actual process image to the fresh inventory.
    let binary_id = concat!(env!("CARGO_PKG_NAME"), "::", env!("CARGO_CRATE_NAME"));
    ensure!(
        run_id.len() == 36 && binary_id == "codex-windows-delete-boundary-probe::aux_mask",
        "unexpected nextest identity"
    );
    let executable = std::env::current_exe().context("read auxiliary process image")?;
    ensure!(
        executable.is_absolute(),
        "auxiliary process image is not absolute"
    );
    let mut executable_utf16 = String::new();
    for unit in executable.as_os_str().encode_wide() {
        write!(&mut executable_utf16, "{unit:04x}")?;
    }
    eprintln!(
        "HEPTA_AUX_IDENTITY run_id={run_id} compiled_binary_id={binary_id} executable_utf16={executable_utf16}"
    );
    let token = RestrictedToken::new(Restriction::Full)?;
    let mut attempts = 0;
    let mut completed = 0;
    let mut failures = Vec::new();
    for scenario in [
        Scenario::Target,
        Scenario::Parent,
        Scenario::NullParent,
        Scenario::Neither,
        Scenario::NullTarget,
    ] {
        let masks = if matches!(scenario, Scenario::NullTarget) {
            &AUXILIARY_MASKS[..1]
        } else {
            &AUXILIARY_MASKS[..]
        };
        for &auxiliary in masks {
            attempts += 1;
            match observe_row(&token, scenario, auxiliary) {
                Ok(()) => completed += 1,
                Err(error) => {
                    eprintln!(
                        "HEPTA_AUX_INCOMPLETE scenario={scenario:?} auxiliary=0x{auxiliary:08x} error={error:#}"
                    );
                    failures.push(format!("{scenario:?}/{auxiliary:08x}: {error:#}"));
                }
            }
        }
    }
    ensure!(
        attempts == 17 && completed == 17 && failures.is_empty(),
        "incomplete auxiliary experiment: attempts={attempts} completed={completed} failures={failures:?}"
    );
    eprintln!(
        "HEPTA_AUX_COMPLETE attempts={attempts} completed={completed} qualifies_original_matrix=false"
    );
    Ok(())
}
