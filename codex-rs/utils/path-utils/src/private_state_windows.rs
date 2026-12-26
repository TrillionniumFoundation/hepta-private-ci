//! Retained-handle private state primitives for Windows product owners.
//!
//! Callers keep policy and schema ownership. This module owns the Windows-only
//! filesystem facts: no followed reparse points, exact retained-directory
//! ancestry, one-link regular files, current-user ownership, no untrusted
//! effective write ACE, and write-through replacement.

use std::ffi::c_void;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::os::windows::ffi::OsStringExt;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::ptr;

use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HLOCAL;
use windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::ACCESS_ALLOWED_ACE;
use windows_sys::Win32::Security::ACE_HEADER;
use windows_sys::Win32::Security::ACL;
use windows_sys::Win32::Security::ACL_SIZE_INFORMATION;
use windows_sys::Win32::Security::AclSizeInformation;
use windows_sys::Win32::Security::Authorization::GetSecurityInfo;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Security::EqualSid;
use windows_sys::Win32::Security::GENERIC_MAPPING;
use windows_sys::Win32::Security::GetAce;
use windows_sys::Win32::Security::GetAclInformation;
use windows_sys::Win32::Security::GetTokenInformation;
use windows_sys::Win32::Security::IsValidAcl;
use windows_sys::Win32::Security::IsValidSid;
use windows_sys::Win32::Security::IsWellKnownSid;
use windows_sys::Win32::Security::MapGenericMask;
use windows_sys::Win32::Security::OWNER_SECURITY_INFORMATION;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::Security::TOKEN_USER;
use windows_sys::Win32::Security::TokenUser;
use windows_sys::Win32::Security::WinBuiltinAdministratorsSid;
use windows_sys::Win32::Security::WinCreatorOwnerSid;
use windows_sys::Win32::Security::WinLocalSystemSid;
use windows_sys::Win32::Storage::FileSystem::CREATE_NEW;
#[cfg(test)]
use windows_sys::Win32::Storage::FileSystem::CreateDirectoryW;
use windows_sys::Win32::Storage::FileSystem::CreateFileW;
use windows_sys::Win32::Storage::FileSystem::DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_APPEND_DATA;
use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_DIRECTORY;
use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_DELETE_CHILD;
#[cfg(test)]
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::FILE_WRITE_ATTRIBUTES;
use windows_sys::Win32::Storage::FileSystem::FILE_WRITE_DATA;
use windows_sys::Win32::Storage::FileSystem::FILE_WRITE_EA;
use windows_sys::Win32::Storage::FileSystem::GetFinalPathNameByHandleW;
use windows_sys::Win32::Storage::FileSystem::MOVEFILE_REPLACE_EXISTING;
use windows_sys::Win32::Storage::FileSystem::MOVEFILE_WRITE_THROUGH;
use windows_sys::Win32::Storage::FileSystem::MoveFileExW;
use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;
use windows_sys::Win32::Storage::FileSystem::WRITE_OWNER;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::OpenProcessToken;

#[path = "private_state_windows_security.rs"]
mod creation_security;
pub(crate) use creation_security::with_private_security;

#[path = "private_state_windows_directory.rs"]
mod directory;
pub use directory::canonical_existing_path_without_reparse;

#[path = "private_state_windows_recovery.rs"]
mod recovery;
pub use recovery::PrivateStateSnapshot;
pub use recovery::create_new_private_state_child;
pub use recovery::create_private_publication_staging;
pub use recovery::create_private_recovery_copy;
pub use recovery::discard_private_recovery_copy;
pub use recovery::open_existing_private_state_directory_for_sync;
pub use recovery::open_frozen_private_state_child;
pub use recovery::private_state_directory_snapshot;
pub use recovery::private_state_file_snapshot;
pub use recovery::read_private_state_child;

#[path = "private_state_windows_identity.rs"]
mod identity;
pub use identity::require_non_impersonating_thread;

