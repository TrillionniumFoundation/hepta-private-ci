//! Create-only files with descriptor-relative Unix traversal.

use super::*;

/// A file proven to have been atomically created by this module.
///
/// Safe callers cannot construct this capability from an arbitrary `File` or
/// extract/clone its handle. Creation fails when the final path component already
/// exists, including when it is empty, truncated, or a symbolic link.
/// A trusted-root constructor additionally retains the containing-directory
/// capability so namespace publication is synchronized before success.
pub struct CreateOnlyArtifactFile {
    pub(crate) file: File,
    pub(super) parent_directory: Option<File>,
}

impl fmt::Debug for CreateOnlyArtifactFile {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("CreateOnlyArtifactFile(<opaque>)")
    }
}

impl CreateOnlyArtifactFile {
    pub fn create(path: impl AsRef<Path>) -> Result<Self, ArtifactStorageError> {
        let mut options = OpenOptions::new();
        options.read(true).write(true).create_new(true);
        #[cfg(unix)]
        options.mode(0o600);
        match options.open(path) {
            Ok(file) => Ok(Self {
                file,
                parent_directory: None,
            }),
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
                Err(ArtifactStorageError::AlreadyExists)
            }
            Err(error) => Err(error.into()),
        }
    }

    /// Create a new final component beneath a host-designated trusted root.
    ///
    /// The relative path must contain only normal components. On Unix every
    /// ancestor and the final file are opened relative to retained directory
    /// descriptors with NOFOLLOW, so a concurrent path replacement cannot swap
    /// in a symlink between validation and creation. The containing directory
    /// descriptor is retained and synchronized by `write_new`. Unix root paths
    /// are normalized lexically: redundant separators and current-directory
    /// components are removed, while an empty root or any parent component is
    /// rejected. Root selection and trusted ancestors above the supplied root
    /// remain host obligations.
    pub fn create_beneath_trusted_root(
        root: impl AsRef<Path>,
        relative: impl AsRef<Path>,
    ) -> Result<Self, ArtifactStorageError> {
        let root = root.as_ref();
        let relative = relative.as_ref();
        validate_relative_path(relative)?;
        #[cfg(unix)]
        {
            create_beneath_directory_capability(root, relative)
        }
        #[cfg(not(unix))]
        {
            Self::create(resolve_beneath_trusted_root(root, relative)?)
        }
    }
}

fn validate_relative_path(relative: &Path) -> Result<(), ArtifactStorageError> {
    if relative.as_os_str().is_empty()
        || relative.is_absolute()
        || relative
            .components()
            .any(|component| !matches!(component, Component::Normal(_)))
    {
        return Err(ArtifactStorageError::InvalidPath);
    }
    Ok(())
}

#[cfg(unix)]
fn create_beneath_directory_capability(
    root: &Path,
    relative: &Path,
) -> Result<CreateOnlyArtifactFile, ArtifactStorageError> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    // Normalize only redundant separators and current-directory components.
    // Never resolve a parent component or follow a symlink to select the root.
    if root.as_os_str().is_empty()
        || root.components().any(|component| matches!(component, Component::ParentDir))
    {
        return Err(ArtifactStorageError::InvalidPath);
    }
    let root: PathBuf = root.components().collect();
    let mut directory: File = rustix::fs::open(
        &root,
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map_err(|error| map_rustix_directory_error(error, rustix::fs::CWD, &root))?
    .into();
    let mut components = relative.components().peekable();
    while let Some(component) = components.next() {
        let Component::Normal(name) = component else {
            return Err(ArtifactStorageError::InvalidPath);
        };
        if components.peek().is_none() {
            let file: File = rustix::fs::openat(
                &directory,
                name,
                OFlags::RDWR
                    | OFlags::CREATE
                    | OFlags::EXCL
                    | OFlags::NOFOLLOW
                    | OFlags::CLOEXEC,
                Mode::RUSR | Mode::WUSR,
            )
            .map_err(map_rustix_create_error)?
            .into();
            return Ok(CreateOnlyArtifactFile {
                file,
                parent_directory: Some(directory),
            });
        }
        directory = rustix::fs::openat(
            &directory,
            name,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(|error| map_rustix_directory_error(error, &directory, Path::new(name)))?
        .into();
    }
    Err(ArtifactStorageError::InvalidPath)
}

#[cfg(unix)]
fn map_rustix_directory_error(
    error: rustix::io::Errno,
    directory: impl std::os::fd::AsFd,
    name: &Path,
) -> ArtifactStorageError {
    // NOFOLLOW|DIRECTORY can report NOTDIR for either a symlink or a regular
    // file. Classify only this already-rejected open, through its same parent;
    // a changed name or failed metadata read never turns rejection into access.
    if error == rustix::io::Errno::NOTDIR
        && rustix::fs::statat(directory, name, rustix::fs::AtFlags::SYMLINK_NOFOLLOW)
            .is_ok_and(|metadata| {
                rustix::fs::FileType::from_raw_mode(metadata.st_mode)
                    == rustix::fs::FileType::Symlink
            })
    {
        return ArtifactStorageError::PathEscape;
    }
    map_rustix_path_error(error)
}

#[cfg(unix)]
fn map_rustix_create_error(error: rustix::io::Errno) -> ArtifactStorageError {
    match error {
        rustix::io::Errno::EXIST => ArtifactStorageError::AlreadyExists,
        other => map_rustix_path_error(other),
    }
}

#[cfg(unix)]
fn map_rustix_path_error(error: rustix::io::Errno) -> ArtifactStorageError {
    match error {
        rustix::io::Errno::LOOP => ArtifactStorageError::PathEscape,
        rustix::io::Errno::NOTDIR => ArtifactStorageError::NotRegular,
        other => ArtifactStorageError::Io(io::Error::from_raw_os_error(other.raw_os_error()).kind()),
    }
}

pub(crate) fn resolve_beneath_trusted_root(
    root: impl AsRef<Path>,
    relative: impl AsRef<Path>,
) -> Result<PathBuf, ArtifactStorageError> {
    let relative = relative.as_ref();
    validate_relative_path(relative)?;

    let canonical_root = std::fs::canonicalize(root).map_err(ArtifactStorageError::from)?;
    if !canonical_root.metadata()?.is_dir() {
        return Err(ArtifactStorageError::NotRegular);
    }
    let parent = relative.parent().unwrap_or_else(|| Path::new(""));
    let mut cursor = PathBuf::from(&canonical_root);
    for component in parent.components() {
        let Component::Normal(component) = component else {
            return Err(ArtifactStorageError::InvalidPath);
        };
        cursor.push(component);
        let metadata = std::fs::symlink_metadata(&cursor)?;
        if metadata.file_type().is_symlink() {
            return Err(ArtifactStorageError::PathEscape);
        }
        if !metadata.is_dir() {
            return Err(ArtifactStorageError::NotRegular);
        }
    }

    Ok(canonical_root.join(relative))
}

#[cfg(all(test, unix))]
#[path = "storage_capability_tests.rs"]
mod tests;
