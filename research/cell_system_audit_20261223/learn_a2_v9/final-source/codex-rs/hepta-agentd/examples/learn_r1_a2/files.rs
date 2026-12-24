//! Bounded artifact reads and create-only evidence. No numerical work here.
use super::contract::FilePin;
use super::contract::MAX_OUTPUT;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_types::Digest32;
use serde::Serialize;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

pub fn read(pin: &FilePin, limit: u64) -> Result<Vec<u8>> {
    ensure!(
        pin.bytes > 0 && pin.bytes <= limit,
        "declared artifact bound before I/O"
    );
    let metadata = std::fs::symlink_metadata(&pin.path)?;
    ensure!(
        metadata.is_file() && metadata.len() == pin.bytes,
        "regular pinned artifact"
    );
    let mut file = File::open(&pin.path)?;
    ensure!(file.metadata()?.len() == pin.bytes, "opened artifact size");
    let mut bytes = Vec::with_capacity(usize::try_from(pin.bytes)?);
    (&mut file).take(limit + 1).read_to_end(&mut bytes)?;
    ensure!(
        bytes.len() as u64 == pin.bytes && Digest32::of_bytes(&bytes) == pin.digest()?,
        "actual artifact content"
    );
    Ok(bytes)
}
pub fn create(path: &Path, bytes: &[u8], limit: u64) -> Result<FilePin> {
    ensure!(bytes.len() as u64 <= limit, "output record bound");
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    if let Some(parent) = path.parent() {
        File::open(parent)?.sync_all()?;
    }
    Ok(FilePin {
        path: path.to_path_buf(),
        bytes: bytes.len() as u64,
        sha256: Digest32::of_bytes(bytes).to_string(),
    })
}
pub fn json(path: &Path, value: &impl Serialize, limit: u64) -> Result<FilePin> {
    let bytes = serde_json::to_vec_pretty(value)?;
    create(path, &bytes, limit)
}
pub fn directory_bytes(root: &Path) -> Result<u64> {
    let mut pending = vec![root.to_path_buf()];
    let mut total = 0_u64;
    let mut entries = 0_u64;
    while let Some(path) = pending.pop() {
        for row in std::fs::read_dir(path)? {
            let row = row?;
            let metadata = row.file_type()?;
            entries += 1;
            ensure!(
                entries <= 131_072 && !metadata.is_symlink(),
                "bounded evidence tree"
            );
            if metadata.is_dir() {
                pending.push(row.path());
            } else if metadata.is_file() {
                total = total
                    .checked_add(row.metadata()?.len())
                    .ok_or_else(|| anyhow::anyhow!("output size overflow"))?;
                ensure!(total <= MAX_OUTPUT, "unit output ceiling exceeded");
            }
        }
    }
    Ok(total)
}