const ACCESS_ALLOWED_ACE_TYPE: u8 = 0;
const ACCESS_DENIED_ACE_TYPE: u8 = 1;
const INHERIT_ONLY_ACE: u8 = 0x08;

/// Access mode for a private state child.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PrivateFileAccess {
    /// Open an existing child for reads.
    Read,
    /// Open an existing child for reads and writes without recreating missing state.
    Write,
    /// Open or create a child for retained-owner reads and writes.
    Create,
}

/// Creates or opens a retained private-state directory.
pub fn open_private_state_directory(root: &Path) -> io::Result<File> {
    let directory = directory::open(root, directory::DirectoryDisposition::OpenOrCreate)?;
    validate_handle(&directory, HandleKind::Directory)?;
    Ok(directory)
}

/// Opens a retained private-state directory without creating missing state.
pub fn open_existing_private_state_directory(root: &Path) -> io::Result<File> {
    let directory = directory::open(root, directory::DirectoryDisposition::OpenExisting)?;
    validate_handle(&directory, HandleKind::Directory)?;
    Ok(directory)
}

/// Creates one new retained private-state directory, refusing every existing leaf.
///
/// Ownership and the protected DACL are applied by the same atomic native open
/// as `open_private_state_directory`. An existing path is never adopted.
pub fn create_private_state_directory(root: &Path) -> io::Result<File> {
    let directory = directory::open(root, directory::DirectoryDisposition::CreateNew)?;
    validate_handle(&directory, HandleKind::Directory)?;
    Ok(directory)
}

/// Opens one normal-name child relative to the retained private directory.
pub fn open_private_state_child(
    directory: &File,
    name: &str,
    access: PrivateFileAccess,
) -> io::Result<File> {
    let access = match access {
        PrivateFileAccess::Read => ChildAccess::Read,
        PrivateFileAccess::Write => ChildAccess::Write,
        PrivateFileAccess::Create => ChildAccess::CreateOrOpen,
    };
    open_child(directory, name, access)
}

/// Creates one new private child, refusing an existing name without writing it.
pub fn create_private_state_child(directory: &File, name: &str) -> io::Result<File> {
    open_child(directory, name, ChildAccess::CreateNew)
}

#[derive(Clone, Copy)]
enum ChildAccess {
    Read,
    Write,
    CreateOrOpen,
    CreateNew,
}

fn open_child(directory: &File, name: &str, access: ChildAccess) -> io::Result<File> {
    let path = child_path(directory, name)?;
    let file = match access {
        ChildAccess::CreateOrOpen | ChildAccess::CreateNew => {
            let wide = wide_path(&path)?;
            with_private_security(|security| {
                let handle = unsafe {
                    CreateFileW(
                        wide.as_ptr(),
                        FILE_GENERIC_READ | FILE_GENERIC_WRITE,
                        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                        security,
                        CREATE_NEW,
                        FILE_FLAG_OPEN_REPARSE_POINT,
                        /*htemplatefile*/ 0,
                    )
                };
                if handle != INVALID_HANDLE_VALUE {
                    // Transfer the newly created, non-inheritable handle to File.
                    return Ok(unsafe { File::from_raw_handle(handle as *mut c_void) });
                }
                let error = io::Error::last_os_error();
                if error.kind() != io::ErrorKind::AlreadyExists
                    || matches!(access, ChildAccess::CreateNew)
                {
                    return Err(error);
                }
                // Existing state is never repaired, re-owned, or re-permissioned.
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
                    .open(&path)
            })?
        }
        ChildAccess::Read | ChildAccess::Write => OpenOptions::new()
            .read(true)
            .write(matches!(access, ChildAccess::Write))
            .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
            .open(&path)?,
    };
    validate_handle(&file, HandleKind::File)?;
    let opened = final_path(&file)?;
    if opened.parent() != path.parent() || opened.file_name() != path.file_name() {
        return Err(unsafe_state("private child escaped its retained directory"));
    }
    Ok(file)
}

