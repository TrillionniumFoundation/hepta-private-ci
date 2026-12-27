//! Private operator files and fail-closed durable in-flight fence.

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

use codex_hepta_types::Digest32;
use rustix::fs::Mode;
use rustix::fs::OFlags;

use super::E;

pub(super) fn private_directory(path: &Path) -> Result<(), E> {
    let meta = path.metadata()?;
    if !path.is_absolute()
        || path.canonicalize()? != path
        || !meta.is_dir()
        || meta.uid() != std::fs::metadata("/proc/self")?.uid()
        || meta.mode() & 0o077 != 0
    {
        return Err(E::Configuration("private directory"));
    }
    Ok(())
}

pub(super) fn read_owned(path: &Path, maximum: u64) -> Result<Vec<u8>, E> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(E::Configuration("absolute regular-file path required"));
    }
    let file = File::from(
        rustix::fs::open(
            path,
            OFlags::RDONLY | OFlags::CLOEXEC | OFlags::NOFOLLOW,
            Mode::empty(),
        )
        .map_err(std::io::Error::from)?,
    );
    let meta = file.metadata()?;
    let uid = std::fs::metadata("/proc/self")?.uid();
    if !meta.is_file()
        || meta.nlink() != 1
        || (meta.uid() != 0 && meta.uid() != uid)
        || meta.mode() & 0o022 != 0
        || meta.len() > maximum
    {
        return Err(E::Configuration("file ownership, mode or size"));
    }
    let mut bytes = Vec::new();
    file.take(maximum + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err(E::Configuration("file size"));
    }
    Ok(bytes)
}

pub(super) fn pinned(path: &Path, expected: Digest32, maximum: u64) -> Result<Vec<u8>, E> {
    let bytes = read_owned(path, maximum)?;
    if Digest32::of_bytes(&bytes) != expected {
        return Err(E::Configuration("file digest"));
    }
    Ok(bytes)
}

pub(super) fn new_file(path: &Path, bytes: &[u8]) -> Result<File, E> {
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(OFlags::NOFOLLOW.bits() as i32)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    file.seek(SeekFrom::Start(0))?;
    Ok(file)
}

pub(super) struct Fence {
    file: File,
    scope: Digest32,
    pub(super) pending: bool,
}

impl Fence {
    pub(super) fn open(file: File, scope: Digest32) -> Result<Self, E> {
        let meta = file.metadata()?;
        if !meta.is_file()
            || meta.nlink() != 1
            || meta.mode() & 0o077 != 0
            || meta.uid() != std::fs::metadata("/proc/self")?.uid()
            || meta.len() > 105
        {
            return Err(E::Configuration("private fence file"));
        }
        // A duplicated File shares its open file description and flock.
        // Reopen this admitted descriptor independently before locking.
        let reopened = OpenOptions::new()
            .read(true)
            .write(true)
            .open(format!("/proc/self/fd/{}", file.as_raw_fd()))?;
        let actual = reopened.metadata()?;
        if actual.dev() != meta.dev()
            || actual.ino() != meta.ino()
            || !actual.is_file()
            || actual.nlink() != 1
            || actual.uid() != meta.uid()
            || actual.mode() & 0o077 != 0
            || actual.len() > 105
        {
            return Err(E::Configuration("fence descriptor identity"));
        }
        drop(file);
        let mut file = reopened;
        file.try_lock().map_err(|_| E::Unresolved)?;
        file.seek(SeekFrom::Start(0))?;
        let mut raw = Vec::new();
        (&mut file).take(106).read_to_end(&mut raw)?;
        let mut fence = Self {
            file,
            scope,
            pending: false,
        };
        if raw.is_empty() {
            fence.record(Digest32::ZERO, /*pending*/ false)?;
        } else if raw.len() != 105
            || &raw[..8] != b"HPTANG01"
            || &raw[8..40] != scope.as_array()
            || raw[40] != 0
            || &raw[73..] != Digest32::of_bytes(&raw[..73]).as_array()
        {
            return Err(E::Unresolved);
        }
        Ok(fence)
    }

    pub(super) fn record(&mut self, request: Digest32, pending: bool) -> Result<(), E> {
        // Any write failure blocks this live object. Fixed-size, checksummed
        // replacement makes partial cold records fail closed instead of empty.
        self.pending = true;
        let mut raw = b"HPTANG01".to_vec();
        raw.extend_from_slice(self.scope.as_array());
        raw.push(u8::from(pending));
        raw.extend_from_slice(request.as_array());
        raw.extend_from_slice(Digest32::of_bytes(&raw).as_array());
        self.file.seek(SeekFrom::Start(0))?;
        self.file.write_all(&raw)?;
        self.file.sync_all()?;
        self.pending = pending;
        Ok(())
    }
}

#[cfg(test)]
#[path = "native_generator_storage_tests.rs"]
mod tests;
