use super::File;
use super::MAX_CONTROL_OWNER_MARKER_BYTES;
use super::NduPublicationErrorV1;
use super::Path;
use super::fs;

/// The original Control WAL, lock marker and pinned private parent must
/// belong to the CURRENT effective Unix principal. Merely matching file
/// descriptor and pathname UIDs is not enough for privileged readers.
/// This local ownership fence is not external anti-rollback or signing proof.
#[cfg(unix)]
pub(super) fn control_original_owner_uid_matches_euid(opened_uid: u32, named_uid: u32) -> bool {
    let euid = rustix::process::geteuid().as_raw();
    opened_uid == euid && named_uid == euid
}

/// A persistent writer-lock inode is independent of the append-only journal
/// inode. Losing either path must never silently bootstrap a new Control
/// frontier, even when the old writer held a lock on an unlinked WAL inode.
/// This is local durability only; external custody is still mandatory.
#[cfg(unix)]
pub(super) fn control_owner_file_identity(
    file: &File,
    path: &Path,
) -> Result<(u64, u64), NduPublicationErrorV1> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;

    let opened = file
        .metadata()
        .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
    let named = fs::symlink_metadata(path).map_err(|_| NduPublicationErrorV1::Indeterminate)?;
    if !opened.is_file()
        || !named.file_type().is_file()
        || opened.dev() != named.dev()
        || opened.ino() != named.ino()
        || !control_original_owner_uid_matches_euid(opened.uid(), named.uid())
        || opened.nlink() != 1
        || named.nlink() != 1
        || opened.permissions().mode() & 0o077 != 0
        || named.permissions().mode() & 0o077 != 0
    {
        return Err(NduPublicationErrorV1::Indeterminate);
    }
    Ok((opened.dev(), opened.ino()))
}

/// Construct the canonical original Control lock marker without heap
/// allocation on each live Neuron checkpoint/readback. The bootstrap uses the
/// identical NDUW1 grammar, including decimal u64 device/inode and final LF.
/// This is an identity check, never independent authority or a signed proof.
#[cfg(unix)]
pub(super) fn encode_control_owner_marker_v1(
    device: u64,
    inode: u64,
) -> Result<([u8; MAX_CONTROL_OWNER_MARKER_BYTES], usize), NduPublicationErrorV1> {
    let mut marker = [0_u8; MAX_CONTROL_OWNER_MARKER_BYTES];
    let prefix = b"NDUW1|";
    marker[..prefix.len()].copy_from_slice(prefix);
    let mut used = prefix.len();

    for (value, separator) in [(device, b'|'), (inode, b'\n')] {
        // A decimal u64 uses at most 20 digits, including the value zero.
        let mut decimal = [0_u8; 20];
        let mut remaining = value;
        let mut begin = decimal.len();
        loop {
            begin -= 1;
            decimal[begin] = b'0' + (remaining % 10) as u8;
            remaining /= 10;
            if remaining == 0 {
                break;
            }
        }
        let digits = &decimal[begin..];
        let end = used
            .checked_add(digits.len() + 1)
            .ok_or(NduPublicationErrorV1::Capacity)?;
        if end > marker.len() {
            return Err(NduPublicationErrorV1::Capacity);
        }
        marker[used..end - 1].copy_from_slice(digits);
        marker[end - 1] = separator;
        used = end;
    }
    Ok((marker, used))
}

/// Bind the Control WAL bootstrap to one already-open private directory.
/// This also rejects a parent path rebind after its first canonical check.
/// Calls are read-only: only the independently locked WAL writer may mutate.
#[cfg(unix)]
pub(super) fn control_parent_dir_identity(
    directory: &File,
    parent: &Path,
) -> Result<(), NduPublicationErrorV1> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;

    if parent
        .canonicalize()
        .map_err(|_| NduPublicationErrorV1::UnsafePath)?
        != parent
    {
        return Err(NduPublicationErrorV1::UnsafePath);
    }
    let opened = directory
        .metadata()
        .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
    let named = fs::symlink_metadata(parent).map_err(|_| NduPublicationErrorV1::Indeterminate)?;
    if !opened.is_dir()
        || !named.file_type().is_dir()
        || named.file_type().is_symlink()
        || opened.dev() != named.dev()
        || opened.ino() != named.ino()
        || !control_original_owner_uid_matches_euid(opened.uid(), named.uid())
        || opened.permissions().mode() & 0o077 != 0
        || named.permissions().mode() & 0o077 != 0
    {
        return Err(NduPublicationErrorV1::Indeterminate);
    }
    Ok(())
}
