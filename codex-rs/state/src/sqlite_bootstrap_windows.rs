//! Explicit private creation and durable synchronization on Windows.
//!
//! Existing database permissions are never repaired by recovery admission.
//! New directories/files receive owner-only security at their creation call.

use super::ObjectKind;
use super::SqliteConfig;
use super::SqliteRecoveryError;
use super::windows_handles as handles;
use super::windows_recovery::FileSnapshot;
use super::windows_recovery::RetainedObject;
use super::windows_recovery::canonical_parent;
use super::windows_security::PrivateSecurity;
use std::fs::File;
use std::io;
use std::io::Write;
use std::path::Path;

static BOOTSTRAP_CREATION: std::sync::Mutex<()> = std::sync::Mutex::new(());

fn name(path: &Path) -> Result<&std::ffi::OsStr, SqliteRecoveryError> {
    path.file_name().ok_or(SqliteRecoveryError::Indeterminate)
}

fn parent_after_children(parent: &RetainedObject) -> Result<(), SqliteRecoveryError> {
    canonical_parent(&parent.path)?;
    let named = handles::open_parent(&parent.path, handles::ParentAccess::Retain)
        .map_err(super::indeterminate)?;
    for file in [&parent.descriptor, &named] {
        let current = FileSnapshot::validated(file, ObjectKind::PrivateDirectory)?;
        if !parent.snapshot.same_directory_identity(&current) {
            #[cfg(test)]
            eprintln!(
                "Windows SQLite bootstrap rejection at {}:{}",
                file!(),
                line!()
            );
            return Err(SqliteRecoveryError::Indeterminate);
        }
    }
    Ok(())
}

fn validate_named_file(
    parent: &RetainedObject,
    path: &Path,
    file: &File,
) -> Result<(), SqliteRecoveryError> {
    parent_after_children(parent)?;
    let named =
        handles::inspect_child(&parent.descriptor, name(path)?).map_err(super::indeterminate)?;
    if FileSnapshot::validated(file, ObjectKind::PrivateFile)?
        != FileSnapshot::validated(&named, ObjectKind::PrivateFile)?
    {
        #[cfg(test)]
        eprintln!(
            "Windows SQLite bootstrap rejection at {}:{}",
            file!(),
            line!()
        );
        return Err(SqliteRecoveryError::Indeterminate);
    }
    parent_after_children(parent)
}

