//! Linux admission for reads whose authority is bound to a proved file handle.
//!
//! The initial descriptor pins the inode while openat2 rejects symlink and magic-link
//! traversal during the secure reopen. Admission ends with matching namespace, mount,
//! device/inode, physical path, regular-file type and single-link metadata. Both path
//! opens use O_PATH; only the proved private regular-file descriptor is converted
//! through its kernel proc link to a readable handle and verified again. Subsequent
//! reads use only that admitted descriptor. Unlike Darwin O_UNIQUE, Linux checks link
//! count after opening; this is not a claim of identical atomic kernel semantics.

use std::fs::File;
use std::io;
use std::os::fd::AsFd;
use std::os::fd::AsRawFd;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::sync::Arc;
use std::sync::LazyLock;

use codex_utils_absolute_path::AbsolutePathBuf;
use codex_utils_path_uri::PathUri;
use rustix::fs::AtFlags;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use rustix::fs::ResolveFlags;
use rustix::fs::StatxFlags;
use tokio::io::AsyncReadExt;

use crate::FILE_READ_CHUNK_SIZE;
use crate::FileSystemSandboxContext;
use crate::local_file_system::authorize_stable_file_path;
use crate::local_file_system::authorized_read_error;
use crate::local_file_system::authorized_read_limit;
use crate::local_file_system::redact_file_access_error;

#[derive(Debug)]
struct MountNamespace {
    // Keep the namespace alive so its identity cannot be recycled during admission.
    descriptor: File,
    device: u64,
    inode: u64,
}

impl MountNamespace {
    fn capture() -> io::Result<Self> {
        let descriptor =
            File::open("/proc/thread-self/ns/mnt").map_err(redact_file_access_error)?;
        let metadata = descriptor.metadata().map_err(redact_file_access_error)?;
        Ok(Self {
            descriptor,
            device: metadata.dev(),
            inode: metadata.ino(),
        })
    }

