//! Local journal storage admission. This carries no effect or signing authority.
//!
//! The caller provisions the top-level private directory. This module retains
//! its directory handle; it never repairs an existing root or file's permissions.

use std::ffi::OsStr;
use std::fs::File;
use std::io::Read as _;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use serde::de::DeserializeOwned;

use crate::error::ShellError;

#[derive(Debug, Clone)]
pub(crate) struct PrivateStateRoot {
    path: PathBuf,
    directory: Arc<File>,
}

#[derive(Clone, Copy)]
enum Access {
    Read,
    Write,
    CreateNew,
}

impl PrivateStateRoot {
    /// Create only the retirement child, under an already private parent.
    pub(crate) fn open(path: impl Into<PathBuf>) -> Result<Self, ShellError> {
        let path = path.into();
        validate_absolute_local_path(&path)?;
        let parent = path
            .parent()
            .ok_or_else(|| ShellError::InvalidInput("private child has no parent".to_owned()))?;
        let held_parent = Self::open_existing(parent.to_path_buf())?;
        let (directory, created) = match create_directory(&path) {
            Ok(file) => (file, true),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                (open_directory(&path)?, false)
            }
            Err(error) => return Err(error.into()),
        };
        let root = Self {
            path,
            directory: Arc::new(directory),
        };
        root.verify()?;
        if created {
            // New root publication is incomplete until both namespaces sync.
            root.sync()?;
            held_parent.sync()?;
        }
        Ok(root)
    }

    pub(crate) fn open_existing(path: impl Into<PathBuf>) -> Result<Self, ShellError> {
        let path = path.into();
        validate_absolute_local_path(&path)?;
        let root = Self {
            directory: Arc::new(open_directory(&path)?),
            path,
        };
        root.verify()?;
        Ok(root)
    }

    pub(crate) fn open_optional(path: impl Into<PathBuf>) -> Result<Option<Self>, ShellError> {
        match Self::open_existing(path) {
            Ok(root) => Ok(Some(root)),
            Err(ShellError::Io(error)) if error.kind() == std::io::ErrorKind::NotFound => Ok(None),
            Err(error) => Err(error),
        }
    }

    pub(crate) fn path(&self) -> &Path {
        &self.path
    }

    pub(crate) fn verify(&self) -> Result<(), ShellError> {
        let current = open_directory(&self.path)?;
        if !same_file(&self.directory, &current)? {
            return Err(ShellError::Security(
                "private directory identity changed".to_owned(),
            ));
        }
        Ok(())
    }

    fn leaf<'a>(&self, path: &'a Path) -> Result<&'a OsStr, ShellError> {
        if path.parent() != Some(self.path.as_path()) {
            return Err(ShellError::Security(
                "state path escaped its retained directory".to_owned(),
            ));
        }
        let leaf = path
            .file_name()
            .ok_or_else(|| ShellError::InvalidInput("state file has no leaf".to_owned()))?;
        let mut parts = Path::new(leaf).components();
        if !matches!(parts.next(), Some(Component::Normal(_))) || parts.next().is_some() {
            return Err(ShellError::InvalidInput(
                "state file requires one literal leaf".to_owned(),
            ));
        }
        Ok(leaf)
    }

    fn open_file(&self, path: &Path, access: Access) -> Result<File, ShellError> {
        self.verify()?;
        let file = open_child(&self.directory, self.leaf(path)?, access)?;
        validate_file(&file)?;
        self.verify()?;
        Ok(file)
    }

    pub(crate) fn read_file(&self, path: &Path) -> Result<File, ShellError> {
        self.open_file(path, Access::Read)
    }

    pub(crate) fn writable_file(&self, path: &Path) -> Result<File, ShellError> {
        self.open_file(path, Access::Write)
    }

    pub(crate) fn create_file(&self, path: &Path) -> Result<File, ShellError> {
        self.open_file(path, Access::CreateNew)
    }

    pub(crate) fn open_or_create(&self, path: &Path) -> Result<(File, bool), ShellError> {
        match self.create_file(path) {
            Ok(file) => Ok((file, true)),
            Err(ShellError::Io(error)) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                Ok((self.writable_file(path)?, false))
            }
            Err(error) => Err(error),
        }
    }

    pub(crate) fn exists(&self, path: &Path) -> Result<bool, ShellError> {
        match self.read_file(path) {
            Ok(_) => Ok(true),
            Err(ShellError::Io(error)) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
            Err(error) => Err(error),
        }
    }

    pub(crate) fn verify_file(&self, path: &Path, held: &File) -> Result<(), ShellError> {
        validate_file(held)?;
        let current = self.read_file(path)?;
        if !same_file(held, &current)? {
            return Err(ShellError::Security(
                "private state file identity changed".to_owned(),
            ));
        }
        Ok(())
    }

    pub(crate) fn read_bytes(&self, path: &Path, maximum: u64) -> Result<Vec<u8>, ShellError> {
        let limit = maximum
            .checked_add(/*rhs*/ 1)
            .ok_or_else(|| ShellError::InvalidInput("state read limit overflow".to_owned()))?;
        let file = self.read_file(path)?;
        if file.metadata()?.len() > maximum {
            return Err(ShellError::State(
                "state file exceeds byte limit".to_owned(),
            ));
        }
        let mut bytes = Vec::new();
        (&file).take(limit).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > maximum {
            return Err(ShellError::State(
                "state file grew beyond byte limit".to_owned(),
            ));
        }
        self.verify_file(path, &file)?;
        Ok(bytes)
    }

    pub(crate) fn read_json<T: DeserializeOwned>(
        &self,
        path: &Path,
        maximum: u64,
    ) -> Result<T, ShellError> {
        Ok(serde_json::from_slice(&self.read_bytes(path, maximum)?)?)
    }

    pub(crate) fn replace(
        &self,
        stage: &Path,
        held_stage: &File,
        destination: &Path,
    ) -> Result<(), ShellError> {
        self.verify_file(stage, held_stage)?;
        let _ = self.exists(destination)?;
        replace_child(&self.directory, self.leaf(stage)?, self.leaf(destination)?)?;
        // A failed readback after replacement is an indeterminate publication.
        self.verify_file(destination, held_stage)?;
        Ok(())
    }

    pub(crate) fn sync(&self) -> Result<(), ShellError> {
        self.verify()?;
        self.directory.sync_all()?;
        self.verify()
    }
}

