//! Create-only, bounded raw sidecars for the existing locked control journal.
//! The journal's containing namespace must be controlled by this same owner.
//! This is not a held artifact lease against hostile same-uid path replacement.
//! Reads compare directory/path/descriptor identities before reading payload;
//! they never repair, overwrite, delete, or finalize an interrupted write.

#[cfg(unix)]
use std::fs;
use std::fs::File;
#[cfg(unix)]
use std::fs::OpenOptions;
#[cfg(unix)]
use std::io::Read;
#[cfg(unix)]
use std::io::Seek;
#[cfg(unix)]
use std::io::SeekFrom;
#[cfg(unix)]
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

use super::Error;
use super::MAX_F32_RAW_BYTES_V1;

pub(super) fn require_platform() -> Result<(), Error> {
    if cfg!(unix) {
        Ok(())
    } else {
        Err(Error::InvalidIdentity("f32 sidecar requires Unix directory durability"))
    }
}

pub(super) fn sidecar_path(journal: &Path, digest: &str) -> Result<PathBuf, Error> {
    super::validate_digest(digest, "f32 sidecar name")?;
    let name = journal.file_name().ok_or(Error::InvalidIdentity("f32 journal filename"))?;
    let mut directory_name = name.to_os_string();
    directory_name.push(".f32-raw-v1");
    Ok(journal.with_file_name(directory_name).join(format!("{digest}.raw")))
}

#[cfg(unix)]
fn same_object(left: &fs::Metadata, right: &fs::Metadata) -> bool {
    use std::os::unix::fs::MetadataExt;
    left.dev() == right.dev() && left.ino() == right.ino()
}

#[cfg(unix)]
fn same_payload_snapshot(left: &fs::Metadata, right: &fs::Metadata) -> bool {
    use std::os::unix::fs::MetadataExt;
    same_object(left, right)
        && left.len() == right.len()
        && left.mtime() == right.mtime()
        && left.mtime_nsec() == right.mtime_nsec()
        && left.ctime() == right.ctime()
        && left.ctime_nsec() == right.ctime_nsec()
        && left.mode() == right.mode()
        && left.nlink() == right.nlink()
        && left.uid() == right.uid()
}

#[cfg(unix)]
fn check_directory(metadata: &fs::Metadata, journal: &File) -> Result<(), Error> {
    use std::os::unix::fs::MetadataExt;
    if !metadata.file_type().is_dir()
        || metadata.mode() & 0o777 != 0o700
        || metadata.uid() != journal.metadata()?.uid()
    {
        return Err(Error::InvalidIdentity("f32 sidecar directory ownership/type/mode"));
    }
    Ok(())
}

#[cfg(unix)]
fn check_payload(metadata: &fs::Metadata, journal: &File) -> Result<(), Error> {
    use std::os::unix::fs::MetadataExt;
    if !metadata.file_type().is_file()
        || metadata.mode() & 0o777 != 0o600
        || metadata.nlink() != 1
        || metadata.uid() != journal.metadata()?.uid()
    {
        return Err(Error::InvalidIdentity("f32 sidecar ownership/type/mode/link"));
    }
    if metadata.len() > MAX_F32_RAW_BYTES_V1 as u64 {
        return Err(Error::CapacityExceeded);
    }
    Ok(())
}

#[cfg(unix)]
fn checked_directory(
    root: &Path,
    journal: &File,
    create: bool,
) -> Result<Option<(File, fs::Metadata)>, Error> {
    use std::os::unix::fs::DirBuilderExt;
    let mut created = false;
    let path_metadata = match fs::symlink_metadata(root) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound && !create => return Ok(None),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            // A concurrent creator is not silently adopted by this write.
            fs::DirBuilder::new().mode(0o700).create(root)?;
            created = true;
            fs::symlink_metadata(root)?
        }
        Err(error) => return Err(error.into()),
    };
    check_directory(&path_metadata, journal)?;
    let directory = File::open(root)?;
    let descriptor_metadata = directory.metadata()?;
    check_directory(&descriptor_metadata, journal)?;
    if !same_object(&path_metadata, &descriptor_metadata) {
        return Err(Error::Conflict);
    }
    if created {
        directory.sync_all()?;
        let parent = root.parent().filter(|p| !p.as_os_str().is_empty())
            .unwrap_or_else(|| Path::new("."));
        File::open(parent)?.sync_all()?;
    }
    Ok(Some((directory, descriptor_metadata)))
}

#[cfg(unix)]
fn verify_directory_path(
    root: &Path,
    directory: &File,
    original: &fs::Metadata,
    journal: &File,
) -> Result<(), Error> {
    let path_metadata = fs::symlink_metadata(root)?;
    let descriptor_metadata = directory.metadata()?;
    check_directory(&path_metadata, journal)?;
    check_directory(&descriptor_metadata, journal)?;
    if !same_object(original, &path_metadata) || !same_object(original, &descriptor_metadata) {
        return Err(Error::Conflict);
    }
    Ok(())
}