/// Checks for one valid private child without following a redirect.
pub fn private_state_child_exists(directory: &File, name: &str) -> io::Result<bool> {
    let path = child_path(directory, name)?;
    let mut options = OpenOptions::new();
    options
        .read(true)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);
    match options.open(path) {
        Ok(file) => {
            validate_handle(&file, HandleKind::File)?;
            Ok(true)
        }
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(error),
    }
}

/// Atomically and durably replaces one validated private child with another.
pub fn replace_private_state_child(
    directory: &File,
    source_name: &str,
    destination_name: &str,
) -> io::Result<()> {
    let source = child_path(directory, source_name)?;
    let destination = child_path(directory, destination_name)?;
    validate_handle(
        &OpenOptions::new()
            .read(true)
            .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
            .open(&source)?,
        HandleKind::File,
    )?;
    if private_state_child_exists(directory, destination_name)? {
        validate_handle(
            &OpenOptions::new()
                .read(true)
                .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
                .open(&destination)?,
            HandleKind::File,
        )?;
    }
    replace_write_through(&source, &destination)
}

/// Replaces a file with a synchronized staging file in the same directory.
/// The caller must control the directory; use `replace_private_state_child`
/// instead when the directory and files must pass private-state validation.
pub fn replace_synced_file(staging: &Path, destination: &Path) -> io::Result<()> {
    let parent = staging
        .parent()
        .filter(|parent| destination.parent() == Some(*parent))
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "durable replacement must remain in the staging directory",
            )
        })?;
    let parent = if parent.as_os_str().is_empty() {
        Path::new(".")
    } else {
        parent
    }
    .canonicalize()?;
    let staged_name = staging.file_name().ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidInput, "staging path has no file name")
    })?;
    let destination_name = destination.file_name().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "destination path has no file name",
        )
    })?;
    replace_write_through(&parent.join(staged_name), &parent.join(destination_name))
}

