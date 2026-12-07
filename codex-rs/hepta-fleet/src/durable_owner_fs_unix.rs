use super::invalid;
use rustix::fs::AtFlags;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use std::fs::File;
use std::io;
use std::os::unix::fs::MetadataExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

pub(super) struct Directory {
    file: File,
    path: PathBuf,
    parent: Option<Arc<Directory>>,
    name: String,
    private: bool,
}

impl Directory {
    pub(super) fn open(path: &Path) -> io::Result<Self> {
        let named = std::fs::symlink_metadata(path)?;
        if !path.is_absolute() || !named.is_dir() || named.file_type().is_symlink() {
            return Err(invalid());
        }
        // Resolve ancestor aliases once, then retain every actual directory FD.
        // All subsequent I/O is relative to this bound directory chain.
        let path = path.canonicalize()?;
        let root: File = rustix::fs::open("/", directory_flags(), Mode::empty())?.into();
        let mut directory = Self {
            file: root,
            path: PathBuf::from("/"),
            parent: None,
            name: String::new(),
            private: false,
        };
        for component in path.components() {
            match component {
                Component::RootDir => {}
                Component::Normal(name) => {
                    let name = name.to_str().ok_or_else(invalid)?.to_owned();
                    directory = Arc::new(directory).open_child(&name, false)?;
                }
                _ => return Err(invalid()),
            }
        }
        directory.private = true;
        directory.check()?;
        let opened = directory.file.metadata()?;
        if named.dev() != opened.dev() || named.ino() != opened.ino() {
            return Err(invalid());
        }
        Ok(directory)
    }

    pub(super) fn path(&self) -> &Path {
        &self.path
    }

    pub(super) fn check(&self) -> io::Result<()> {
        let current = self.file.metadata()?;
        if !current.is_dir() || current.nlink() == 0 {
            return Err(invalid());
        }
        if self.private
            && (current.uid() != rustix::process::geteuid().as_raw()
                || current.mode() & 0o7777 != 0o700)
        {
            return Err(invalid());
        }
        if let Some(parent) = &self.parent {
            parent.check()?;
            let named =
                rustix::fs::statat(&parent.file, self.name.as_str(), AtFlags::SYMLINK_NOFOLLOW)?;
            let descriptor = rustix::fs::fstat(&self.file)?;
            if named.st_dev != descriptor.st_dev || named.st_ino != descriptor.st_ino {
                return Err(invalid());
            }
        }
        Ok(())
    }

    fn open_child(self: &Arc<Self>, name: &str, private: bool) -> io::Result<Self> {
        self.check()?;
        let file = rustix::fs::openat(&self.file, name, directory_flags(), Mode::empty())?.into();
        let child = Self {
            file,
            path: self.path.join(name),
            parent: Some(Arc::clone(self)),
            name: name.to_owned(),
            private,
        };
        child.check()?;
        Ok(child)
    }

    pub(super) fn child(self: &Arc<Self>, name: &str, create: bool) -> io::Result<Self> {
        self.check()?;
        if create {
            rustix::fs::mkdirat(&self.file, name, Mode::RUSR | Mode::WUSR | Mode::XUSR)?;
        }
        self.open_child(name, true)
    }

    pub(super) fn exists(&self, name: &str) -> io::Result<bool> {
        self.check()?;
        let result = match rustix::fs::statat(&self.file, name, AtFlags::SYMLINK_NOFOLLOW) {
            Ok(_) => Ok(true),
            Err(rustix::io::Errno::NOENT) => Ok(false),
            Err(error) => Err(error.into()),
        };
        self.check()?;
        result
    }

    pub(super) fn names(&self) -> io::Result<Vec<String>> {
        self.check()?;
        let mut names = Vec::new();
        for entry in rustix::fs::Dir::read_from(&self.file)? {
            let entry = entry?;
            let name = entry.file_name().to_str().map_err(|_| invalid())?;
            if name != "." && name != ".." {
                names.push(name.to_owned());
            }
        }
        self.check()?;
        Ok(names)
    }

    pub(super) fn open_file(&self, name: &str, write: bool, create: bool) -> io::Result<File> {
        self.check()?;
        let mut flags = OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK;
        flags |= if write { OFlags::RDWR } else { OFlags::RDONLY };
        if create {
            flags |= OFlags::CREATE | OFlags::EXCL;
        }
        let file = rustix::fs::openat(&self.file, name, flags, Mode::RUSR | Mode::WUSR)?.into();
        self.check()?;
        Ok(file)
    }

    pub(super) fn check_file(
        &self,
        name: &str,
        file: &File,
        bound: u64,
        allowed_links: u64,
    ) -> io::Result<u64> {
        self.check()?;
        let descriptor = file.metadata()?;
        let named = rustix::fs::statat(&self.file, name, AtFlags::SYMLINK_NOFOLLOW)?;
        let opened = rustix::fs::fstat(file)?;
        if !descriptor.is_file()
            || descriptor.uid() != rustix::process::geteuid().as_raw()
            || descriptor.mode() & 0o7777 != 0o600
            || descriptor.len() > bound
            || descriptor.nlink() == 0
            || descriptor.nlink() > allowed_links
            || opened.st_dev != named.st_dev
            || opened.st_ino != named.st_ino
            || opened.st_nlink != named.st_nlink
        {
            return Err(invalid());
        }
        Ok(descriptor.nlink())
    }

    pub(super) fn link(&self, source: &str, target: &str) -> io::Result<()> {
        self.check()?;
        rustix::fs::linkat(&self.file, source, &self.file, target, AtFlags::empty())?;
        // The caller records publication before checking the path again, so a
        // post-link binding failure is reported as indeterminate, never absent.
        Ok(())
    }

    pub(super) fn unlink(&self, name: &str) -> io::Result<()> {
        self.check()?;
        rustix::fs::unlinkat(&self.file, name, AtFlags::empty())?;
        self.check()
    }

    pub(super) fn rename(&self, source: &str, target: &str) -> io::Result<()> {
        self.check()?;
        rustix::fs::renameat(&self.file, source, &self.file, target)?;
        self.check()
    }

    pub(super) fn sync(&self) -> io::Result<()> {
        self.check()?;
        self.file.sync_all()?;
        self.check()
    }
}

pub(super) fn same_file(left: &File, right: &File) -> io::Result<bool> {
    let left = left.metadata()?;
    let right = right.metadata()?;
    Ok(left.dev() == right.dev() && left.ino() == right.ino())
}

fn directory_flags() -> OFlags {
    OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC
}
