//! Read-only loading of caller-protected local configuration inputs.
//!
//! The caller must protect these paths and their ancestors from replacement.
//! Metadata and descriptor checks detect changes; they do not make a hostile
//! directory safe, authenticate a transport request, or acquire an owner fence.

use std::collections::BTreeMap;
use std::fs;
use std::fs::File;
use std::fs::Metadata;
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::path::Component;
use std::path::Path;

use super::ArtifactOwnerConfigError;
use super::MAX_CONFIG_BYTES;

pub(super) fn read_key_value_file(
    path: &Path,
    expected_schema: &str,
) -> Result<BTreeMap<String, String>, ArtifactOwnerConfigError> {
    with_secure_regular_file(path, |file| {
        let metadata = file.metadata()?;
        if metadata.len() == 0 || metadata.len() > MAX_CONFIG_BYTES {
            return Err(ArtifactOwnerConfigError::Capacity);
        }
        let mut text = String::new();
        file.take(MAX_CONFIG_BYTES + 1).read_to_string(&mut text)?;
        if text.len() as u64 > MAX_CONFIG_BYTES {
            return Err(ArtifactOwnerConfigError::Capacity);
        }
        if !text.ends_with('\n') {
            return Err(ArtifactOwnerConfigError::NonCanonical);
        }
        let mut values = BTreeMap::new();
        for line in text.lines() {
            if line.is_empty() || line.starts_with('#') {
                continue;
            }
            let (name, value) = line
                .split_once('=')
                .ok_or(ArtifactOwnerConfigError::NonCanonical)?;
            if name.is_empty()
                || value.is_empty()
                || name.bytes().any(|byte| {
                    !(byte.is_ascii_lowercase()
                        || byte.is_ascii_digit()
                        || matches!(byte, b'_' | b'.'))
                })
                || values.insert(name.to_owned(), value.to_owned()).is_some()
            {
                return Err(ArtifactOwnerConfigError::NonCanonical);
            }
        }
        if values.get("schema").map(String::as_str) != Some(expected_schema) {
            return Err(ArtifactOwnerConfigError::WrongSchema);
        }
        Ok(values)
    })
}

pub(super) fn validate_secure_regular_file(path: &Path) -> Result<(), ArtifactOwnerConfigError> {
    with_secure_regular_file(path, |_| Ok(()))
}

/// Keep the original descriptor through the complete parse, including failures.
/// A cloned descriptor may be passed to an existing reader that consumes File.
pub(super) fn with_secure_regular_file<T>(
    path: &Path,
    operation: impl FnOnce(&File) -> Result<T, ArtifactOwnerConfigError>,
) -> Result<T, ArtifactOwnerConfigError> {
    validate_path_ancestors(path)?;
    let before = fs::symlink_metadata(path)?;
    validate_metadata(&before)?;
    let file = File::open(path)?;
    let opened = file.metadata()?;
    validate_metadata(&opened)?;
    validate_same_file(&before, &opened)?;
    let result = operation(&file);
    let descriptor_after = file.metadata()?;
    let path_after = fs::symlink_metadata(path)?;
    validate_metadata(&descriptor_after)?;
    validate_metadata(&path_after)?;
    validate_same_file(&opened, &descriptor_after)?;
    validate_same_file(&opened, &path_after)?;
    result
}

pub(super) fn validate_path_ancestors(path: &Path) -> Result<(), ArtifactOwnerConfigError> {
    if !path.is_absolute()
        || path
            .components()
            .any(|component| matches!(component, Component::ParentDir | Component::CurDir))
    {
        return Err(ArtifactOwnerConfigError::InvalidPath);
    }
    let mut current = path.to_path_buf();
    while let Some(parent) = current.parent() {
        match fs::symlink_metadata(parent) {
            Ok(metadata) if metadata.is_dir() && !metadata.file_type().is_symlink() => {}
            Ok(_) => return Err(ArtifactOwnerConfigError::InvalidPath),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
        }
        current = parent.to_path_buf();
    }
    Ok(())
}

fn validate_metadata(metadata: &Metadata) -> Result<(), ArtifactOwnerConfigError> {
    if metadata.file_type().is_symlink() || !metadata.is_file() {
        return Err(ArtifactOwnerConfigError::InvalidPath);
    }
    #[cfg(unix)]
    if metadata.nlink() != 1 || metadata.permissions().mode() & 0o022 != 0 {
        return Err(ArtifactOwnerConfigError::InsecurePermissions);
    }
    Ok(())
}

fn validate_same_file(before: &Metadata, after: &Metadata) -> Result<(), ArtifactOwnerConfigError> {
    if before.len() != after.len() || before.modified()? != after.modified()? {
        return Err(ArtifactOwnerConfigError::InvalidPath);
    }
    #[cfg(unix)]
    if (
        before.dev(),
        before.ino(),
        before.ctime(),
        before.ctime_nsec(),
    ) != (after.dev(), after.ino(), after.ctime(), after.ctime_nsec())
    {
        return Err(ArtifactOwnerConfigError::InvalidPath);
    }
    Ok(())
}