fn replace_write_through(source: &Path, destination: &Path) -> io::Result<()> {
    let source = wide_path(source)?;
    let destination = wide_path(destination)?;
    // SAFETY: Both buffers hold NUL-terminated paths with no interior NUL
    // and remain valid for the synchronous call.
    let replaced = unsafe {
        MoveFileExW(
            source.as_ptr(),
            destination.as_ptr(),
            MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH,
        )
    };
    if replaced == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

#[derive(Clone, Copy)]
enum HandleKind {
    Directory,
    File,
}

fn validate_handle(file: &File, kind: HandleKind) -> io::Result<()> {
    let information = winapi_util::file::information(file)?;
    let attributes = information.file_attributes();
    let is_directory = attributes & u64::from(FILE_ATTRIBUTE_DIRECTORY) != 0;
    if attributes & u64::from(FILE_ATTRIBUTE_REPARSE_POINT) != 0
        || is_directory != matches!(kind, HandleKind::Directory)
        || matches!(kind, HandleKind::File) && information.number_of_links() != 1
    {
        return Err(unsafe_state("private state handle type is unsafe"));
    }
    validate_private_owner_and_dacl(file)
}

fn validate_private_owner_and_dacl(file: &File) -> io::Result<()> {
    let current_user = CurrentUser::read()?;
    let mut owner = ptr::null_mut();
    let mut dacl: *mut ACL = ptr::null_mut();
    let mut descriptor = ptr::null_mut();
    let status = unsafe {
        GetSecurityInfo(
            file.as_raw_handle() as HANDLE,
            1, // SE_FILE_OBJECT
            OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
            &mut owner,
            ptr::null_mut(),
            &mut dacl,
            ptr::null_mut(),
            &mut descriptor,
        )
    };
    if status != ERROR_SUCCESS || descriptor.is_null() || owner.is_null() || dacl.is_null() {
        if !descriptor.is_null() {
            unsafe { LocalFree(descriptor as HLOCAL) };
        }
        return Err(unsafe_state(
            "private state security descriptor is incomplete",
        ));
    }
    let valid = unsafe {
        EqualSid(owner, current_user.sid()) != 0
            && !dacl_grants_untrusted_access(dacl, current_user.sid())
    };
    unsafe { LocalFree(descriptor as HLOCAL) };
    if !valid {
        return Err(unsafe_state("private state owner or DACL is unsafe"));
    }
    Ok(())
}

unsafe fn dacl_grants_untrusted_access(dacl: *mut ACL, current_user: *mut c_void) -> bool {
    if dacl.is_null() || unsafe { IsValidAcl(dacl) } == 0 {
        return true;
    }
    let mut information: ACL_SIZE_INFORMATION = unsafe { std::mem::zeroed() };
    if unsafe {
        GetAclInformation(
            dacl as *const ACL,
            (&mut information as *mut ACL_SIZE_INFORMATION).cast(),
            std::mem::size_of::<ACL_SIZE_INFORMATION>() as u32,
            AclSizeInformation,
        )
    } == 0
    {
        return true;
    }
    // GetAclInformation authenticates the number of in-use ACL bytes. Use
    // that returned span to validate every GetAce pointer before dereferencing
    // the ACE header, SID count or allow-mask. Never trust AceSize alone.
    let acl_start = dacl as usize;
    let acl_bytes_in_use = information.AclBytesInUse as usize;
    let mapping = GENERIC_MAPPING {
        GenericRead: FILE_GENERIC_READ,
        GenericWrite: FILE_GENERIC_WRITE,
        GenericExecute: FILE_GENERIC_EXECUTE,
        GenericAll: u32::MAX,
    };
    let access_mask = FILE_GENERIC_READ
        | FILE_GENERIC_WRITE
        | FILE_GENERIC_EXECUTE
        | FILE_WRITE_DATA
        | FILE_APPEND_DATA
        | FILE_WRITE_EA
        | FILE_WRITE_ATTRIBUTES
        | FILE_DELETE_CHILD
        | DELETE
        | WRITE_DAC
        | WRITE_OWNER;
    for index in 0..information.AceCount {
        let mut ace = ptr::null_mut();
        if unsafe { GetAce(dacl as *const ACL, index, &mut ace) } == 0 || ace.is_null() {
            // A failed lookup or null ACE must never reach a raw dereference.
            return true;
        }
        if !ace_span_fits_acl(
            acl_start,
            acl_bytes_in_use,
            ace as usize,
            std::mem::size_of::<ACE_HEADER>(),
        ) {
            return true;
        }
        let header = unsafe { ptr::read_unaligned(ace.cast::<ACE_HEADER>()) };
        let ace_size = usize::from(header.AceSize);
        if ace_size < std::mem::size_of::<ACCESS_ALLOWED_ACE>()
            || !ace_span_fits_acl(acl_start, acl_bytes_in_use, ace as usize, ace_size)
        {
            return true;
        }
        if header.AceType == ACCESS_DENIED_ACE_TYPE || header.AceFlags & INHERIT_ONLY_ACE != 0 {
            continue;
        }
        if header.AceType != ACCESS_ALLOWED_ACE_TYPE {
            return true;
        }
        // Validate the complete SID lies within the ACE before Win32 reads it.
        let sid_offset = std::mem::offset_of!(ACCESS_ALLOWED_ACE, SidStart);
        if !sid_length_fits_ace(usize::from(header.AceSize), /*sub_authority_count*/ 0) {
            return true;
        }
        let sid = unsafe { ace.cast::<u8>().add(sid_offset) }.cast::<c_void>();
        let sub_authority_count = unsafe { *sid.cast::<u8>().add(1) };
        if !sid_length_fits_ace(usize::from(header.AceSize), sub_authority_count)
            || unsafe { IsValidSid(sid) } == 0
        {
            return true;
        }
        // The fixed-size ACE fields are now within the validated allocation.
        // Avoid producing a reference to a possibly unaligned Win32 buffer.
        let allowed = unsafe { ptr::read_unaligned(ace.cast::<ACCESS_ALLOWED_ACE>()) };
        let mut mask = allowed.Mask;
        unsafe { MapGenericMask(&mut mask, &mapping) };
        if mask & access_mask != 0 && !unsafe { trusted_access_sid(sid, current_user) } {
            return true;
        }
    }
    false
}

/// Validate an ACE pointer and its requested span using the ACL byte count
/// returned by Win32, without dereferencing any untrusted ACE pointer first.
///
/// The caller owns a live ACL from GetSecurityInfo (or a test fixture),
/// validated by IsValidAcl and GetAclInformation. Integer overflow and ACE
/// pointers before the first ACE or into unused ACL capacity fail closed.
fn ace_span_fits_acl(
    acl_start: usize,
    acl_bytes_in_use: usize,
    ace_start: usize,
    span: usize,
) -> bool {
    if span < std::mem::size_of::<ACE_HEADER>() {
        return false;
    }
    let Some(first_ace) = acl_start.checked_add(std::mem::size_of::<ACL>()) else {
        return false;
    };
    let Some(acl_end) = acl_start.checked_add(acl_bytes_in_use) else {
        return false;
    };
    let Some(ace_end) = ace_start.checked_add(span) else {
        return false;
    };
    ace_start >= first_ace && ace_end <= acl_end
}

/// Check that a SID header and all sub-authorities fit inside the ACE.
fn sid_length_fits_ace(ace_size: usize, sub_authority_count: u8) -> bool {
    let Some(sid_bytes) = ace_size.checked_sub(std::mem::offset_of!(ACCESS_ALLOWED_ACE, SidStart))
    else {
        return false;
    };
    let required_bytes = 8 + usize::from(sub_authority_count) * 4;
    sid_bytes >= required_bytes
}

unsafe fn trusted_access_sid(sid: *mut c_void, current_user: *mut c_void) -> bool {
    unsafe {
        EqualSid(sid, current_user) != 0
            || IsWellKnownSid(sid, WinLocalSystemSid) != 0
            || IsWellKnownSid(sid, WinBuiltinAdministratorsSid) != 0
            || IsWellKnownSid(sid, WinCreatorOwnerSid) != 0
    }
}

fn child_path(directory: &File, name: &str) -> io::Result<PathBuf> {
    let path = Path::new(name);
    let mut components = path.components();
    if !matches!(components.next(), Some(Component::Normal(_))) || components.next().is_some() {
        return Err(unsafe_state("private child name is not a normal component"));
    }
    Ok(final_path(directory)?.join(path))
}

fn final_path(file: &File) -> io::Result<PathBuf> {
    let handle = file.as_raw_handle() as HANDLE;
    let length = unsafe { GetFinalPathNameByHandleW(handle, ptr::null_mut(), 0, 0) };
    if length == 0 {
        return Err(io::Error::last_os_error());
    }
    let mut buffer = vec![0_u16; length as usize + 1];
    let written =
        unsafe { GetFinalPathNameByHandleW(handle, buffer.as_mut_ptr(), buffer.len() as u32, 0) };
    if written == 0 || written as usize >= buffer.len() {
        return Err(io::Error::last_os_error());
    }
    Ok(std::ffi::OsString::from_wide(&buffer[..written as usize]).into())
}

fn wide_path(path: &Path) -> io::Result<Vec<u16>> {
    use std::os::windows::ffi::OsStrExt;

    if path.as_os_str().encode_wide().any(|unit| unit == 0) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "path contains NUL",
        ));
    }
    let absolute = std::path::absolute(path)?;
    let mut wide: Vec<u16> = absolute.as_os_str().encode_wide().collect();
    // Preserve Rust filesystem support for long paths when using Win32 directly.
    if !wide.starts_with(&[92, 92, 63, 92]) {
        let prefix = if wide.starts_with(&[92, 92]) {
            wide.drain(..2);
            r"\\?\UNC\"
        } else {
            r"\\?\"
        };
        wide.splice(..0, prefix.encode_utf16());
    }
    wide.push(0);
    Ok(wide)
}

