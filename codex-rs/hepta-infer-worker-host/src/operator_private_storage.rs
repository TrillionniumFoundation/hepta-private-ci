//! Create-only private attempt files under pinned Unix directory descriptors.

use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;

use rustix::fs::Mode;
use rustix::fs::OFlags;
use rustix::fs::mkdirat;
use rustix::fs::open;
use rustix::fs::openat;

use super::operator_action_sample::OperatorResult;

pub(crate) struct PrivateOperatorDirectoryV1 {
    file: File,
    path: PathBuf,
}

impl PrivateOperatorDirectoryV1 {
    pub(crate) fn create(path: &Path) -> OperatorResult<Self> {
        let parent = path.parent().ok_or("operator directory has no parent")?;
        let name = path
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or("invalid directory name")?;
        let owner = Self::open_existing(parent)?;
        owner.child(name)
    }

    pub(crate) fn open_existing(path: &Path) -> OperatorResult<Self> {
        if !path.is_absolute() || path.canonicalize()? != path {
            return Err("operator directory must be canonical and absolute".into());
        }
        let file = File::from(open(
            path,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )?);
        let value = Self {
            file,
            path: path.into(),
        };
        value.check()?;
        Ok(value)
    }

    pub(crate) fn child(&self, name: &str) -> OperatorResult<Self> {
        self.check()?;
        check_name(name)?;
        mkdirat(&self.file, name, Mode::RWXU)?;
        let file = File::from(openat(
            &self.file,
            name,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )?);
        let child = Self {
            file,
            path: self.path.join(name),
        };
        child.check()?;
        child.file.sync_all()?;
        self.file.sync_all()?;
        self.check()?;
        Ok(child)
    }

    pub(crate) fn check(&self) -> OperatorResult<()> {
        let meta = self.file.metadata()?;
        let named = std::fs::symlink_metadata(&self.path)?;
        if !meta.is_dir()
            || meta.uid() != rustix::process::geteuid().as_raw()
            || meta.mode() & 0o777 != 0o700
            || meta.nlink() == 0
            || !named.is_dir()
            || named.dev() != meta.dev()
            || named.ino() != meta.ino()
        {
            return Err("operator directory identity, ownership or privacy changed".into());
        }
        Ok(())
    }

    pub(crate) fn descriptor(&self) -> OperatorResult<File> {
        self.check()?;
        Ok(self.file.try_clone()?)
    }
    pub(crate) fn path(&self) -> &Path {
        &self.path
    }

    pub(crate) fn create_file(&self, name: &str) -> OperatorResult<File> {
        self.check()?;
        check_name(name)?;
        let file = File::from(openat(
            &self.file,
            name,
            OFlags::RDWR
                | OFlags::CREATE
                | OFlags::EXCL
                | OFlags::NOFOLLOW
                | OFlags::CLOEXEC
                | OFlags::NONBLOCK,
            Mode::RUSR | Mode::WUSR,
        )?);
        check_private_file(&file)?;
        self.file.sync_all()?;
        self.check()?;
        Ok(file)
    }

    pub(crate) fn open_file(&self, name: &str) -> OperatorResult<File> {
        self.check()?;
        check_name(name)?;
        let file = File::from(openat(
            &self.file,
            name,
            OFlags::RDWR | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
            Mode::empty(),
        )?);
        check_private_file(&file)?;
        self.check()?;
        Ok(file)
    }

    pub(crate) fn read_file(&self, name: &str, maximum: usize) -> OperatorResult<Vec<u8>> {
        let mut file = self.open_file(name)?;
        let length = file.metadata()?.len();
        if length > maximum as u64 {
            return Err("private operator read exceeds its bound".into());
        }
        let mut bytes = Vec::new();
        Read::by_ref(&mut file)
            .take(maximum as u64 + 1)
            .read_to_end(&mut bytes)?;
        check_private_file(&file)?;
        if bytes.len() as u64 != length || file.metadata()?.len() != length {
            return Err("private file changed during read".into());
        }
        self.check()?;
        Ok(bytes)
    }

    pub(crate) fn write_new(&self, name: &str, bytes: &[u8]) -> OperatorResult<()> {
        if bytes.len() > 32 * 1_048_576 {
            return Err("private attempt file capacity exceeded".into());
        }
        let mut file = self.create_file(name)?;
        file.write_all(bytes)?;
        file.sync_all()?;
        check_private_file(&file)?;
        let named = std::fs::symlink_metadata(self.path.join(name))?;
        let meta = file.metadata()?;
        if named.dev() != meta.dev() || named.ino() != meta.ino() {
            return Err("private attempt file identity changed".into());
        }
        self.file.sync_all()?;
        self.check()
    }
}

fn check_name(name: &str) -> OperatorResult<()> {
    if name.is_empty()
        || name.len() > 128
        || name == "."
        || name == ".."
        || !name
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
    {
        return Err("invalid private operator basename".into());
    }
    Ok(())
}

fn check_private_file(file: &File) -> OperatorResult<()> {
    let meta = file.metadata()?;
    if !meta.is_file()
        || meta.uid() != rustix::process::geteuid().as_raw()
        || meta.mode() & 0o777 != 0o600
        || meta.nlink() != 1
    {
        return Err("operator file ownership, privacy or links changed".into());
    }
    Ok(())
}

pub(crate) fn read_private_config(path: &Path) -> OperatorResult<Vec<u8>> {
    if !path.is_absolute() {
        return Err("configuration path must be absolute".into());
    }
    let mut file = File::from(open(
        path,
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
        Mode::empty(),
    )?);
    check_private_file(&file)?;
    let length = file.metadata()?.len();
    if length == 0 || length > 1_048_576 {
        return Err("operator configuration size is invalid".into());
    }
    let mut bytes = Vec::new();
    Read::by_ref(&mut file)
        .take(1_048_577)
        .read_to_end(&mut bytes)?;
    check_private_file(&file)?;
    if bytes.len() as u64 != length || file.metadata()?.len() != length {
        return Err("operator configuration changed while reading".into());
    }
    Ok(bytes)
}

/// Actual OS randomness on the explicitly Unix-only operator profile.
pub(crate) fn operator_random_32() -> OperatorResult<[u8; 32]> {
    let mut bytes = [0; 32];
    File::open("/dev/urandom")?.read_exact(&mut bytes)?;
    if bytes == [0; 32] {
        return Err("OS random source returned the forbidden zero key".into());
    }
    Ok(bytes)
}
