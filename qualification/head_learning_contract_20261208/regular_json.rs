//! JSON inputs are ordinary bounded files, not streams or final-component symlinks.
use std::fs::File;
use std::io::Read;
use std::path::Path;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[cfg(unix)]
fn open_regular(path: &Path) -> Result<File> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    Ok(File::from(rustix::fs::open(
        path,
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )?))
}

#[cfg(not(unix))]
fn open_regular(_path: &Path) -> Result<File> {
    Err("this qualification's regular-file JSON boundary requires Unix".into())
}

pub fn read_json<T: serde::de::DeserializeOwned>(path: &Path, maximum: u64) -> Result<T> {
    let file = open_regular(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > maximum {
        return Err("JSON input must be a bounded regular file".into());
    }
    let mut bytes = Vec::new();
    file.take(maximum.checked_add(1).ok_or("JSON size bound overflow")?)
        .read_to_end(&mut bytes)?;
    if u64::try_from(bytes.len())? > maximum {
        return Err("JSON input grew beyond its bound".into());
    }
    Ok(serde_json::from_slice(&bytes)?)
}
