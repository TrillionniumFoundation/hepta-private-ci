//! Private Windows owner/DACL admission for retained SQLite files.
//!
//! Ordinary recovery never changes an existing object's ACL. Only the explicit
//! private-home preparation operation creates an absent directory with a
//! protected owner-only DACL. Existing directories are validated, not rewritten.

use super::ObjectKind;
use super::SqliteRecoveryError;
use super::windows_handles::raw;
use std::ffi::c_void;
use std::fs::File;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::ptr::NonNull;
use windows_sys::Win32::Foundation::ERROR_INSUFFICIENT_BUFFER;
use windows_sys::Win32::Foundation::ERROR_NO_TOKEN;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::ACCESS_ALLOWED_ACE;
use windows_sys::Win32::Security::ACE_HEADER;
use windows_sys::Win32::Security::ACL;
use windows_sys::Win32::Security::ACL_REVISION;
use windows_sys::Win32::Security::ACL_REVISION_INFORMATION;
use windows_sys::Win32::Security::ACL_SIZE_INFORMATION;
use windows_sys::Win32::Security::AclRevisionInformation;
use windows_sys::Win32::Security::AclSizeInformation;
use windows_sys::Win32::Security::AddAccessAllowedAceEx;
use windows_sys::Win32::Security::Authorization::GetSecurityInfo;
use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;
use windows_sys::Win32::Security::CONTAINER_INHERIT_ACE;
use windows_sys::Win32::Security::CreateWellKnownSid;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Security::GROUP_SECURITY_INFORMATION;
use windows_sys::Win32::Security::GetAce;
use windows_sys::Win32::Security::GetAclInformation;
use windows_sys::Win32::Security::GetLengthSid;
use windows_sys::Win32::Security::GetSecurityDescriptorControl;
use windows_sys::Win32::Security::GetTokenInformation;
use windows_sys::Win32::Security::InitializeAcl;
use windows_sys::Win32::Security::InitializeSecurityDescriptor;
use windows_sys::Win32::Security::IsValidAcl;
use windows_sys::Win32::Security::IsValidSecurityDescriptor;
use windows_sys::Win32::Security::IsValidSid;
use windows_sys::Win32::Security::OBJECT_INHERIT_ACE;
use windows_sys::Win32::Security::OWNER_SECURITY_INFORMATION;
use windows_sys::Win32::Security::SE_DACL_PROTECTED;
use windows_sys::Win32::Security::SECURITY_DESCRIPTOR;
use windows_sys::Win32::Security::SetSecurityDescriptorControl;
use windows_sys::Win32::Security::SetSecurityDescriptorDacl;
use windows_sys::Win32::Security::SetSecurityDescriptorOwner;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::Security::TOKEN_USER;
use windows_sys::Win32::Security::TokenUser;
use windows_sys::Win32::Security::WinBuiltinAdministratorsSid;
use windows_sys::Win32::Security::WinLocalSystemSid;
use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;
use windows_sys::Win32::System::SystemServices::SECURITY_DESCRIPTOR_REVISION;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::GetCurrentThread;
use windows_sys::Win32::System::Threading::OpenProcessToken;
use windows_sys::Win32::System::Threading::OpenThreadToken;

const MAX_SID_BYTES: usize = 68;
const MAX_TOKEN_BYTES: u32 = 64 * 1024;

#[track_caller]
fn failure<T>() -> Result<T, SqliteRecoveryError> {
    eprintln!(
        "Windows SQLite owner/DACL admission failed at {}",
        std::panic::Location::caller()
    );
    Err(SqliteRecoveryError::Indeterminate)
}

struct LocalDescriptor(*mut c_void);

impl Drop for LocalDescriptor {
    fn drop(&mut self) {
        // SAFETY: GetSecurityInfo allocated this one descriptor with LocalAlloc.
        if !self.0.is_null() {
            unsafe { LocalFree(self.0) };
        }
    }
}

struct RetainedAcl<'a> {
    _descriptor: &'a LocalDescriptor,
    pointer: NonNull<ACL>,
    bytes: &'a [u8],
    ace_count: u32,
    revision: u8,
}