    fn ensure_current(&self) -> io::Result<()> {
        let current = Self::capture()?;
        let pinned = self
            .descriptor
            .metadata()
            .map_err(redact_file_access_error)?;
        if current.device != pinned.dev()
            || current.inode != pinned.ino()
            || self.device != pinned.dev()
            || self.inode != pinned.ino()
        {
            return Err(authorized_read_error(io::ErrorKind::PermissionDenied));
        }
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub(super) struct UniqueFileIdentity {
    device: u64,
    inode: u64,
    mount: u64,
    namespace: Arc<MountNamespace>,
}

fn file_identity(file: &File, namespace: Arc<MountNamespace>) -> io::Result<UniqueFileIdentity> {
    namespace.ensure_current()?;
    let metadata = file.metadata().map_err(redact_file_access_error)?;
    if !metadata.is_file() || metadata.nlink() != 1 {
        return Err(authorized_read_error(io::ErrorKind::PermissionDenied));
    }
    let stat = rustix::fs::statx(file, "", AtFlags::EMPTY_PATH, StatxFlags::MNT_ID)
        .map_err(|error| redact_file_access_error(error.into()))?;
    if stat.stx_mask & StatxFlags::MNT_ID.bits() == 0 {
        return Err(authorized_read_error(io::ErrorKind::PermissionDenied));
    }
    Ok(UniqueFileIdentity {
        device: metadata.dev(),
        inode: metadata.ino(),
        mount: stat.stx_mnt_id,
        namespace,
    })
}

pub(super) fn stable_file_path(file: &impl AsFd) -> io::Result<AbsolutePathBuf> {
    let descriptor = file.as_fd();
    let before =
        rustix::fs::fstat(descriptor).map_err(|error| redact_file_access_error(error.into()))?;
    if rustix::fs::FileType::from_raw_mode(before.st_mode) != rustix::fs::FileType::RegularFile
        || before.st_nlink != 1
    {
        return Err(authorized_read_error(io::ErrorKind::PermissionDenied));
    }
    let fd = descriptor.as_raw_fd();
    let path = std::fs::read_link(format!("/proc/thread-self/fd/{fd}"))
        .map_err(redact_file_access_error)?;
    let after =
        rustix::fs::fstat(descriptor).map_err(|error| redact_file_access_error(error.into()))?;
    // The proc link's " (deleted)" suffix is also legal filename text. Prove
    // liveness from the pinned descriptor, never from that ambiguous spelling.
    if !path.is_absolute()
        || rustix::fs::FileType::from_raw_mode(after.st_mode) != rustix::fs::FileType::RegularFile
        || after.st_nlink != 1
        || before.st_dev != after.st_dev
        || before.st_ino != after.st_ino
    {
        return Err(authorized_read_error(io::ErrorKind::PermissionDenied));
    }
    AbsolutePathBuf::from_absolute_path_checked(path)
        .map_err(|_| authorized_read_error(io::ErrorKind::PermissionDenied))
}

fn verify_identity(file: &File, path: &Path, expected: &UniqueFileIdentity) -> io::Result<()> {
    expected.namespace.ensure_current()?;
    if stable_file_path(file)?.as_path() != path {
        return Err(authorized_read_error(io::ErrorKind::PermissionDenied));
    }
    // This final fstat and mount check precede admission; a link introduced after
    // admission does not invalidate the already-proved descriptor.
    let actual = file_identity(file, Arc::clone(&expected.namespace))?;
    if actual.device != expected.device
        || actual.inode != expected.inode
        || actual.mount != expected.mount
    {
        return Err(authorized_read_error(io::ErrorKind::PermissionDenied));
    }
    Ok(())
}

fn secure_reopen(path: &Path, expected: &UniqueFileIdentity) -> io::Result<File> {
    expected.namespace.ensure_current()?;
    let fd = rustix::fs::openat2(
        rustix::fs::CWD,
        path,
        OFlags::PATH | OFlags::CLOEXEC,
        Mode::empty(),
        ResolveFlags::NO_SYMLINKS | ResolveFlags::NO_MAGICLINKS,
    )
    .map_err(|error| redact_file_access_error(error.into()))?;
    let pinned = File::from(fd);
    verify_identity(&pinned, path, expected)?;
    // This is an internally owned, proved regular-file descriptor, never a
    // caller-supplied path or descriptor number. Keep it alive through conversion
    // so the proc link cannot resolve to a reused descriptor or another inode.
    let fd = pinned.as_raw_fd();
    let descriptor_path = format!("/proc/thread-self/fd/{fd}");
    let readable = File::from(
        rustix::fs::open(
            descriptor_path.as_str(),
            OFlags::RDONLY | OFlags::CLOEXEC | OFlags::NONBLOCK | OFlags::NOCTTY,
            Mode::empty(),
        )
        .map_err(|error| redact_file_access_error(error.into()))?,
    );
    verify_identity(&readable, path, expected)?;
    Ok(readable)
}

fn pin_file(path: &Path) -> io::Result<File> {
    // O_PATH pins the object without opening it for I/O before authorization.
    rustix::fs::open(path, OFlags::PATH | OFlags::CLOEXEC, Mode::empty())
        .map(File::from)
        .map_err(|error| redact_file_access_error(error.into()))
}

fn admit(path: &Path, sandbox: &FileSystemSandboxContext) -> io::Result<File> {
    let namespace = Arc::new(MountNamespace::capture()?);
    let original = pin_file(path)?;
    let identity = file_identity(&original, namespace)?;
    let physical_path = stable_file_path(&original)?;
    authorize_stable_file_path(physical_path.as_path(), sandbox)?;
    let admitted = secure_reopen(physical_path.as_path(), &identity)?;
    let reopened_path = stable_file_path(&admitted)?;
    authorize_stable_file_path(reopened_path.as_path(), sandbox)?;
    verify_identity(&admitted, physical_path.as_path(), &identity)?;
    // `original` remains alive through the final identity check, preventing inode ABA.
    drop(original);
    Ok(admitted)
}

pub(super) async fn read_bounded_authorized(
    path: &PathUri,
    sandbox: &FileSystemSandboxContext,
    max_bytes: usize,
) -> io::Result<Vec<u8>> {
    if !available() {
        return Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "bounded authorized file reads are unsupported",
        ));
    }
    let limit = authorized_read_limit(max_bytes)?;
    let path = path
        .to_abs_path()
        .map_err(|_| authorized_read_error(io::ErrorKind::InvalidInput))?;
    let sandbox = sandbox.clone();
    // All path and namespace work stays on one thread. After admission, async reads
    // can move between executor threads because they use only the returned descriptor.
    let file = tokio::task::spawn_blocking(move || admit(path.as_path(), &sandbox))
        .await
        .map_err(|_| authorized_read_error(io::ErrorKind::PermissionDenied))??;
    let mut bytes = Vec::with_capacity(max_bytes.min(FILE_READ_CHUNK_SIZE));
    tokio::fs::File::from_std(file)
        .take(limit)
        .read_to_end(&mut bytes)
        .await
        .map_err(redact_file_access_error)?;
    if bytes.len() > max_bytes {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "authorized file read exceeds bound",
        ));
    }
    Ok(bytes)
}

