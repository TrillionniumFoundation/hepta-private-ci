//! Bounded snapshot/WAL I/O through a retained private directory.
//! Persistence errors remain errors; the journal owner latches them until reopen.
use crate::error::ShellError;
use crate::model::sha256_hex;
use crate::private_state::PrivateStateRoot;
use std::io::Seek as _;
use std::io::SeekFrom;
use std::io::Write as _;
use std::path::Path;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
const WAL_MAGIC: &[u8; 8] = b"HPTNWAL1";
const WAL_HEADER_BYTES: usize = 8 + 4 + 64;
static STAGING_SEQUENCE: AtomicU64 = AtomicU64::new(/*v*/ 0);
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Boundary {
    Opened,
    Written,
    FileSynced,
    Replaced,
    DirectorySynced,
}
#[derive(Debug)]
pub(crate) struct WalFrames {
    pub(crate) frames: Vec<Vec<u8>>,
    pub(crate) valid_bytes: u64,
    pub(crate) total_bytes: u64,
    pub(crate) partial_tail: bool,
}
pub(crate) fn previous_path(path: &Path) -> PathBuf {
    let mut name = path.as_os_str().to_os_string();
    name.push(".previous");
    PathBuf::from(name)
}
pub(crate) fn wal_path(path: &Path) -> PathBuf {
    let mut name = path.as_os_str().to_os_string();
    name.push(".wal");
    PathBuf::from(name)
}
pub(crate) fn write_in_root(
    root: &PrivateStateRoot,
    path: &Path,
    bytes: &[u8],
) -> Result<(), ShellError> {
    write_at_boundaries_in_root(root, path, bytes, |_| Ok(()))
}
pub(crate) fn append_wal_frame_in_root(
    root: &PrivateStateRoot,
    snapshot_path: &Path,
    payload: &[u8],
    maximum_total: u64,
    maximum_frame: u64,
) -> Result<u64, ShellError> {
    if payload.is_empty() || payload.len() as u64 > maximum_frame {
        return Err(ShellError::State(
            "native journal WAL frame exceeds its byte budget".to_owned(),
        ));
    }
    let payload_length = u32::try_from(payload.len()).map_err(|_| {
        ShellError::State("native journal WAL frame length exceeds its wire type".to_owned())
    })?;
    let frame_bytes = WAL_HEADER_BYTES
        .checked_add(payload.len())
        .ok_or_else(|| ShellError::State("native journal WAL size overflow".to_owned()))?
        as u64;
    if frame_bytes > maximum_total {
        return Err(ShellError::State(
            "native journal WAL frame exceeds its total budget".to_owned(),
        ));
    }
    let path = wal_path(snapshot_path);
    let (mut file, created) = root.open_or_create(&path)?;
    let existing = file.metadata()?.len();
    let next = existing
        .checked_add(frame_bytes)
        .ok_or_else(|| ShellError::State("native journal WAL size overflow".to_owned()))?;
    if next > maximum_total {
        return Err(ShellError::State(
            "native journal WAL reached its checkpoint budget".to_owned(),
        ));
    }
    root.verify_file(&path, &file)?;
    // The enclosing OperationJournal retains the one real owner lock.
    file.seek(SeekFrom::End(0))?;
    file.write_all(WAL_MAGIC)?;
    file.write_all(&payload_length.to_be_bytes())?;
    file.write_all(sha256_hex(payload).as_bytes())?;
    file.write_all(payload)?;
    file.sync_all()?;
    root.verify_file(&path, &file)?;
    if created {
        root.sync()?;
    }
    Ok(next)
}
pub(crate) fn read_wal_frames_in_root(
    root: &PrivateStateRoot,
    snapshot_path: &Path,
    maximum_total: u64,
    maximum_frame: u64,
) -> Result<WalFrames, ShellError> {
    let path = wal_path(snapshot_path);
    if !root.exists(&path)? {
        return Ok(WalFrames {
            frames: Vec::new(),
            valid_bytes: 0,
            total_bytes: 0,
            partial_tail: false,
        });
    }
    let bytes = root.read_bytes(&path, maximum_total)?;
    let mut frames = Vec::new();
    let mut offset = 0usize;
    let mut partial_tail = false;
    while offset < bytes.len() {
        if bytes.len() - offset < WAL_HEADER_BYTES {
            partial_tail = true;
            break;
        }
        if &bytes[offset..offset + WAL_MAGIC.len()] != WAL_MAGIC {
            return Err(ShellError::State(
                "native journal WAL framing magic mismatch".to_owned(),
            ));
        }
        let length_offset = offset + WAL_MAGIC.len();
        let length =
            u32::from_be_bytes(bytes[length_offset..length_offset + 4].try_into().map_err(
                |_| ShellError::State("native journal WAL length framing failed".to_owned()),
            )?) as usize;
        if length == 0 || length as u64 > maximum_frame {
            return Err(ShellError::State(
                "native journal WAL frame length is invalid".to_owned(),
            ));
        }
        let checksum_offset = length_offset + 4;
        let payload_offset = checksum_offset + 64;
        let Some(end) = payload_offset.checked_add(length) else {
            return Err(ShellError::State(
                "native journal WAL frame length overflow".to_owned(),
            ));
        };
        if end > bytes.len() {
            partial_tail = true;
            break;
        }
        let checksum =
            std::str::from_utf8(&bytes[checksum_offset..payload_offset]).map_err(|_| {
                ShellError::State("native journal WAL checksum is not UTF-8".to_owned())
            })?;
        let payload = &bytes[payload_offset..end];
        if checksum != sha256_hex(payload) {
            return Err(ShellError::State(
                "native journal WAL frame checksum mismatch".to_owned(),
            ));
        }
        frames.push(payload.to_vec());
        offset = end;
    }
    Ok(WalFrames {
        frames,
        valid_bytes: offset as u64,
        total_bytes: bytes.len() as u64,
        partial_tail,
    })
}

