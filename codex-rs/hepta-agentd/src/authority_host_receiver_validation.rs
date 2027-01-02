//! Read-only validation used by the original Root receiver.
//! No issuer, service, listener or authority is constructed here.

use crate::HostAuthorityRegistration;
use std::io;
use std::os::unix::fs::MetadataExt;

pub(crate) fn verify_process(
    registration: &HostAuthorityRegistration,
    uid: u32,
    gid: u32,
) -> io::Result<()> {
    if registration.peer_pid == 0
        || registration.peer_pid > i32::MAX as u32
        || registration.process_start_ticks == 0
    {
        return Err(io::Error::other("invalid owner process"));
    }
    let boot = std::fs::read_to_string("/proc/sys/kernel/random/boot_id")?;
    if boot.trim() != registration.boot_id {
        return Err(io::Error::other("registered boot mismatch"));
    }
    let stat = std::fs::read_to_string(format!("/proc/{}/stat", registration.peer_pid))?;
    let start = stat
        .rsplit_once(") ")
        .and_then(|(_, fields)| fields.split_whitespace().nth(19))
        .and_then(|value| value.parse::<u64>().ok());
    if start != Some(registration.process_start_ticks) {
        return Err(io::Error::other("registered start identity mismatch"));
    }
    verify_process_credentials(registration.peer_pid, uid, gid)
}

/// Shared exact credential contract for the Root validator and the original
/// child's single-threaded transition. This supplies no identity or authority.
pub(crate) fn verify_process_credentials(pid: u32, uid: u32, gid: u32) -> io::Result<()> {
    if pid == 0 || pid > i32::MAX as u32 {
        return Err(io::Error::other("invalid owner process"));
    }
    let status = std::fs::read_to_string(format!("/proc/{pid}/status"))?;
    let actual_uid = status
        .lines()
        .find_map(|line| line.strip_prefix("Uid:"))
        .map(|line| line.split_whitespace().collect::<Vec<_>>());
    let expected_uid = uid.to_string();
    let actual_gid = status
        .lines()
        .find_map(|line| line.strip_prefix("Gid:"))
        .map(|line| line.split_whitespace().collect::<Vec<_>>());
    let expected_gid = gid.to_string();
    if actual_uid
        .as_ref()
        .is_none_or(|values| values.len() != 4 || values.iter().any(|value| *value != expected_uid))
        || actual_gid.as_ref().is_none_or(|values| {
            values.len() != 4 || values.iter().any(|value| *value != expected_gid)
        })
        || !status.lines().any(|line| line == "NoNewPrivs:\t1")
        || ["CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"]
            .iter()
            .any(|field| {
                !status.lines().any(|line| {
                    line.strip_prefix(field)
                        .is_some_and(|value| value == ":\t0000000000000000")
                })
            })
        || !status.lines().any(|line| {
            line.strip_prefix("Groups:")
                .is_some_and(|groups| groups.split_whitespace().next().is_none())
        })
    {
        return Err(io::Error::other(
            "owner must have exact dedicated UID/GID, no groups/capabilities and NoNewPrivileges",
        ));
    }
    Ok(())
}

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

#[cfg(test)]
#[path = "authority_host_process_tests.rs"]
mod process_tests;
