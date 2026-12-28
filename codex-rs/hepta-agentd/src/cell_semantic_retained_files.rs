//! Owner-held directories and regular files for the explicit live predictor.
//! Reads and copies use the opened descriptors; path names only revalidate custody.

use std::ffi::CString;
use std::ffi::OsStr;
use std::fs::File;
use std::fs::Metadata;
use std::os::fd::AsRawFd;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::FileExt;
use std::os::unix::fs::MetadataExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use sha2::Digest;

use crate::AgentdIntelligenceInvocationContextV1;
use crate::SemanticPredictionResultV1;
use crate::private_directory_fd::open_at;

#[derive(Clone, Debug, Eq, PartialEq)]
struct Identity {
    device: u64,
    inode: u64,
    owner: u32,
    mode: u32,
}

impl Identity {
    fn of(meta: &Metadata) -> Self {
        Self {
            device: meta.dev(),
            inode: meta.ino(),
            owner: meta.uid(),
            mode: meta.mode(),
        }
    }

    fn from_stat_values(
        device: impl Into<i128>,
        inode: impl Into<i128>,
        owner: u32,
        mode: impl Into<i128>,
    ) -> Self {
        // libc uses both signed and unsigned widths across Unix targets.
        // Widen losslessly before preserving the original wrapping casts.
        Self {
            device: device.into() as u64,
            inode: inode.into() as u64,
            owner,
            mode: mode.into() as u32,
        }
    }
}

#[derive(Clone)]
struct Link {
    parent: Arc<File>,
    name: std::ffi::OsString,
    identity: Identity,
}

#[derive(Clone)]
pub(crate) struct Directory {
    pub(super) file: Arc<File>,
    path: PathBuf,
    identity: Identity,
    links: Vec<Link>,
}

impl Directory {
    pub(crate) fn open(path: &Path) -> SemanticPredictionResultV1<Self> {
        if !path.is_absolute() {
            return Err("absolute retained directory required".into());
        }
        let root = Arc::new(File::open("/")?);
        let mut directory = Self {
            identity: Identity::of(&root.metadata()?),
            file: root,
            path: PathBuf::from("/"),
            links: Vec::new(),
        };
        for component in path.components() {
            match component {
                Component::RootDir => {}
                Component::Normal(name) => directory = directory.child(name)?,
                Component::CurDir | Component::ParentDir | Component::Prefix(_) => {
                    return Err("non-normal retained directory".into());
                }
            }
        }
        directory.require_current()?;
        Ok(directory)
    }

    #[cfg(test)]
    pub(super) fn path(&self) -> &Path {
        &self.path
    }

    pub(super) fn require_current(&self) -> SemanticPredictionResultV1<()> {
        if !self.file.metadata()?.is_dir() || Identity::of(&self.file.metadata()?) != self.identity
        {
            return Err("retained directory descriptor changed".into());
        }
        for link in &self.links {
            require_named(&link.parent, &link.name, &link.identity)?;
        }
        Ok(())
    }

    pub(crate) fn require_private(&self) -> SemanticPredictionResultV1<()> {
        self.require_current()?;
        let meta = self.file.metadata()?;
        // SAFETY: geteuid has no pointer arguments or side effects.
        if meta.uid() != unsafe { libc::geteuid() } || meta.mode() & 0o777 != 0o700 {
            return Err("private owner directory required".into());
        }
        Ok(())
    }

    pub(super) fn child(&self, name: &OsStr) -> SemanticPredictionResultV1<Self> {
        normal_name(name)?;
        self.require_current()?;
        let file = Arc::new(open_at(
            &self.file,
            name,
            libc::O_RDONLY | libc::O_DIRECTORY,
        )?);
        let meta = file.metadata()?;
        if !meta.is_dir() {
            return Err("retained child is not a directory".into());
        }
        let identity = Identity::of(&meta);
        require_named(&self.file, name, &identity)?;
        let mut links = self.links.clone();
        links.push(Link {
            parent: Arc::clone(&self.file),
            name: name.to_owned(),
            identity: identity.clone(),
        });
        Ok(Self {
            file,
            path: self.path.join(name),
            identity,
            links,
        })
    }

