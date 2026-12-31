use super::super::SqliteConfig;
use super::super::windows_bootstrap;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::test_support::PathExt;
use std::ffi::c_void;
use std::fs::OpenOptions;
use std::os::windows::ffi::OsStrExt;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::path::Path;
use std::path::PathBuf;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::Authorization::ConvertStringSecurityDescriptorToSecurityDescriptorW;
use windows_sys::Win32::Security::Authorization::SDDL_REVISION_1;
use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;
use windows_sys::Win32::Security::Authorization::SetSecurityInfo;
use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Security::GetSecurityDescriptorDacl;
use windows_sys::Win32::Security::PROTECTED_DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::READ_CONTROL;
use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;
use windows_sys::Win32::System::IO::DeviceIoControl;
use windows_sys::Win32::System::Ioctl::FSCTL_SET_REPARSE_POINT;
use windows_sys::Win32::System::SystemServices::IO_REPARSE_TAG_MOUNT_POINT;

pub(super) struct Fixture {
    root: PathBuf,
    pub(super) home: PathBuf,
    pub(super) database: PathBuf,
    pub(super) config: SqliteConfig,
}

impl Fixture {
    pub(super) fn new() -> anyhow::Result<Self> {
        // Other tests create entries in the process-wide temporary directory.
        // Give this fixture its own parent before the production creator takes
        // an immutable snapshot; keep every metadata and owner/DACL check.
        let root = unique_temp_dir();
        std::fs::create_dir(&root)?;
        let cleanup = scopeguard::guard(root, |path| {
            let _ = std::fs::remove_dir_all(path);
        });
        let parent = cleanup.canonicalize()?;
        SqliteConfig::prepare_private_recovery_directory(&parent)?;
        let home = parent.join("home");
        SqliteConfig::prepare_private_recovery_directory(&home)?;
        let home = home.canonicalize()?;
        let database = home.join("recovery.sqlite3");
        let config = SqliteConfig::new_for_testing(home.as_path().abs());
        Ok(Self {
            root: scopeguard::ScopeGuard::into_inner(cleanup),
            home,
            database,
            config,
        })
    }

    pub(super) fn write(&self, path: &Path, bytes: &[u8]) -> anyhow::Result<()> {
        windows_bootstrap::write_private(path, bytes)?;
        Ok(())
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

struct LocalDescriptor(*mut c_void);

impl Drop for LocalDescriptor {
    fn drop(&mut self) {
        // SAFETY: ConvertStringSecurityDescriptor allocated this descriptor.
        if !self.0.is_null() {
            unsafe { LocalFree(self.0) };
        }
    }
}

pub(super) fn grant_everyone_access(path: &Path) -> anyhow::Result<()> {
    let file = OpenOptions::new()
        .access_mode(READ_CONTROL | WRITE_DAC)
        .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS)
        .open(path)?;
    let sddl: Vec<u16> = "D:P(A;;GA;;;WD)\0".encode_utf16().collect();
    let mut descriptor = std::ptr::null_mut();
    // SAFETY: the NUL-terminated SDDL remains live and the descriptor is owned
    // by the LocalFree guard before any subsequent fallible operation.
    let result = unsafe {
        ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl.as_ptr(),
            SDDL_REVISION_1,
            &mut descriptor,
            std::ptr::null_mut(),
        )
    };
    let descriptor = LocalDescriptor(descriptor);
    anyhow::ensure!(
        result != 0 && !descriptor.0.is_null(),
        "build widened test DACL"
    );
    let mut present = 0;
    let mut defaulted = 0;
    let mut dacl = std::ptr::null_mut();
    // SAFETY: the validated SDK-produced descriptor outlives both calls.
    anyhow::ensure!(
        unsafe { GetSecurityDescriptorDacl(descriptor.0, &mut present, &mut dacl, &mut defaulted) }
            != 0
            && present != 0
            && !dacl.is_null(),
        "obtain widened test DACL"
    );
    let result = unsafe {
        SetSecurityInfo(
            file.as_raw_handle(),
            SE_FILE_OBJECT,
            DACL_SECURITY_INFORMATION | PROTECTED_DACL_SECURITY_INFORMATION,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            dacl,
            std::ptr::null_mut(),
        )
    };
    anyhow::ensure!(
        result == ERROR_SUCCESS,
        "install widened test DACL: {result}"
    );
    Ok(())
}

/// Create a real directory junction. This does not require the symbolic-link
/// privilege, and an inability to create it fails the test rather than skipping.
pub(super) fn junction(path: &Path, target: &Path) -> anyhow::Result<()> {
    SqliteConfig::prepare_private_recovery_directory(path)?;
    let canonical = target.canonicalize()?;
    let target: Vec<u16> = canonical.as_os_str().encode_wide().collect();
    let prefix: Vec<u16> = r"\\?\".encode_utf16().collect();
    anyhow::ensure!(
        target.starts_with(&prefix),
        "canonical verbatim junction destination"
    );
    let mut substitute: Vec<u16> = r"\??\".encode_utf16().collect();
    substitute.extend_from_slice(&target[prefix.len()..]);
    let substitute_bytes = u16::try_from(substitute.len() * 2)?;
    let print_bytes = u16::try_from(target.len() * 2)?;
    let print_offset = substitute_bytes
        .checked_add(2)
        .ok_or_else(|| anyhow::anyhow!("junction name size"))?;
    let data_length = 8_u16
        .checked_add(print_offset)
        .and_then(|n| n.checked_add(print_bytes))
        .and_then(|n| n.checked_add(2))
        .ok_or_else(|| anyhow::anyhow!("junction data size"))?;
    let mut data = Vec::new();
    data.extend_from_slice(&IO_REPARSE_TAG_MOUNT_POINT.to_le_bytes());
    data.extend_from_slice(&data_length.to_le_bytes());
    data.extend_from_slice(&0_u16.to_le_bytes());
    for value in [0_u16, substitute_bytes, print_offset, print_bytes] {
        data.extend_from_slice(&value.to_le_bytes());
    }
    for unit in substitute.into_iter().chain([0]).chain(target).chain([0]) {
        data.extend_from_slice(&unit.to_le_bytes());
    }
    anyhow::ensure!(
        data.len() == usize::from(data_length) + 8,
        "complete mount-point reparse buffer"
    );
    let file = OpenOptions::new()
        .access_mode(FILE_GENERIC_WRITE)
        .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE)
        .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
        .open(path)?;
    let mut returned = 0;
    // SAFETY: this serializes the documented mount-point REPARSE_DATA_BUFFER,
    // with both length-delimited UTF-16 names and terminators inside data.
    if unsafe {
        DeviceIoControl(
            file.as_raw_handle(),
            FSCTL_SET_REPARSE_POINT,
            data.as_ptr().cast(),
            u32::try_from(data.len())?,
            std::ptr::null_mut(),
            /*noutbuffersize*/ 0,
            &mut returned,
            std::ptr::null_mut(),
        )
    } == 0
    {
        return Err(std::io::Error::last_os_error().into());
    }
    Ok(())
}