#[cfg(unix)]
pub(super) fn write_once(
    journal_path: &Path,
    journal: &File,
    digest: &str,
    raw: &[u8],
) -> Result<(), Error> {
    use std::os::unix::fs::OpenOptionsExt;
    if raw.len() > MAX_F32_RAW_BYTES_V1 {
        return Err(Error::CapacityExceeded);
    }
    let path = sidecar_path(journal_path, digest)?;
    let root = path.parent().ok_or(Error::InvalidIdentity("f32 sidecar parent"))?;
    let (directory, root_metadata) = checked_directory(root, journal, true)?
        .ok_or(Error::InvalidIdentity("f32 sidecar directory missing"))?;
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&path)?;
    let created_metadata = file.metadata()?;
    check_payload(&created_metadata, journal)?;
    let path_metadata = fs::symlink_metadata(&path)?;
    check_payload(&path_metadata, journal)?;
    if !same_object(&created_metadata, &path_metadata) {
        return Err(Error::Conflict);
    }
    verify_directory_path(root, &directory, &root_metadata, journal)?;
    for (index, chunk) in raw.chunks(65_536).enumerate() {
        file.write_all(chunk)?;
        #[cfg(test)]
        if index == 0 {
            super::tests::pause_at("after_raw_chunk");
        }
        #[cfg(not(test))]
        let _ = index;
    }
    file.flush()?;
    file.sync_all()?;
    directory.sync_all()?;
    verify_directory_path(root, &directory, &root_metadata, journal)?;
    file.seek(SeekFrom::Start(0))?;
    let before = file.metadata()?;
    check_payload(&before, journal)?;
    let mut returned = Vec::with_capacity(raw.len());
    (&mut file).take(MAX_F32_RAW_BYTES_V1 as u64 + 1).read_to_end(&mut returned)?;
    let after = file.metadata()?;
    let current_path = fs::symlink_metadata(&path)?;
    check_payload(&after, journal)?;
    check_payload(&current_path, journal)?;
    if returned.len() > MAX_F32_RAW_BYTES_V1 {
        return Err(Error::CapacityExceeded);
    }
    if !same_payload_snapshot(&before, &after)
        || !same_payload_snapshot(&after, &current_path)
        || returned.as_slice() != raw
    {
        return Err(Error::Conflict);
    }
    verify_directory_path(root, &directory, &root_metadata, journal)?;
    Ok(())
}

#[cfg(unix)]
pub(super) fn read_original(
    journal_path: &Path,
    journal: &File,
    digest: &str,
) -> Result<Option<Vec<u8>>, Error> {
    let path = sidecar_path(journal_path, digest)?;
    let root = path.parent().ok_or(Error::InvalidIdentity("f32 sidecar parent"))?;
    let Some((directory, root_metadata)) = checked_directory(root, journal, false)? else {
        return Ok(None);
    };
    let path_metadata = match fs::symlink_metadata(&path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            verify_directory_path(root, &directory, &root_metadata, journal)?;
            return Ok(None);
        }
        Err(error) => return Err(error.into()),
    };
    check_payload(&path_metadata, journal)?;
    let mut file = File::open(&path)?;
    let before = file.metadata()?;
    check_payload(&before, journal)?;
    // A changed inode, link or type is rejected before any payload read.
    if !same_payload_snapshot(&path_metadata, &before) {
        return Err(Error::Conflict);
    }
    verify_directory_path(root, &directory, &root_metadata, journal)?;
    let mut raw = Vec::with_capacity(before.len() as usize);
    (&mut file).take(MAX_F32_RAW_BYTES_V1 as u64 + 1).read_to_end(&mut raw)?;
    let after = file.metadata()?;
    let current_path = fs::symlink_metadata(&path)?;
    check_payload(&after, journal)?;
    check_payload(&current_path, journal)?;
    if raw.len() > MAX_F32_RAW_BYTES_V1 {
        return Err(Error::CapacityExceeded);
    }
    if !same_payload_snapshot(&before, &after)
        || !same_payload_snapshot(&after, &current_path)
        || raw.len() as u64 != after.len()
    {
        return Err(Error::Conflict);
    }
    verify_directory_path(root, &directory, &root_metadata, journal)?;
    Ok(Some(raw))
}

#[cfg(not(unix))]
pub(super) fn write_once(
    _journal_path: &Path, _journal: &File, _digest: &str, _raw: &[u8],
) -> Result<(), Error> {
    require_platform()
}

#[cfg(not(unix))]
pub(super) fn read_original(
    _journal_path: &Path, _journal: &File, _digest: &str,
) -> Result<Option<Vec<u8>>, Error> {
    require_platform()?;
    Ok(None)
}
