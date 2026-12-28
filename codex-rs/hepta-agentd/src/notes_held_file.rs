//! Hold the file actually inspected and compare it with its named path.
//! Every path component is opened without following symbolic links. Rollout
//! append is permitted; callers retain their own byte and metadata budgets.
use std::fs::File;
use std::fs::Metadata;
use std::io;
use std::os::unix::fs::MetadataExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

use rustix::fs::Mode;
use rustix::fs::OFlags;
use rustix::fs::open;
use rustix::fs::openat;

type FileIdentity = (u64, u64, u32, u32, u32, u64);

pub(crate) struct HeldFile {
    file: File,
    parent: File,
    path: PathBuf,
    file_identity: FileIdentity,
    parent_identity: FileIdentity,
}

impl HeldFile {
    pub(crate) fn open(path: &Path) -> io::Result<Self> {
        require_canonical(path)?;
        let parent = open_parent(path)?;
        let parent_identity = identity(&parent.metadata()?);
        let file = open_named_file(&parent, path)?;
        let file_identity = identity(&file.metadata()?);
        let held = Self {
            file,
            parent,
            path: path.to_path_buf(),
            file_identity,
            parent_identity,
        };
        held.verify()?;
        Ok(held)
    }

    pub(crate) fn file(&self) -> &File {
        &self.file
    }

    pub(crate) fn verify(&self) -> io::Result<()> {
        require_canonical(&self.path)?;
        let named_parent = open_parent(&self.path)?;
        if identity(&named_parent.metadata()?) != self.parent_identity
            || identity(&self.parent.metadata()?) != self.parent_identity
        {
            return Err(io::Error::other("original file parent changed while held"));
        }
        let named_file = open_named_file(&named_parent, &self.path)?;
        if identity(&named_file.metadata()?) != self.file_identity
            || identity(&self.file.metadata()?) != self.file_identity
        {
            return Err(io::Error::other("original file path changed while held"));
        }
        Ok(())
    }
}

fn require_canonical(path: &Path) -> io::Result<()> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "original inspected file must have its canonical absolute path",
        ));
    }
    Ok(())
}

fn open_parent(path: &Path) -> io::Result<File> {
    let parent = path.parent().ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidInput, "original file has no parent")
    })?;
    let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let mut held = File::from(open("/", flags, Mode::empty())?);
    for component in parent.components() {
        match component {
            Component::RootDir => {}
            Component::Normal(name) => {
                held = File::from(openat(&held, name, flags, Mode::empty())?);
            }
            _ => {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidInput,
                    "original file parent is not an absolute canonical component path",
                ));
            }
        }
    }
    Ok(held)
}

fn open_named_file(parent: &File, path: &Path) -> io::Result<File> {
    let name = path
        .file_name()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "original file has no name"))?;
    let file = File::from(openat(
        parent,
        name,
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )?);
    if !file.metadata()?.is_file() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "original inspected file is not a regular file",
        ));
    }
    Ok(file)
}

fn identity(metadata: &Metadata) -> FileIdentity {
    (
        metadata.dev(),
        metadata.ino(),
        metadata.mode(),
        metadata.uid(),
        metadata.gid(),
        metadata.nlink(),
    )
}

#[cfg(test)]
#[path = "notes_held_file_tests.rs"]
mod tests;