impl<'a> RetainedAcl<'a> {
    // SAFETY: pointer is the non-null, IsValidAcl-checked DACL output from the
    // successful GetSecurityInfo call that allocated descriptor. No caller may
    // modify that allocation while this view is alive.
    unsafe fn from_descriptor(
        descriptor: &'a LocalDescriptor,
        pointer: NonNull<ACL>,
    ) -> Result<Self, SqliteRecoveryError> {
        let mut size = ACL_SIZE_INFORMATION::default();
        let mut revision = ACL_REVISION_INFORMATION::default();
        // SAFETY: the descriptor owns this validated ACL, and both outputs are
        // initialized structures with their exact SDK-prescribed buffer sizes.
        if unsafe {
            GetAclInformation(
                pointer.as_ptr(),
                (&mut size as *mut ACL_SIZE_INFORMATION).cast(),
                std::mem::size_of::<ACL_SIZE_INFORMATION>() as u32,
                AclSizeInformation,
            )
        } == 0
            || unsafe {
                GetAclInformation(
                    pointer.as_ptr(),
                    (&mut revision as *mut ACL_REVISION_INFORMATION).cast(),
                    std::mem::size_of::<ACL_REVISION_INFORMATION>() as u32,
                    AclRevisionInformation,
                )
            } == 0
        {
            return failure();
        }
        let allocated = size
            .AclBytesInUse
            .checked_add(size.AclBytesFree)
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        if size.AclBytesInUse < std::mem::size_of::<ACL>() as u32 || allocated > u32::from(u16::MAX)
        {
            return failure();
        }
        let revision =
            u8::try_from(revision.AclRevision).map_err(|_| SqliteRecoveryError::Indeterminate)?;
        // SAFETY: GetSecurityInfo owns a complete ACL in descriptor; the SDK
        // reports its initialized header and ACE bytes separately from unused
        // allocation space. The descriptor borrow retains that storage.
        let bytes = unsafe {
            std::slice::from_raw_parts(pointer.as_ptr().cast::<u8>(), size.AclBytesInUse as usize)
        };
        Ok(Self {
            _descriptor: descriptor,
            pointer,
            bytes,
            ace_count: size.AceCount,
            revision,
        })
    }

    fn ace(&self, index: u32) -> Result<&[u8], SqliteRecoveryError> {
        let mut pointer = std::ptr::null_mut();
        // SAFETY: this view retains the validated ACL and index comes from its
        // SDK-reported entry count. No returned pointer is dereferenced here.
        if unsafe { GetAce(self.pointer.as_ptr(), index, &mut pointer) } == 0 {
            return failure();
        }
        let pointer = NonNull::new(pointer).ok_or(SqliteRecoveryError::Indeterminate)?;
        let offset = (pointer.as_ptr() as usize)
            .checked_sub(self.bytes.as_ptr() as usize)
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        bounded_ace(self.bytes, offset)
    }
}

// GetAce's address is converted to an offset before this pure bounds parser.
// Only returned ACE bytes are interpreted; the ACL header remains opaque.
fn bounded_ace(acl: &[u8], offset: usize) -> Result<&[u8], SqliteRecoveryError> {
    if offset < std::mem::size_of::<ACL>() || offset % 4 != 0 {
        return failure();
    }
    let remaining = acl
        .get(offset..)
        .ok_or(SqliteRecoveryError::Indeterminate)?;
    let header = remaining
        .get(..std::mem::size_of::<ACE_HEADER>())
        .ok_or(SqliteRecoveryError::Indeterminate)?;
    let size = usize::from(u16::from_ne_bytes([header[2], header[3]]));
    // Unknown/callback/object ACE types are rejected, never ignored.
    if !matches!(header[0], 0 | 1) || size < 16 {
        return failure();
    }
    remaining
        .get(..size)
        .ok_or(SqliteRecoveryError::Indeterminate)
}

