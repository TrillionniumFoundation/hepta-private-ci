//! Descriptor-anchored material from an explicitly signed host-owned root.
//! The copied bytes still pass through the original FinalUse and durable barrier.
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AutomationPonPacketV1;
#[cfg(unix)]
use codex_hepta_contracts::Sha256Digest;
#[cfg(unix)]
use std::fs;
#[cfg(unix)]
use std::fs::File;
use std::path::Path;
#[cfg(unix)]
use std::path::PathBuf;
#[cfg(unix)]
use std::sync::Arc;
use std::time::Instant;

#[derive(Clone, Debug)]
pub(super) struct PonPacketRoot {
    #[cfg(unix)]
    path: PathBuf,
    #[cfg(unix)]
    directory: Arc<File>,
    #[cfg(unix)]
    identity: fs::Metadata,
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(message.to_string())
}

impl PonPacketRoot {
    #[cfg(unix)]
    pub(super) fn open(path: &Path, agent: &AgentdIdentity) -> Result<Self, AgentdError> {
        use std::os::unix::fs::MetadataExt;

        if !path.is_absolute()
            || path.canonicalize()? != path
            || [&agent.home_root, &agent.run_root, &agent.workspace]
                .iter()
                .any(|owned| path.starts_with(owned) || owned.starts_with(path))
        {
            return Err(invalid(
                "PoN packet root is not canonical or overlaps an Agent namespace",
            ));
        }
        let directory = unix::open_directory(&rustix::fs::CWD, path)?;
        let identity = directory.metadata()?;
        unix::check_directory(&identity, fs::metadata(&agent.home_root)?.uid())?;
        let root = Self {
            path: path.to_path_buf(),
            directory: Arc::new(directory),
            identity,
        };
        root.verify_identity()?;
        Ok(root)
    }

    #[cfg(not(unix))]
    pub(super) fn open(_path: &Path, _agent: &AgentdIdentity) -> Result<Self, AgentdError> {
        Err(invalid(
            "PoN packet roots require descriptor-relative file access",
        ))
    }

    #[cfg(unix)]
    pub(super) fn verify_identity(&self) -> Result<(), AgentdError> {
        use std::os::unix::fs::MetadataExt;

        let observed = fs::symlink_metadata(&self.path)?;
        let held = self.directory.metadata()?;
        if self.path.canonicalize()? != self.path
            || !unix::same_identity(&self.identity, &held)
            || !unix::same_identity(&self.identity, &observed)
        {
            return Err(invalid("PoN packet root identity changed"));
        }
        unix::check_directory(&held, self.identity.uid())?;
        unix::check_directory(&observed, self.identity.uid())
    }

    #[cfg(not(unix))]
    pub(super) fn verify_identity(&self) -> Result<(), AgentdError> {
        Err(invalid(
            "PoN packet roots require descriptor-relative file access",
        ))
    }

    #[cfg(unix)]
    pub(super) fn read(
        &self,
        packet: &AutomationPonPacketV1,
        deadline: Instant,
    ) -> Result<Vec<u8>, AgentdError> {
        unix::read(self, packet, deadline)
    }

    #[cfg(not(unix))]
    pub(super) fn read(
        &self,
        _packet: &AutomationPonPacketV1,
        _deadline: Instant,
    ) -> Result<Vec<u8>, AgentdError> {
        Err(invalid(
            "PoN packet roots require descriptor-relative file access",
        ))
    }
}

#[cfg(unix)]
mod unix {
    use super::*;
    use rustix::fd::AsFd;
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use rustix::fs::openat;
    use std::io::Read;
    use std::os::unix::fs::MetadataExt;

    pub(super) fn open_directory(parent: &impl AsFd, path: &Path) -> Result<File, AgentdError> {
        Ok(File::from(
            openat(
                parent,
                path,
                OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
                Mode::empty(),
            )
            .map_err(std::io::Error::from)?,
        ))
    }

    pub(super) fn check_directory(metadata: &fs::Metadata, uid: u32) -> Result<(), AgentdError> {
        if !metadata.is_dir()
            || metadata.uid() != uid
            || metadata.mode() & 0o022 != 0
            || metadata.nlink() == 0
        {
            return Err(invalid(
                "PoN packet directory owner or permissions are invalid",
            ));
        }
        Ok(())
    }