    pub(super) fn create_child(&self, name: &OsStr) -> SemanticPredictionResultV1<Self> {
        normal_name(name)?;
        self.require_private()?;
        let c_name = CString::new(name.as_bytes())?;
        // SAFETY: the retained parent and NUL-terminated name remain alive.
        if unsafe { libc::mkdirat(self.file.as_raw_fd(), c_name.as_ptr(), 0o700) } != 0 {
            return Err(std::io::Error::last_os_error().into());
        }
        let child = self.child(name)?;
        child.require_private()?;
        self.file.sync_all()?;
        Ok(child)
    }

    pub(super) fn contains(&self, name: &OsStr) -> SemanticPredictionResultV1<bool> {
        normal_name(name)?;
        self.require_current()?;
        let c_name = CString::new(name.as_bytes())?;
        let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
        // SAFETY: stat is writable and name and parent remain alive.
        let result = unsafe {
            libc::fstatat(
                self.file.as_raw_fd(),
                c_name.as_ptr(),
                stat.as_mut_ptr(),
                libc::AT_SYMLINK_NOFOLLOW,
            )
        };
        if result == 0 {
            return Ok(true);
        }
        let error = std::io::Error::last_os_error();
        if error.kind() == std::io::ErrorKind::NotFound {
            Ok(false)
        } else {
            Err(error.into())
        }
    }

    pub(super) fn open_file(&self, name: &OsStr) -> SemanticPredictionResultV1<HeldFile> {
        normal_name(name)?;
        self.require_current()?;
        let file = Arc::new(open_at(&self.file, name, libc::O_RDONLY)?);
        HeldFile::capture(self.clone(), name.to_owned(), file)
    }

    pub(super) fn relative_file(&self, relative: &Path) -> SemanticPredictionResultV1<HeldFile> {
        if relative.is_absolute() {
            return Err("relative retained input required".into());
        }
        let parts = relative
            .components()
            .map(|part| match part {
                Component::Normal(name) => Ok(name),
                _ => Err("non-normal retained input"),
            })
            .collect::<Result<Vec<_>, _>>()?;
        let (name, parents) = parts.split_last().ok_or("empty retained input")?;
        let mut directory = self.clone();
        for parent in parents {
            directory = directory.child(parent)?;
        }
        directory.open_file(name)
    }

    pub(super) fn new_file(&self, name: &OsStr) -> SemanticPredictionResultV1<OutputFile> {
        normal_name(name)?;
        self.require_private()?;
        let file = Arc::new(open_at(
            &self.file,
            name,
            libc::O_RDWR | libc::O_CREAT | libc::O_EXCL,
        )?);
        let meta = file.metadata()?;
        require_regular(&meta)?;
        if meta.len() != 0 || meta.mode() & 0o777 != 0o600 {
            return Err("new private output identity differs".into());
        }
        require_named(&self.file, name, &Identity::of(&meta))?;
        self.file.sync_all()?;
        Ok(OutputFile {
            directory: self.clone(),
            name: name.to_owned(),
            identity: Identity::of(&meta),
            file,
        })
    }

    pub(super) fn write_new(
        &self,
        name: &OsStr,
        bytes: &[u8],
    ) -> SemanticPredictionResultV1<HeldFile> {
        let output = self.new_file(name)?;
        output.file.write_all_at(bytes, 0)?;
        output.file.sync_all()?;
        output.seal()
    }

