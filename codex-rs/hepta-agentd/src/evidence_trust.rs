//! Bounded private owner-file reads for kernel.evidence control inputs.

#[cfg(unix)]
use std::fs::OpenOptions;
#[cfg(unix)]
use std::io::Read;
use std::path::Path;

use crate::AgentdError;
use crate::AgentdIdentity;

#[cfg(unix)]
const MAX_EVIDENCE_TRUST_FILE_BYTES: u64 = 32_768;

#[cfg(unix)]
pub(crate) fn read_owner_file(
    path: &Path,
    identity: &AgentdIdentity,
) -> Result<Vec<u8>, AgentdError> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;

    if !path.is_absolute()
        || path.parent() != Some(identity.home_root.as_path())
        || identity.home_root.canonicalize()? != identity.home_root
    {
        return Err(invalid(
            "evidence owner file must be a direct child of the canonical Agent home",
        ));
    }
    let home_handle = OpenOptions::new()
        .read(/*read*/ true)
        .custom_flags(libc::O_CLOEXEC | libc::O_DIRECTORY | libc::O_NOFOLLOW)
        .open(&identity.home_root)?;
    let home = home_handle.metadata()?;
    let before = std::fs::symlink_metadata(path)?;
    if !home.is_dir()
        || home.mode() & 0o077 != 0
        || !before.is_file()
        || before.nlink() != 1
        || before.uid() != home.uid()
        || before.mode() & 0o077 != 0
        || before.len() == 0
        || before.len() > MAX_EVIDENCE_TRUST_FILE_BYTES
    {
        return Err(invalid(
            "evidence owner file must be a non-empty private owner-controlled regular file",
        ));
    }
    let mut file = OpenOptions::new()
        .read(/*read*/ true)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let opened = file.metadata()?;
    let identity_tuple = |metadata: &std::fs::Metadata| {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.uid(),
            metadata.mode(),
            metadata.nlink(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        )
    };
    if !opened.is_file()
        || opened.uid() != home.uid()
        || opened.mode() & 0o077 != 0
        || opened.nlink() != 1
        || opened.len() == 0
        || opened.len() > MAX_EVIDENCE_TRUST_FILE_BYTES
        || identity_tuple(&opened) != identity_tuple(&before)
    {
        return Err(invalid("evidence owner file changed while opening"));
    }
    let mut bytes = Vec::new();
    file.by_ref()
        .take(MAX_EVIDENCE_TRUST_FILE_BYTES + 1)
        .read_to_end(&mut bytes)?;
    let after = std::fs::symlink_metadata(path)?;
    let home_after = std::fs::symlink_metadata(&identity.home_root)?;
    let directory_identity = |metadata: &std::fs::Metadata| {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.uid(),
            metadata.mode(),
        )
    };
    if u64::try_from(bytes.len()).unwrap_or(u64::MAX) != before.len()
        || u64::try_from(bytes.len()).unwrap_or(u64::MAX) > MAX_EVIDENCE_TRUST_FILE_BYTES
        || !after.is_file()
        || identity_tuple(&after) != identity_tuple(&before)
        || identity_tuple(&file.metadata()?) != identity_tuple(&before)
        || directory_identity(&home_after) != directory_identity(&home)
        || directory_identity(&home_handle.metadata()?) != directory_identity(&home)
    {
        return Err(invalid("evidence owner file changed while reading"));
    }
    Ok(bytes)
}

#[cfg(not(unix))]
pub(crate) fn read_owner_file(
    _path: &Path,
    _identity: &AgentdIdentity,
) -> Result<Vec<u8>, AgentdError> {
    Err(invalid(
        "the kernel evidence owner-file profile currently requires Unix ownership checks",
    ))
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("kernel.evidence: {message}"))
}
