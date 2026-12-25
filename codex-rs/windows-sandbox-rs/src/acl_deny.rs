//! Native deny normalization and identity-bound ACL repair.

use super::DenyAceKind;
use super::DenyAceScope;
use super::acl_api_result;
use anyhow::Context;
use anyhow::Result;
use anyhow::anyhow;
use std::ffi::c_void;
use std::fs::File;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::path::Path;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HLOCAL;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::ACL;
use windows_sys::Win32::Security::Authorization::EXPLICIT_ACCESS_W;
use windows_sys::Win32::Security::Authorization::GetSecurityInfo;
use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;
use windows_sys::Win32::Security::Authorization::SetEntriesInAclW;
use windows_sys::Win32::Security::Authorization::SetSecurityInfo;
use windows_sys::Win32::Security::Authorization::TRUSTEE_IS_SID;
use windows_sys::Win32::Security::Authorization::TRUSTEE_IS_UNKNOWN;
use windows_sys::Win32::Security::Authorization::TRUSTEE_W;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Security::GENERIC_MAPPING;
use windows_sys::Win32::Security::MapGenericMask;
use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;
use windows_sys::Win32::Storage::FileSystem::FILE_ID_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::FILE_STANDARD_INFO;
use windows_sys::Win32::Storage::FileSystem::FileIdInfo;
use windows_sys::Win32::Storage::FileSystem::FileStandardInfo;
use windows_sys::Win32::Storage::FileSystem::GetFileInformationByHandleEx;
use windows_sys::Win32::Storage::FileSystem::READ_CONTROL;
use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;

#[derive(Clone, Copy)]
pub(super) enum DenyTarget {
    File,
    Directory,
}

impl DenyTarget {
    unsafe fn already_present(self, dacl: *mut ACL, sid: *mut c_void, kind: DenyAceKind) -> bool {
        let scope = match self {
            Self::File => DenyAceScope::Object,
            Self::Directory => DenyAceScope::Recursive,
        };
        kind.already_present(dacl, sid, scope)
    }
}

// SAFETY: the caller retains a valid ACL (or null) and SID for the whole query.
pub(super) unsafe fn has_complete_deny(
    dacl: *mut ACL,
    sid: *mut c_void,
    required: u32,
    target: DenyTarget,
) -> bool {
    let scope = match target {
        DenyTarget::File => DenyAceScope::Object,
        DenyTarget::Directory => DenyAceScope::Recursive,
    };
    super::dacl_has_complete_deny_for_sid(dacl, sid, required, scope)
}

struct LocalAllocation(*mut c_void);

impl Drop for LocalAllocation {
    fn drop(&mut self) {
        if !self.0.is_null() {
            // SAFETY: this guard uniquely owns an allocation returned by the ACL APIs.
            unsafe { LocalFree(self.0 as HLOCAL) };
        }
    }
}

unsafe fn read_dacl(file: &File, path: &Path) -> Result<(LocalAllocation, *mut ACL)> {
    let mut descriptor = std::ptr::null_mut();
    let mut dacl = std::ptr::null_mut();
    let code = GetSecurityInfo(
        file.as_raw_handle() as HANDLE,
        SE_FILE_OBJECT,
        DACL_SECURITY_INFORMATION,
        std::ptr::null_mut(),
        std::ptr::null_mut(),
        &mut dacl,
        std::ptr::null_mut(),
        &mut descriptor,
    );
    let allocation = LocalAllocation(descriptor);
    acl_api_result(path, "GetSecurityInfo", code)?;
    Ok((allocation, dacl))
}

fn file_identity(file: &File, path: &Path) -> Result<(u64, [u8; 16])> {
    // SAFETY: the live file owns the handle and the output has the exact API layout.
    let mut information: FILE_ID_INFO = unsafe { std::mem::zeroed() };
    if unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle() as HANDLE,
            FileIdInfo,
            std::ptr::addr_of_mut!(information).cast(),
            std::mem::size_of::<FILE_ID_INFO>() as u32,
        )
    } == 0
    {
        return Err(std::io::Error::last_os_error()).with_context(|| {
            format!(
                "GetFileInformationByHandleEx(FileIdInfo) failed for {}",
                path.display()
            )
        });
    }
    let id = information.FileId.Identifier;
    // MS-FSCC defines zero and all-one IDs as unsupported or non-unique.
    // Neither sentinel can establish identity, even when both handles agree.
    if id == [0; 16] || id == [u8::MAX; 16] {
        return Err(anyhow!(
            "ACL repair requires a unique 128-bit file ID for {}",
            path.display()
        ));
    }
    Ok((information.VolumeSerialNumber, id))
}