    /// Compare the original model directory's visible files with the manifest.
    /// Enumeration borrows retained descriptors and never follows source links.
    pub(super) fn visible_regular_files(
        &self,
        maximum_entries: usize,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> SemanticPredictionResultV1<std::collections::BTreeSet<PathBuf>> {
        let mut remaining = maximum_entries;
        let mut pending = vec![(self.clone(), PathBuf::new())];
        let mut files = std::collections::BTreeSet::new();
        while let Some((directory, prefix)) = pending.pop() {
            context.require_live()?;
            let seal = directory.seal_directory()?;
            for entry in rustix::fs::Dir::read_from(directory.file.as_ref())? {
                context.require_live()?;
                let entry = entry?;
                let bytes = entry.file_name().to_bytes();
                if bytes == b"." || bytes == b".." {
                    continue;
                }
                remaining = remaining
                    .checked_sub(1)
                    .ok_or("model directory entry limit")?;
                // Preserve the original Python verifier's hidden-entry rule.
                if bytes.starts_with(b".") {
                    continue;
                }
                let name = OsStr::from_bytes(bytes);
                normal_name(name)?;
                let opened = open_at(&directory.file, name, libc::O_RDONLY)?;
                let metadata = opened.metadata()?;
                let relative = prefix.join(name);
                if metadata.is_dir() {
                    pending.push((directory.child(name)?, relative));
                } else if metadata.is_file() {
                    require_named(&directory.file, name, &Identity::of(&metadata))?;
                    files.insert(relative);
                } else {
                    return Err("non-regular visible model entry".into());
                }
            }
            seal.require_current()?;
        }
        self.require_current()?;
        context.require_live()?;
        Ok(files)
    }

    pub(super) fn seal_directory(&self) -> SemanticPredictionResultV1<DirectorySeal> {
        self.require_current()?;
        Ok(DirectorySeal {
            directory: self.clone(),
            stamp: stamp(&self.file.metadata()?),
        })
    }
}

pub(super) struct DirectorySeal {
    directory: Directory,
    stamp: (u64, i64, i64, i64, i64),
}

impl DirectorySeal {
    pub(super) fn require_current(&self) -> SemanticPredictionResultV1<()> {
        self.directory.require_current()?;
        if stamp(&self.directory.file.metadata()?) != self.stamp {
            return Err("private staged directory changed during execution".into());
        }
        Ok(())
    }
}

pub(super) struct OutputFile {
    directory: Directory,
    name: std::ffi::OsString,
    identity: Identity,
    pub(super) file: Arc<File>,
}

impl OutputFile {
    pub(super) fn require_current(&self) -> SemanticPredictionResultV1<()> {
        self.directory.require_current()?;
        let meta = self.file.metadata()?;
        require_regular(&meta)?;
        if Identity::of(&meta) != self.identity {
            return Err("private output descriptor changed".into());
        }
        require_named(&self.directory.file, &self.name, &self.identity)
    }

    pub(super) fn seal(&self) -> SemanticPredictionResultV1<HeldFile> {
        self.require_current()?;
        HeldFile::capture(
            self.directory.clone(),
            self.name.clone(),
            Arc::clone(&self.file),
        )
    }
}

#[derive(Clone)]
pub(super) struct HeldFile {
    directory: Directory,
    name: std::ffi::OsString,
    file: Arc<File>,
    identity: Identity,
    stamp: (u64, i64, i64, i64, i64),
}

impl HeldFile {
    fn capture(
        directory: Directory,
        name: std::ffi::OsString,
        file: Arc<File>,
    ) -> SemanticPredictionResultV1<Self> {
        let meta = file.metadata()?;
        require_regular(&meta)?;
        let value = Self {
            directory,
            name,
            file,
            identity: Identity::of(&meta),
            stamp: stamp(&meta),
        };
        value.require_current()?;
        Ok(value)
    }

    pub(super) fn require_current(&self) -> SemanticPredictionResultV1<()> {
        self.directory.require_current()?;
        let meta = self.file.metadata()?;
        require_regular(&meta)?;
        if Identity::of(&meta) != self.identity || stamp(&meta) != self.stamp {
            return Err("retained input changed".into());
        }
        require_named(&self.directory.file, &self.name, &self.identity)
    }