fn unsafe_state(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::PermissionDenied, message)
}

struct CurrentUser {
    token: HANDLE,
    buffer: Vec<u8>,
}

impl CurrentUser {
    fn read() -> io::Result<Self> {
        let mut token = 0;
        if unsafe { OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut token) } == 0 {
            return Err(io::Error::last_os_error());
        }
        let mut length = 0;
        unsafe {
            GetTokenInformation(token, TokenUser, ptr::null_mut(), 0, &mut length);
        }
        if length == 0 {
            unsafe { CloseHandle(token) };
            return Err(io::Error::last_os_error());
        }
        let mut buffer = vec![0_u8; length as usize];
        let ok = unsafe {
            GetTokenInformation(
                token,
                TokenUser,
                buffer.as_mut_ptr().cast(),
                length,
                &mut length,
            )
        };
        if ok == 0 {
            unsafe { CloseHandle(token) };
            return Err(io::Error::last_os_error());
        }
        Ok(Self { token, buffer })
    }

    fn sid(&self) -> *mut c_void {
        let user = unsafe { ptr::read_unaligned(self.buffer.as_ptr() as *const TOKEN_USER) };
        user.User.Sid
    }
}

impl Drop for CurrentUser {
    fn drop(&mut self) {
        if self.token != 0 {
            unsafe { CloseHandle(self.token) };
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;
    use std::io::Read;
    use std::io::Write;
    use windows_sys::Win32::Security::ACL_REVISION;
    use windows_sys::Win32::Security::AddAccessAllowedAceEx;
    use windows_sys::Win32::Security::CreateWellKnownSid;
    use windows_sys::Win32::Security::GetLengthSid;
    use windows_sys::Win32::Security::InitializeAcl;
    use windows_sys::Win32::Security::WinWorldSid;
    use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;

    fn world_sid() -> Vec<u32> {
        let mut length = 0;
        unsafe {
            CreateWellKnownSid(WinWorldSid, ptr::null_mut(), ptr::null_mut(), &mut length);
        }
        assert!(length > 0);
        let mut sid = vec![0_u32; (length as usize).div_ceil(std::mem::size_of::<u32>())];
        assert_ne!(
            unsafe {
                CreateWellKnownSid(
                    WinWorldSid,
                    ptr::null_mut(),
                    sid.as_mut_ptr().cast(),
                    &mut length,
                )
            },
            0
        );
        sid
    }

    #[test]
    fn malformed_ace_sid_bounds_fail_closed() {
        let offset = std::mem::offset_of!(ACCESS_ALLOWED_ACE, SidStart);
        assert!(!sid_length_fits_ace(offset - 1, 0));
        assert!(!sid_length_fits_ace(offset + 7, 0));
        assert!(sid_length_fits_ace(offset + 8, 0));
        assert!(!sid_length_fits_ace(offset + 8, 1));
        assert!(sid_length_fits_ace(offset + 12, 1));
        assert!(!sid_length_fits_ace(offset + 12, u8::MAX));
    }

    #[test]
    fn malformed_getace_spans_fail_closed() {
        let acl_start = 0x1000_usize;
        let acl_header = std::mem::size_of::<ACL>();
        let ace_header = std::mem::size_of::<ACE_HEADER>();
        let first_ace = acl_start + acl_header;
        let allocated = acl_header + 32;
        assert!(ace_span_fits_acl(
            acl_start, allocated, first_ace, ace_header
        ));
        assert!(ace_span_fits_acl(acl_start, allocated, first_ace, 32));
        assert!(!ace_span_fits_acl(
            acl_start, allocated, acl_start, ace_header
        ));
        assert!(!ace_span_fits_acl(
            acl_start,
            allocated,
            first_ace - 1,
            ace_header
        ));
        assert!(!ace_span_fits_acl(
            acl_start,
            allocated,
            first_ace,
            ace_header - 1
        ));
        assert!(!ace_span_fits_acl(acl_start, allocated, first_ace + 1, 32));
        assert!(!ace_span_fits_acl(
            acl_start,
            acl_header - 1,
            first_ace,
            ace_header
        ));
        assert!(!ace_span_fits_acl(
            usize::MAX - 1,
            32,
            usize::MAX - 1,
            ace_header
        ));
        assert!(!ace_span_fits_acl(acl_start, allocated, usize::MAX - 1, 32));
    }

    #[test]
    fn public_read_access_is_not_private() {
        let current_user = CurrentUser::read().expect("current user");
        let world = world_sid();
        let current_user_length = unsafe { GetLengthSid(current_user.sid()) } as usize;
        let world_length = unsafe { GetLengthSid(world.as_ptr().cast_mut().cast()) } as usize;
        let acl_bytes = std::mem::size_of::<ACL>()
            + 2 * (std::mem::size_of::<ACCESS_ALLOWED_ACE>() - std::mem::size_of::<u32>())
            + current_user_length
            + world_length;
        let mut storage = vec![0_u32; acl_bytes.div_ceil(std::mem::size_of::<u32>())];
        let dacl = storage.as_mut_ptr().cast::<ACL>();
        assert_ne!(
            unsafe { InitializeAcl(dacl, acl_bytes as u32, ACL_REVISION) },
            0
        );
        assert_ne!(
            unsafe {
                AddAccessAllowedAceEx(dacl, ACL_REVISION, 0, FILE_ALL_ACCESS, current_user.sid())
            },
            0
        );
        assert_ne!(
            unsafe {
                AddAccessAllowedAceEx(
                    dacl,
                    ACL_REVISION,
                    0,
                    FILE_GENERIC_READ,
                    world.as_ptr().cast_mut().cast(),
                )
            },
            0
        );
        assert!(unsafe { dacl_grants_untrusted_access(dacl, current_user.sid()) });
    }

    #[test]
    fn retained_directory_opens_private_single_link_children() {
        let temporary = tempfile::tempdir().expect("tempdir");
        let root = temporary.path().join("registry");
        let directory = open_private_state_directory(&root).expect("private directory");
        drop(directory);
        let directory = open_private_state_directory(&root).expect("reopen private directory");
        let file = open_private_state_child(&directory, "state.next", PrivateFileAccess::Create)
            .expect("private child");
        assert_eq!(
            winapi_util::file::information(&file)
                .expect("file information")
                .number_of_links(),
            1
        );
        assert!(private_state_child_exists(&directory, "state.next").expect("entry query"));
    }

    #[test]
    fn hard_link_is_rejected() {
        let temporary = tempfile::tempdir().expect("tempdir");
        let root = temporary.path().join("registry");
        let directory = open_private_state_directory(&root).expect("private directory");
        drop(
            open_private_state_child(&directory, "state", PrivateFileAccess::Create)
                .expect("private child"),
        );
        std::fs::hard_link(root.join("state"), root.join("other")).expect("create hard link");
        assert!(open_private_state_child(&directory, "state", PrivateFileAccess::Read).is_err());
    }

    #[test]
    fn retained_directory_pins_root_and_ancestor_until_drop() {
        let temporary = tempfile::tempdir().expect("tempdir");
        let ancestor = temporary.path().join("ancestor");
        std::fs::create_dir(&ancestor).expect("ancestor");
        let root = ancestor.join("registry");
        let directory = open_private_state_directory(&root).expect("private directory");
        assert!(std::fs::rename(&root, ancestor.join("moved-registry")).is_err());
        assert!(std::fs::rename(&ancestor, temporary.path().join("moved-ancestor")).is_err());

        // Pinning the owner directory must not prevent durable child replacement.
        let mut next =
            open_private_state_child(&directory, "state.next", PrivateFileAccess::Create)
                .expect("private child");
        std::io::Write::write_all(&mut next, b"committed").expect("write state");
        next.sync_all().expect("sync state");
        replace_private_state_child(&directory, "state.next", "state").expect("replace state");
        directory.sync_all().expect("sync directory");
        assert_eq!(
            std::fs::read(root.join("state")).expect("read state"),
            b"committed"
        );
        drop(next);
        drop(directory);
        let moved_root = ancestor.join("moved-registry");
        std::fs::rename(&root, &moved_root).expect("root released after drop");
        std::fs::rename(&ancestor, temporary.path().join("moved-ancestor"))
            .expect("ancestor released after drop");
    }

    #[test]
    fn replacement_reopens_exact_bytes_and_preserves_predecessor_on_failure() -> io::Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().join("private");
        let directory = open_private_state_directory(&root)?;
        let mut next =
            open_private_state_child(&directory, "state.next", PrivateFileAccess::Create)?;
        next.write_all(b"first durable generation")?;
        next.sync_all()?;
        replace_private_state_child(&directory, "state.next", "state.json")?;
        directory.sync_all()?;
        drop(next);
        assert!(!private_state_child_exists(&directory, "state.next")?);
        assert!(private_state_child_exists(&directory, "state.json")?);
        let before = std::fs::read(root.join("state.json"))?;
        assert!(replace_private_state_child(&directory, "absent.next", "state.json").is_err());
        assert_eq!(std::fs::read(root.join("state.json"))?, before);

        let mut next =
            open_private_state_child(&directory, "state.next", PrivateFileAccess::Create)?;
        next.write_all(b"second")?;
        next.sync_all()?;
        replace_private_state_child(&directory, "state.next", "state.json")?;
        directory.sync_all()?;
        drop(next);
        drop(directory);
        let reopened = open_private_state_directory(&root)?;
        let mut state = open_private_state_child(&reopened, "state.json", PrivateFileAccess::Read)?;
        let mut bytes = Vec::new();
        state.read_to_end(&mut bytes)?;
        assert_eq!(bytes, b"second");
        Ok(())
    }

    #[test]
    fn exclusive_owner_lock_contends_and_releases() -> io::Result<()> {
        let temp = tempfile::tempdir()?;
        let directory = open_private_state_directory(&temp.path().join("private"))?;
        let first = open_private_state_child(&directory, "owner.lock", PrivateFileAccess::Create)?;
        let second = open_private_state_child(&directory, "owner.lock", PrivateFileAccess::Create)?;
        first.try_lock().map_err(io::Error::from)?;
        assert!(second.try_lock().is_err());
        drop(first);
        second.try_lock().map_err(io::Error::from)?;
        Ok(())
    }

    #[test]
    fn hard_links_are_rejected_without_truncating_the_external_name() -> io::Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().join("private");
        let directory = open_private_state_directory(&root)?;
        let mut state =
            open_private_state_child(&directory, "state.next", PrivateFileAccess::Create)?;
        state.write_all(b"must remain unchanged")?;
        state.sync_all()?;
        drop(state);
        let external = temp.path().join("external");
        std::fs::hard_link(root.join("state.next"), &external)?;
        assert!(
            open_private_state_child(&directory, "state.next", PrivateFileAccess::Create).is_err()
        );
        assert!(private_state_child_exists(&directory, "state.next").is_err());
        assert!(replace_private_state_child(&directory, "state.next", "state.json").is_err());
        assert_eq!(std::fs::read(external)?, b"must remain unchanged");
        Ok(())
    }
}

#[cfg(test)]
#[path = "private_state_windows_security_tests.rs"]
mod security_tests;
