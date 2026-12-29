use std::error::Error;
use std::fs::{self, File, OpenOptions};
use std::io::Write;
use std::path::Path;

pub use codex_hepta_types::{Digest32, Generation, StableId};
pub use serde_json::{Value, json};
pub type Result<T> = std::result::Result<T, Box<dyn Error>>;

pub fn id(value: &str) -> Result<StableId> {
    Ok(StableId::new(value.to_owned())?)
}
pub fn digest(value: &str) -> Result<Digest32> {
    Ok(value.parse()?)
}
pub fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key]
        .as_str()
        .ok_or_else(|| format!("missing string {key}").into())
}
pub fn number(value: &Value, key: &str) -> Result<u64> {
    value[key]
        .as_u64()
        .ok_or_else(|| format!("missing integer {key}").into())
}
pub fn integers(value: &Value) -> Result<Vec<i64>> {
    value
        .as_array()
        .ok_or("integer vector missing")?
        .iter()
        .map(|v| v.as_i64().ok_or_else(|| "invalid integer".into()))
        .collect()
}
pub fn read_json(path: impl AsRef<Path>) -> Result<Value> {
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}
pub fn sha(path: &Path) -> Result<Digest32> {
    Ok(Digest32::of_bytes(&fs::read(path)?))
}
pub fn require(condition: bool, message: &str) -> Result<()> {
    if condition {
        Ok(())
    } else {
        Err(message.to_owned().into())
    }
}
pub fn persist(path: &Path, bytes: &[u8]) -> Result<()> {
    match OpenOptions::new().write(true).create_new(true).open(path) {
        Ok(mut file) => {
            file.write_all(bytes)?;
            file.sync_all()?;
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            require(fs::read(path)? == bytes, "immutable object collision")?;
        }
        Err(error) => return Err(error.into()),
    }
    File::open(path.parent().ok_or("missing parent")?)?.sync_all()?;
    Ok(())
}
