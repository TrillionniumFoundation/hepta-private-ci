//! Bounded descriptor reads and create-only writes for the research bridge.

use std::fs::symlink_metadata;
use std::fs::File;
use std::fs::Metadata;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::path::Path;

pub const MAX_REQUEST_BYTES: usize = 65_536;
pub const MAX_MANIFEST_BYTES: usize = 32_768;

pub fn same_file(left: &Metadata, right: &Metadata) -> bool {
    left.is_file()
        && right.is_file()
        && left.dev() == right.dev()
        && left.ino() == right.ino()
        && left.len() == right.len()
        && left.mtime() == right.mtime()
        && left.mtime_nsec() == right.mtime_nsec()
        && left.ctime() == right.ctime()
        && left.ctime_nsec() == right.ctime_nsec()
}

pub fn read_bounded(path: &Path, limit: usize) -> Result<Vec<u8>, String> {
    if path.as_os_str().len() > 4096 {
        return Err("input_path_too_long".to_owned());
    }
    let mut file = File::open(path).map_err(|error| format!("input_open:{error}"))?;
    let before = file
        .metadata()
        .map_err(|error| format!("input_stat:{error}"))?;
    let named = symlink_metadata(path).map_err(|error| format!("input_path_stat:{error}"))?;
    if !same_file(&before, &named) || before.len() > limit as u64 {
        return Err("input_identity_or_size".to_owned());
    }
    let mut raw = Vec::new();
    Read::by_ref(&mut file)
        .take(limit as u64 + 1)
        .read_to_end(&mut raw)
        .map_err(|error| format!("input_read:{error}"))?;
    let after = file
        .metadata()
        .map_err(|error| format!("input_final_stat:{error}"))?;
    let named = symlink_metadata(path).map_err(|error| format!("input_final_path_stat:{error}"))?;
    if raw.len() != before.len() as usize
        || raw.len() > limit
        || !same_file(&before, &after)
        || !same_file(&after, &named)
    {
        return Err("input_changed_or_exceeded_budget".to_owned());
    }
    Ok(raw)
}

pub fn write_new(path: &Path, raw: &[u8]) -> Result<(), String> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(|error| format!("publication_create:{error}"))?;
    file.write_all(raw)
        .and_then(|()| file.sync_all())
        .map_err(|error| format!("publication_write:{error}"))
}

pub fn sync_directory(path: &Path) -> Result<(), String> {
    File::open(path)
        .and_then(|file| file.sync_all())
        .map_err(|error| format!("directory_sync:{error}"))
}
