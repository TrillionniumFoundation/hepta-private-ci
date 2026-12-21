//! Qualification-only bounded public records. No secret-key or grant constructor.
use super::*;
use serde::Serialize;
use serde::de::DeserializeOwned;
use std::io::Read;
use std::os::unix::fs::MetadataExt;

pub(super) type Hash = [u8; 32];
pub(super) fn hash(value: Hash) -> Digest32 {
    Digest32::from_array(value)
}
pub(super) fn stable(value: &str) -> PipelineResult<StableId> {
    Ok(StableId::new(value)?)
}
pub(super) fn generation(value: u64) -> PipelineResult<Generation> {
    Ok(Generation::new(value)?)
}
pub(super) fn require(value: bool, message: &'static str) -> PipelineResult {
    if value { Ok(()) } else { Err(message.into()) }
}
pub(super) fn existing(path: &Path) -> PipelineResult<File> {
    let before = std::fs::symlink_metadata(path)?;
    require(before.is_file() && before.nlink() == 1, "existing regular owner file")?;
    let file = OpenOptions::new().read(true).write(true).open(path)?;
    let after = file.metadata()?;
    require((before.dev(), before.ino()) == (after.dev(), after.ino()), "same opened owner file")?;
    Ok(file)
}
pub(super) fn bytes(path: &Path) -> PipelineResult<Vec<u8>> {
    let before = std::fs::symlink_metadata(path)?;
    require(before.is_file() && before.nlink() == 1 && before.len() <= 2_097_152,
            "bounded regular qualification input")?;
    let file = File::open(path)?;
    let after = file.metadata()?;
    require((before.dev(), before.ino()) == (after.dev(), after.ino()), "same qualification input")?;
    let mut output = Vec::new();
    file.take(2_097_153).read_to_end(&mut output)?;
    require(output.len() as u64 == before.len(), "complete bounded qualification input")?;
    Ok(output)
}
pub(super) fn read<T: DeserializeOwned>(path: &Path) -> PipelineResult<T> {
    Ok(serde_json::from_slice(&bytes(path)?)?)
}
pub(super) fn write<T: Serialize>(root: &Path, name: &str, value: &T) -> PipelineResult {
    write_bytes(root, name, &serde_json::to_vec(value)?)
}
pub(super) fn signature(value: &[u8]) -> PipelineResult<[u8; 64]> {
    value.try_into().map_err(|_| "exact retained signature width".into())
}
