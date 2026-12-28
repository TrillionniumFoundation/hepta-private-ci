//! Native object custody and protected DACL validation; never repairs existing objects.
use super::native::check;
use super::native::copy_bounded_sid;
use super::native::same_sid;
use super::native::sid_ptr;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use std::fs::File;
use std::fs::OpenOptions;
use std::mem::size_of;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::path::Prefix;
use std::ptr;
use windows_sys::Win32::Foundation as foundation;
use windows_sys::Win32::Security as security;
use windows_sys::Win32::Security::Authorization as authorization;
use windows_sys::Win32::Storage::FileSystem as filesystem;

const MAX_SECURITY_BYTES: u32 = 65_536;
const ACCESS_ALLOWED_ACE_TYPE: u8 = 0;
const ACCESS_DENIED_ACE_TYPE: u8 = 1;
const SECURITY_DESCRIPTOR_REVISION: u32 = 1;

pub(super) struct LocalDescriptor(pub(super) security::PSECURITY_DESCRIPTOR);
impl Drop for LocalDescriptor {
    fn drop(&mut self) {
        if !self.0.is_null() {
            unsafe { foundation::LocalFree(self.0 as _) };
        }
    }
}

pub(super) fn descriptor(sids: &[Vec<u32>; 3], directory: bool) -> Result<LocalDescriptor> {
    let real_user = crate::winutil::string_from_sid_bytes(unsafe {
        std::slice::from_raw_parts(
            sid_ptr(&sids[0]).cast::<u8>(),
            security::GetLengthSid(sid_ptr(&sids[0])) as usize,
        )
    })
    .map_err(anyhow::Error::msg)?;
    let inheritance = if directory { "OICI" } else { "" };
    // The native primary user owns this new object. Only that exact user,
    // SYSTEM and Administrators receive access; no inherited ACE is adopted.
    let text = to_wide(format!(
        "O:{real_user}D:P(A;{inheritance};FA;;;SY)(A;{inheritance};FA;;;BA)(A;{inheritance};FA;;;{real_user})"
    ));
    let mut raw = ptr::null_mut();
    check(unsafe {
        authorization::ConvertStringSecurityDescriptorToSecurityDescriptorW(
            text.as_ptr(),
            authorization::SDDL_REVISION_1,
            &mut raw,
            ptr::null_mut(),
        )
    })?;
    Ok(LocalDescriptor(raw))
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) struct ObjectState {
    pub(super) identity: [u32; 3],
    attributes: u32,
    links: u32,
    pub(super) bytes: u64,
    write_time: [u32; 2],
}

pub(super) fn object_state(file: &File, directory: bool) -> Result<ObjectState> {
    let mut info: filesystem::BY_HANDLE_FILE_INFORMATION = unsafe { std::mem::zeroed() };
    check(unsafe {
        filesystem::GetFileInformationByHandle(
            file.as_raw_handle() as foundation::HANDLE,
            &mut info,
        )
    })?;
    ensure!(
        info.dwFileAttributes & filesystem::FILE_ATTRIBUTE_REPARSE_POINT == 0
            && (info.dwFileAttributes & filesystem::FILE_ATTRIBUTE_DIRECTORY != 0) == directory
            && (directory || info.nNumberOfLinks == 1),
        "credential object is redirected, has the wrong kind, or has multiple links"
    );
    Ok(ObjectState {
        identity: [
            info.dwVolumeSerialNumber,
            info.nFileIndexHigh,
            info.nFileIndexLow,
        ],
        attributes: info.dwFileAttributes,
        links: info.nNumberOfLinks,
        bytes: (u64::from(info.nFileSizeHigh) << 32) | u64::from(info.nFileSizeLow),
        write_time: [
            info.ftLastWriteTime.dwHighDateTime,
            info.ftLastWriteTime.dwLowDateTime,
        ],
    })
}

