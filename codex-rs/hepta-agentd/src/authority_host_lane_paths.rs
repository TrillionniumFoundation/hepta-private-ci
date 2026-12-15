//! The original read-only lane path custody check shared by both sides.
//! This validates existing paths and neither binds nor reserves a listener.
use std::io;
use std::os::unix::fs::MetadataExt;

/// The authenticated consumer repeats the same path custody check before
/// connecting. This contains no registration, issuer or listener owner.
pub(crate) fn validate_lane_paths(paths: &[&std::path::PathBuf], peer_gid: u32) -> io::Result<()> {
    if paths.is_empty() {
        return Err(io::Error::other("lane sockets required"));
    }
    if paths
        .iter()
        .collect::<std::collections::BTreeSet<_>>()
        .len()
        != paths.len()
    {
        return Err(io::Error::other("distinct lane sockets required"));
    }
    let parent = paths[0]
        .parent()
        .ok_or_else(|| io::Error::other("socket parent"))?;
    let metadata = std::fs::symlink_metadata(parent)?;
    if !metadata.is_dir()
        || metadata.uid() != 0
        || metadata.gid() != peer_gid
        || metadata.mode() & 0o7777 != 0o2710
        || paths
            .iter()
            .any(|path| !path.is_absolute() || path.parent() != Some(parent))
    {
        return Err(io::Error::other(
            "private runtime parent must be root:peer-gid mode02710",
        ));
    }
    // Public runtime ancestors must allow peer traversal but never peer writes.
    // Every checked path is root-owned; the unprivileged peer cannot replace an
    // ancestor between this check and bind. Private state has stricter 0700 rules.
    for ancestor in parent.ancestors() {
        let entry = std::fs::symlink_metadata(ancestor)?;
        if !entry.is_dir() || entry.uid() != 0 || entry.mode() & 0o022 != 0 {
            return Err(io::Error::other("unsafe runtime ancestor"));
        }
    }
    Ok(())
}