static AVAILABLE: LazyLock<bool> = LazyLock::new(|| {
    use std::os::unix::fs::DirBuilderExt;
    use std::os::unix::fs::symlink;

    let probe_dir = std::env::temp_dir().join(format!(
        "codex-linux-authorized-read-probe-{}-{}",
        std::process::id(),
        uuid::Uuid::new_v4()
    ));
    let mut builder = std::fs::DirBuilder::new();
    builder.mode(0o700);
    if builder.create(&probe_dir).is_err() {
        return false;
    }
    let result = (|| -> io::Result<bool> {
        let probe_dir = std::fs::canonicalize(&probe_dir)?;
        let path = probe_dir.join("original");
        let alias = probe_dir.join("alias");
        let link = probe_dir.join("symlink");
        std::fs::write(&path, b"probe")?;
        let original = pin_file(&path)?;
        let identity = file_identity(&original, Arc::new(MountNamespace::capture()?))?;
        let physical_path = stable_file_path(&original)?;
        let mut admitted = secure_reopen(physical_path.as_path(), &identity)?;
        let mut contents = Vec::new();
        std::io::Read::read_to_end(&mut admitted, &mut contents)?;
        if physical_path.as_path() != path || contents != b"probe" {
            return Ok(false);
        }
        // Exercise each kernel resolution flag directly: a later descriptor-path
        // comparison alone cannot prove that openat2 rejected link traversal.
        let probe_open = |path: &Path, resolve| {
            rustix::fs::openat2(
                rustix::fs::CWD,
                path,
                OFlags::PATH | OFlags::CLOEXEC,
                Mode::empty(),
                resolve,
            )
        };
        symlink(&path, &link)?;
        let ordinary_symlink_allowed = probe_open(&link, ResolveFlags::NO_MAGICLINKS).is_ok();
        let symlink_rejected = matches!(
            probe_open(&link, ResolveFlags::NO_SYMLINKS),
            Err(rustix::io::Errno::LOOP)
        );
        let fd = original.as_raw_fd();
        let magic_link_rejected = matches!(
            probe_open(
                Path::new(&format!("/proc/thread-self/fd/{fd}")),
                ResolveFlags::NO_MAGICLINKS,
            ),
            Err(rustix::io::Errno::LOOP)
        );
        std::fs::hard_link(&path, &alias)?;
        let hardlink_rejected = secure_reopen(&path, &identity).is_err();
        std::fs::remove_file(&alias)?;
        verify_identity(&admitted, &path, &identity)?;
        std::fs::remove_file(&path)?;
        let deleted_rejected = stable_file_path(&original).is_err()
            && file_identity(&original, Arc::clone(&identity.namespace)).is_err();
        Ok(ordinary_symlink_allowed
            && symlink_rejected
            && magic_link_rejected
            && hardlink_rejected
            && deleted_rejected)
    })()
    .unwrap_or(/*default*/ false);
    let _ = std::fs::remove_dir_all(&probe_dir);
    result
});

pub(super) fn available() -> bool {
    *AVAILABLE
}

#[cfg(test)]
pub(super) use tests::secure_reopen_matching_identity;
#[cfg(test)]
pub(super) use tests::unique_file_identity;

#[cfg(test)]
#[path = "linux_authorized_read_tests.rs"]
mod tests;