pub(super) fn open_directory(path: &Path) -> Result<File> {
    let file = OpenOptions::new()
        .access_mode(filesystem::READ_CONTROL | filesystem::FILE_READ_ATTRIBUTES)
        .share_mode(filesystem::FILE_SHARE_READ | filesystem::FILE_SHARE_WRITE)
        .custom_flags(
            filesystem::FILE_FLAG_BACKUP_SEMANTICS | filesystem::FILE_FLAG_OPEN_REPARSE_POINT,
        )
        .open(path)?;
    object_state(&file, /*directory*/ true)?;
    Ok(file)
}

#[derive(Clone, Copy)]
pub(super) enum HomePresence {
    Existing,
    AllowAbsent,
}

pub(super) fn retain_local_home(
    path: &Path,
    presence: HomePresence,
) -> Result<Option<(PathBuf, Vec<File>)>> {
    ensure!(
        path.is_absolute()
            && matches!(path.components().next(),
            Some(Component::Prefix(prefix)) if matches!(prefix.kind(), Prefix::Disk(_) | Prefix::VerbatimDisk(_)))
            && !path
                .components()
                .any(|part| matches!(part, Component::ParentDir)),
        "credential home must be an absolute local Windows path without parent traversal"
    );
    let mut ancestors = path.ancestors().collect::<Vec<_>>();
    ensure!(
        ancestors.len() <= 256,
        "credential home exceeds the ancestor bound"
    );
    ancestors.reverse();
    let mut handles = Vec::with_capacity(ancestors.len());
    for ancestor in ancestors {
        match open_directory(ancestor) {
            Ok(handle) => handles.push(handle),
            Err(error)
                if matches!(presence, HomePresence::AllowAbsent)
                    && error
                        .downcast_ref::<std::io::Error>()
                        .is_some_and(|io| matches!(io.raw_os_error(), Some(2 | 3))) =>
            {
                // Every existing ancestor was opened without following reparse
                // points and is still held. This first missing component is
                // genuine absence, not a dangling redirect or denied lookup.
                return Ok(None);
            }
            Err(error) => {
                return Err(error)
                    .with_context(|| format!("retain credential ancestor {}", ancestor.display()));
            }
        }
    }
    let canonical = std::fs::canonicalize(path)?;
    let expected = object_state(
        handles.last().context("credential home handle is absent")?,
        /*directory*/ true,
    )?;
    ensure!(
        object_state(&open_directory(&canonical)?, /*directory*/ true)?.identity
            == expected.identity,
        "canonical credential home differs from its retained native handle"
    );
    Ok(Some((canonical, handles)))
}