impl SqliteConfig {
    /// Create one absent private Windows home under an already existing parent.
    /// Existing homes must already have an owner-held private DACL. This never
    /// changes an existing directory or recursively repairs its descendants.
    pub fn prepare_private_recovery_directory(path: &Path) -> Result<(), SqliteRecoveryError> {
        match std::fs::symlink_metadata(path) {
            Ok(_) => {
                // An already-private home does not require a private grandparent
                // and is never rewritten. bind_parent also rejects redirection.
                let retained = RetainedObject::bind_parent(path)?;
                return retained.revalidate();
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => {}
            Err(error) => return Err(super::indeterminate(error)),
        }
        let parent_path = path.parent().ok_or(SqliteRecoveryError::Indeterminate)?;
        // Require the caller's existing parent itself to be canonical. Do not
        // follow a requested junction and then validate only its destination.
        canonical_parent(parent_path)?;
        let parent = RetainedObject::bind_parent(parent_path)?;
        let security = PrivateSecurity::new(ObjectKind::PrivateDirectory)?;
        let mut created = None;
        match handles::create_directory(&parent.descriptor, name(path)?, &security.descriptor) {
            Ok(directory) => {
                let snapshot = FileSnapshot::validated(&directory, ObjectKind::PrivateDirectory)?;
                directory.sync_all().map_err(super::indeterminate)?;
                parent_after_children(&parent)?;
                created = Some((directory, snapshot));
            }
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
            Err(error) => return Err(super::indeterminate(error)),
        }
        // This rejects a final-component junction or other redirection, too.
        let retained = RetainedObject::bind_parent(path)?;
        if let Some((directory, snapshot)) = &created {
            if FileSnapshot::validated(directory, ObjectKind::PrivateDirectory)? != *snapshot
                || retained.snapshot != *snapshot
            {
                #[cfg(test)]
                eprintln!(
                    "Windows SQLite bootstrap rejection at {}:{}",
                    file!(),
                    line!()
                );
                return Err(SqliteRecoveryError::Indeterminate);
            }
        }
        sync_directory(path)?;
        // Persist the new name in its parent as well as the directory itself.
        // A filesystem which cannot honor either flush remains unsupported.
        if created.is_some() {
            sync_directory(parent_path)?;
        }
        retained.revalidate()?;
        parent_after_children(&parent)
    }

    /// Prepare the main file privately before the ordinary SQLite pool opens.
    /// A metadata-only check of an existing file can coexist with other ordinary
    /// pools; it does not grant content/recovery authority or close their handles.
    pub fn prepare_private_bootstrap_database(
        &self,
        path: &Path,
    ) -> Result<(), SqliteRecoveryError> {
        let _creation = BOOTSTRAP_CREATION
            .lock()
            .map_err(|_| SqliteRecoveryError::Indeterminate)?;
        if path.parent() != Some(self.home()) {
            #[cfg(test)]
            eprintln!(
                "Windows SQLite bootstrap rejection at {}:{}",
                file!(),
                line!()
            );
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let parent = RetainedObject::bind_parent(self.home())?;
        let security = PrivateSecurity::new(ObjectKind::PrivateFile)?;
        match handles::create_child(&parent.descriptor, name(path)?, &security.descriptor) {
            Ok(file) => {
                let opened = FileSnapshot::validated(&file, ObjectKind::PrivateFile)?;
                if opened.length != 0 {
                    #[cfg(test)]
                    eprintln!(
                        "Windows SQLite bootstrap rejection at {}:{}",
                        file!(),
                        line!()
                    );
                    return Err(SqliteRecoveryError::Indeterminate);
                }
                validate_named_file(&parent, path, &file)?;
                file.sync_all().map_err(super::indeterminate)?;
                sync_directory(self.home())?;
                validate_named_file(&parent, path, &file)?;
                drop(file);
            }
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
                let file = handles::inspect_child(&parent.descriptor, name(path)?)
                    .map_err(super::indeterminate)?;
                validate_named_file(&parent, path, &file)?;
            }
            Err(error) => return Err(super::indeterminate(error)),
        }
        parent_after_children(&parent)
    }

    /// Check a private file without changing its DACL or taking a writer role.
    pub fn validate_private_recovery_file(path: &Path) -> Result<(), SqliteRecoveryError> {
        let parent =
            RetainedObject::bind_parent(path.parent().ok_or(SqliteRecoveryError::Indeterminate)?)?;
        let file = handles::inspect_child(&parent.descriptor, name(path)?)
            .map_err(super::indeterminate)?;
        validate_named_file(&parent, path, &file)
    }

    /// Flush the selected private candidate using a handle with write access.
    /// Windows FlushFileBuffers rejects read-only handles. No create/truncate,
    /// path fallback, authority transition or ignored error is permitted here.
    pub fn sync_private_recovery_file(&self, path: &Path) -> Result<(), SqliteRecoveryError> {
        if path.parent() != Some(self.home()) {
            #[cfg(test)]
            eprintln!(
                "Windows SQLite bootstrap rejection at {}:{}",
                file!(),
                line!()
            );
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let parent = RetainedObject::bind_parent(self.home())?;
        let file = handles::open_writable_child(&parent.descriptor, name(path)?)
            .map_err(super::indeterminate)?;
        validate_named_file(&parent, path, &file)?;
        file.sync_all().map_err(super::indeterminate)?;
        validate_named_file(&parent, path, &file)
    }

    pub fn sync_private_recovery_directory(path: &Path) -> Result<(), SqliteRecoveryError> {
        sync_directory(path)
    }
}

pub(super) fn write_private(path: &Path, bytes: &[u8]) -> Result<(), SqliteRecoveryError> {
    let parent =
        RetainedObject::bind_parent(path.parent().ok_or(SqliteRecoveryError::Indeterminate)?)?;
    let security = PrivateSecurity::new(ObjectKind::PrivateFile)?;
    let mut file = handles::create_child(&parent.descriptor, name(path)?, &security.descriptor)
        .map_err(super::indeterminate)?;
    validate_named_file(&parent, path, &file)?;
    file.write_all(bytes).map_err(super::indeterminate)?;
    file.sync_all().map_err(super::indeterminate)?;
    validate_named_file(&parent, path, &file)?;
    if FileSnapshot::validated(&file, ObjectKind::PrivateFile)?.length != bytes.len() as u64 {
        #[cfg(test)]
        eprintln!(
            "Windows SQLite bootstrap rejection at {}:{}",
            file!(),
            line!()
        );
        return Err(SqliteRecoveryError::Indeterminate);
    }
    parent_after_children(&parent)
}

pub(super) fn sync_directory(path: &Path) -> Result<(), SqliteRecoveryError> {
    let parent = RetainedObject::bind_parent(path)?;
    let writable =
        handles::open_parent(path, handles::ParentAccess::Flush).map_err(super::indeterminate)?;
    if FileSnapshot::validated(&writable, ObjectKind::PrivateDirectory)? != parent.snapshot {
        #[cfg(test)]
        eprintln!(
            "Windows SQLite bootstrap rejection at {}:{}",
            file!(),
            line!()
        );
        return Err(SqliteRecoveryError::Indeterminate);
    }
    writable.sync_all().map_err(super::indeterminate)?;
    parent.revalidate()
}