pub(super) fn open_acl_repair_handle(pinned: &File, path: &Path) -> Result<File> {
    let expected = file_identity(pinned, path)?;
    let writable = File::options()
        .access_mode(READ_CONTROL | WRITE_DAC)
        .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE)
        .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
        .open(path)
        .with_context(|| format!("open ACL repair handle for {}", path.display()))?;
    // Both handles remain live. A rename or replacement must not pair the
    // original type/ACL with another object. Do not fall back to 64-bit IDs.
    if file_identity(&writable, path)? != expected {
        return Err(anyhow!("ACL repair target changed for {}", path.display()));
    }
    Ok(writable)
}

pub(super) unsafe fn add_deny_ace(
    path: &Path,
    sid: *mut c_void,
    kind: DenyAceKind,
) -> Result<bool> {
    // Keep the first object live without delete sharing throughout comparison and repair.
    let sharing = FILE_SHARE_READ | FILE_SHARE_WRITE;
    let file = File::options()
        .access_mode(READ_CONTROL)
        .share_mode(sharing)
        .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
        .open(path)?;
    add_deny_ace_on_object(path, &file, sid, kind)
}

// The caller retains the original query object for the entire repair. The
// production entry above opens it without delete sharing; physical identity
// tests also pass a retained, deliberately share-delete fixture here.
pub(super) unsafe fn add_deny_ace_on_object(
    path: &Path,
    file: &File,
    sid: *mut c_void,
    kind: DenyAceKind,
) -> Result<bool> {
    let mut information: FILE_STANDARD_INFO = std::mem::zeroed();
    // Preserve the current type query: it needs no extra data/attribute rights,
    // including when this object is already protected by a read deny.
    if GetFileInformationByHandleEx(
        file.as_raw_handle() as HANDLE,
        FileStandardInfo,
        std::ptr::addr_of_mut!(information).cast(),
        std::mem::size_of::<FILE_STANDARD_INFO>() as u32,
    ) == 0
    {
        return Err(std::io::Error::last_os_error().into());
    }
    let target = if information.Directory != 0 {
        DenyTarget::Directory
    } else {
        DenyTarget::File
    };
    let (_descriptor, dacl) = read_dacl(file, path)?;
    if target.already_present(dacl, sid, kind) {
        return Ok(false);
    }
    // The no-op path above needs neither WRITE_DAC nor file-ID support.
    // Every repair uses the same object that supplied its type and first ACL.
    let writable = open_acl_repair_handle(file, path)?;
    let (_current_descriptor, current_dacl) = read_dacl(&writable, path)?;
    if target.already_present(current_dacl, sid, kind) {
        return Ok(false);
    }
    let mapping = GENERIC_MAPPING {
        GenericRead: FILE_GENERIC_READ,
        GenericWrite: FILE_GENERIC_WRITE,
        GenericExecute: FILE_GENERIC_EXECUTE,
        GenericAll: FILE_ALL_ACCESS,
    };
    let mut mask = kind.mask();
    // Install the same complete specific rights and file/directory scope as current.
    // Recognition above also accepts earlier Windows-normalized recursive pairs.
    MapGenericMask(&mut mask, &mapping);
    let scope = match target {
        DenyTarget::File => DenyAceScope::Object,
        DenyTarget::Directory => DenyAceScope::Recursive,
    };
    let entry = EXPLICIT_ACCESS_W {
        grfAccessPermissions: mask,
        grfAccessMode: super::DENY_ACCESS,
        grfInheritance: scope.inheritance(),
        Trustee: TRUSTEE_W {
            pMultipleTrustee: std::ptr::null_mut(),
            MultipleTrusteeOperation: 0,
            TrusteeForm: TRUSTEE_IS_SID,
            TrusteeType: TRUSTEE_IS_UNKNOWN,
            ptstrName: sid as *mut u16,
        },
    };
    let mut new_dacl = std::ptr::null_mut();
    let code = SetEntriesInAclW(
        /*ccountofexplicitentries*/ 1,
        &entry,
        current_dacl,
        &mut new_dacl,
    );
    let _new_allocation = LocalAllocation(new_dacl.cast());
    acl_api_result(path, "SetEntriesInAclW", code)?;
    if new_dacl.is_null() {
        return Err(anyhow!("ACL repair returned a null DACL"));
    }
    let code = SetSecurityInfo(
        writable.as_raw_handle() as HANDLE,
        SE_FILE_OBJECT,
        DACL_SECURITY_INFORMATION,
        std::ptr::null_mut(),
        std::ptr::null_mut(),
        new_dacl,
        std::ptr::null_mut(),
    );
    acl_api_result(path, "SetSecurityInfo", code)?;
    let (_readback_descriptor, readback_dacl) = read_dacl(&writable, path)?;
    anyhow::ensure!(
        kind.already_present(readback_dacl, sid, scope),
        "deny ACL readback differs for {}",
        path.display()
    );
    Ok(true)
}