fn current_user() -> Result<Vec<u32>, SqliteRecoveryError> {
    let mut token = std::ptr::null_mut();
    // SAFETY: pseudo-handles refer to this process/thread and token is an output.
    let opened = unsafe {
        OpenThreadToken(
            GetCurrentThread(),
            TOKEN_QUERY,
            /*openasself*/ 1,
            &mut token,
        )
    };
    if opened == 0 {
        // Only the documented absence of impersonation permits the process token.
        if unsafe { GetLastError() } != ERROR_NO_TOKEN
            || unsafe { OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut token) } == 0
        {
            return failure();
        }
    }
    if token.is_null() {
        return failure();
    }
    // SAFETY: successful token creation transfers one owned handle.
    let token = unsafe { OwnedHandle::from_raw_handle(token) };
    let mut required = 0;
    // SAFETY: the first call intentionally provides no buffer to obtain its size.
    let sized = unsafe {
        GetTokenInformation(
            token.as_raw_handle(),
            TokenUser,
            std::ptr::null_mut(),
            /*tokeninformationlength*/ 0,
            &mut required,
        )
    };
    if sized != 0
        || unsafe { GetLastError() } != ERROR_INSUFFICIENT_BUFFER
        || required < std::mem::size_of::<TOKEN_USER>() as u32
        || required > MAX_TOKEN_BYTES
    {
        return failure();
    }
    let mut storage = vec![0_usize; (required as usize).div_ceil(std::mem::size_of::<usize>())];
    // SAFETY: usize storage has pointer alignment and at least required bytes.
    if unsafe {
        GetTokenInformation(
            token.as_raw_handle(),
            TokenUser,
            storage.as_mut_ptr().cast(),
            required,
            &mut required,
        )
    } == 0
    {
        return failure();
    }
    // SAFETY: a successful TokenUser query initialized this aligned TOKEN_USER.
    let user = unsafe { &*storage.as_ptr().cast::<TOKEN_USER>() };
    sid_words(user.User.Sid)
}

fn sid_words(sid: *mut c_void) -> Result<Vec<u32>, SqliteRecoveryError> {
    // SAFETY: callers use SID pointers returned by validated Windows structures.
    if sid.is_null() || unsafe { IsValidSid(sid) } == 0 {
        return failure();
    }
    let length = unsafe { GetLengthSid(sid) } as usize;
    if !(8..=MAX_SID_BYTES).contains(&length) || length % 4 != 0 {
        return failure();
    }
    let mut result = vec![0_u32; length / 4];
    // SAFETY: IsValidSid/GetLengthSid establish exactly length readable bytes.
    unsafe { std::ptr::copy_nonoverlapping(sid.cast::<u8>(), result.as_mut_ptr().cast(), length) };
    Ok(result)
}