fn validate_absolute_local_path(path: &Path) -> Result<(), ShellError> {
    if !path.is_absolute()
        || path
            .components()
            .any(|part| matches!(part, Component::CurDir | Component::ParentDir))
    {
        return Err(ShellError::InvalidInput(
            "private directory must be absolute without traversal".to_owned(),
        ));
    }
    Ok(())
}

#[cfg(unix)]
fn validate_directory(file: &File) -> std::io::Result<()> {
    use std::os::unix::fs::MetadataExt as _;
    let metadata = file.metadata()?;
    if !metadata.is_dir()
        || metadata.mode() & 0o777 != 0o700
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(std::io::Error::new(
            std::io::ErrorKind::PermissionDenied,
            "private root requires current owner and mode 0700",
        ));
    }
    Ok(())
}

#[cfg(unix)]
fn open_directory(path: &Path) -> std::io::Result<File> {
    let file = File::from(
        rustix::fs::open(
            path,
            rustix::fs::OFlags::RDONLY
                | rustix::fs::OFlags::DIRECTORY
                | rustix::fs::OFlags::NOFOLLOW
                | rustix::fs::OFlags::CLOEXEC,
            rustix::fs::Mode::empty(),
        )
        .map_err(std::io::Error::from)?,
    );
    validate_directory(&file)?;
    Ok(file)
}

#[cfg(unix)]
fn create_directory(path: &Path) -> std::io::Result<File> {
    use std::os::unix::fs::DirBuilderExt as _;
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(path)?;
    open_directory(path)
}

#[cfg(unix)]
fn open_child(directory: &File, leaf: &OsStr, access: Access) -> std::io::Result<File> {
    let flags = match access {
        // Admission must not wait for a peer before rejecting a non-regular file.
        Access::Read => rustix::fs::OFlags::RDONLY | rustix::fs::OFlags::NONBLOCK,
        Access::Write => rustix::fs::OFlags::RDWR,
        Access::CreateNew => {
            rustix::fs::OFlags::RDWR | rustix::fs::OFlags::CREATE | rustix::fs::OFlags::EXCL
        }
    } | rustix::fs::OFlags::NOFOLLOW
        | rustix::fs::OFlags::CLOEXEC;
    Ok(File::from(
        rustix::fs::openat(
            directory,
            leaf,
            flags,
            rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
        )
        .map_err(std::io::Error::from)?,
    ))
}