pub(super) fn verify_security(file: &File, directory: bool, sids: &[Vec<u32>; 3]) -> Result<()> {
    object_state(file, directory)?;
    let mut owner = ptr::null_mut();
    let mut dacl = ptr::null_mut();
    let mut raw = ptr::null_mut();
    let status = unsafe {
        authorization::GetSecurityInfo(
            file.as_raw_handle() as foundation::HANDLE,
            authorization::SE_FILE_OBJECT,
            security::OWNER_SECURITY_INFORMATION | security::DACL_SECURITY_INFORMATION,
            &mut owner,
            ptr::null_mut(),
            &mut dacl,
            ptr::null_mut(),
            &mut raw,
        )
    };
    if status != foundation::ERROR_SUCCESS {
        return Err(std::io::Error::from_raw_os_error(status as i32))
            .context("read credential DACL");
    }
    let descriptor = LocalDescriptor(raw);
    ensure!(
        !descriptor.0.is_null()
            && unsafe { security::IsValidSecurityDescriptor(descriptor.0) } != 0,
        "credential security descriptor is invalid"
    );
    let length = unsafe { security::GetSecurityDescriptorLength(descriptor.0) };
    ensure!(
        (20..=MAX_SECURITY_BYTES).contains(&length),
        "credential security descriptor exceeds its bound"
    );
    let mut control = 0;
    let mut revision = 0;
    check(unsafe {
        security::GetSecurityDescriptorControl(descriptor.0, &mut control, &mut revision)
    })?;
    ensure!(
        revision == SECURITY_DESCRIPTOR_REVISION
            && control & security::SE_DACL_PROTECTED != 0
            && control & security::SE_SELF_RELATIVE != 0,
        "credential security descriptor is not protected and self-relative"
    );
    let owner = copy_bounded_sid(descriptor.0.cast(), length as usize, owner)?;
    ensure!(
        sids.iter().any(|trusted| same_sid(trusted, &owner)),
        "credential owner is not the native user, SYSTEM or Administrators"
    );
    let mut present = 0;
    let mut defaulted = 0;
    check(unsafe {
        security::GetSecurityDescriptorDacl(descriptor.0, &mut present, &mut dacl, &mut defaulted)
    })?;
    ensure!(
        present != 0 && defaulted == 0 && !dacl.is_null(),
        "credential DACL is missing or defaulted"
    );
    let dacl_offset = (dacl as usize)
        .checked_sub(descriptor.0 as usize)
        .filter(|offset| *offset <= length as usize - size_of::<security::ACL>())
        .context("credential ACL is outside its retained descriptor")?;
    let acl_length = unsafe { (*dacl).AclSize } as usize;
    ensure!(
        acl_length >= size_of::<security::ACL>()
            && acl_length <= length as usize - dacl_offset
            && unsafe { security::IsValidAcl(dacl) } != 0,
        "credential DACL is invalid or outside its descriptor"
    );
    let count = unsafe { (*dacl).AceCount };
    ensure!(
        (3..=32).contains(&count),
        "credential DACL has an unexpected ACE count"
    );
    let mut allowed = [false; 3];
    for index in 0..u32::from(count) {
        let mut raw_ace = ptr::null_mut();
        check(unsafe { security::GetAce(dacl, index, &mut raw_ace) })?;
        let offset = (raw_ace as usize)
            .checked_sub(dacl as usize)
            .filter(|offset| *offset <= acl_length - size_of::<security::ACE_HEADER>())
            .context("credential ACE is outside its retained ACL")?;
        let header = unsafe { &*raw_ace.cast::<security::ACE_HEADER>() };
        let ace_length = usize::from(header.AceSize);
        ensure!(
            matches!(
                header.AceType,
                ACCESS_ALLOWED_ACE_TYPE | ACCESS_DENIED_ACE_TYPE
            ) && ace_length >= 8 + 8
                && ace_length <= acl_length - offset,
            "credential DACL has an unsupported or malformed ACE"
        );
        let ace = unsafe { &*raw_ace.cast::<security::ACCESS_ALLOWED_ACE>() };
        let sid = copy_bounded_sid(
            raw_ace.cast(),
            ace_length,
            std::ptr::addr_of!(ace.SidStart).cast_mut().cast(),
        )?;
        ensure!(
            ace_length == 8 + unsafe { security::GetLengthSid(sid_ptr(&sid)) } as usize,
            "credential ACE has trailing or missing SID bytes"
        );
        if header.AceType == ACCESS_DENIED_ACE_TYPE {
            continue;
        }
        let principal = sids
            .iter()
            .position(|trusted| same_sid(trusted, &sid))
            .context("credential DACL grants an untrusted principal")?;
        let expected_flags = if directory {
            security::OBJECT_INHERIT_ACE | security::CONTAINER_INHERIT_ACE
        } else {
            0
        };
        ensure!(
            !allowed[principal]
                && u32::from(header.AceFlags) == expected_flags
                && (ace.Mask == filesystem::FILE_ALL_ACCESS || ace.Mask == foundation::GENERIC_ALL),
            "credential allow ACE is inherited, duplicated or incomplete"
        );
        allowed[principal] = true;
    }
    ensure!(
        allowed.into_iter().all(|value| value),
        "credential DACL omits a required principal"
    );
    Ok(())
}
