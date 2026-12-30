//! Retained-file custody for the coordinator's bounded decision frontier.
//!
//! The coordinator remains the only writer. Files are opened relative to a
//! retained private directory; named replacements, links and changed ownership
//! fail closed. Windows uses the existing local-NTFS private-state primitives.

use std::fs::File;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

use crate::AgentRunError;

#[derive(Debug)]
pub(crate) struct CodexEffectFile {
    directory: File,
    file: File,
    parent: PathBuf,
    name: String,
    maximum: u64,
}

impl CodexEffectFile {
    pub(crate) fn open(path: &Path, maximum: u64) -> Result<Self, AgentRunError> {
        let parent = path
            .parent()
            .ok_or(AgentRunError::EffectFrontierUnavailable)?;
        let name = path
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or(AgentRunError::EffectFrontierUnavailable)?;
        if !path.is_absolute()
            || maximum == 0
            || name.is_empty()
            || !name
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
            || matches!(name, "." | "..")
        {
            return Err(AgentRunError::EffectFrontierUnavailable);
        }
        let (directory, file) = open_platform(parent, name)?;
        file.try_lock()
            .map_err(|_| AgentRunError::EffectFrontierUnavailable)?;
        let result = Self {
            directory,
            file,
            parent: parent.to_path_buf(),
            name: name.to_string(),
            maximum,
        };
        result.validate(/*expected_bytes*/ None)?;
        Ok(result)
    }

    // Test byte comparisons use the locked owner handle on Windows.
    // Always restore its shared seek position, including when reading fails.
    #[cfg(all(test, windows))]
    pub(crate) fn bytes_for_test(&mut self, path: &Path) -> std::io::Result<Vec<u8>> {
        use std::io::Read;

        assert_eq!(
            self.parent.join(&self.name),
            path,
            "the original journal path"
        );
        let position = self.file.stream_position()?;
        let result: std::io::Result<Vec<u8>> = (|| {
            self.file.rewind()?;
            let mut bytes = Vec::new();
            self.file.read_to_end(&mut bytes)?;
            Ok(bytes)
        })();
        self.file.seek(SeekFrom::Start(position))?;
        result
    }

    pub(crate) fn reader(&self) -> Result<File, AgentRunError> {
        self.validate(/*expected_bytes*/ None)?;
        let mut file = self.file.try_clone().map_err(unavailable)?;
        file.seek(SeekFrom::Start(/*offset*/ 0))
            .map_err(unavailable)?;
        Ok(file)
    }

    pub(crate) fn validate(&self, expected_bytes: Option<u64>) -> Result<(), AgentRunError> {
        let metadata = self.file.metadata().map_err(unavailable)?;
        if !metadata.is_file()
            || metadata.len() > self.maximum
            || expected_bytes.is_some_and(|expected| metadata.len() != expected)
        {
            return Err(AgentRunError::EffectFrontierUnavailable);
        }
        validate_platform(self)
    }

    pub(crate) fn write(&mut self, bytes: &[u8]) -> Result<(), AgentRunError> {
        self.file
            .seek(SeekFrom::End(/*offset*/ 0))
            .map_err(unavailable)?;
        self.file.write_all(bytes).map_err(unavailable)
    }

    pub(crate) fn sync(&self) -> Result<(), AgentRunError> {
        self.file.sync_all().map_err(unavailable)
    }

    pub(crate) fn sync_directory(&self) -> Result<(), AgentRunError> {
        self.directory.sync_all().map_err(unavailable)
    }
}

#[cfg(unix)]
fn open_platform(parent: &Path, name: &str) -> Result<(File, File), AgentRunError> {
    let directory = crate::private_directory_fd::directory(parent)
        .map_err(|_| AgentRunError::EffectFrontierUnavailable)?;
    validate_unix_directory(&directory)?;
    let file = match crate::private_directory_fd::open_at(
        &directory,
        std::ffi::OsStr::new(name),
        libc::O_RDWR | libc::O_APPEND | libc::O_CREAT | libc::O_EXCL,
    ) {
        Ok(file) => file,
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            crate::private_directory_fd::open_at(
                &directory,
                std::ffi::OsStr::new(name),
                libc::O_RDWR | libc::O_APPEND,
            )
            .map_err(unavailable)?
        }
        Err(error) => return Err(unavailable(error)),
    };
    Ok((directory, file))
}

