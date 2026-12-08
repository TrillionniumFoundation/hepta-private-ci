//! Private descriptor-relative files for explicitly new research namespaces.
use super::*;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::os::fd::AsRawFd;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;

pub(super) fn validate_paths(paths: &ResearchLearningPathsV1) -> Result<()> {
    for path in [&paths.data_directory, &paths.custody_directory] {
        if !path.is_absolute()
            || path.file_name().is_none()
            || path.components().any(|part| {
                matches!(
                    part,
                    std::path::Component::ParentDir | std::path::Component::CurDir
                )
            })
        {
            return Err("explicit normalized absolute research paths required".into());
        }
        let parent = path.parent().ok_or("research parent absent")?;
        if std::fs::canonicalize(parent)? != parent {
            return Err("research parent must be explicit without symlink aliases".into());
        }
    }
    if paths.data_directory.starts_with(&paths.custody_directory)
        || paths.custody_directory.starts_with(&paths.data_directory)
    {
        return Err("research ledger and independent custody roots must be separate".into());
    }
    Ok(())
}
pub(super) fn open_root(path: &Path) -> Result<File> {
    let file = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags((OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC).bits() as i32)
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_dir() || metadata.permissions().mode() & 0o077 != 0 {
        return Err("private research directory required".into());
    }
    Ok(file)
}
pub(super) fn create_root(path: &Path) -> Result<File> {
    std::fs::DirBuilder::new().mode(0o700).create(path)?;
    File::open(path.parent().ok_or("new research parent absent")?)?.sync_all()?;
    open_root(path)
}
pub(super) fn create_directory(root: &File, name: &str) -> Result<File> {
    rustix::fs::mkdirat(root, name, Mode::RUSR | Mode::WUSR | Mode::XUSR)?;
    root.sync_all()?;
    open_directory(root, name)
}
pub(super) fn open_directory(root: &File, name: &str) -> Result<File> {
    let file: File = rustix::fs::openat(
        root,
        name,
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
        Mode::empty(),
    )?
    .into();
    let metadata = file.metadata()?;
    if metadata.permissions().mode() & 0o077 != 0 || metadata.uid() != root.metadata()?.uid() {
        return Err("research child directory must retain its private owner".into());
    }
    Ok(file)
}
pub(super) fn create_file(root: &File, name: &str) -> Result<File> {
    Ok(rustix::fs::openat(
        root,
        name,
        OFlags::RDWR | OFlags::CREATE | OFlags::EXCL | OFlags::NOFOLLOW | OFlags::CLOEXEC,
        Mode::RUSR | Mode::WUSR,
    )?
    .into())
}
pub(super) fn open_file(root: &File, name: &str) -> Result<File> {
    let file: File = rustix::fs::openat(
        root,
        name,
        OFlags::RDWR | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
        Mode::empty(),
    )?
    .into();
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.nlink() != 1
        || metadata.permissions().mode() & 0o077 != 0
        || metadata.uid() != root.metadata()?.uid()
    {
        return Err("single-link private research record required".into());
    }
    Ok(file)
}
pub(super) fn read(root: &File, name: &str, bound: usize) -> Result<Vec<u8>> {
    let file = open_file(root, name)?;
    if file.metadata()?.len() > bound as u64 {
        return Err("research record exceeds declared bound".into());
    }
    let mut bytes = Vec::new();
    file.take(bound as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > bound {
        return Err("research record grew beyond its bound".into());
    }
    Ok(bytes)
}
pub(super) fn write_new(root: &File, name: &str, bytes: &[u8]) -> Result<()> {
    use std::io::Write;
    let mut file = create_file(root, name)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    root.sync_all()?;
    Ok(())
}
pub(super) fn new_key(custody: &File, label: &str) -> Result<ed25519_dalek::SigningKey> {
    let mut file = create_file(custody, &format!("{label}.seed"))?;
    // Only newly created files receive OS randomness. No deterministic seed,
    // secret JSON, stdout, or caller-selected byte string is accepted here.
    let mut random = File::open("/dev/urandom")?.take(32);
    if std::io::copy(&mut random, &mut file)? != 32 {
        return Err("OS random key initialization incomplete".into());
    }
    file.sync_all()?;
    custody.sync_all()?;
    file.seek(SeekFrom::Start(0))?;
    Ok(codex_hepta_supervisor::load_signing_key_from_fd(
        file.as_raw_fd(),
    )?)
}