    pub(super) fn read(
        &self,
        maximum: u64,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> SemanticPredictionResultV1<Vec<u8>> {
        context.require_live()?;
        self.require_current()?;
        if self.stamp.0 > maximum {
            return Err("retained input exceeds its bound".into());
        }
        let mut bytes = Vec::with_capacity(usize::try_from(self.stamp.0)?);
        let mut buffer = [0_u8; 64 * 1024];
        loop {
            context.require_live()?;
            let offset = u64::try_from(bytes.len())?;
            let count = self.file.read_at(&mut buffer, offset)?;
            if count == 0 {
                break;
            }
            if offset
                .checked_add(count as u64)
                .is_none_or(|end| end > maximum)
            {
                return Err("retained input grew beyond its bound".into());
            }
            bytes.extend_from_slice(&buffer[..count]);
        }
        self.require_current()?;
        if bytes.len() as u64 != self.stamp.0 {
            return Err("retained input length changed".into());
        }
        context.require_live()?;
        Ok(bytes)
    }

    pub(super) fn copy_pinned(
        &self,
        destination: &Directory,
        name: &OsStr,
        expected: Digest32,
        expected_bytes: u64,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> SemanticPredictionResultV1<HeldFile> {
        self.require_current()?;
        if self.stamp.0 != expected_bytes {
            return Err("retained model file length differs".into());
        }
        let output = destination.new_file(name)?;
        let mut hash = sha2::Sha256::new();
        let mut offset = 0_u64;
        let mut buffer = [0_u8; 64 * 1024];
        loop {
            context.require_live()?;
            let count = self.file.read_at(&mut buffer, offset)?;
            if count == 0 {
                break;
            }
            let end = offset
                .checked_add(count as u64)
                .ok_or("model length overflow")?;
            if end > expected_bytes {
                return Err("model file grew".into());
            }
            output.file.write_all_at(&buffer[..count], offset)?;
            hash.update(&buffer[..count]);
            offset = end;
        }
        if offset != expected_bytes || Digest32::from_array(hash.finalize().into()) != expected {
            return Err("retained model file differs from its exact pin".into());
        }
        output.file.sync_all()?;
        self.require_current()?;
        context.require_live()?;
        output.seal()
    }

    pub(super) fn stdio_file(&self) -> SemanticPredictionResultV1<Arc<File>> {
        self.require_current()?;
        Ok(Arc::clone(&self.file))
    }

    pub(super) fn stdio(&self) -> SemanticPredictionResultV1<std::process::Stdio> {
        self.require_current()?;
        // The original descriptor was never consumed through its shared offset.
        Ok(std::process::Stdio::from(self.file.try_clone()?))
    }
}

fn stamp(meta: &Metadata) -> (u64, i64, i64, i64, i64) {
    (
        meta.len(),
        meta.mtime(),
        meta.mtime_nsec(),
        meta.ctime(),
        meta.ctime_nsec(),
    )
}

fn require_regular(meta: &Metadata) -> SemanticPredictionResultV1<()> {
    // SAFETY: geteuid has no pointer arguments or side effects.
    if !meta.is_file()
        || meta.nlink() != 1
        || meta.uid() != unsafe { libc::geteuid() }
        || meta.mode() & 0o022 != 0
    {
        return Err("single-link owner-held regular input required".into());
    }
    Ok(())
}

fn normal_name(name: &OsStr) -> SemanticPredictionResultV1<()> {
    let mut parts = Path::new(name).components();
    if !matches!(parts.next(), Some(Component::Normal(_))) || parts.next().is_some() {
        return Err("one normal retained entry name required".into());
    }
    Ok(())
}

fn require_named(
    parent: &File,
    name: &OsStr,
    identity: &Identity,
) -> SemanticPredictionResultV1<()> {
    let name = CString::new(name.as_bytes())?;
    let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
    // SAFETY: stat is writable and both the held descriptor and name are alive.
    if unsafe {
        libc::fstatat(
            parent.as_raw_fd(),
            name.as_ptr(),
            stat.as_mut_ptr(),
            libc::AT_SYMLINK_NOFOLLOW,
        )
    } != 0
    {
        return Err(std::io::Error::last_os_error().into());
    }
    // SAFETY: a successful fstatat initialized the complete stat object.
    let stat = unsafe { stat.assume_init() };
    if Identity::from_stat_values(stat.st_dev, stat.st_ino, stat.st_uid, stat.st_mode) != *identity
    {
        return Err("named entry differs from its retained descriptor".into());
    }
    Ok(())
}

#[cfg(test)]
#[path = "cell_semantic_retained_identity_tests.rs"]
mod identity_conversion_tests;