pub(crate) fn truncate_wal_in_root(
    root: &PrivateStateRoot,
    snapshot_path: &Path,
    length: u64,
) -> Result<(), ShellError> {
    let path = wal_path(snapshot_path);
    if !root.exists(&path)? {
        return if length == 0 {
            Ok(())
        } else {
            Err(ShellError::State(
                "native journal WAL disappeared before truncation".to_owned(),
            ))
        };
    }
    let file = root.writable_file(&path)?;
    if length > file.metadata()?.len() {
        return Err(ShellError::State(
            "WAL truncation cannot extend the file".to_owned(),
        ));
    }
    root.verify_file(&path, &file)?;
    file.set_len(length)?;
    file.sync_all()?;
    root.verify_file(&path, &file)?;
    root.sync()
}
fn write_at_boundaries_in_root(
    root: &PrivateStateRoot,
    path: &Path,
    bytes: &[u8],
    mut observe: impl FnMut(Boundary) -> Result<(), ShellError>,
) -> Result<(), ShellError> {
    // Refuse malformed existing state before any replacement. A stale stage
    // is never reused or deleted by a later call.
    let _ = root.exists(path)?;
    let mut stage = None;
    for _ in 0..64 {
        let sequence = STAGING_SEQUENCE
            .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
                value.checked_add(/*rhs*/ 1)
            })
            .map_err(|_| ShellError::State("private staging sequence exhausted".to_owned()))?;
        let candidate = root.path().join(format!(
            ".native-journal-stage-{}-{sequence}",
            std::process::id()
        ));
        match root.create_file(&candidate) {
            Ok(file) => {
                stage = Some((candidate, file));
                break;
            }
            Err(ShellError::Io(error)) if error.kind() == std::io::ErrorKind::AlreadyExists => {}
            Err(error) => return Err(error),
        }
    }
    let (staged_path, mut file) = stage
        .ok_or_else(|| ShellError::State("private staging collision limit reached".to_owned()))?;
    // No best-effort pathname cleanup after an error: preserve uncertain state.
    observe(Boundary::Opened)?;
    file.write_all(bytes)?;
    observe(Boundary::Written)?;
    file.sync_all()?;
    observe(Boundary::FileSynced)?;
    root.replace(&staged_path, &file, path)?;
    observe(Boundary::Replaced)?;
    root.sync()?;
    observe(Boundary::DirectorySynced)?;
    Ok(())
}
// Original source controls retain their exact bodies. These private test-only
// adapters enter the same implementation with an existing private fixture root.
#[cfg(test)]
fn fixture_root(path: &Path) -> Result<PrivateStateRoot, ShellError> {
    let parent = path
        .parent()
        .ok_or_else(|| ShellError::InvalidInput("fixture path has no parent".to_owned()))?;
    PrivateStateRoot::open_existing(parent.to_path_buf())
}
#[cfg(test)]
fn write(path: &Path, bytes: &[u8]) -> Result<(), ShellError> {
    write_in_root(&fixture_root(path)?, path, bytes)
}
#[cfg(test)]
fn write_at_boundaries(
    path: &Path,
    bytes: &[u8],
    observe: impl FnMut(Boundary) -> Result<(), ShellError>,
) -> Result<(), ShellError> {
    write_at_boundaries_in_root(&fixture_root(path)?, path, bytes, observe)
}
#[cfg(test)]
fn append_wal_frame(
    path: &Path,
    payload: &[u8],
    maximum_total: u64,
    maximum_frame: u64,
) -> Result<u64, ShellError> {
    append_wal_frame_in_root(
        &fixture_root(path)?,
        path,
        payload,
        maximum_total,
        maximum_frame,
    )
}
#[cfg(test)]
fn read_wal_frames(
    path: &Path,
    maximum_total: u64,
    maximum_frame: u64,
) -> Result<WalFrames, ShellError> {
    read_wal_frames_in_root(&fixture_root(path)?, path, maximum_total, maximum_frame)
}
#[cfg(test)]
fn truncate_wal(path: &Path, length: u64) -> Result<(), ShellError> {
    truncate_wal_in_root(&fixture_root(path)?, path, length)
}
#[cfg(test)]
#[path = "journal_storage_tests.rs"]
mod tests;
