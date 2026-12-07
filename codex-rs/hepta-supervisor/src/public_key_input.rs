//! Bounded public-key file input shared by the supervisor's two binary callers.
//! Public readability is allowed; this reader binds the opened file rather than
//! imposing private-key permissions on public verifier material.

use std::fs::OpenOptions;
use std::io::Read;
use std::path::Path;

const MAX_PUBLIC_KEY_INPUT_BYTES: u64 = 8_192;

pub(crate) fn read(path: &Path, label: &str) -> anyhow::Result<Vec<u8>> {
    let validated = std::fs::symlink_metadata(path)?;
    if !validated.file_type().is_file() || validated.file_type().is_symlink() {
        anyhow::bail!("{label} must be a bounded regular non-symlink file");
    }
    if validated.len() > MAX_PUBLIC_KEY_INPUT_BYTES {
        anyhow::bail!("{label} exceeds {MAX_PUBLIC_KEY_INPUT_BYTES} bytes");
    }

    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
        options.custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);
    }
    let file = options.open(path)?;
    let opened = file.metadata()?;
    if !opened.file_type().is_file() || opened.file_type().is_symlink() {
        anyhow::bail!("opened {label} must be a bounded regular non-symlink file");
    }
    if opened.len() > MAX_PUBLIC_KEY_INPUT_BYTES {
        anyhow::bail!("opened {label} exceeds {MAX_PUBLIC_KEY_INPUT_BYTES} bytes");
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if opened.dev() != validated.dev() || opened.ino() != validated.ino() {
            anyhow::bail!("{label} changed during descriptor binding");
        }
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        use std::os::windows::io::AsRawHandle;
        use windows_sys::Win32::Foundation::HANDLE;
        use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;
        use windows_sys::Win32::Storage::FileSystem::FILE_TYPE_DISK;
        use windows_sys::Win32::Storage::FileSystem::GetFileType;

        // SAFETY: file owns this handle for the duration of the query.
        let file_type = unsafe { GetFileType(file.as_raw_handle() as HANDLE) };
        if file_type != FILE_TYPE_DISK
            || opened.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
        {
            anyhow::bail!("opened {label} must be a regular disk file without reparse points");
        }
    }

    let mut bytes = Vec::new();
    file.take(MAX_PUBLIC_KEY_INPUT_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_PUBLIC_KEY_INPUT_BYTES {
        anyhow::bail!("{label} grew beyond {MAX_PUBLIC_KEY_INPUT_BYTES} bytes");
    }
    Ok(bytes)
}