fn well_known(kind: i32) -> Result<Vec<u32>, SqliteRecoveryError> {
    let mut storage = vec![0_u32; MAX_SID_BYTES / 4];
    let mut length = MAX_SID_BYTES as u32;
    // SAFETY: the aligned output buffer is MAX_SID_BYTES long and the domain is absent.
    if unsafe {
        CreateWellKnownSid(
            kind,
            std::ptr::null_mut(),
            storage.as_mut_ptr().cast(),
            &mut length,
        )
    } == 0
    {
        return failure();
    }
    sid_words(storage.as_mut_ptr().cast())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct SecuritySnapshot {
    owner: Vec<u32>,
    group: Vec<u32>,
    control: u16,
    revision: u32,
    acl_revision: u8,
    aces: Vec<Vec<u8>>,
}

pub(super) fn snapshot(file: &File) -> Result<SecuritySnapshot, SqliteRecoveryError> {
    let current = current_user()?;
    let system = well_known(WinLocalSystemSid)?;
    let administrators = well_known(WinBuiltinAdministratorsSid)?;
    let mut owner = std::ptr::null_mut();
    let mut group = std::ptr::null_mut();
    let mut dacl: *mut ACL = std::ptr::null_mut();
    let mut descriptor = std::ptr::null_mut();
    // SAFETY: GetSecurityInfo allocates the descriptor and its embedded SID/ACL
    // outputs. LocalDescriptor retains it throughout every following access.
    let status = unsafe {
        GetSecurityInfo(
            raw(file),
            SE_FILE_OBJECT,
            OWNER_SECURITY_INFORMATION | GROUP_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
            &mut owner,
            &mut group,
            &mut dacl,
            std::ptr::null_mut(),
            &mut descriptor,
        )
    };
    let descriptor = LocalDescriptor(descriptor);
    if status != ERROR_SUCCESS
        || descriptor.0.is_null()
        || unsafe { IsValidSecurityDescriptor(descriptor.0) } == 0
        || dacl.is_null()
        || unsafe { IsValidAcl(dacl) } == 0
    {
        return failure();
    }
    let owner = sid_words(owner)?;
    if owner != current {
        return failure();
    }
    let group = sid_words(group)?;
    let mut control = 0;
    let mut revision = 0;
    if unsafe { GetSecurityDescriptorControl(descriptor.0, &mut control, &mut revision) } == 0 {
        return failure();
    }
    let mut aces = Vec::new();
    let dacl = NonNull::new(dacl).ok_or(SqliteRecoveryError::Indeterminate)?;
    // SAFETY: the preceding successful GetSecurityInfo and validity checks
    // establish that this DACL belongs to the retained descriptor.
    let acl = unsafe { RetainedAcl::from_descriptor(&descriptor, dacl) }?;
    for index in 0..acl.ace_count {
        let ace = acl.ace(index)?;
        // Check the SID's own length against this ACE before asking SID APIs
        // to inspect it. A malformed final ACE must never cause an overread.
        let sid_header = &ace[8..16];
        let sid_length = 8 + usize::from(sid_header[1]) * 4;
        if sid_length > ace.len() - 8 || sid_length > MAX_SID_BYTES {
            return failure();
        }
        let sid = ace[8..].as_ptr().cast_mut().cast::<c_void>();
        let words = sid_words(sid)?;
        if 8 + words.len() * 4 > ace.len() {
            return failure();
        }
        // SYSTEM/Administrators are the privileged local principals analogous
        // to the Unix root override. No ordinary other user/group is admitted,
        // including inherit-only grants that would expose later sidecars.
        if ace[0] == 0 && words != current && words != system && words != administrators {
            // Diagnostics use only the bounded ACE/SID copies already validated above.
            // This branch still rejects the same principal and returns the same error.
            let pid = std::process::id();
            let ace_count = acl.ace_count;
            let flags = ace[1];
            let mask = u32::from_ne_bytes([ace[4], ace[5], ace[6], ace[7]]);
            eprintln!(
                "Windows SQLite disallowed allow ACE v1: pid={pid} index={index} \
                 count={ace_count} flags={flags:#04x} mask={mask:#010x} \
                 control={control:#06x} token_sid_words={current:08x?} \
                 owner_sid_words={owner:08x?} ace_sid_words={words:08x?}"
            );
            return failure();
        }
        aces.push(ace.to_vec());
    }
    Ok(SecuritySnapshot {
        owner,
        group,
        control,
        revision,
        acl_revision: acl.revision,
        aces,
    })
}

pub(super) struct PrivateSecurity {
    _sid: Vec<u32>,
    _acl: Vec<u32>,
    pub(super) descriptor: SECURITY_DESCRIPTOR,
}

impl PrivateSecurity {
    pub(super) fn new(kind: ObjectKind) -> Result<Self, SqliteRecoveryError> {
        let mut sid = current_user()?;
        let acl_bytes = std::mem::size_of::<ACL>() + std::mem::size_of::<ACCESS_ALLOWED_ACE>() - 4
            + sid.len() * 4;
        let mut acl = vec![0_u32; acl_bytes.div_ceil(4)];
        let mut descriptor = SECURITY_DESCRIPTOR::default();
        let flags = match kind {
            ObjectKind::PrivateDirectory => CONTAINER_INHERIT_ACE | OBJECT_INHERIT_ACE,
            ObjectKind::PrivateFile => 0,
        };
        // SAFETY: SID/ACL buffers are aligned and remain heap-owned by the
        // returned value; the absolute descriptor only points into those buffers.
        let success = unsafe {
            InitializeAcl(
                acl.as_mut_ptr().cast(),
                (acl.len() * 4) as u32,
                ACL_REVISION,
            ) != 0
                && AddAccessAllowedAceEx(
                    acl.as_mut_ptr().cast(),
                    ACL_REVISION,
                    flags,
                    FILE_ALL_ACCESS,
                    sid.as_mut_ptr().cast(),
                ) != 0
                && InitializeSecurityDescriptor(
                    (&mut descriptor as *mut SECURITY_DESCRIPTOR).cast(),
                    SECURITY_DESCRIPTOR_REVISION,
                ) != 0
                && SetSecurityDescriptorOwner(
                    (&mut descriptor as *mut SECURITY_DESCRIPTOR).cast(),
                    sid.as_mut_ptr().cast(),
                    /*bownerdefaulted*/ 0,
                ) != 0
                && SetSecurityDescriptorDacl(
                    (&mut descriptor as *mut SECURITY_DESCRIPTOR).cast(),
                    /*bdaclpresent*/ 1,
                    acl.as_mut_ptr().cast(),
                    /*bdacldefaulted*/ 0,
                ) != 0
                && SetSecurityDescriptorControl(
                    (&mut descriptor as *mut SECURITY_DESCRIPTOR).cast(),
                    SE_DACL_PROTECTED,
                    SE_DACL_PROTECTED,
                ) != 0
        };
        if !success {
            return failure();
        }
        Ok(Self {
            _sid: sid,
            _acl: acl,
            descriptor,
        })
    }
}

#[cfg(test)]
#[path = "sqlite_windows_security_tests.rs"]
mod tests;
