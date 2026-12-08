//! Bounded private profile input bound to opened Unix descriptors.

use crate::ProcessDriverError;
use std::path::Path;

pub(super) const MAX_PROFILE_BYTES: u64 = 1 << 20;

#[cfg(unix)]
pub(super) fn read(path: &Path) -> Result<Vec<u8>, ProcessDriverError> {
    use rustix::fs::AtFlags;
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::fs::File;
    use std::io::Read;
    use std::os::unix::fs::MetadataExt;
    use std::path::Component;

    if !path.is_absolute() {
        return Err(invalid("profile path must be absolute"));
    }
    let mut names = Vec::new();
    for component in path.components() {
        match component {
            Component::RootDir => {}
            Component::Normal(name) => names.push(name.to_os_string()),
            _ => return Err(invalid("profile path contains a non-physical component")),
        }
    }
    let leaf = names
        .pop()
        .ok_or_else(|| invalid("profile path has no file name"))?;
    let directory_flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let root: File = rustix::fs::open("/", directory_flags, Mode::empty())
        .map_err(io)?
        .into();
    let mut directories = vec![root];
    for name in &names {
        let parent = directories
            .last()
            .ok_or_else(|| invalid("missing profile parent"))?;
        let child: File = rustix::fs::openat(parent, name, directory_flags, Mode::empty())
            .map_err(io)?
            .into();
        directories.push(child);
    }
    let parent = directories
        .last()
        .ok_or_else(|| invalid("missing profile parent"))?;
    let mut file: File = rustix::fs::openat(
        parent,
        &leaf,
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
        Mode::empty(),
    )
    .map_err(io)?
    .into();
    let before = file.metadata().map_err(ProcessDriverError::from)?;
    if !before.is_file()
        || before.nlink() != 1
        || before.uid() != rustix::process::geteuid().as_raw()
        || before.mode() & 0o777 != 0o600
        || before.len() > MAX_PROFILE_BYTES
    {
        return Err(invalid(
            "profile must be an owned private bounded regular file with one link",
        ));
    }
    #[cfg(test)]
    tests::after_open();
    let mut bytes = Vec::new();
    file.by_ref()
        .take(MAX_PROFILE_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(ProcessDriverError::from)?;
    let after = file.metadata().map_err(ProcessDriverError::from)?;
    if bytes.is_empty()
        || bytes.len() as u64 > MAX_PROFILE_BYTES
        || before.len() != after.len()
        || after.len() != bytes.len() as u64
        || before.mtime() != after.mtime()
        || before.mtime_nsec() != after.mtime_nsec()
        || before.ctime() != after.ctime()
        || before.ctime_nsec() != after.ctime_nsec()
        || after.nlink() != 1
        || after.uid() != before.uid()
        || after.mode() != before.mode()
    {
        return Err(invalid("profile changed or grew during its bounded read"));
    }
    for (index, name) in names.iter().enumerate() {
        let named =
            rustix::fs::statat(&directories[index], name, AtFlags::SYMLINK_NOFOLLOW).map_err(io)?;
        let opened = rustix::fs::fstat(&directories[index + 1]).map_err(io)?;
        if named.st_dev != opened.st_dev || named.st_ino != opened.st_ino || opened.st_nlink == 0 {
            return Err(invalid("profile parent was replaced during its read"));
        }
    }
    let named = rustix::fs::statat(parent, &leaf, AtFlags::SYMLINK_NOFOLLOW).map_err(io)?;
    let opened = rustix::fs::fstat(&file).map_err(io)?;
    if named.st_dev != opened.st_dev || named.st_ino != opened.st_ino || opened.st_nlink != 1 {
        return Err(invalid("profile file was replaced during its read"));
    }
    Ok(bytes)
}

#[cfg(unix)]
fn io(error: rustix::io::Errno) -> ProcessDriverError {
    ProcessDriverError::from(std::io::Error::from(error))
}

#[cfg(not(unix))]
pub(super) fn read(_path: &Path) -> Result<Vec<u8>, ProcessDriverError> {
    Err(invalid(
        "fleet process profiles require the supported Unix process host",
    ))
}

fn invalid(message: &str) -> ProcessDriverError {
    ProcessDriverError::new(message)
}

#[cfg(all(test, unix))]
#[path = "fleet_profile_file_tests.rs"]
mod tests;