    pub(super) fn same_identity(left: &fs::Metadata, right: &fs::Metadata) -> bool {
        (left.dev(), left.ino(), left.uid(), left.gid(), left.mode())
            == (
                right.dev(),
                right.ino(),
                right.uid(),
                right.gid(),
                right.mode(),
            )
    }

    fn same_file(left: &fs::Metadata, right: &fs::Metadata) -> bool {
        same_identity(left, right)
            && (
                left.len(),
                left.nlink(),
                left.mtime(),
                left.mtime_nsec(),
                left.ctime(),
                left.ctime_nsec(),
            ) == (
                right.len(),
                right.nlink(),
                right.mtime(),
                right.mtime_nsec(),
                right.ctime(),
                right.ctime_nsec(),
            )
    }

    fn check_deadline(deadline: Instant) -> Result<(), AgentdError> {
        if Instant::now() >= deadline {
            return Err(invalid(
                "PoN packet material deadline expired before dispatch",
            ));
        }
        Ok(())
    }

    pub(super) fn read(
        root: &PonPacketRoot,
        packet: &AutomationPonPacketV1,
        deadline: Instant,
    ) -> Result<Vec<u8>, AgentdError> {
        packet.validate().map_err(AgentdError::Invalid)?;
        check_deadline(deadline)?;
        root.verify_identity()?;
        let components: Vec<_> = packet.relative_path.split('/').collect();
        let (name, parents) = components
            .split_last()
            .ok_or_else(|| invalid("empty PoN path"))?;
        let mut directories = vec![Arc::clone(&root.directory)];
        for component in parents {
            check_deadline(deadline)?;
            let parent = directories
                .last()
                .ok_or_else(|| invalid("missing PoN parent"))?;
            let directory = open_directory(parent.as_ref(), Path::new(component))?;
            check_directory(&directory.metadata()?, root.identity.uid())?;
            directories.push(Arc::new(directory));
        }
        let parent = directories
            .last()
            .ok_or_else(|| invalid("missing PoN file parent"))?;
        let mut input = File::from(
            openat(
                parent.as_ref(),
                *name,
                OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
                Mode::empty(),
            )
            .map_err(std::io::Error::from)?,
        );
        let before = input.metadata()?;
        if !before.is_file()
            || before.nlink() != 1
            || before.uid() != root.identity.uid()
            || before.mode() & 0o022 != 0
            || before.len() != packet.byte_length
        {
            return Err(invalid(
                "PoN packet file identity, permissions or length are invalid",
            ));
        }
        let capacity = usize::try_from(packet.byte_length)
            .map_err(|_| invalid("PoN packet allocation length is invalid"))?;
        let mut bytes = Vec::with_capacity(capacity);
        let mut buffer = [0_u8; 16 * 1024];
        loop {
            check_deadline(deadline)?;
            let read = input.read(&mut buffer)?;
            if read == 0 {
                break;
            }
            if bytes.len().saturating_add(read) > capacity {
                return Err(invalid("PoN packet grew during read"));
            }
            bytes.extend_from_slice(&buffer[..read]);
        }
        let current = File::from(
            openat(
                parent.as_ref(),
                *name,
                OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
                Mode::empty(),
            )
            .map_err(std::io::Error::from)?,
        );
        if !same_file(&before, &input.metadata()?)
            || !same_file(&before, &current.metadata()?)
            || bytes.len() != capacity
            || Sha256Digest::for_bytes(&bytes) != packet.payload_sha256
        {
            return Err(invalid("PoN packet changed before dispatch"));
        }
        // Check every directory edge again through its held parent descriptor.
        // Replacing a component with a symlink or another directory cannot make
        // the material admissible even if an earlier open was still alive.
        for (index, component) in parents.iter().enumerate() {
            let current = open_directory(directories[index].as_ref(), Path::new(component))?;
            let held = directories[index + 1].metadata()?;
            check_directory(&held, root.identity.uid())?;
            if !same_identity(&held, &current.metadata()?) {
                return Err(invalid("PoN packet parent identity changed during read"));
            }
        }
        root.verify_identity()?;
        check_deadline(deadline)?;
        Ok(bytes)
    }
}

#[cfg(all(
    test,
    target_os = "linux",
    any(target_arch = "x86_64", target_arch = "aarch64")
))]
#[path = "automation_effect_host_pon_packet_root_tests.rs"]
mod tests;