#[cfg(unix)]
fn validate_file(file: &File) -> std::io::Result<()> {
    use std::os::unix::fs::MetadataExt as _;
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.nlink() != 1
        || metadata.mode() & 0o777 != 0o600
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(std::io::Error::new(
            std::io::ErrorKind::PermissionDenied,
            "private file requires current owner, mode 0600 and one link",
        ));
    }
    Ok(())
}

#[cfg(unix)]
fn same_file(a: &File, b: &File) -> std::io::Result<bool> {
    use std::os::unix::fs::MetadataExt as _;
    let a = a.metadata()?;
    let b = b.metadata()?;
    Ok((a.dev(), a.ino()) == (b.dev(), b.ino()))
}

#[cfg(unix)]
fn replace_child(directory: &File, source: &OsStr, destination: &OsStr) -> std::io::Result<()> {
    rustix::fs::renameat(directory, source, directory, destination).map_err(std::io::Error::from)
}

#[cfg(windows)]
fn open_directory(path: &Path) -> std::io::Result<File> {
    codex_utils_path::open_existing_private_state_directory(path)
}
#[cfg(windows)]
fn create_directory(path: &Path) -> std::io::Result<File> {
    codex_utils_path::create_private_state_directory(path)
}
#[cfg(windows)]
fn windows_leaf(name: &OsStr) -> std::io::Result<&str> {
    name.to_str().ok_or_else(|| {
        std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "private Windows file leaf must be UTF-8",
        )
    })
}
#[cfg(windows)]
fn open_child(directory: &File, leaf: &OsStr, access: Access) -> std::io::Result<File> {
    let leaf = windows_leaf(leaf)?;
    match access {
        Access::Read => codex_utils_path::open_private_state_child(
            directory,
            leaf,
            codex_utils_path::PrivateFileAccess::Read,
        ),
        Access::Write => codex_utils_path::open_private_state_child(
            directory,
            leaf,
            codex_utils_path::PrivateFileAccess::Write,
        ),
        Access::CreateNew => codex_utils_path::create_private_state_child(directory, leaf),
    }
}
#[cfg(windows)]
fn validate_file(file: &File) -> std::io::Result<()> {
    // Full private-owner/DACL/link/reparse validation belongs to the current
    // path-utils open above; every use also matches a newly validated handle.
    if !file.metadata()?.is_file() {
        return Err(std::io::Error::new(
            std::io::ErrorKind::PermissionDenied,
            "private state is not a regular file",
        ));
    }
    Ok(())
}
#[cfg(windows)]
fn same_file(a: &File, b: &File) -> std::io::Result<bool> {
    codex_utils_path::same_file_handles(a, b)
}
#[cfg(windows)]
fn replace_child(directory: &File, source: &OsStr, destination: &OsStr) -> std::io::Result<()> {
    codex_utils_path::replace_private_state_child(
        directory,
        windows_leaf(source)?,
        windows_leaf(destination)?,
    )
}

#[cfg(not(any(unix, windows)))]
fn unsupported() -> std::io::Error {
    std::io::Error::new(
        std::io::ErrorKind::Unsupported,
        "private journal storage is unsupported on this platform",
    )
}
#[cfg(not(any(unix, windows)))]
fn open_directory(_path: &Path) -> std::io::Result<File> {
    Err(unsupported())
}
#[cfg(not(any(unix, windows)))]
fn create_directory(_path: &Path) -> std::io::Result<File> {
    Err(unsupported())
}
#[cfg(not(any(unix, windows)))]
fn open_child(_directory: &File, _leaf: &OsStr, _access: Access) -> std::io::Result<File> {
    Err(unsupported())
}
#[cfg(not(any(unix, windows)))]
fn validate_file(_file: &File) -> std::io::Result<()> {
    Err(unsupported())
}
#[cfg(not(any(unix, windows)))]
fn same_file(_a: &File, _b: &File) -> std::io::Result<bool> {
    Err(unsupported())
}
#[cfg(not(any(unix, windows)))]
fn replace_child(_directory: &File, _source: &OsStr, _destination: &OsStr) -> std::io::Result<()> {
    Err(unsupported())
}

#[cfg(all(test, target_os = "linux"))]
#[path = "private_state_tests.rs"]
mod tests;