#[cfg(unix)]
fn validate_unix_directory(directory: &File) -> Result<(), AgentRunError> {
    use std::os::unix::fs::MetadataExt;
    let metadata = directory.metadata().map_err(unavailable)?;
    if !metadata.is_dir()
        || metadata.uid() != rustix::process::geteuid().as_raw()
        || metadata.mode() & 0o077 != 0
    {
        return Err(AgentRunError::EffectFrontierUnavailable);
    }
    Ok(())
}

#[cfg(unix)]
fn validate_platform(value: &CodexEffectFile) -> Result<(), AgentRunError> {
    use std::os::unix::fs::MetadataExt;
    validate_unix_directory(&value.directory)?;
    let current_parent = crate::private_directory_fd::directory(&value.parent)
        .map_err(|_| AgentRunError::EffectFrontierUnavailable)?;
    validate_unix_directory(&current_parent)?;
    let held_parent = value.directory.metadata().map_err(unavailable)?;
    let current_parent = current_parent.metadata().map_err(unavailable)?;
    let named = crate::private_directory_fd::open_at(
        &value.directory,
        std::ffi::OsStr::new(&value.name),
        libc::O_RDONLY,
    )
    .map_err(unavailable)?
    .metadata()
    .map_err(unavailable)?;
    let opened = value.file.metadata().map_err(unavailable)?;
    if (held_parent.dev(), held_parent.ino()) != (current_parent.dev(), current_parent.ino())
        || !named.is_file()
        || (named.dev(), named.ino()) != (opened.dev(), opened.ino())
        || opened.nlink() != 1
        || opened.uid() != held_parent.uid()
        || opened.mode() & 0o077 != 0
    {
        return Err(AgentRunError::EffectFrontierUnavailable);
    }
    Ok(())
}

#[cfg(windows)]
fn open_platform(parent: &Path, name: &str) -> Result<(File, File), AgentRunError> {
    let directory = codex_utils_path::open_existing_private_state_directory_for_sync(parent)
        .map_err(unavailable)?;
    let file = match codex_utils_path::create_new_private_state_child(&directory, name) {
        Ok(file) => file,
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            codex_utils_path::open_private_state_child(
                &directory,
                name,
                codex_utils_path::PrivateFileAccess::Write,
            )
            .map_err(unavailable)?
        }
        Err(error) => return Err(unavailable(error)),
    };
    Ok((directory, file))
}

#[cfg(windows)]
fn validate_platform(value: &CodexEffectFile) -> Result<(), AgentRunError> {
    codex_utils_path::private_state_directory_snapshot(&value.directory).map_err(unavailable)?;
    codex_utils_path::private_state_file_snapshot(&value.file).map_err(unavailable)?;
    let current_parent =
        codex_utils_path::open_existing_private_state_directory_for_sync(&value.parent)
            .map_err(unavailable)?;
    let named = codex_utils_path::open_private_state_child(
        &value.directory,
        &value.name,
        codex_utils_path::PrivateFileAccess::Read,
    )
    .map_err(unavailable)?;
    if !codex_utils_path::same_file_handles(&current_parent, &value.directory)
        .map_err(unavailable)?
        || !codex_utils_path::same_file_handles(&named, &value.file).map_err(unavailable)?
    {
        return Err(AgentRunError::EffectFrontierUnavailable);
    }
    Ok(())
}

#[cfg(not(any(unix, windows)))]
fn open_platform(_parent: &Path, _name: &str) -> Result<(File, File), AgentRunError> {
    Err(AgentRunError::EffectFrontierUnavailable)
}

#[cfg(not(any(unix, windows)))]
fn validate_platform(_value: &CodexEffectFile) -> Result<(), AgentRunError> {
    Err(AgentRunError::EffectFrontierUnavailable)
}

fn unavailable(_: std::io::Error) -> AgentRunError {
    AgentRunError::EffectFrontierUnavailable
}
