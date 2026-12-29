//! Descriptor-bound, bounded fixture reads for the Unix qualification tool.
//! This is not a parent-directory lease or a production authority boundary.
#[cfg(unix)]
use std::fs::File;
#[cfg(unix)]
use std::fs::Metadata;
#[cfg(unix)]
use std::fs::OpenOptions;
#[cfg(unix)]
use std::io::ErrorKind;
#[cfg(unix)]
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
#[cfg(unix)]
use std::path::Component;
use std::path::Path;
#[cfg(unix)]
use std::path::PathBuf;

const MAX_FILE_BYTES: usize = 8_388_608;

#[cfg(unix)]
#[derive(Clone, Debug, Eq, PartialEq)]
struct Stamp {
    dev: u64,
    ino: u64,
    len: u64,
    mtime: (i64, i64),
    ctime: (i64, i64),
}

#[cfg(unix)]
fn stamp(metadata: &Metadata) -> Stamp {
    Stamp {
        dev: metadata.dev(),
        ino: metadata.ino(),
        len: metadata.len(),
        mtime: (metadata.mtime(), metadata.mtime_nsec()),
        ctime: (metadata.ctime(), metadata.ctime_nsec()),
    }
}

#[derive(Debug, Eq, PartialEq)]
struct ReadFailure {
    phase: &'static str,
    detail: String,
    observed_bytes: usize,
    buffer_bytes: usize,
}

impl std::fmt::Display for ReadFailure {
    fn fmt(&self, out: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            out,
            "{}: {}; observed_bytes={}; buffer_bytes={}",
            self.phase, self.detail, self.observed_bytes, self.buffer_bytes
        )
    }
}

#[cfg(unix)]
struct PreparedRead {
    file: File,
    path: PathBuf,
    initial: Stamp,
    limit: usize,
}

#[cfg(unix)]
impl PreparedRead {
    fn open(directory: &Path, relative: &str, limit: usize) -> Result<Self, ReadFailure> {
        let fail = |phase, detail: String| ReadFailure {
            phase,
            detail,
            observed_bytes: 0,
            buffer_bytes: 0,
        };
        if limit > MAX_FILE_BYTES || limit.checked_add(1).is_none() {
            return Err(fail("limit", "unsupported file budget".to_owned()));
        }
        let relative_path = Path::new(relative);
        if relative_path.as_os_str().is_empty()
            || !relative_path
                .components()
                .all(|part| matches!(part, Component::Normal(_)))
        {
            return Err(fail(
                "path",
                "normal relative components required".to_owned(),
            ));
        }
        let path = directory.join(relative_path);
        // O_NOFOLLOW covers the final component only. O_NONBLOCK prevents a
        // swapped FIFO from blocking open before the regular-file check.
        let file = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC)
            .open(&path)
            .map_err(|error| fail("open", error.to_string()))?;
        let metadata = file
            .metadata()
            .map_err(|error| fail("initial-fstat", error.to_string()))?;
        if !metadata.is_file() || metadata.len() > limit as u64 {
            return Err(fail(
                "initial-fstat",
                "regular bounded file required".to_owned(),
            ));
        }
        Ok(Self {
            file,
            path,
            initial: stamp(&metadata),
            limit,
        })
    }

    fn read(mut self) -> Result<Vec<u8>, ReadFailure> {
        let capacity = self.limit.checked_add(1).ok_or_else(|| ReadFailure {
            phase: "limit",
            detail: "sentinel overflow".to_owned(),
            observed_bytes: 0,
            buffer_bytes: 0,
        })?;
        let mut buffer = Vec::new();
        buffer
            .try_reserve_exact(capacity)
            .map_err(|error| ReadFailure {
                phase: "allocate",
                detail: error.to_string(),
                observed_bytes: 0,
                buffer_bytes: 0,
            })?;
        // One requested payload allocation of limit+1; no append/read_to_end.
        // Allocator bookkeeping and OS buffers are not included in this bound.
        buffer.resize(capacity, 0);
        let mut observed = 0;
        loop {
            let fail = |phase, detail: String| ReadFailure {
                phase,
                detail,
                observed_bytes: observed,
                buffer_bytes: capacity,
            };
            if observed == capacity {
                return Err(fail("read-limit", "sentinel byte observed".to_owned()));
            }
            match self.file.read(&mut buffer[observed..capacity]) {
                Ok(0) => break,
                Ok(count) => observed += count,
                Err(error) if error.kind() == ErrorKind::Interrupted => continue,
                Err(error) => return Err(fail("read", error.to_string())),
            }
        }
        let fail = |phase, detail: String| ReadFailure {
            phase,
            detail,
            observed_bytes: observed,
            buffer_bytes: capacity,
        };
        let after = self
            .file
            .metadata()
            .map_err(|error| fail("final-fstat", error.to_string()))?;
        let named = std::fs::symlink_metadata(&self.path)
            .map_err(|error| fail("final-lstat", error.to_string()))?;
        if !named.is_file() || named.dev() != self.initial.dev || named.ino() != self.initial.ino {
            return Err(fail(
                "final-lstat",
                "path no longer names the opened file".to_owned(),
            ));
        }
        if !after.is_file()
            || stamp(&after) != self.initial
            || stamp(&named) != stamp(&after)
            || after.len() != observed as u64
        {
            return Err(fail(
                "final-fstat",
                "file changed during bounded read".to_owned(),
            ));
        }
        buffer.truncate(observed);
        Ok(buffer)
    }
}

pub(super) fn bytes(directory: &Path, relative: &str, limit: usize) -> Result<Vec<u8>, String> {
    #[cfg(unix)]
    {
        PreparedRead::open(directory, relative, limit)
            .and_then(PreparedRead::read)
            .map_err(|error| error.to_string())
    }
    #[cfg(not(unix))]
    {
        let _ = (directory, relative, limit);
        Err("bounded fixture qualification requires a Unix descriptor profile".to_owned())
    }
}

#[cfg(all(test, unix))]
#[path = "bounded_file_tests.rs"]
mod tests;
