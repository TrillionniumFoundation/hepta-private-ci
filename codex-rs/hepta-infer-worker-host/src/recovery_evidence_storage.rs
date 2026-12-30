//! Bounded create-only recovery evidence under retained Unix directory handles.

use std::ffi::OsString;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;

use rustix::fs::Mode;
use rustix::fs::OFlags;
use rustix::fs::mkdirat;
use rustix::fs::open;
use rustix::fs::openat;
use rustix::io::Errno;

use super::RecoveryEvidenceError;

const MAX_EVIDENCE_BYTES: u64 = 2 * 1024 * 1024;

pub(super) struct EvidenceDirectory {
    parent: File,
    file: File,
    name: OsString,
    path: PathBuf,
}

impl EvidenceDirectory {
    pub(super) fn open(path: &Path) -> Result<Self, RecoveryEvidenceError> {
        let parent_path = path
            .parent()
            .ok_or(RecoveryEvidenceError::InvalidDirectory)?;
        let name = path
            .file_name()
            .ok_or(RecoveryEvidenceError::InvalidDirectory)?;
        if !path.is_absolute() || parent_path.canonicalize()? != parent_path {
            return Err(RecoveryEvidenceError::InvalidDirectory);
        }
        let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
        let parent =
            File::from(open(parent_path, flags, Mode::empty()).map_err(std::io::Error::from)?);
        match mkdirat(&parent, name, Mode::RWXU) {
            Ok(()) | Err(Errno::EXIST) => {}
            Err(error) => return Err(std::io::Error::from(error).into()),
        }
        let file =
            File::from(openat(&parent, name, flags, Mode::empty()).map_err(std::io::Error::from)?);
        let directory = Self {
            parent,
            file,
            name: name.to_owned(),
            path: path.to_owned(),
        };
        directory.check()?;
        directory.file.sync_all()?;
        directory.parent.sync_all()?;
        directory.check()?;
        Ok(directory)
    }

    fn check(&self) -> Result<(), RecoveryEvidenceError> {
        let held = self.file.metadata()?;
        let named = std::fs::symlink_metadata(&self.path)?;
        let relative = File::from(
            openat(
                &self.parent,
                self.name.as_os_str(),
                OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
                Mode::empty(),
            )
            .map_err(std::io::Error::from)?,
        )
        .metadata()?;
        if !held.is_dir()
            || held.uid() != rustix::process::geteuid().as_raw()
            || held.mode() & 0o7777 != 0o700
            || held.nlink() == 0
            || !named.is_dir()
            || named.dev() != held.dev()
            || named.ino() != held.ino()
            || relative.dev() != held.dev()
            || relative.ino() != held.ino()
        {
            return Err(RecoveryEvidenceError::InvalidDirectory);
        }
        Ok(())
    }

    pub(super) fn persist(&self, name: &str, bytes: &[u8]) -> Result<File, RecoveryEvidenceError> {
        if bytes.is_empty() || bytes.len() as u64 > MAX_EVIDENCE_BYTES {
            return Err(RecoveryEvidenceError::EvidenceTooLarge);
        }
        if name.is_empty()
            || name.len() > 128
            || name == "."
            || name == ".."
            || !name
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
        {
            return Err(RecoveryEvidenceError::InvalidEvidence);
        }
        self.check()?;
        let flags = OFlags::RDWR | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK;
        let (mut file, created) = match openat(
            &self.file,
            name,
            flags | OFlags::CREATE | OFlags::EXCL,
            Mode::RUSR | Mode::WUSR,
        ) {
            Ok(file) => (File::from(file), true),
            Err(Errno::EXIST) => (
                File::from(
                    openat(&self.file, name, flags, Mode::empty()).map_err(std::io::Error::from)?,
                ),
                false,
            ),
            Err(error) => return Err(std::io::Error::from(error).into()),
        };
        check_private_file(&file)?;
        if created {
            // Preserve any partial or uncertain write for inspection. Never
            // overwrite it or remove a name that another writer may now own.
            file.write_all(bytes)?;
        }
        file.sync_all()?;
        check_private_file(&file)?;
        let before = file.metadata()?;
        file.seek(SeekFrom::Start(/* offset */ 0))?;
        let mut observed = Vec::new();
        Read::by_ref(&mut file)
            .take(MAX_EVIDENCE_BYTES + 1)
            .read_to_end(&mut observed)?;
        let after = file.metadata()?;
        if observed != bytes
            || before.len() != bytes.len() as u64
            || before.len() != after.len()
            || before.mtime() != after.mtime()
            || before.mtime_nsec() != after.mtime_nsec()
            || before.ctime() != after.ctime()
            || before.ctime_nsec() != after.ctime_nsec()
        {
            return Err(RecoveryEvidenceError::EvidenceConflict);
        }
        check_private_file(&file)?;
        let named = File::from(
            openat(
                &self.file,
                name,
                OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
                Mode::empty(),
            )
            .map_err(std::io::Error::from)?,
        );
        check_private_file(&named)?;
        let named_metadata = named.metadata()?;
        if named_metadata.dev() != after.dev() || named_metadata.ino() != after.ino() {
            return Err(RecoveryEvidenceError::EvidenceConflict);
        }
        self.file.sync_all()?;
        self.check()?;
        Ok(file)
    }
}

fn check_private_file(file: &File) -> Result<(), RecoveryEvidenceError> {
    let meta = file.metadata()?;
    if !meta.is_file()
        || meta.uid() != rustix::process::geteuid().as_raw()
        || meta.mode() & 0o7777 != 0o600
        || meta.nlink() != 1
    {
        return Err(RecoveryEvidenceError::InvalidEvidence);
    }
    if meta.len() > MAX_EVIDENCE_BYTES {
        return Err(RecoveryEvidenceError::EvidenceTooLarge);
    }
    Ok(())
}
