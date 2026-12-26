//! Shared original custody checks for explicit calibration consumers.
use std::fs::File;
use std::os::unix::fs::MetadataExt;
use std::path::Component;
use std::path::Path;

type HostResult<T> = Result<T, Box<dyn std::error::Error>>;

pub fn root_boundary() -> HostResult<()> {
    let status = std::fs::read_to_string("/proc/self/status")?;
    for field in ["Uid:", "Gid:"] {
        let values = status
            .lines()
            .find_map(|line| line.strip_prefix(field))
            .ok_or("Root identity")?;
        if values.split_whitespace().count() != 4 || values.split_whitespace().any(|s| s != "0") {
            return Err("product provider requires actual Root custody identity".into());
        }
    }
    for field in ["CapInh:", "CapPrm:", "CapEff:", "CapBnd:", "CapAmb:"] {
        if status
            .lines()
            .find_map(|line| line.strip_prefix(field))
            .map(str::trim)
            != Some("0000000000000000")
        {
            return Err("product custody provider requires zero capabilities".into());
        }
    }
    if status
        .lines()
        .find_map(|line| line.strip_prefix("NoNewPrivs:"))
        .map(str::trim)
        != Some("1")
        || !std::fs::read_to_string("/proc/self/cgroup")?.contains("hepta-fixed-holdout-custody-")
    {
        return Err("product provider requires the existing bounded custody service".into());
    }
    Ok(())
}
pub(crate) fn private_parent(path: &Path) -> HostResult<File> {
    let parent = path.parent().ok_or("report parent")?;
    if !path.is_absolute()
        || path
            .components()
            .any(|c| matches!(c, Component::CurDir | Component::ParentDir))
    {
        return Err("canonical report location required".into());
    }
    for ancestor in parent.ancestors() {
        let meta = std::fs::symlink_metadata(ancestor)?;
        if !meta.is_dir() || meta.uid() != 0 || meta.mode() & 0o022 != 0 {
            return Err("unprotected report ancestor".into());
        }
    }
    if parent.metadata()?.mode() & 0o077 != 0 {
        return Err("original evaluation inputs require private Root custody".into());
    }
    Ok(File::open(parent)?)
}
